"""用电脑上已有的 Edge/Chrome 无头模式画帧。页面通过本机 127.0.0.1 回传帧，不下载浏览器。"""
import json, os, shutil, subprocess, tempfile, threading, time, uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse, parse_qs

HERE = os.path.dirname(os.path.abspath(__file__))
NOWIN = 0x08000000 if os.name == "nt" else 0

def find_browser():
    c = [] if os.name == "nt" else [os.environ.get("REV_BROWSER")]
    if os.name == "nt":
        roots = [os.environ.get(k) for k in ("ProgramFiles(x86)","ProgramFiles","LOCALAPPDATA","ProgramW6432")]
        roots += [r"C:\Program Files (x86)", r"C:\Program Files"]
        for sub in (r"Microsoft\Edge\Application\msedge.exe", r"Google\Chrome\Application\chrome.exe"):
            c += [os.path.join(r, sub) for r in roots if r]
        try:
            import winreg
            for exe in ("msedge.exe","chrome.exe"):
                for hive in (winreg.HKEY_LOCAL_MACHINE, winreg.HKEY_CURRENT_USER):
                    try:
                        with winreg.OpenKey(hive, rf"SOFTWARE\Microsoft\Windows\CurrentVersion\App Paths\{exe}") as k:
                            c.append(winreg.QueryValue(k, None))
                    except OSError: pass
        except ImportError: pass
    else:
        for n in ("microsoft-edge","google-chrome","chromium","chromium-browser"):
            c.append(shutil.which(n))
        c += ["/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge","/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"]
    for p in c:
        if p and os.path.exists(p.strip('"')): return p.strip('"')
    raise RuntimeError("没有找到 Microsoft Edge 或 Chrome 浏览器。出片需要用它们来画画面，请安装或修复 Microsoft Edge 后重试。")

class Hub:
    def __init__(self):
        self.jobs = {}
        hub = self
        class Hd(BaseHTTPRequestHandler):
            protocol_version = "HTTP/1.1"
            def log_message(self, *a): pass
            def send(self, code, body=b"", ct="text/plain; charset=utf-8"):
                self.send_response(code); self.send_header("Content-Type", ct)
                self.send_header("Content-Length", str(len(body))); self.end_headers(); self.wfile.write(body)
            def route(self):
                u = urlparse(self.path); p = u.path.strip("/").split("/")
                if len(p) == 3 and p[0] == "job" and p[1] in hub.jobs: return hub.jobs[p[1]], p[2], parse_qs(u.query)
                return None, u.path, {}
            def do_GET(self):
                j, a, q = self.route()
                if j is not None and a == "info":
                    j["seen"] = time.time(); return self.send(200, j["info"], "application/json")
                if a in ("/", "/render.html"): return self.send(200, open(os.path.join(HERE,"render.html"),"rb").read(), "text/html; charset=utf-8")
                if a == "/render.js": return self.send(200, open(os.path.join(HERE,"render.js"),"rb").read(), "text/javascript; charset=utf-8")
                self.send(404)
            def do_POST(self):
                body = self.rfile.read(int(self.headers.get("Content-Length") or 0))
                j, a, q = self.route()
                if j is None: return self.send(404)
                j["seen"] = time.time()
                try:
                    if a == "frame":
                        o = 0
                        for L in map(int, q["n"][0].split(",")):
                            j["sink"](body[o:o+L]); o += L
                    elif a == "still": j["got"][int(q["i"][0])] = body
                    elif a == "done": j["end"].set()
                    elif a == "fail": j["err"] = body.decode("utf-8","ignore"); j["end"].set()
                except Exception as e:
                    j["err"] = repr(e); j["end"].set(); return self.send(500)
                self.send(200, b"ok")
        self.srv = ThreadingHTTPServer(("127.0.0.1", 0), Hd)
        self.srv.daemon_threads = True
        self.srv.handle_error = lambda *a: None
        self.port = self.srv.server_address[1]
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()
        self.exe = find_browser()

    def run(self, info, sink=None, stall=60):
        jid = uuid.uuid4().hex
        j = {"info": json.dumps(info, ensure_ascii=False).encode(), "sink": sink, "end": threading.Event(), "err": None, "seen": time.time(), "got": {}}
        self.jobs[jid] = j
        prof = tempfile.mkdtemp(prefix="rev_edge_")
        args = [self.exe, "--headless=new", "--disable-gpu", "--no-first-run", "--no-default-browser-check",
                "--disable-extensions", "--disable-background-networking", "--disable-sync", "--mute-audio",
                "--no-proxy-server", "--disable-background-timer-throttling", "--disable-renderer-backgrounding",
                "--disable-features=Translate,msEdgeSidebarV2", "--window-size=400,300",
                f"--user-data-dir={prof}"]
        if os.name != "nt": args.append("--no-sandbox")
        args.append(f"http://127.0.0.1:{self.port}/render.html?job={jid}")
        kw = {"creationflags": NOWIN} if os.name == "nt" else {"start_new_session": True}
        p = subprocess.Popen(args, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, **kw)
        try:
            while not j["end"].wait(1):
                if time.time() - j["seen"] > stall:
                    raise RuntimeError("浏览器画帧没有响应。请确认 Microsoft Edge 能正常打开；如果有命令执行的确认框，确认是本技能的 render.bat 后再允许。仍不行请联系维护人。")
            if j["err"]: raise RuntimeError("画面绘制出错：" + j["err"][:600])
            return j["got"]
        finally:
            self.jobs.pop(jid, None)
            try:
                if os.name == "nt": subprocess.run(["taskkill","/F","/T","/PID",str(p.pid)], capture_output=True, creationflags=NOWIN)
                else: os.killpg(p.pid, 9)
            except Exception: pass
            try: p.wait(5)
            except Exception: pass
            shutil.rmtree(prof, ignore_errors=True)

    def close(self):
        self.srv.shutdown(); self.srv.server_close()
