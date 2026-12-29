"""下载并组装 runtime/：嵌入版 Python、依赖库和 FFmpeg。
只使用 Python 标准库；每个下载文件都按 tools/runtime.lock.json 的 SHA-256 校验。

用法：python tools/fetch_runtime.py [--cache 下载缓存目录] [--dest 技能目录]
"""
import argparse, hashlib, json, os, shutil, sys, zipfile
from urllib import request

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)

def sha256(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""): h.update(b)
    return h.hexdigest()

def fetch(item, cache):
    p = os.path.join(cache, item["file"])
    if os.path.isfile(p) and sha256(p) == item["sha256"]: return p
    print("下载", item["file"], flush=True)
    tmp = p + ".part"
    req = request.Request(item["url"], headers={"User-Agent": "rule-explainer-video-fetch"})
    with request.urlopen(req, timeout=300) as r, open(tmp, "wb") as f: shutil.copyfileobj(r, f)
    if sha256(tmp) != item["sha256"]:
        os.remove(tmp); sys.exit("SHA-256 不一致：" + item["file"])
    os.replace(tmp, p); return p

def extract(z, name, root):
    dst = os.path.realpath(os.path.join(root, name))
    if not dst.startswith(os.path.realpath(root) + os.sep): sys.exit("压缩包路径异常：" + name)
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    with z.open(name) as s, open(dst, "wb") as d: shutil.copyfileobj(s, d)

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--cache", default=os.path.join(REPO, ".runtime-cache"))
    ap.add_argument("--dest", default=REPO)
    a = ap.parse_args()
    with open(os.path.join(HERE, "runtime.lock.json"), encoding="utf-8") as f: lock = json.load(f)
    os.makedirs(a.cache, exist_ok=True)
    rt = os.path.join(a.dest, "runtime")
    if os.path.exists(rt): sys.exit(rt + " 已存在。要重新生成请先手动删除它。")
    py_zip = fetch(lock["python"], a.cache)
    whls = [fetch(w, a.cache) for w in lock["wheels"]]
    work = rt + ".tmp"; shutil.rmtree(work, ignore_errors=True)
    py = os.path.join(work, "python"); sp = os.path.join(py, "Lib", "site-packages")
    ff = os.path.join(work, "ffmpeg"); lic = os.path.join(work, "licenses")
    for d in (sp, ff, lic): os.makedirs(d)
    with zipfile.ZipFile(py_zip) as z:
        for n in z.namelist():
            if not n.endswith("/"): extract(z, n, py)
    pth = next(x for x in os.listdir(py) if x.endswith("._pth"))
    with open(os.path.join(py, pth), "w", newline="") as f:
        f.write(pth.replace("._pth", ".zip") + "\r\n.\r\nLib\\site-packages\r\nimport site\r\n")
    for w in whls:
        b = os.path.basename(w)
        with zipfile.ZipFile(w) as z:
            for n in z.namelist():
                if n.endswith("/"): continue
                low = n.lower()
                if ".dist-info/" in low and ("licen" in low or "copying" in low):
                    with open(os.path.join(lic, b.split("-")[0] + "_" + os.path.basename(n)), "wb") as f: f.write(z.read(n))
                if b.startswith("imageio_ffmpeg"):
                    if n.endswith(".exe"):
                        with z.open(n) as s, open(os.path.join(ff, "ffmpeg.exe"), "wb") as d: shutil.copyfileobj(s, d)
                elif n.startswith("PIL/_avif.") and n.endswith(".pyd"): continue  # 不用 AVIF，减小体积
                else: extract(z, n, sp)
    exe = os.path.join(ff, "ffmpeg.exe")
    if sha256(exe) != lock["ffmpeg_exe_sha256"]: sys.exit("ffmpeg.exe 的 SHA-256 不一致")
    shutil.copy(os.path.join(py, "LICENSE.txt"), os.path.join(lic, "python_LICENSE.txt"))
    shutil.copy(os.path.join(REPO, "LICENSES", "GPL-3.0.txt"), os.path.join(lic, "ffmpeg_GPLv3.txt"))
    os.replace(work, rt)
    print("完成：", rt)

if __name__ == "__main__":
    main()
