"""把技能文件和 runtime/ 打成 Release 用的 zip，并输出 SHA-256。
用法：python tools/build_release.py [输出.zip] [--runtime 已有的runtime目录]
"""
import argparse, hashlib, os, sys, zipfile
REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
VERSION = "1.1.0"
# 只打包技能运行需要的文件，示例、开发工具和本地临时文件不会进安装包
FILES = ["SKILL.md", "render.bat", "LICENSE", "第三方组件与来源说明.md"]
DIRS = ["scripts", "references", "assets", "LICENSES"]

def walk(root, prefix):
    for d, ds, fs in os.walk(root):
        ds[:] = sorted(x for x in ds if x != "__pycache__")
        for f in sorted(fs):
            if f.endswith(".pyc"): continue
            p = os.path.join(d, f)
            yield p, prefix + "/" + os.path.relpath(p, root).replace(os.sep, "/")

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("out", nargs="?", default=os.path.join(REPO, "release", f"rule-explainer-video-{VERSION}-windows.zip"))
    ap.add_argument("--runtime", default=os.path.join(REPO, "runtime"))
    a = ap.parse_args()
    if not os.path.isfile(os.path.join(a.runtime, "ffmpeg", "ffmpeg.exe")):
        sys.exit("请先运行 python tools/fetch_runtime.py")
    items = [(os.path.join(REPO, f), f) for f in FILES]
    for d in DIRS: items += list(walk(os.path.join(REPO, d), d))
    items += list(walk(a.runtime, "runtime"))
    os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
    with zipfile.ZipFile(a.out, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        for p, name in items: z.write(p, "rule-explainer-video/" + name)
    h = hashlib.sha256()
    with open(a.out, "rb") as fh:
        for b in iter(lambda: fh.read(1 << 20), b""): h.update(b)
    print(h.hexdigest() + "  " + os.path.basename(a.out))

if __name__ == "__main__":
    main()
