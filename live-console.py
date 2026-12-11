#!/usr/bin/env python3
"""云桌面直播台：把我在云电脑上的操作实时打到桌面窗口，并允许你在这台机器上直接敲命令。

只监听 127.0.0.1:8899，外部访问不到。
  GET  /               页面
  GET  /api/state?since=N  新增的行
  POST /api/note       {"text": "..."}  追加一段输出（我用 bash 推）
  POST /api/run        {"cmd": "..."}   在云电脑上执行并回显
"""
import json
import subprocess
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

LOCK = threading.Lock()
LOG = []          # [(seq, kind, text)]  kind: "run" | "out" | "err" | "note"
BUSY = [False]


def add(kind, text):
    with LOCK:
        LOG.append((len(LOG), kind, text))
        if len(LOG) > 4000:
            del LOG[:2000]


def run_cmd(cmd):
    BUSY[0] = True
    add("run", "$ " + cmd)
    started = time.time()
    try:
        out = subprocess.run(["bash", "-lc", cmd], capture_output=True, text=True, timeout=180, cwd="/home/user/w/modlib")
        for line in (out.stdout or "").rstrip("\n").split("\n"):
            if line:
                add("out", line)
        for line in (out.stderr or "").rstrip("\n").split("\n"):
            if line:
                add("err", line)
        add("note", f"（{time.time() - started:.1f}s · 退出码 {out.returncode}）")
    except subprocess.TimeoutExpired:
        add("err", "命令超过 180 秒被中断")
    finally:
        BUSY[0] = False


PAGE = """<!DOCTYPE html>
<html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>云电脑直播台</title>
<style>
  :root{--ink:#0b0e12;--paper:#d7d3c8;--muted:#6f7b87;--run:#e0a64b;--err:#d46a5f;--ok:#6fbf8f;--line:#1d242b}
  *{box-sizing:border-box}
  html,body{margin:0;height:100%;background:var(--ink);color:var(--paper);
    font-family:ui-monospace,SFMono-Regular,Menlo,"DejaVu Sans Mono",monospace;font-size:13px}
  .app{display:flex;flex-direction:column;height:100%}
  header{display:flex;align-items:center;justify-content:space-between;
    padding:8px 12px;border-bottom:1px solid var(--line);color:var(--muted);font-size:12px}
  header b{color:var(--paper);font-weight:600}
  #log{flex:1;overflow-y:auto;padding:10px 14px;white-space:pre-wrap;word-break:break-word;line-height:1.55}
  .run{color:var(--run)}
  .err{color:var(--err)}
  .note{color:var(--muted)}
  .out{color:#b9c2cc}
  form{display:flex;gap:8px;padding:10px 12px;border-top:1px solid var(--line)}
  input{flex:1;min-width:0;background:#11161b;border:1px solid var(--line);border-radius:4px;
    color:var(--paper);padding:9px 10px;font:inherit;font-size:14px;outline:none}
  input:focus{border-color:#3a4653}
  button{background:#11161b;color:var(--paper);border:1px solid var(--line);border-radius:4px;
    padding:9px 14px;font:inherit;cursor:pointer;min-height:38px}
  button:hover{border-color:#3a4653}
  .dot{display:inline-block;width:6px;height:6px;border-radius:50%;background:var(--ok);margin-right:6px;vertical-align:1px}
  .dot.off{background:var(--muted)}
</style></head><body>
<div class="app">
  <header><span><span class="dot" id="dot"></span><b>云电脑直播台</b> · 127.0.0.1:8899</span><span id="seq">—</span></header>
  <div id="log"></div>
  <form id="f"><input id="cmd" placeholder="在这台云电脑上执行命令…" autocomplete="off" spellcheck="false"><button>执行</button></form>
</div>
<script>
let since = 0, stick = true;
const log = document.getElementById('log');
log.addEventListener('scroll', () => {
  stick = log.scrollTop + log.clientHeight >= log.scrollHeight - 24;
});
function cls(k){ return k === 'run' ? 'run' : k === 'err' ? 'err' : k === 'note' ? 'note' : 'out'; }
async function pull(){
  try{
    const r = await fetch('/api/state?since=' + since, {cache:'no-store'});
    const d = await r.json();
    if (d.entries.length){
      const frag = document.createDocumentFragment();
      for (const [seq, kind, text] of d.entries){
        const div = document.createElement('div');
        div.className = cls(kind);
        div.textContent = text;
        frag.appendChild(div);
        since = seq + 1;
      }
      log.appendChild(frag);
      if (stick) log.scrollTop = log.scrollHeight;
    }
    document.getElementById('seq').textContent = since + ' 行' + (d.busy ? ' · 运行中' : '');
    document.getElementById('dot').className = d.busy ? 'dot off' : 'dot';
  }catch(e){
    document.getElementById('dot').className = 'dot off';
  }
}
document.getElementById('f').addEventListener('submit', async (e) => {
  e.preventDefault();
  const input = document.getElementById('cmd');
  const cmd = input.value.trim();
  if (!cmd) return;
  input.value = '';
  await fetch('/api/run', {method:'POST', headers:{'Content-Type':'application/json'}, body: JSON.stringify({cmd})});
  pull();
});
pull();
setInterval(pull, 900);
</script></body></html>"""


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, *args):
        pass

    def _send(self, code, body, ctype="application/json; charset=utf-8"):
        data = body.encode("utf-8") if isinstance(body, str) else body
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        if self.path.startswith("/api/state"):
            since = 0
            if "since=" in self.path:
                try:
                    since = int(self.path.split("since=")[1].split("&")[0])
                except ValueError:
                    since = 0
            with LOCK:
                entries = [list(e) for e in LOG if e[0] >= since]
            self._send(200, json.dumps({"entries": entries, "busy": BUSY[0]}))
        else:
            self._send(200, PAGE, "text/html; charset=utf-8")

    def do_POST(self):
        length = int(self.headers.get("Content-Length") or 0)
        try:
            body = json.loads(self.rfile.read(length) or b"{}")
        except json.JSONDecodeError:
            body = {}
        if self.path.startswith("/api/run"):
            cmd = str(body.get("cmd") or "").strip()
            if cmd:
                threading.Thread(target=run_cmd, args=(cmd,), daemon=True).start()
            self._send(200, '{"ok":true}')
        elif self.path.startswith("/api/note"):
            text = str(body.get("text") or "")
            kind = str(body.get("kind") or "note")
            if text:
                add(kind, text)
            self._send(200, '{"ok":true}')
        else:
            self._send(404, '{"ok":false}')


if __name__ == "__main__":
    add("note", "直播台已启动 · 上面是我在云电脑上敲的命令与输出，下面可以直接输入命令在这台机器执行")
    ThreadingHTTPServer(("127.0.0.1", 8899), Handler).serve_forever()