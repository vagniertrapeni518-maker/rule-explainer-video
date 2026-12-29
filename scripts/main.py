"""规则示意动画渲染器入口。
用法: render.bat 规则视频\项目名\分镜.json 规则视频\项目名\成片 [--workspace 工作空间] [--only h|v]
        [--check] [--preview] [--no-music] [--tts online|local] [--refresh-voice]
      render.bat --selftest [要检查能否写入的目录]
      render.bat --api 图片 规则视频\项目名   （备用：使用 API 读图写分镜）
"""
import argparse, glob, io, json, os, re, shutil, sys, tempfile, threading, time, subprocess, base64

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
SITE = os.path.join(ROOT, "runtime", "python", "Lib", "site-packages")
if os.name == "nt" and os.path.isdir(SITE): sys.path.append(SITE)
for st in (sys.stdout, sys.stderr):
    try: st.reconfigure(encoding="utf-8", errors="replace")
    except Exception: pass

import audio, timeline
from validate import validate, LAYOUTS
from browser import Hub, find_browser

WORK, OUTDIR = "规则视频", "成片"
IMG_EXT = {".png",".jpg",".jpeg",".webp",".bmp",".gif"}
AUD_EXT = {".mp3",".wav",".m4a",".aac",".ogg",".flac"}
WIN_RESERVED = {"con","prn","aux","nul",*(f"com{i}" for i in range(1,10)),*(f"lpt{i}" for i in range(1,10))}

def log(*a): print(*a, flush=True)

class Err(Exception): pass
class Invalid(Exception): pass

def find_ffmpeg():
    if os.name == "nt": c = [os.path.join(ROOT,"runtime","ffmpeg","ffmpeg.exe")]
    else: c = [os.environ.get("REV_FFMPEG"), shutil.which("ffmpeg")]
    for p in c:
        if p and os.path.isfile(p): return p
    raise Err("找不到 ffmpeg。技能包里缺少 runtime\\ffmpeg\\ffmpeg.exe，请重新完整解压技能包。")

def default_tts():
    """默认配音方式只在 assets/settings.json 的 tts_default 里配置。"""
    try:
        with open(os.path.join(ROOT,"assets","settings.json"), encoding="utf-8-sig") as fh:
            v = json.load(fh).get("tts_default")
    except (OSError, ValueError, AttributeError):
        v = None
    if v not in ("online","local"):
        raise Err("assets\\settings.json 里的 tts_default 必须是 online 或 local。")
    return v

def load(path):
    if not os.path.isfile(path): raise Err(f"找不到分镜文件：{path}")
    if os.path.getsize(path) > 2_000_000: raise Invalid("分镜文件太大，请精简内容")
    with open(path,"rb") as fh: raw = fh.read()
    for enc in ("utf-8-sig","gbk"):
        try: txt = raw.decode(enc); break
        except UnicodeDecodeError: continue
    else: raise Invalid("分镜文件编码无法识别，请用 UTF-8 保存。")
    txt = txt.strip(); fence = chr(96)*3
    if txt.startswith(fence): txt = txt.split("\n",1)[-1].rsplit(fence,1)[0]
    try: return json.loads(txt)
    except json.JSONDecodeError as e:
        raise Invalid(f"分镜 JSON 格式有误：第 {e.lineno} 行第 {e.colno} 列（{e.msg}）。请修正后重试。")
    except (ValueError, RecursionError):
        raise Invalid("分镜 JSON 无法解析，请检查内容。")

# ---------- 路径边界 ----------
def norm(p): return os.path.normcase(os.path.realpath(os.path.abspath(p)))
def inside(child, parent):
    c, p = norm(child), norm(parent)
    return c == p or c.startswith(p.rstrip(os.sep) + os.sep)

def clean_arg(p, what):
    s = str(p).strip().strip('"')
    if not s: raise Invalid(f"{what}为空。")
    if ".." in re.split(r"[\\/]+", s): raise Invalid(f"{what}不能包含 ..：{p}。请直接写 工作空间\\规则视频\\项目名 下的路径。")
    if any(ord(ch) < 32 for ch in s): raise Invalid(f"{what}里有非法字符。")
    return os.path.abspath(s)

