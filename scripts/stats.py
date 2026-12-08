#!/usr/bin/env python3
"""Totals for one year of Claude Code use, read from the local logs (~/.claude/projects/**/*.jsonl).

    python3 stats.py [--year 2026] [--root ~/.claude/projects] [--out stats.json] [--first-prompt]

Privacy: reads timestamps, model names, token counts, tool and skill names and file extensions. It never
reads or prints replies, file contents, paths or project names, and it sends nothing anywhere. Prompts are
not read either, except with --first-prompt: then the year's first prompt is kept (first 160 characters,
links, paths, emails and key-like strings masked) so the user can decide whether to show it.

API cost: what the logged token usage would have cost at Anthropic's API list prices (PRICES below, per
million tokens), with cache writes at 1.25x (5 min) or 2x (1 hour) the input price and fast mode at 2x.
Subscription plans are billed differently; this is an estimate for fun, not a bill.

Active hours: every log event of the year on one timeline; a gap longer than 5 minutes is idle time and
is not counted. Times are in this computer's local time zone.
"""
import argparse, glob, json, os, re, sys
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
# model id prefix: (input, output, cache read) in US$ per million tokens. Claude API list prices, November 2026.
PRICES_AS_OF = "2026-11"
PRICES = {
    "claude-fable-5-2": (8, 40, 0.20), "claude-mythos-5-2": (8, 40, 0.20),
    "claude-fable-5-1": (10, 50, 0.25), "claude-mythos-5-1": (10, 50, 0.25),
    "claude-fable-5": (10, 50, 1.0), "claude-mythos-5": (10, 50, 1.0),
    "claude-opus-5-5": (4, 20, 0.20), "claude-opus-5": (5, 25, 0.50),
    "claude-opus-4-8": (5, 25, 0.50), "claude-opus-4-7": (5, 25, 0.50), "claude-opus-4-6": (5, 25, 0.50),
    "claude-opus-4-5": (5, 25, 0.50), "claude-opus-4-1": (15, 75, 1.50), "claude-opus-4": (15, 75, 1.50),
    "claude-sonnet-5-5": (2, 10, 0.10), "claude-sonnet-5": (2, 10, 0.20),
    "claude-sonnet-4-6": (3, 15, 0.30), "claude-sonnet-4-5": (3, 15, 0.30), "claude-sonnet-4": (3, 15, 0.30),
    "claude-3-7-sonnet": (3, 15, 0.30), "claude-3-5-sonnet": (3, 15, 0.30),
    "claude-haiku-5-5": (0.10, 0.50, 0.01),  # prompts over 100K tokens: 0.50 / 2.50 / 0.05
    "claude-haiku-4-5": (1, 5, 0.10), "claude-3-5-haiku": (0.80, 4, 0.08), "claude-3-haiku": (0.25, 1.25, 0.03),
    "claude-3-opus": (15, 75, 1.50),
}
IDLE = timedelta(minutes=5)


def price_of(model):
    m = (model or "").lower()
    i = m.find("claude-")
    if i < 0:
        return None
    m = m[i:]
    for k in sorted(PRICES, key=len, reverse=True):
        if m == k or m.startswith(k + "-") or m.startswith(k + "@"):
            return PRICES[k]
    return None


def cost_of(model, u):
    """US$ for one API response's usage block, or None for an unknown model."""
    p = price_of(model)
    if not p:
        return None
    inp, out, read = p
    cin = int(u.get("input_tokens") or 0)
    cw = int(u.get("cache_creation_input_tokens") or 0)
    cr = int(u.get("cache_read_input_tokens") or 0)
    co = int(u.get("output_tokens") or 0)
    if "haiku-5-5" in model and cin + cw + cr > 100_000:
        inp, out, read = 0.50, 2.50, 0.05
    split = u.get("cache_creation") or {}
    w1h = int(split.get("ephemeral_1h_input_tokens") or 0)
    w5 = max(0, cw - w1h)
    usd = (cin * inp + w5 * inp * 1.25 + w1h * inp * 2 + cr * read + co * out) / 1e6
    return usd * (2 if u.get("speed") == "fast" else 1)


def first_prompt_text(d):
    """The user's own words in a user log line, or None (tool results, commands, meta lines)."""
    if d.get("type") != "user" or d.get("isMeta") or d.get("isSidechain"):
        return None
    c = (d.get("message") or {}).get("content")
    if isinstance(c, list):
        if any(isinstance(b, dict) and b.get("type") == "tool_result" for b in c):
            return None
        c = " ".join(b.get("text", "") for b in c if isinstance(b, dict) and b.get("type") == "text")
    if not isinstance(c, str):
        return None
    c = c.strip()
    if not c or c.startswith("<") or c.startswith("[Request interrupted") or c.startswith("Caveat:"):
        return None
    return c


