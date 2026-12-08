#!/usr/bin/env python3
"""Totals for one year of Claude Code use, read from the local logs (~/.claude/projects/**/*.jsonl).

    python3 stats.py [--year 2026] [--root ~/.claude/projects] [--out stats.json]

Privacy: reads timestamps, model names, tool names and file extensions only. It never reads or prints
prompts, replies, file contents, paths or project names, and it sends nothing anywhere.

Active hours: every log event of the year on one timeline; a gap longer than 5 minutes is idle time and
is not counted. Times are in this computer's local time zone.
"""
import argparse, glob, json, os, sys
from collections import Counter, defaultdict
from datetime import datetime, timedelta

EXT_LANG = {
    ".py": "Python", ".ts": "TypeScript", ".tsx": "TypeScript", ".js": "JavaScript", ".jsx": "JavaScript",
    ".mjs": "JavaScript", ".cjs": "JavaScript", ".swift": "Swift", ".kt": "Kotlin", ".java": "Java",
    ".dart": "Dart", ".cs": "C#", ".go": "Go", ".rs": "Rust", ".rb": "Ruby", ".php": "PHP", ".c": "C",
    ".cpp": "C++", ".cc": "C++", ".hpp": "C++", ".h": "C/C++", ".m": "Objective-C", ".scala": "Scala",
    ".lua": "Lua", ".r": "R", ".jl": "Julia", ".ex": "Elixir", ".exs": "Elixir", ".vue": "Vue",
    ".svelte": "Svelte", ".html": "HTML", ".css": "CSS", ".scss": "CSS", ".sql": "SQL", ".sh": "Shell",
    ".zsh": "Shell", ".ps1": "PowerShell",
}
IDLE = timedelta(minutes=5)
MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]


def family(model):
    m = (model or "").lower()
    if not m or m == "<synthetic>":
        return None
    for fam in ("fable", "opus", "sonnet", "haiku"):
        if fam in m:
            return fam.capitalize()
    return None