def safe(name):
    s = re.sub(r'[\\/:*?"<>|\x00-\x1f\s]+', "_", str(name))
    s = re.sub(r"\.{2,}", "_", s).strip("._ ")[:40].strip("._ ")
    if not s: return "项目"
    if s.split(".")[0].lower() in WIN_RESERVED: s = "项目_" + s
    return s

def folder_ok(name):
    return (bool(name) and len(name) <= 60 and not re.search(r'[\\/:*?"<>|\x00-\x1f]', name)
            and name == name.strip(" .") and name.split(".")[0].lower() not in WIN_RESERVED
            and not name.startswith("."))

def check_project(proj, workspace=None):
    """proj 必须是 工作空间\\规则视频\\项目名。"""
    proj = os.path.abspath(proj)
    up = os.path.dirname(proj); name = os.path.basename(proj)
    if os.path.basename(up) != WORK:
        raise Invalid(f"项目文件夹必须放在 工作空间\\规则视频\\项目名 下，现在是：{proj}")
    if not folder_ok(name):
        raise Invalid(f"项目文件夹名「{name}」不适合做文件名，请改成「{safe(name)}」")
    ws = os.path.dirname(up)
    if workspace:
        w = clean_arg(workspace, "工作空间")
        if norm(w) != norm(ws):
            raise Invalid(f"项目文件夹不在当前工作空间里：{proj}。应放在 {os.path.join(w, WORK)} 下。")
    if inside(proj, ROOT) or inside(ROOT, proj):
        raise Invalid("不能把文件写进技能目录，请把项目文件夹放在当前工作空间下。")
    # 防止符号链接或目录联接把输出带到别处
    if norm(proj) != os.path.join(norm(ws), os.path.normcase(WORK), os.path.normcase(name)):
        raise Invalid(f"项目文件夹不能是链接到别处的目录：{proj}")
    return proj

def project_of(jp, workspace=None):
    d = os.path.dirname(jp)
    # 也允许拿旧版里存档的分镜重新渲染：项目名\成片\vN\xxx_分镜.json
    if re.fullmatch(r"v\d+", os.path.basename(d)) and os.path.basename(os.path.dirname(d)) == OUTDIR:
        d = os.path.dirname(os.path.dirname(d))
    return check_project(d, workspace)

def out_dir(arg, proj):
    o = clean_arg(arg, "输出目录") if arg else os.path.join(proj, OUTDIR)
    target = os.path.join(proj, OUTDIR)
    if os.path.normcase(os.path.normpath(o)) not in (os.path.normcase(os.path.normpath(proj)), os.path.normcase(os.path.normpath(target))):
        raise Invalid(f"输出只能写到 {target}，现在给的是：{o}")
    if os.path.lexists(target) and (not os.path.isdir(target) or norm(target) != os.path.join(norm(proj), os.path.normcase(OUTDIR))):
        raise Invalid(f"{target} 不是普通文件夹，不能作为输出目录。")
    return target

def sub_dir(parent, name):
    p = os.path.join(parent, name)
    if os.path.lexists(p) and (not os.path.isdir(p) or norm(p) != os.path.join(norm(parent), os.path.normcase(name))):
        raise Invalid(f"{p} 不是普通文件夹。")
    os.makedirs(p, exist_ok=True)
    return p

def asset(p, proj, exts, what):
    """素材只能来自项目文件夹内部。返回路径；找不到返回 None。"""
    s = str(p).strip().strip('"')
    parts = re.split(r"[\\/]+", s)
    if ".." in parts: raise Invalid(f"{what} 不能包含 ..")
    if os.name != "nt": s = s.replace("\\", "/")
    full = os.path.abspath(s if os.path.isabs(s) else os.path.join(proj, s))
    if re.match(r"^[A-Za-z]:", s) and not os.path.isabs(s):
        raise Invalid(f"{what} 的路径不合法：{p}")
    if not inside(full, proj):
        raise Invalid(f"{what} 只能用项目文件夹里的文件：{p}。请先把文件复制到 {proj}，再只写文件名。")
    if os.path.splitext(full)[1].lower() not in exts:
        raise Invalid(f"{what} 的格式不支持，可用：{'、'.join(sorted(exts))}")
    return full if os.path.isfile(full) else None