def mask(text, limit=160):
    t = re.sub(r"https?://\S+|www\.\S+", "[link]", text)
    t = re.sub(r"[\w.+-]+@[\w-]+\.[\w.]+", "[email]", t)
    t = re.sub(r"(~|\.{1,2})?/[\w.@ -]*(/[\w.@ -]+)+", "[path]", t)
    t = re.sub(r"\b[A-Za-z]:\\\S+", "[path]", t)
    t = re.sub(r"\b(sk|pk|ghp|gho|xox[abp])[-_][\w-]{8,}|\b[A-Za-z0-9_-]{32,}\b", "[key]", t)
    t = " ".join(t.split())
    if len(t) > limit:
        t = t[:limit].rsplit(" ", 1)[0].rstrip(",.;:") + "…"
    return t


def skill_names(home):
    """Installed skill folder names, so a slash command counts as a skill only when it is one."""
    names = set()
    for pat in ("skills/*/SKILL.md", "plugins/**/skills/*/SKILL.md"):
        for f in glob.glob(os.path.join(home, pat), recursive=True):
            names.add(os.path.basename(os.path.dirname(f)).lower())
    return names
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
    ap.add_argument("--first-prompt", action="store_true", help="also keep the year's first prompt (masked)")
    a = ap.parse_args()
    installed = skill_names(os.path.dirname(os.path.abspath(os.path.expanduser(a.root))))

    seen, times = set(), []
    model_by_msg, tool_ids = {}, set()
    tools, langs = Counter(), Counter()
    projects, sessions = set(), set()
    skills, slash = Counter(), Counter()
    usage_ids, cost, cost_by_model, tokens, unpriced = set(), 0.0, Counter(), Counter(), Counter()
    first = None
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
                if d.get("type") == "user" and isinstance(msg, dict):
                    c = msg.get("content")
                    if isinstance(c, str) and "<command-name>" in c:
                        m = re.search(r"<command-name>/?([^<\s]+)</command-name>", c)
                        if m:
                            slash[m.group(1).lower()] += 1
                    elif a.first_prompt and (first is None or t < first[0]):
                        txt = first_prompt_text(d)
                        if txt:
                            first = (t, txt)
                if d.get("type") != "assistant" or not isinstance(msg, dict):
                    continue
                fam = family(msg.get("model"))
                if fam:
                    model_by_msg[msg.get("id") or d.get("uuid")] = fam
                u, mid = msg.get("usage"), msg.get("id") or d.get("uuid")
                if isinstance(u, dict) and mid not in usage_ids and msg.get("model") not in (None, "<synthetic>"):
                    usage_ids.add(mid)
                    for k in ("input_tokens", "cache_creation_input_tokens", "cache_read_input_tokens", "output_tokens"):
                        tokens[k] += int(u.get(k) or 0)
                    usd = cost_of(msg["model"], u)
                    if usd is None:
                        unpriced[msg["model"]] += 1
                    else:
                        cost += usd
                        cost_by_model[family(msg["model"]) or msg["model"]] += usd
                for blk in msg.get("content") or []:
                    if not (isinstance(blk, dict) and blk.get("type") == "tool_use") or blk.get("id") in tool_ids:
                        continue
                    tool_ids.add(blk.get("id"))
                    name = blk.get("name", "")
                    tools["MCP tools" if name.startswith("mcp__") else name] += 1
                    inp = blk.get("input") if isinstance(blk.get("input"), dict) else {}
                    if name == "Skill" and isinstance(inp.get("skill"), str):
                        skills[inp["skill"].split(":")[-1].lower()] += 1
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
    for name, n in slash.items():  # skills typed as /name
        if name.split(":")[-1] in installed or name.split(":")[-1] in skills:
            skills[name.split(":")[-1]] += n
    s["top_skills"] = [[k, v] for k, v in skills.most_common(5)]
    s["skill_runs_total"] = sum(skills.values())
    s["api_cost_usd"] = round(cost, 2)
    s["api_cost_by_model_usd"] = [[k, round(v, 2)] for k, v in cost_by_model.most_common()]
    s["api_prices_as_of"] = PRICES_AS_OF
    s["tokens"] = dict(tokens, total=sum(tokens.values()))
    if unpriced:
        s["api_cost_unpriced_responses"] = dict(unpriced)
    if first:
        s["first_prompt"] = {"date": first[0].date().isoformat(), "text": mask(first[1])}
    s["suggested_type_id"], s["suggested_type"], s["suggested_type_line"] = suggest_type(s)
    s["suggested_theme"] = {"terminal": "terminal", "night": "midnight", "reader": "ocean", "shipper": "sunset",
                            "steady": "matcha"}[s["suggested_type_id"]]
    text = json.dumps(s, indent=1, ensure_ascii=False)
    if a.out:
        with open(a.out, "w", encoding="utf-8") as fh:
            fh.write(text + "\n")
    short = {k: v for k, v in s.items() if k not in ("active_dates", "events_by_hour")}
    print(json.dumps(short, indent=1, ensure_ascii=False))


if __name__ == "__main__":
    main()
