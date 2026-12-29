"""配音、字幕、背景音乐与混音。"""
import asyncio, array, hashlib, json, math, os, re, shutil, subprocess, tempfile, wave

SR = 24000
VOICES = {"female":"zh-CN-XiaoxiaoNeural", "male":"zh-CN-YunxiNeural", "lively":"zh-CN-XiaoyiNeural"}
FFMPEG = "ffmpeg"
NOWIN = 0x08000000 if os.name == "nt" else 0

class VoiceError(RuntimeError): pass

def run(cmd, **kw):
    r = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, creationflags=NOWIN, **kw)
    if r.returncode:
        raise RuntimeError(r.stderr.decode("utf-8","ignore")[-800:] or f"命令失败 {cmd[0]}")
    return r.stdout

def to_wav(src, dst, tempo=1.0):
    af = ["-af", f"atempo={tempo:.3f}"] if abs(tempo-1) > 0.01 else []
    run([FFMPEG,"-y","-loglevel","error","-i",src,*af,"-ac","1","-ar",str(SR),"-c:a","pcm_s16le",dst])
    return dst

def read_wav(p):
    with wave.open(p,"rb") as w:
        a = array.array("h"); a.frombytes(w.readframes(w.getnframes()))
    return a

def write_wav(p, a):
    with wave.open(p,"wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR); w.writeframes(a.tobytes())

def wav_dur(p):
    with wave.open(p,"rb") as w: return w.getnframes()/w.getframerate()

def chunk_text(text, maxlen=18):
    parts = [p for p in re.split(r"(?<=[，。；！？、,;!?])", text) if p.strip()]
    out, cur = [], ""
    for p in parts:
        if cur and (len(cur)+len(p) > maxlen or cur[-1] in "。！？"):
            out.append(cur); cur = p
        else: cur += p
    if cur: out.append(cur)
    res = []
    for o in out:
        while len(o) > maxlen + 6:
            k = len(o)//2 if len(o) < 2*(maxlen+6) else maxlen
            res.append(o[:k]); o = o[k:]
        res.append(o)
    return res or [text]

def marks_of(text, words):
    idx, marks = 0, []
    for (a,b,w) in words:
        j = text.find(w, idx)
        if j < 0: continue
        marks.append([j, a]); idx = j+len(w); marks.append([idx, b])
    return marks

def subtitles(text, marks, total, cut=None):
    m2 = marks or [[0,0],[len(text), total]]
    def at(i):
        prev = [0, 0.0]
        for m in m2:
            if m[0] >= i:
                if m[0] == prev[0]: return m[1]
                return prev[1] + (m[1]-prev[1])*(i-prev[0])/(m[0]-prev[0])
            prev = m
        return total
    subs, pos = [], 0
    chunks = chunk_text(text[:cut]) + chunk_text(text[cut:]) if cut and 0 < cut < len(text) else chunk_text(text)
    for c in chunks:
        subs.append([at(pos), 0, c.rstrip("，。；、,;")]); pos += len(c)
    for i in range(len(subs)-1): subs[i][1] = subs[i+1][0]
    subs[-1][1] = total
    return [s for s in subs if s[2].strip()] or [[0,total,text]]

async def _edge(text, path, rate, voice):
    import edge_tts
    c = edge_tts.Communicate(text, voice, rate=f"{int(rate):+d}%", boundary="WordBoundary")
    words = []
    with open(path, "wb") as f:
        async for ch in c.stream():
            if ch["type"] == "audio": f.write(ch["data"])
            elif ch["type"] == "WordBoundary":
                words.append((ch["offset"]/1e7, (ch["offset"]+ch["duration"])/1e7, ch["text"]))
    if os.path.getsize(path) < 200: raise RuntimeError("在线配音返回了空音频")
    return words

def edge_all(texts, outdir, rate, voice):
    import edge_tts  # noqa
    async def go():
        sem = asyncio.Semaphore(4)
        async def job(i, t):
            async with sem:
                p = os.path.join(outdir, f"e{i:02d}.mp3")
                err = None
                for k in range(2):
                    try:
                        return p, await asyncio.wait_for(_edge(t, p, rate, voice), 30)
                    except Exception as e:
                        err = e; await asyncio.sleep(0.8)
                raise err
        # 先试第一段，网络不通就尽快切换备用
        first = await job(0, texts[0])
        rest = await asyncio.gather(*[job(i+1,t) for i,t in enumerate(texts[1:])])
        return [first, *rest]
    return asyncio.run(go())

PS = r'''
$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Speech
$s = New-Object System.Speech.Synthesis.SpeechSynthesizer
$v = $s.GetInstalledVoices() | Where-Object { $_.Enabled -and $_.VoiceInfo.Culture.Name -like 'zh*' } | Select-Object -First 1
if (-not $v) { [Console]::Error.WriteLine('NO_ZH_VOICE'); exit 3 }
$s.SelectVoice($v.VoiceInfo.Name)
$s.Rate = [int]$env:REV_RATE
$lines = [System.IO.File]::ReadAllLines($env:REV_LIST, [System.Text.Encoding]::UTF8)
for ($i = 0; $i -lt $lines.Length; $i++) {
  $s.SetOutputToWaveFile((Join-Path $env:REV_DIR ("s{0:D2}.wav" -f $i)))
  $s.Speak($lines[$i])
}
$s.SetOutputToNull(); $s.Dispose()
'''

def ps_exe():
    root = os.environ.get("SystemRoot") or r"C:\Windows"
    p = os.path.join(root, "System32", "WindowsPowerShell", "v1.0", "powershell.exe")
    if not os.path.isfile(p): raise VoiceError("找不到 Windows PowerShell，无法调用本地系统语音")
    return p

def system_all(texts, outdir, rate):
    if os.name == "nt":
        # 用 Windows 自带的 System.Speech。命令以明文 -Command 传入，不写 .ps1 脚本，
        # 不改动执行策略，也不使用 -EncodedCommand。中文内容走 UTF-8 文件。
        lst = os.path.join(outdir, "list.txt")
        with open(lst, "w", encoding="utf-8") as f:
            f.write("\n".join(t.replace("\n"," ").replace("\r"," ") for t in texts) + "\n")
        env = dict(os.environ, REV_LIST=lst, REV_DIR=outdir, REV_RATE=str(max(-5,min(6,round(rate/8)))))
        try:
            run([ps_exe(),"-NoProfile","-NonInteractive","-Command",PS.strip()], env=env, timeout=180, stdin=subprocess.DEVNULL)
        except Exception as e:
            if "NO_ZH_VOICE" in str(e): raise VoiceError("这台电脑没有安装中文系统语音")
            raise VoiceError("本地系统语音调用失败：" + str(e))
        return [(os.path.join(outdir, f"s{i:02d}.wav"), []) for i in range(len(texts))]
    exe = shutil.which("espeak-ng") or shutil.which("espeak")
    if not exe: raise VoiceError("当前系统没有可用的本地语音")
    out = []
    for i,t in enumerate(texts):
        p = os.path.join(outdir, f"s{i:02d}.wav")
        run([exe, "-v", "cmn" if exe.endswith("ng") else "zh", "-s", str(int(170*(1+rate/100))), "-w", p, t])
        out.append((p, []))
    return out

def silent_all(texts, outdir, rate):
    out = []
    for i,t in enumerate(texts):
        n = int(SR * max(1.2, len(t)/4.5/(1+rate/100)))
        p = os.path.join(outdir, f"n{i:02d}.wav"); write_wav(p, array.array("h", bytes(n*2)))
        out.append((p, []))
    return out

MODES = {"online":["edge","system"], "auto":["edge","system"], "edge":["edge"],
         "local":["system"], "system":["system"], "none":["none"]}
ENGINE_NAMES = {"edge":"在线配音", "system":"本地系统语音", "none":"无配音"}

def synth(texts, outdir, rate=10, voice="female", mode="online", paces=None, log=print, refresh=False):
    """按来源分别缓存：在线配音只读在线缓存，断网时生成的本地语音不会被当成在线配音。
    refresh=True 时忽略在线缓存，重新向在线服务获取。"""
    os.makedirs(outdir, exist_ok=True)
    v = VOICES.get(voice, voice if str(voice).startswith("zh-") else VOICES["female"])
    paces = paces or [1.0]*len(texts)
    order = MODES.get(mode)
    if not order: raise VoiceError(f"不认识的配音方式：{mode}")
    errs = []
    for eng in order:
        key = hashlib.sha256(json.dumps([2, eng, texts, rate, v if eng == "edge" else "", paces], ensure_ascii=False).encode()).hexdigest()[:16]
        cache = os.path.join(outdir, f"c_{eng}_{key}.json")
        if os.path.isfile(cache) and not (refresh and eng == "edge"):
            try:
                with open(cache, encoding="utf-8") as fh: d = json.load(fh)
                vs = [dict(x, file=os.path.join(outdir, os.path.basename(x["file"]))) for x in d["v"]]
                if d.get("engine") == eng and len(vs) == len(texts) and all(os.path.isfile(x["file"]) for x in vs):
                    return vs, eng
            except (OSError, ValueError, KeyError, TypeError): pass
        tmp = tempfile.mkdtemp(prefix="t_", dir=outdir)
        try:
            if eng == "edge": res = edge_all(texts, tmp, rate, v)
            elif eng == "system": res = system_all(texts, tmp, rate)
            else: res = silent_all(texts, tmp, rate)
            if len(res) != len(texts): raise RuntimeError("配音段数不对")
            out = []
            for i, (t, (p, words)) in enumerate(zip(texts, res)):
                pace = max(0.5, min(2.0, float(paces[i] or 1)))
                tempo = 1/pace
                w = os.path.join(outdir, f"{eng}_{key}_{i:02d}.wav")
                to_wav(p, w, tempo)
                d = wav_dur(w)
                if d < 0.3: raise RuntimeError(f"第 {i+1} 段配音是空的")
                marks = [[c, x/tempo] for c,x in marks_of(t, words)]
                out.append({"file":w,"dur":d,"subs":subtitles(t,marks,d),"text":t,"marks":marks})
            with open(cache, "w", encoding="utf-8") as fh:
                json.dump({"v":out,"engine":eng}, fh, ensure_ascii=False)
            return out, eng
        except Exception as e:
            try: os.remove(cache)
            except OSError: pass
            msg = str(e) or type(e).__name__
            errs.append((eng, msg[:160]))
            if eng == "edge":
                log("【提示】在线配音（微软 Edge 语音）不可用，可能是断网、公司网络限制或服务暂时故障。")
                if "system" in order: log("【提示】正在改用电脑自带的本地系统语音。")
        finally:
            shutil.rmtree(tmp, ignore_errors=True)
    detail = "；".join(f"{ENGINE_NAMES.get(e,e)}: {m}" for e,m in errs)
    head = "在线语音连不上，本地系统语音也不可用。" if "edge" in order and "system" in order else ("在线语音不可用。" if "edge" in order else "本地系统语音不可用。")
    raise VoiceError("配音失败。" + head + "\n"
                     "可以这样处理：1）如果允许联网配音，检查网络后重新获取在线配音；2）在 Windows 设置的「语音」里安装中文语音包；"
                     "3）先不要配音，把 output.voice 改成 none 出一版只有字幕的视频。\n详细原因：" + detail)

def music_loop():
    """程序合成的 8 秒轻快循环：C-G-Am-F 和弦分解音 + 轻鼓点。不含任何外部素材。"""
    bpm = 120; beat = 0.5; dur = 8.0; n = int(SR*dur)
    buf = [0.0]*n
    mtof = lambda m: 440*2**((m-69)/12)
    def note(t0, f, ln, amp, dec=6.0):
        s0 = int(t0*SR); L = min(int(ln*SR), n-s0)
        w = 2*math.pi*f/SR
        for k in range(0, L):
            x = k/SR
            env = min(1, x/0.01)*math.exp(-dec*x)
            buf[s0+k] += amp*env*(math.sin(w*k) + 0.25*math.sin(2*w*k))
    chords = [(60,64,67),(55,59,62),(57,60,64),(53,57,60)]
    pat = [0,1,2,1,0,2,1,2]
    for ci, ch in enumerate(chords):
        base = ci*4*beat
        note(base, mtof(ch[0]-12), 1.8, 0.35, 2.0)
        for j,p in enumerate(pat):
            note(base+j*beat/2, mtof(ch[p]+12), 0.5, 0.16 if j%2 else 0.22, 7)
    seed = 7
    for b in range(16):
        s0 = int(b*beat*SR)
        for k in range(int(0.12*SR)):
            x=k/SR; buf[s0+k] += 0.3*math.exp(-28*x)*math.sin(2*math.pi*(110-50*x/0.12)*x)
        h0 = s0 + int(beat/2*SR)
        for k in range(int(0.04*SR)):
            seed = (seed*1103515245+12345) & 0x7fffffff
            buf[h0+k] += 0.06*math.exp(-80*k/SR)*((seed/0x7fffffff)*2-1)
    peak = max(abs(x) for x in buf) or 1
    return [x/peak for x in buf]

def mix(scene, out_wav, music=True, volume=0.10, custom=None):
    n = int(scene["duration"]*SR) + SR//10
    m = [0.0]*n
    for s in scene["segs"]:
        a = read_wav(s["file"]); o = int(s["a0"]*SR)
        for k in range(min(len(a), n-o)):
            m[o+k] += a[k]/32768
    if music:
        if custom and os.path.exists(custom):
            cw = out_wav + ".bgm.wav"; to_wav(custom, cw)
            loop = [x/32768 for x in read_wav(cw)]; os.remove(cw)
        else:
            loop = music_loop()
        L = len(loop); fade = SR*1.2
        for k in range(n):
            f = min(1.0, k/fade, (n-k)/(fade*1.5))
            m[k] += loop[k % L]*volume*f
    peak = max(abs(x) for x in m) or 1
    g = min(1.0, 0.95/peak)
    write_wav(out_wav, array.array("h", (int(x*g*32767) for x in m)))
