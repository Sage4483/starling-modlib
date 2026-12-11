#!/usr/bin/env python3
"""构建实时监控：每 15 秒刷新一次 GitHub Actions 进度（终端窗口版）。

用法：build-monitor.py [run_id]
不给 run_id 时盯 main 上最新一次 build-mods-092。
"""
import datetime
import json
import subprocess
import sys
import time

REPO = "Sage4483/starling-modlib"
WF = "build-mods-092.yml"
GREEN, RED, YELLOW, GRAY, CLR = "\033[32m", "\033[31m", "\033[33m", "\033[90m", "\033[0m"
now_utc = lambda: datetime.datetime.now(datetime.timezone.utc)


def parse(ts):
    return datetime.datetime.strptime(ts, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=datetime.timezone.utc)


def dur(a, b=None):
    s = int(((b or now_utc()) - a).total_seconds())
    return f"{s // 60:>2}m{s % 60:02d}s"


def gh(*args):
    out = subprocess.run(["gh", *args], capture_output=True, text=True, cwd="/home/user/w/modlib")
    return out.stdout


def latest_run():
    j = json.loads(gh("run", "list", "--workflow=" + WF, "--limit", "1", "--json", "databaseId") or "[]")
    return str(j[0]["databaseId"]) if j else None


def main():
    run = sys.argv[1] if len(sys.argv) > 1 else None
    while True:
        if run is None:
            run = latest_run()
        lines = ["\033[H\033[2J", "=" * 68, f"  Starling 0.9.2 构建监控            {datetime.datetime.now():%H:%M:%S}", "=" * 68]
        if not run:
            lines.append("  还没有可查的构建")
        else:
            try:
                d = json.loads(gh("api", f"repos/{REPO}/actions/runs/{run}"))
                jo = json.loads(gh("api", f"repos/{REPO}/actions/runs/{run}/jobs"))
                state = d["status"] + (f" / {d['conclusion']}" if d.get("conclusion") else "")
                color = GREEN if d.get("conclusion") == "success" else (RED if d.get("conclusion") in ("failure", "cancelled") else YELLOW)
                elapsed = dur(parse(d["created_at"]), parse(d["updated_at"]) if d.get("conclusion") else None)
                lines += [
                    f"  run {d['id']}   {d['head_branch']}   {color}{state}{CLR}   {elapsed}",
                    f"  {d['head_sha'][:10]}  {d['path']}",
                    "",
                    "  ── 步骤 " + "-" * 56,
                ]
                for job in jo.get("jobs", []):
                    for s in job.get("steps", []):
                        st, cn = s.get("status"), s.get("conclusion") or ""
                        if cn == "success":
                            mark = GREEN + "✔" + CLR
                        elif cn in ("skipped", "neutral"):
                            mark = GRAY + "—" + CLR
                        elif st == "completed":
                            mark = RED + "✖" + CLR
                        elif st == "in_progress":
                            mark = YELLOW + "▶" + CLR
                        else:
                            mark = GRAY + "·" + CLR
                        timing = ""
                        if s.get("started_at"):
                            timing = "  " + dur(parse(s["started_at"]), parse(s["completed_at"]) if s.get("completed_at") else None)
                        lines.append(f"  {mark} {s['name'][:50]:<52}{timing}")
                lines.append("  " + "-" * 64)
                if d.get("conclusion") == "success":
                    lines.append(f"  构建完成 · gh run download {run} --repo {REPO} -n apk-mods-092 -D <目录>")
            except Exception as exc:  # 网络抖动就显示上一帧，不让窗口退出
                lines.append(f"  刷新失败：{exc}")
        lines.append("  每 15 秒刷新 · 关窗口即停")
        print("\n".join(lines), flush=True)
        time.sleep(15)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        pass