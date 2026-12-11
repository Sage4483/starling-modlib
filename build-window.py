#!/usr/bin/env python3
"""云桌面上的构建监控窗口（tkinter）。

放在屏幕右侧，置顶，每 10 秒刷新一次 GitHub Actions 进度。
用 gh api 取数，不占匿名额度。
"""
import datetime
import json
import subprocess
import tkinter as tk
from tkinter import font as tkfont

REPO = "Sage4483/starling-modlib"
WF = "build-mods-092.yml"
POLL_MS = 10_000

INK = "#0E1216"
PANEL = "#151B21"
LINE = "#242D36"
PAPER = "#E7E3D9"
MUTED = "#8C97A3"
RUN = "#E0A64B"
OK = "#6FBF8F"
BAD = "#D46A5F"


def gh(*args):
    out = subprocess.run(["gh", *args], capture_output=True, text=True, cwd="/home/user/w/modlib")
    return out.stdout


def parse(ts):
    return datetime.datetime.strptime(ts, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=datetime.timezone.utc)


def fmt_elapsed(seconds):
    seconds = max(0, int(seconds))
    h, m, s = seconds // 3600, (seconds % 3600) // 60, seconds % 60
    return f"{h}:{m:02d}:{s:02d}" if h else f"{m:02d}:{s:02d}"


def fmt_dur_ms(ms):
    s = max(0, round(ms / 1000))
    return f"{s}s" if s < 60 else f"{s // 60}m{s % 60:02d}s"