def photo_of(story, proj):
    src = story.get("source") or {}
    if not src.get("image"): return None
    box = src.get("photo_box")
    if box is False or ("photo_box" in src and box is None): return None
    p = asset(src["image"], proj, IMG_EXT, "source.image")
    if not p:
        log(f"【提示】找不到原图 {src['image']}，片头不放照片。"); return None
    try:
        from PIL import Image, ImageOps
        im = ImageOps.exif_transpose(Image.open(p)).convert("RGB")
    except Exception as e:
        log(f"【提示】原图打不开（{e}），片头不放照片。"); return None
    from PIL import Image
    W,H = im.size
    if box is None: box = [0,0,1,1]
    l,t,r,b = [float(v) for v in box]
    ins = 0.004 if (r-l) < 0.999 else 0
    x0,y0,x1,y1 = int((l+ins)*W), int((t+ins)*H), int((r-ins)*W), int((b-ins)*H)
    if x1-x0 < 20 or y1-y0 < 20:
        log("【提示】photo_box 太小，片头不放照片。"); return None
    c = im.crop((x0,y0,x1,y1))
    c.thumbnail((1400,1400))
    if c.width < 800: c = c.resize((800, max(1,int(c.height*800/c.width))), Image.LANCZOS)
    buf = io.BytesIO(); c.save(buf, "JPEG", quality=90)
    return "data:image/jpeg;base64," + base64.b64encode(buf.getvalue()).decode()

def layouts(story, only):
    o = story.get("output") or {}
    ratio = next((o[k] for k in ("ratio","aspect","aspect_ratio","比例") if k in o), None)
    want = only or o.get("layouts") or ({"16:9":"h","9:16":"v"}[ratio] if ratio else ["h","v"])
    if isinstance(want, str): want = [want]
    mp = {"h":"h","horizontal":"h","landscape":"h","横屏":"h","16:9":"h","v":"v","vertical":"v","portrait":"v","竖屏":"v","9:16":"v"}
    out = []
    for x in want:
        if x in ("both","all","全部"): return ["h","v"]
        if x in mp and mp[x] not in out: out.append(mp[x])
    return out or ["h","v"]

SIZE = {"h":("横屏",1920,1080), "v":("竖屏",1080,1920)}

