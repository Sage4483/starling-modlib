#!/usr/bin/env bash
# 构建实时监控：每 15 秒刷新一次 GitHub Actions 进度。
# 用法：build-monitor.sh [run_id]；不给 run_id 就盯最新一次构建。
export TERM=xterm-256color
set -u
cd /home/user/w/modlib || exit 1
RUN="${1:-}"
REPO="Sage4483/starling-modlib"

while true; do
  [ -z "$RUN" ] && RUN=$(gh run list --workflow=build-mods-092.yml --limit 1 --json databaseId -q '.[0].databaseId' 2>/dev/null)
  clear
  echo "════════════════════════════════════════════════════════════════"
  echo "  Starling 0.9.2 构建监控                 $(date '+%H:%M:%S')"
  echo "════════════════════════════════════════════════════════════════"
  if [ -z "$RUN" ]; then echo "  还没有可查的构建"; sleep 15; continue; fi
  gh api "repos/$REPO/actions/runs/$RUN" 2>/dev/null | python3 - "$RUN" <<'PY' 2>/dev/null
import json,sys,datetime
d=json.load(sys.stdin)
now=datetime.datetime.now(datetime.timezone.utc)
def t(s): return datetime.datetime.strptime(s,"%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=datetime.timezone.utc)
def dur(a,b=None):
    s=int(((b or now)-a).total_seconds())
    return f"{s//60}m{s%60:02d}s" if s>=60 else f"{s}s"
el=dur(t(d["created_at"]), t(d["updated_at"]) if d.get("updated_at") and d["status"]=="completed" else None)
print(f"  run {d['id']}  {d['head_branch']}  {d['status']}" + (f" / {d['conclusion']}" if d.get('conclusion') else "") + f"   {el}")
print(f"  {d['display_title'][:70]}")
PY
  JOB=$(gh api "repos/$REPO/actions/runs/$RUN/jobs" -q '.jobs[0].id' 2>/dev/null)
  echo "  ── 步骤 ──────────────────────────────────────────────────────"
  gh api "repos/$REPO/actions/runs/$RUN/jobs" 2>/dev/null | python3 - <<'PY' 2>/dev/null
import json,sys,datetime
now=datetime.datetime.now(datetime.timezone.utc)
def t(s): return datetime.datetime.strptime(s,"%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=datetime.timezone.utc)
def dur(a,b=None):
    s=int(((b or now)-a).total_seconds())
    return f"{s//60:>2}m{s%60:02d}s"
d=json.load(sys.stdin)
for job in d.get("jobs",[]):
    for s in job.get("steps",[]):
        st=s.get("status"); cn=s.get("conclusion") or ""
        if st=="completed":
            mark="\033[32m✔\033[0m" if cn=="success" else "\033[31m✖\033[0m"
        elif st=="in_progress": mark="\033[33m▶\033[0m"
        else: mark="\033[90m·\033[0m"
        timing=""
        if s.get("started_at"):
            end=t(s["completed_at"]) if s.get("completed_at") else None
            timing="  "+dur(t(s["started_at"]),end)
        print(f"  {mark} {s['name'][:52]:<54}{timing}")
PY
  echo "  ──────────────────────────────────────────────────────────────"
  echo "  每 15 秒刷新 · 关掉窗口即停止"
  sleep 15
done