class Monitor(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Starling 构建监控")
        self.configure(bg=INK)
        self.geometry("720x1010+1190+30")
        self.attributes("-topmost", True)
        self.minsize(420, 400)

        mono = tkfont.Font(family="DejaVu Sans Mono", size=11)
        big = tkfont.Font(family="DejaVu Sans Mono", size=30, weight="bold")
        h1 = tkfont.Font(family="DejaVu Sans", size=13, weight="bold")
        small = tkfont.Font(family="DejaVu Sans", size=10)

        head = tk.Frame(self, bg=INK)
        head.pack(fill="x", padx=16, pady=(14, 6))
        tk.Label(head, text="构建监控", bg=INK, fg=PAPER, font=h1, anchor="w").pack(side="left")
        self.clock = tk.Label(head, text="", bg=INK, fg=MUTED, font=small, anchor="e")
        self.clock.pack(side="right")

        self.repo = tk.Label(self, text=f"{REPO} · {WF}", bg=INK, fg=MUTED, font=small, anchor="w")
        self.repo.pack(fill="x", padx=16)

        card = tk.Frame(self, bg=PANEL, highlightbackground=LINE, highlightthickness=1)
        card.pack(fill="x", padx=16, pady=(10, 12))

        row = tk.Frame(card, bg=PANEL)
        row.pack(fill="x", padx=12, pady=(10, 2))
        self.runid = tk.Label(row, text="run —", bg=PANEL, fg=MUTED, font=mono, anchor="w")
        self.runid.pack(side="left")
        self.chip = tk.Label(row, text="连接中", bg=PANEL, fg=MUTED, font=small, anchor="e")
        self.chip.pack(side="right")

        self.elapsed = tk.Label(card, text="--:--", bg=PANEL, fg=PAPER, font=big, anchor="w")
        self.elapsed.pack(fill="x", padx=12)
        self.elapsed_lab = tk.Label(card, text="已运行", bg=PANEL, fg=MUTED, font=small, anchor="w")
        self.elapsed_lab.pack(fill="x", padx=12, pady=(0, 8))

        self.bar = tk.Canvas(card, height=6, bg="#1E262E", highlightthickness=0)
        self.bar.pack(fill="x", padx=12)
        self.bar_fill = self.bar.create_rectangle(0, 0, 0, 6, fill=RUN, width=0)
        self.bar.bind("<Configure>", lambda e: self._draw_bar())

        self.progress = tk.Label(card, text="等待数据", bg=PANEL, fg=MUTED, font=small, anchor="w")
        self.progress.pack(fill="x", padx=12, pady=(6, 12))

        steps_head = tk.Frame(self, bg=INK)
        steps_head.pack(fill="x", padx=16)
        tk.Label(steps_head, text="步骤", bg=INK, fg=MUTED, font=small, anchor="w").pack(side="left")
        self.count = tk.Label(steps_head, text="", bg=INK, fg=MUTED, font=small, anchor="e")
        self.count.pack(side="right")

        wrap = tk.Frame(self, bg=INK)
        wrap.pack(fill="both", expand=True, padx=16, pady=(4, 0))
        self.text = tk.Text(wrap, bg=INK, fg="#AFB8C2", font=mono, bd=0, highlightthickness=0,
                            wrap="word", padx=0, pady=0, cursor="arrow")
        self.text.pack(side="left", fill="both", expand=True)
        self.text.tag_configure("ok", foreground=OK)
        self.text.tag_configure("bad", foreground=BAD)
        self.text.tag_configure("run", foreground=RUN)
        self.text.tag_configure("skip", foreground="#5A6773")
        self.text.tag_configure("name", foreground="#AFB8C2")
        self.text.tag_configure("name_on", foreground=PAPER)
        self.text.tag_configure("dur", foreground="#5A6773")
        self.text.configure(state="disabled")

        foot = tk.Frame(self, bg=INK)
        foot.pack(fill="x", padx=16, pady=(6, 12))
        self.beat = tk.Label(foot, text="—", bg=INK, fg=MUTED, font=small, anchor="w")
        self.beat.pack(side="left")
        tk.Button(foot, text="立即刷新", command=self.refresh, bg=PANEL, fg=PAPER,
                  activebackground="#1E262E", activeforeground=PAPER, bd=0,
                  highlightbackground=LINE, highlightthickness=1, padx=12, pady=4,
                  font=small).pack(side="right")

        self.run = None
        self.steps = []
        self.err = ""
        self.next_at = 0
        self.busy = False
        self.reported = None

        self.text.tag_add("body", "1.0", "end")
        self.after(200, self.refresh)
        self.after(1000, self.tick)

    # ---------- 取数 ----------
    def refresh(self):
        if self.busy:
            return
        self.busy = True
        self.update_idletasks()
        self._load()
        self.busy = False

    def _load(self):
        err = ""
        run = None
        steps = []
        try:
            runs = json.loads(gh("api", f"repos/{REPO}/actions/workflows/{WF}/runs?per_page=1") or "{}")
            lst = runs.get("workflow_runs") or []
            if not lst:
                raise RuntimeError("还没有构建记录")
            run = lst[0]
            jobs = json.loads(gh("api", f"repos/{REPO}/actions/runs/{run['id']}/jobs") or "{}")
            for job in jobs.get("jobs", []):
                steps.extend(job.get("steps", []))
        except Exception as exc:
            err = str(exc)[:120]
        self._apply(run, steps, err)

    def _apply(self, run, steps, err):
        self.busy = False
        self.err = err
        if run:
            self.run = run
            self.steps = steps
        self.next_at = self._now() + POLL_MS / 1000
        self.render()

    @staticmethod
    def _now():
        return datetime.datetime.now(datetime.timezone.utc).timestamp()

    # ---------- 渲染 ----------
    def _draw_bar(self, pct=None):
        width = self.bar.winfo_width()
        if pct is None:
            pct = getattr(self, "_pct", 0)
        self.bar.coords(self.bar_fill, 0, 0, width * pct / 100, 6)

    def render(self):
        run = self.run
        if not run:
            self.chip.config(text=self.err or "连接中", fg=BAD if self.err else MUTED)
            return
        running = run["status"] != "completed"
        conclusion = run.get("conclusion")
        self.runid.config(text=f"run {run['id']}")
        if running:
            self.chip.config(text=f"运行中 · {run.get('head_branch','')}", fg=RUN)
        elif conclusion == "success":
            self.chip.config(text="已完成", fg=OK)
        elif conclusion == "cancelled":
            self.chip.config(text="已取消", fg=BAD)
        else:
            self.chip.config(text="失败", fg=BAD)

        counted = [s for s in self.steps if (s.get("conclusion") or "") != "skipped"]
        done = [s for s in counted if s.get("status") == "completed"]
        pct = round(len(done) / len(counted) * 100) if counted else 0
        self._pct = 100 if not running else max(pct, 2)
        self.bar.itemconfig(self.bar_fill, fill=OK if conclusion == "success" else (BAD if not running else RUN))
        self._draw_bar()
        self.progress.config(text=f"{len(done)} / {len(counted)} 步" if counted else "读取步骤中")
        self.count.config(text=f"{len(done)} 已完成" if counted else "")

        self.text.configure(state="normal")
        self.text.delete("1.0", "end")
        for s in self.steps:
            st, cn = s.get("status"), s.get("conclusion") or ""
            if cn == "success":
                mark, tag = "✔", "ok"
            elif cn in ("skipped", "neutral"):
                mark, tag = "—", "skip"
            elif st == "completed":
                mark, tag = "✖", "bad"
            elif st == "in_progress":
                mark, tag = "▶", "run"
            else:
                mark, tag = "·", "skip"
            self.text.insert("end", f"{mark} ", tag)
            name = s.get("name", "")[:46]
            self.text.insert("end", f"{name}\n", "name_on" if tag in ("run", "ok") else "name")
            dur = ""
            if s.get("started_at"):
                start = parse(s["started_at"])
                end = parse(s["completed_at"]) if s.get("completed_at") else datetime.datetime.now(datetime.timezone.utc)
                dur = fmt_dur_ms((end - start).total_seconds() * 1000)
            if dur:
                self.text.insert("end", f"    {dur}\n", "dur")
        self.text.configure(state="disabled")

        if conclusion == "success" and self.reported != run["id"]:
            self.reported = run["id"]
            self.title(f"✔ 构建 {run['id']} 完成")

    def tick(self):
        run = self.run
        if run:
            start = parse(run["created_at"]).timestamp()
            end = parse(run["updated_at"]).timestamp() if run["status"] == "completed" else self._now()
            self.elapsed.config(text=fmt_elapsed(end - start))
            self.elapsed_lab.config(text="总耗时" if run["status"] == "completed" else "已运行")
        left = int(self.next_at - self._now())
        self.clock.config(text=datetime.datetime.now().strftime("%H:%M:%S"))
        self.beat.config(text="正在刷新…" if self.busy else (f"{max(left,0)} 秒后刷新" if left > 0 else "刷新中…"))
        if not self.busy and left <= 0:
            self.refresh()
        self.after(1000, self.tick)


if __name__ == "__main__":
    Monitor().mainloop()