def srt(scene):
    f = lambda x: "%02d:%02d:%02d,%03d" % (x//3600, x%3600//60, x%60, int(round(x*1000))%1000)
    return "\n".join(f"{i+1}\n{f(a)} --> {f(b)}\n{t}\n" for i,(a,b,t) in enumerate(scene["subs"]))

def key_times(scene):
    segs = scene["segs"]; ev = scene["events"]
    out = [("开场", segs[0]["t1"]-0.6)]
    cand = [e for e in ev if e["op"] in ("drop","throw","perform","pick","move")]
    if cand:
        e = cand[len(cand)//3]; out.append(("过程", e["t0"]+(e["t1"]-e["t0"])*0.5))
    else:
        s = segs[1]; out.append(("过程", (s["t0"]+s["t1"])/2))
    out.append(("片尾", scene["duration"]-0.5))
    return out

def workers_n(a):
    cpu = os.cpu_count() or 4
    return max(1, min(a.workers or max(1, cpu//2), 4))

def render_video(hub, scene, w, h, out, work, aud, nw, fps):
    n = int(round(scene["duration"]*fps)); step = (n+nw-1)//nw
    parts, errs = {}, []
    done = [0]; lock = threading.Lock()
    def job(i0):
        i1 = min(n, i0+step); path = os.path.join(work, f"c{i0}.mp4")
        try: ff = subprocess.Popen([audio.FFMPEG,"-y","-loglevel","error","-f","image2pipe","-framerate",str(fps),"-c:v","mjpeg","-i","-",
            *video_args(),"-r",str(fps),"-threads","2",path],
            stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, creationflags=audio.NOWIN)
        except Exception as e:
            errs.append(RuntimeError(f"无法启动 ffmpeg：{e}")); return
        try:
            def sink(b):
                ff.stdin.write(b)
                with lock:
                    done[0]+=1
                    if done[0] % (fps*10) == 0: log(f"  画面 {done[0]*100//n}%")
            hub.run({"scene":scene,"w":w,"h":h,"i0":i0,"i1":i1,"fps":fps}, sink)
            ff.stdin.close(); err = ff.stderr.read(); ff.wait()
            if ff.returncode: raise RuntimeError("ffmpeg 编码失败：" + err.decode("utf-8","ignore")[-400:])
            parts[i0] = path
        except Exception as e:
            errs.append(e); ff.kill()
    th = [threading.Thread(target=job, args=(i,)) for i in range(0,n,step)]
    for t in th: t.start()
    for t in th: t.join()
    if errs: raise errs[0]
    if len(parts) != len(th): raise RuntimeError("部分画面没有生成成功，请重试。")
    lst = os.path.join(work, f"list{w}.txt")
    with open(lst,"w",encoding="utf-8") as f:
        for k in sorted(parts): f.write(f"file '{os.path.basename(parts[k])}'\n")
    tmp = os.path.join(work, "final.mp4")
    audio.run([audio.FFMPEG,"-y","-loglevel","error","-f","concat","-safe","0","-i",lst,"-i",aud,
        "-map","0:v","-map","1:a","-c:v","copy","-c:a","aac","-b:a","160k","-ar","44100","-shortest","-movflags","+faststart",tmp])
    if os.path.exists(out): raise Err(f"{out} 已存在，为避免覆盖已停止。")
    shutil.move(tmp, out)
    for p in parts.values(): os.remove(p)

def stills(hub, scene, w, h, d, tag, times):
    got = hub.run({"scene":scene,"w":w,"h":h,"stills":[t for _,t in times]})
    res = []
    for i,(nm,_) in enumerate(times):
        p = os.path.join(d, f"{tag}_{nm}.png")
        with open(p,"wb") as fh: fh.write(got[i])
        res.append(p)
    return res

def texts_of(story):
    return [story["meta"]["intro"]] + [s["narration"] for s in story["steps"]] + [story["outro"]["narration"]]

def video_args():
    return ["-c:v","libx264","-preset","veryfast","-crf","20","-pix_fmt","yuv420p"]

def selftest(where=None):
    log("正在自检渲染环境……")
    audio.FFMPEG = find_ffmpeg()
    v = audio.run([audio.FFMPEG,"-version"]).decode("utf-8","ignore").splitlines()[0]
    try:
        import edge_tts, PIL  # noqa: F401
    except ImportError as e: raise Err(f"技能包缺少组件（{e}），请重新完整解压。")
    log("Python", sys.version.split()[0]); log("ffmpeg", v[:60]); log("浏览器", find_browser())
    mode = default_tts()
    log("默认配音", "在线配音（online）" if mode == "online" else "本地系统语音（local）")
    story = load(os.path.join(ROOT,"assets","sample.json")); E,Wn = validate(story)
    if E: raise Err("示例分镜校验失败：" + "；".join(E))
    d = tempfile.mkdtemp(prefix="rev_test_")
    try:
        enc = os.path.join(d, "enc.mp4")
        try:
            audio.run([audio.FFMPEG,"-y","-loglevel","error","-f","lavfi","-i","testsrc=size=320x180:rate=25:duration=0.4",
                       "-f","lavfi","-i","sine=frequency=440:duration=0.4", *video_args(), "-c:a","aac","-shortest", enc], timeout=60)
            if os.path.getsize(enc) < 500: raise RuntimeError("输出为空")
        except Exception as e: raise Err(f"视频编码测试失败：{e}")
        log("视频编码测试 通过")
        try:
            (wp,_), = audio.system_all(["本地配音测试。"], d, 0)
            dur = audio.wav_dur(audio.to_wav(wp, os.path.join(d,"s.wav")))
            if dur < 0.3: raise RuntimeError("生成的音频为空")
            log(f"本地中文语音 可用（试读 {dur:.1f} 秒）")
        except Exception as e:
            log(f"【提醒】本地中文语音不可用：{str(e)[:120]}。需要本地配音或断网时，请在 Windows 设置的「语音」里安装中文语音包。")
        tgt = clean_arg(where, "检查目录") if where else os.getcwd()
        if where and not os.path.isdir(tgt): raise Err(f"检查目录不存在：{tgt}")
        if not where and inside(tgt, ROOT): tgt = tempfile.gettempdir()
        try:
            fd, tp = tempfile.mkstemp(prefix=".rev_write_", dir=tgt)
            os.write(fd, b"ok"); os.close(fd); os.remove(tp)
        except OSError as e: raise Err(f"目录无法写入：{tgt}（{e}）")
        log("输出目录可写", tgt)
        if not where: log("  （要检查具体的工作空间，可以运行 render.bat --selftest \"工作空间路径\"）")
        vs,_ = audio.synth(texts_of(story), d, mode="none")
        sc = timeline.build(story, vs)
        hub = Hub()
        try: stills(hub, sc, 1920, 1080, d, "t", [("t", sc["segs"][1]["t0"]+1)])
        finally: hub.close()
        log("画面绘制 通过")
    finally: shutil.rmtree(d, ignore_errors=True)
    log("自检通过：渲染环境可用。")

def existing_versions(out, name):
    nums = []
    pat = glob.escape(out + os.sep) + "v*"          # 只转义固定前缀
    for p in glob.glob(pat):
        m = re.fullmatch(r"v(\d+)", os.path.basename(p))
        if m: nums.append(int(m.group(1)))
    old = glob.escape(os.path.join(out, name + "_v")) + "*"
    for p in glob.glob(old) + glob.glob(glob.escape(out + os.sep) + "*_v*_*.mp4"):
        m = re.search(r"_v(\d+)_", os.path.basename(p))
        if m: nums.append(int(m.group(1)))
    return nums

def next_version(out, name):
    return max(existing_versions(out, name) or [0]) + 1

def claim_version(out, name, stage):
    """把做完的文件整体放进一个全新的版本目录。"""
    for _ in range(20):
        ver = next_version(out, name)
        dst = os.path.join(out, f"v{ver}")
        try:
            os.mkdir(dst)  # 独占创建，绝不复用已有目录
        except FileExistsError:
            continue
        try:
            for fn in os.listdir(stage):
                new = fn.replace("{v}", f"v{ver}")
                os.rename(os.path.join(stage, fn), os.path.join(dst, new))
        except Exception:
            shutil.rmtree(dst, ignore_errors=True); raise
        return ver, dst
    raise Err("无法创建新的版本目录，请确认没有其他出片任务同时在写这个文件夹。")

def write_json(path, data):
    tmp = path + ".tmp"
    with open(tmp,"w",encoding="utf-8") as fh: json.dump(data, fh, ensure_ascii=False, indent=1)
    os.replace(tmp, path)

def fail(E):
    log("校验未通过，请修改后重新运行：")
    for e in E: log(" - " + e)
    return 2

def do_render(a):
    t0 = time.time()
    jp = clean_arg(a.json, "分镜路径")
    if os.path.splitext(jp)[1].lower() != ".json": raise Invalid(f"分镜文件必须是 .json：{jp}")
    story = load(jp)
    E, Wn = validate(story)
    if a.only is not None and a.only not in LAYOUTS + ("16:9","9:16"): E.append(f"--only 只能是 h 或 v，现在是 {a.only}")
    if a.tts is not None and a.tts not in ("online","local"): E.append(f"--tts 只能是 online 或 local，现在是 {a.tts}")
    if a.voice is not None and a.voice not in ("female","male","lively","none","system","edge"): E.append(f"--voice 不支持 {a.voice}")
    if a.workers is not None and not 1 <= a.workers <= 4: E.append("--workers 要在 1–4 之间")
    for w in Wn: log("【提醒】" + w)
    if E: return fail(E)
    if a.check and not a.out and not a.workspace and os.path.basename(os.path.dirname(os.path.dirname(jp))) != WORK:
        log("校验通过。"); return 0
    proj = project_of(jp, a.workspace)
    out = out_dir(a.out, proj)
    src, opt = story.get("source") or {}, story.get("output") or {}
    music_f = asset(opt["music_file"], proj, AUD_EXT, "output.music_file") if opt.get("music_file") else None
    if src.get("image"): asset(src["image"], proj, IMG_EXT, "source.image")
    if a.check:
        log("校验通过。"); return 0
    a.safe_out = proj
    if opt.get("music_file") and not music_f: log("【提示】找不到 output.music_file 指定的音乐，改用自带背景音乐。")
    audio.FFMPEG = find_ffmpeg(); find_browser()
    os.makedirs(out, exist_ok=True)
    name = safe(story["meta"]["title"])
    cache = sub_dir(out, ".过程文件")
    texts = texts_of(story)
    paces = [1.0] + [float(s.get("pace") or 1) for s in story["steps"]] + [1.0]
    voice = a.voice or opt.get("voice") or "female"
    mode = a.tts or opt.get("tts") or default_tts()
    if voice == "none": mode = "none"
    elif voice == "system" and not a.tts: mode = "local"
    elif voice == "edge": mode = "online"
    vv = "female" if voice in ("none","system","edge") else voice
    if a.refresh_voice and not a.preview:
        if mode != "online": return fail(["重新获取在线配音只在在线配音方式下可用。如要用在线配音，请把 output.tts 设为 online（或加 --tts online）"])
    photo = photo_of(story, proj)
    hub = None; work = tempfile.mkdtemp(prefix="rv_", dir=cache)
    try:
        if a.preview:
            log("① 正在估算时间轴（预览不做配音，不联网）……")
            voices, eng = audio.synth(texts, work, int(opt.get("rate") if opt.get("rate") is not None else 10), vv, "none", paces, log)
            scene = timeline.build(story, voices, photo)
        else:
            log("① 正在配音（" + {"online":"在线配音","local":"本地系统语音","none":"不配音"}[mode] + "）……")
            rate = opt.get("rate")
            limit = float(opt.get("max_seconds") or 62)
            r = 10 if rate is None else int(rate)
            for n in range(3):
                voices, eng = audio.synth(texts, cache, r, vv, mode, paces, log, refresh=a.refresh_voice)
                scene = timeline.build(story, voices, photo)
                if rate is not None or scene["duration"] <= limit or r >= 40 or eng != "edge": break
                if n == 2: break
                r = min(40, r + int((scene["duration"]/(limit-3)-1)*100) + 3)
                log(f"  视频偏长，语速调整为 {r:+d}%")
            if eng == "system" and mode == "online":
                msg = "本版使用了本地系统语音，因为在线配音暂时不可用。联网后可以重新出片换回在线配音。"
                log("【提醒】" + msg); Wn = Wn + [msg]
        L = layouts(story, a.only)
        log(f"  总时长 {scene['duration']:.1f} 秒，输出：" + "、".join(SIZE[x][0] for x in L))
        hub = Hub()
        if a.preview:
            d = sub_dir(out, "预览")
            for fn in os.listdir(d):
                if re.fullmatch(r"(横屏|竖屏)_\d+\.png", fn): os.remove(os.path.join(d, fn))
            ts = [(f"{i:02d}", s["t0"]+(s["t1"]-s["t0"])*0.6) for i,s in enumerate(scene["segs"])]
            for x in L:
                tag,w,h = SIZE[x]
                for p in stills(hub, scene, w, h, d, tag, ts): log("预览图：" + p)
            return 0
        music = (not a.no_music) and opt.get("music", True) is not False
        vol = opt.get("music_volume")
        aud = os.path.join(work, "mix.wav")
        audio.mix(scene, aud, music, 0.10 if vol is None else float(vol), music_f)
        fps = int(opt.get("fps") or 25)
        stage = os.path.join(work, "stage"); os.mkdir(stage)
        pre = f"{name}_{{v}}"
        kd = os.path.join(stage, "关键帧"); os.mkdir(kd)
        vids = []
        for x in L:
            tag,w,h = SIZE[x]
            log(f"② 正在生成{tag}视频……")
            render_video(hub, scene, w, h, os.path.join(stage, f"{pre}_{tag}.mp4"), work, aud, workers_n(a), fps)
            stills(hub, scene, w, h, kd, tag, key_times(scene))
            vids.append(tag)
        with open(os.path.join(stage, f"{pre}_字幕.srt"),"w",encoding="utf-8-sig") as fh: fh.write(srt(scene))
        write_json(os.path.join(stage, f"{pre}_分镜.json"), story)
        if os.environ.get("REV_DEBUG"):
            write_json(os.path.join(cache,"时间轴.json"), {k:v for k,v in scene.items() if k!="photo"})
        ver, vd = claim_version(out, name, stage)
        p = f"{name}_v{ver}"
        files = [os.path.join(vd, f"{p}_{tag}.mp4") for tag in vids]
        sp, sj, kd = os.path.join(vd, f"{p}_字幕.srt"), os.path.join(vd, f"{p}_分镜.json"), os.path.join(vd, "关键帧")
        res = {"版本":ver, "版本目录":vd, "成片":files, "字幕":sp, "分镜":sj,
               "关键帧":sorted(os.path.join(kd, f) for f in os.listdir(kd) if f.endswith(".png")),
               "时长秒":round(scene["duration"],1), "配音方式":mode, "配音":eng, "配音说明":audio.ENGINE_NAMES[eng],
               "背景音乐":music, "用时秒":round(time.time()-t0,1), "提醒":Wn}
        write_json(os.path.join(out,"最新结果.json"), res)
        log("出片完成：")
        for f in files: log("  成片：" + f)
        log("  字幕：" + sp); log("  关键帧目录：" + kd)
        log(f"  第 {ver} 版，时长 {scene['duration']:.1f} 秒，配音：{audio.ENGINE_NAMES[eng]}，渲染用时 {res['用时秒']} 秒")
        return 0
    finally:
        if hub: hub.close()
        shutil.rmtree(work, ignore_errors=True)

class Parser(argparse.ArgumentParser):
    def error(self, message):
        log("参数有误：" + message); sys.exit(4)

def main(argv=None):
    ap = Parser(description="项目规则示意动画渲染器")
    ap.add_argument("json", nargs="?"); ap.add_argument("out", nargs="?")
    ap.add_argument("--workspace", help="当前工作空间目录")
    ap.add_argument("--only"); ap.add_argument("--check", action="store_true"); ap.add_argument("--preview", action="store_true")
    ap.add_argument("--no-music", action="store_true"); ap.add_argument("--voice"); ap.add_argument("--workers", type=int)
    ap.add_argument("--tts", help="online 在线配音 / local 本地系统语音")
    ap.add_argument("--refresh-voice", action="store_true", help="忽略缓存，重新获取在线配音")
    ap.add_argument("--selftest", action="store_true"); ap.add_argument("--api", action="store_true")
    a = ap.parse_args(argv); a.safe_out = None
    try:
        if a.selftest or not a.json:
            selftest(a.json if a.selftest else None); return 0
        if a.api:
            if not a.out: raise Invalid("用法：render.bat --api 图片路径 工作空间\\规则视频\\项目名")
            o = clean_arg(a.out, "项目文件夹")
            proj = check_project(os.path.dirname(o) if os.path.basename(o) == OUTDIR else o, a.workspace)
            a.safe_out = proj if os.path.isdir(proj) else None
            import api_mode
            a.json = api_mode.make(clean_arg(a.json, "图片路径"), proj, log)
            a.out = os.path.join(proj, OUTDIR)
        return do_render(a)
    except Invalid as e:
        return fail([str(e)])
    except Err as e:
        log("出错：" + str(e)); return 1
    except audio.VoiceError as e:
        log("出错：" + str(e)); return 3
    except KeyboardInterrupt:
        log("已取消。"); return 130
    except Exception as e:
        msg = str(e)
        log("出错：" + (msg if re.search(r"[\u4e00-\u9fff]", msg) else "渲染过程出现意外错误：" + msg))
        import traceback
        lp = os.path.join(a.safe_out or tempfile.gettempdir(), "错误日志.txt" if a.safe_out else "规则讲解视频_错误日志.txt")
        try:
            with open(lp,"w",encoding="utf-8") as fh: fh.write(traceback.format_exc())
            log("详细日志：" + lp)
        except Exception: pass
        return 1

if __name__ == "__main__":
    sys.exit(main())