def suggest_type(s):
    """A builder type from the numbers only. The user can always replace it."""
    tools = dict(s["top_tools"])
    total = max(1, s["tool_calls_total"])
    bash, read = tools.get("Bash", 0), tools.get("Read", 0)
    make = tools.get("Write", 0) + tools.get("Edit", 0) + tools.get("MultiEdit", 0)
    peak = int(s["busiest_hour"][:2])
    if bash / total >= 0.4:
        return "terminal", "The Terminal Tinkerer", "You'd rather run it than read about it."
    if peak >= 21 or peak <= 3:
        return "night", "The Night Builder", "Your best ideas show up after dark."
    if read >= 2 * max(1, make):
        return "reader", "The Deep Reader", "You read the whole map before you move."
    if make >= read:
        return "shipper", "The Rapid Shipper", "Write it, ship it, fix it later."
    return "steady", "The Steady Builder", "A little every day adds up."


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--year", type=int, default=datetime.now().year)
    ap.add_argument("--root", default=os.path.expanduser("~/.claude/projects"))
    ap.add_argument("--out", default="")
    a = ap.parse_args()

    seen, times = set(), []
    model_by_msg, tool_ids = {}, set()
    tools, langs = Counter(), Counter()
    projects, sessions = set(), set()
    files = glob.glob(os.path.join(a.root, "**", "*.jsonl"), recursive=True)
    if not files:
        sys.exit(f"No Claude Code logs found in {a.root}")
    for path in files:
        with open(path, encoding="utf-8", errors="ignore") as fh:
            for line in fh:
                try:
                    d = json.loads(line)
                    ts = d["timestamp"]
                    t = datetime.fromisoformat(ts.replace("Z", "+00:00")).astimezone()
                except Exception:
                    continue
                if t.year != a.year:
                    continue
                key = d.get("uuid") or (d.get("sessionId"), ts, d.get("type"))
                if key in seen:
                    continue
                seen.add(key)
                times.append(t)
                projects.add(os.path.relpath(path, a.root).split(os.sep)[0])
                if d.get("sessionId") and not d.get("isSidechain"):
                    sessions.add(d["sessionId"])
                msg = d.get("message")
                if d.get("type") != "assistant" or not isinstance(msg, dict):
                    continue
                fam = family(msg.get("model"))
                if fam:
                    model_by_msg[msg.get("id") or d.get("uuid")] = fam
                for blk in msg.get("content") or []:
                    if not (isinstance(blk, dict) and blk.get("type") == "tool_use") or blk.get("id") in tool_ids:
                        continue
                    tool_ids.add(blk.get("id"))
                    name = blk.get("name", "")
                    tools["MCP tools" if name.startswith("mcp__") else name] += 1
                    inp = blk.get("input") if isinstance(blk.get("input"), dict) else {}
                    fp = inp.get("file_path")
                    if isinstance(fp, str) and name in ("Edit", "Write", "MultiEdit"):
                        lang = EXT_LANG.get(os.path.splitext(fp)[1].lower())
                        if lang:
                            langs[lang] += 1
    if not times:
        sys.exit(f"No Claude Code activity in {a.year}")
    times.sort()

    per_day = defaultdict(float)
    start = prev = times[0]
    for t in times[1:] + [None]:
        if t is None or t - prev > IDLE:
            per_day[start.date()] += (prev - start).total_seconds() / 3600
            if t is not None:
                start = t
        if t is not None:
            prev = t
    hours = sum(per_day.values())
    days = sorted({t.date() for t in times})
    best, run, run_start, best_range = 1, 1, days[0], (days[0], days[0])
    for x, y in zip(days, days[1:]):
        if (y - x).days == 1:
            run += 1
        else:
            run, run_start = 1, y
        if run > best:
            best, best_range = run, (run_start, y)
    by_hour = Counter(t.hour for t in times)
    by_month = defaultdict(float)
    for day, h in per_day.items():
        by_month[day.month] += h
    big_day = max(per_day.items(), key=lambda kv: kv[1])
    models = Counter(model_by_msg.values())
    msum = sum(models.values()) or 1

    s = {
        "year": a.year,
        "first_day": days[0].isoformat(),
        "last_day": days[-1].isoformat(),
        "active_hours": round(hours, 1),
        "active_days": len(days),
        "active_dates": [d.isoformat() for d in days],
        "longest_streak_days": best,
        "streak_from": best_range[0].isoformat(),
        "streak_to": best_range[1].isoformat(),
        "sessions": len(sessions),
        "projects": len(projects),
        "busiest_hour": f"{by_hour.most_common(1)[0][0]:02d}:00",
        "events_by_hour": [by_hour.get(h, 0) for h in range(24)],
        "busiest_weekday": Counter(t.strftime("%A") for t in times).most_common(1)[0][0],
        "biggest_day": big_day[0].isoformat(),
        "biggest_day_hours": round(big_day[1], 1),
        "hours_by_month": [[MONTHS[m - 1], round(by_month[m], 1)] for m in sorted(by_month)],
        "model_share_pct": [[k, round(100 * v / msum, 1)] for k, v in models.most_common()],
        "tool_calls_total": sum(tools.values()),
        "top_tools": [[k, v] for k, v in tools.most_common(8)],
        "languages_by_edits": [[k, v] for k, v in langs.most_common(5)],
    }
    s["suggested_type_id"], s["suggested_type"], s["suggested_type_line"] = suggest_type(s)
    text = json.dumps(s, indent=1, ensure_ascii=False)
    if a.out:
        with open(a.out, "w", encoding="utf-8") as fh:
            fh.write(text + "\n")
    short = {k: v for k, v in s.items() if k not in ("active_dates", "events_by_hour")}
    print(json.dumps(short, indent=1, ensure_ascii=False))


if __name__ == "__main__":
    main()
