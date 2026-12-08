#!/usr/bin/env python3
"""Turn stats.json + config.json into the Wrapped video.

    python build.py data    <project>    timeline, words and numbers -> data.ts; makes music if asked
    python build.py preview <project>    silent render + contact sheet of every slide (check this first)
    python build.py final   <project>    music + sound effects mixed in, share card, files in <project>/out

<project> is a folder holding stats.json (from stats.py) and config.json:

{
  "name": "Sam",                 optional; shown as "Sam, this is" and "Sam's year"
  "city": "Lisbon",              optional; shown on the ring text and summary card
  "type": "The Night Builder",   builder type (stats.json has a suggestion)
  "type_line": "Your best ideas show up after dark.",
  "chats": null,                 or {"total": 62, "by_month": [["Feb", 7], ...], "note": "Not counting Projects."}
  "music": "generate",           "generate" (original techno track) or a path to a track you may post
  "music_drop": null,            seconds where the track's drop hits; null = detect it
  "use_3d": false,               true after blender_3d.py rendered public/spark and public/shapes
  "hide": []                     slide ids to leave out: "months", "langs", "chats", "bigday", "receipts"
}

Every number on screen comes from stats.json or from the chat counts the user typed into config.json.
"""
import calendar, json, math, os, shutil, subprocess, sys
from datetime import date

HERE = os.path.dirname(os.path.abspath(__file__))
ENV = os.path.expanduser(os.environ.get("CLAUDE_WRAPPED_HOME", "~/.claude-wrapped-video"))
REMOTION = os.path.join(ENV, "remotion")
FPS = 30
MONTHS = list(calendar.month_abbr)[1:]
FULL = list(calendar.month_name)[1:]

# slide id, bars, transition into it, transition origin (x, y)
SLIDES = [
    ("intro", 3, "cut", [540, 960]),
    ("since", 1, "iris", [930, 430]),
    ("heat", 3, "bars", [540, 960]),
    ("ask", 1, "zoom", [540, 960]),
    ("hours", 2, "star", [540, 1000]),
    ("months", 2, "up", [540, 960]),
    ("clock", 2, "iris", [980, 440]),
    ("guess", 1, "diag", [540, 960]),
    ("model", 3, "cut", [540, 960]),  # the drop lands here
    ("bigday", 1, "left", [540, 960]),
    ("receipts", 2, "bars", [540, 960]),
    ("langs", 2, "star", [900, 600]),
    ("chats", 2, "up", [540, 960]),
    ("type", 2, "iris", [540, 960]),
    ("summary", 4, "zoom", [540, 960]),
]


def fmt(n):
    return f"{n:,}"


def md(iso):
    d = date.fromisoformat(iso)
    return f"{MONTHS[d.month - 1]} {d.day}"


def split2(text):
    words = text.split()
    if len(text) <= 30 or len(words) < 2:
        return [text]
    best = min(range(1, len(words)), key=lambda i: abs(len(" ".join(words[:i])) - len(text) / 2))
    return [" ".join(words[:best]), " ".join(words[best:])]


def type_lines(name):
    w = name.split()
    if len(w) <= 3:
        return w
    if w[0].lower() == "the":
        return [w[0], " ".join(w[1:-1]), w[-1]]
    return [" ".join(w[:-1]), w[-1]]


def load(project):
    with open(os.path.join(project, "stats.json"), encoding="utf-8") as f:
        s = json.load(f)
    cfg_path = os.path.join(project, "config.json")
    cfg = json.load(open(cfg_path, encoding="utf-8")) if os.path.exists(cfg_path) else {}
    return s, cfg


def music_plan(project, cfg, model_bar, total_bars):
    """Returns bpm, music file and music_start so the track's drop hits the top-model reveal."""
    py = sys.executable
    track = cfg.get("music") or "generate"
    if track == "generate":
        out = os.path.join(project, "build", "music.wav")
        bpm = float(cfg.get("bpm", 124))
        res = json.loads(subprocess.run([py, os.path.join(HERE, "audio.py"), "make", out, "--bpm", str(bpm), "--bars",
                                         str(total_bars), "--drop", str(model_bar)], capture_output=True, text=True,
                                        check=True).stdout)
        return {"file": out, "bpm": bpm, "music_start": 0.0, "note": "original track made for this video",
                "drop_time": res["drop_time"]}
    track = os.path.abspath(os.path.expanduser(track))
    if not os.path.exists(track):
        sys.exit(f"Music file not found: {track}")
    a = json.loads(subprocess.run([py, os.path.join(HERE, "audio.py"), "analyze", track], capture_output=True, text=True,
                                  check=True).stdout)
    bpm = float(cfg.get("bpm") or a["bpm"])
    bar = 240 / bpm
    drop = cfg.get("music_drop")
    drop = float(drop) if drop is not None else a["drop_time"]
    start = drop - model_bar * bar
    note = f"drop at {drop:.2f}s of the track lands on the top-model reveal"
    if start < 0:
        start = a["first_beat"]
        note = "track's drop comes too early to line up; music starts on its first beat instead"
    left = a["duration"] - start
    if left < total_bars * bar:
        note += f"; track runs out after {left:.0f}s and will loop"
    return {"file": track, "bpm": round(bpm, 2), "music_start": round(start, 3), "note": note,
            "detected": {k: a[k] for k in ("bpm", "first_beat", "drop_time", "duration")}}


def build_data(project):
    s, cfg = load(project)
    os.makedirs(os.path.join(project, "build"), exist_ok=True)
    os.makedirs(os.path.join(project, "public"), exist_ok=True)
    os.makedirs(os.path.join(project, "out"), exist_ok=True)
    year = int(s["year"])
    hide = set(cfg.get("hide") or [])
    if len(s["hours_by_month"]) < 2:
        hide.add("months")
    if not s.get("languages_by_edits"):
        hide.add("langs")
    if not cfg.get("chats"):
        hide.add("chats")
    slides = [x for x in SLIDES if x[0] not in hide or x[0] in ("intro", "since", "hours", "guess", "model", "summary")]

    model_bar = sum(b for sid, b, _, _ in slides[: [x[0] for x in slides].index("model")])
    total_bars = sum(b for _, b, _, _ in slides)
    mp = music_plan(project, cfg, model_bar, total_bars)
    beat = 60 / mp["bpm"]
    bar = 4 * beat
    timeline, at = [], 0
    for sid, bars, kind, origin in slides:
        timeline.append({"id": sid, "at": round(at * bar, 4), "kind": kind, "from": origin})
        at += bars
    duration = total_bars * bar + 0.05

    # ---- words and numbers (all from stats.json / config.json)
    name, city = (cfg.get("name") or "").strip(), (cfg.get("city") or "").strip()
    since = md(s["first_day"])
    first = date.fromisoformat(s["first_day"])
    last = date.fromisoformat(s["last_day"])
    hours = s["active_hours"]
    full_days = hours / 24
    if full_days >= 1.5:
        hl1 = f"That's nearly {math.ceil(full_days)} full days," if full_days % 1 >= 0.75 else f"That's over {int(full_days)} full days,"
    else:
        hl1 = "Every hour of it real work,"
    months = s["hours_by_month"]
    top = max(months, key=lambda m: m[1])
    peak = int(s["busiest_hour"][:2])
    mood = ("You're a night builder." if peak >= 21 or peak <= 3 else "You're an early riser." if peak <= 11
            else "You build in broad daylight." if peak <= 17 else "Evenings are your thing.")
    models = [[m, p] for m, p in s["model_share_pct"] if p > 0] or [["Claude", 100.0]]
    tools = dict(s["top_tools"])
    receipts = [{"n": fmt(s["tool_calls_total"]), "l": "tool calls in total", "foot": "Busy hands."}]
    for key, label, foot in (("Bash", "terminal commands", "Mostly Bash."), ("Read", "file reads", "Read first, then build."),
                             ("Write", "file writes", "New things, made."), ("Edit", "edits", "Small fixes add up.")):
        if tools.get(key):
            receipts.append({"n": fmt(tools[key]), "l": label, "foot": foot})
    receipts.append({"n": str(s["sessions"]), "l": "sessions", "foot": f"Since {since}."})
    receipts = receipts[:6]
    langs = s.get("languages_by_edits") or []
    streak = s["longest_streak_days"]
    streak_lines = ([f"Longest streak: {streak} days in a row,", f"{md(s['streak_from'])} to {md(s['streak_to'])}."]
                    if streak > 1 else [f"{s['active_days']} days you showed up."])
    heat = []
    for m in range(first.month, last.month + 1):
        n = calendar.monthrange(year, m)[1]
        heat.append({"m": m - 1, "name": MONTHS[m - 1], "from": first.day if m == first.month else 1,
                     "to": last.day if m == last.month else n})
    type_name = cfg.get("type") or s.get("suggested_type") or "The Builder"
    type_line = cfg.get("type_line") or s.get("suggested_type_line") or ""
    tl = type_lines(type_name)
    core = max(tl, key=len).upper()
    if len(core) > 12:
        core = "".join(ch for ch in core if ch.isalnum())
    if len(core) > 12:
        core = tl[-1].upper()[:12]
    tiles = list(core)
    chats = None
    if cfg.get("chats"):
        c = cfg["chats"]
        chats = {"total": int(c["total"]), "months": [[m, int(v)] for m, v in c.get("by_month", [])],
                 "note": c.get("note", "Saved chats on claude.ai.")}
    tiles6 = [[str(hours), "Hours with Claude"], [str(s["active_days"]), "Days active"],
              [fmt(s["tool_calls_total"]), "Tool calls"], [s["busiest_hour"], "Golden hour"],
              [f"{streak} days", "Longest streak"]]
    tiles6.append([str(chats["total"]), "Saved chats"] if chats else [str(s["sessions"]), "Sessions"])
    ring = " · ".join(x for x in ["CLAUDE WRAPPED", f"SINCE {since.upper()}", city.upper()] if x) + " · "
    while len(ring) < 44:
        ring += ring
    data = {
        "year": year, "name": name, "has3d": bool(cfg.get("use_3d")) and os.path.isdir(os.path.join(project, "public", "spark")),
        "ringText": ring[:60], "sinceLabel": since, "sinceLine": "The first day in your Claude Code logs.",
        "activeDates": s["active_dates"], "heatMonths": heat, "days": s["active_days"],
        "streakFrom": s["streak_from"], "streakTo": s["streak_to"], "streakLines": streak_lines,
        "hours": str(hours), "hoursLines": [hl1, f"across {s['sessions']} sessions."],
        "topMonthFull": FULL[MONTHS.index(top[0])], "monthHours": months,
        "topMonthLine": f"{top[1]} hours of building in {FULL[MONTHS.index(top[0])]} alone.",
        "hourly": s["events_by_hour"], "peakHour": s["busiest_hour"],
        "hourLines": [mood, f"Busiest day of the week: {s['busiest_weekday']}."],
        "models": models, "modelLines": [f"{round(models[0][1])}% of Claude's replies", f"came from {models[0][0]}."],
        "bigDayLabel": md(s["biggest_day"]), "bigDayHours": str(s["biggest_day_hours"]),
        "receipts": receipts, "langs": langs, "langLine": f"{langs[0][0]} was your song of the year." if langs else "",
        "chats": chats, "typeTiles": tiles, "typeLines": tl, "typeLineSplit": split2(type_line), "typeName": type_name,
        "summaryTitle": [f"{name}'s year" if name else "My year", "with Claude"],
        "summarySub": " · ".join(x for x in [f"SINCE {since.upper()}", city.upper()] if x), "summaryTiles": tiles6,
    }
    ts = ("// Written by scripts/build.py. Do not edit by hand: change config.json and run build.py data again.\n"
          f"export const BEAT = {beat!r};\nexport const DURATION = {duration!r};\n"
          f"export const TIMELINE = {json.dumps(timeline)};\n"
          f"export const DATA = {json.dumps(data, ensure_ascii=False)};\n")
    with open(os.path.join(project, "build", "data.ts"), "w", encoding="utf-8") as f:
        f.write(ts)

    # sound effects on the picture's events
    t = {x["id"]: x["at"] for x in timeline}
    ev = {"music_start": mp["music_start"], "whoosh": [x["at"] for x in timeline[1:] if x["kind"] != "cut"],
          "hit": [t["model"]], "tick": [t["guess"] + beat * k for k in (1, 2, 3)], "pop": []}
    if "receipts" in t:
        ev["pop"] += [round(t["receipts"] + beat * (1 + i * 0.75), 3) for i in range(len(receipts))]
    if "intro" in t:
        ev["pop"].append(round(t["intro"] + bar, 3))
    json.dump(ev, open(os.path.join(project, "build", "events.json"), "w"), indent=1)
    json.dump(mp, open(os.path.join(project, "build", "music.json"), "w"), indent=1)
    summary = {"duration_s": round(duration, 2), "bpm": mp["bpm"], "music": mp["note"], "slides": " | ".join(f"{x['id']} {x['at']:.1f}s" for x in timeline),
               "has3d": data["has3d"], "hidden": sorted(hide)}
    print(json.dumps(summary, indent=1))
    return summary


def remotion(project, *args):
    if not os.path.isdir(os.path.join(REMOTION, "node_modules")):
        sys.exit("Render environment missing. Run scripts/setup.sh first.")
    shutil.copy(os.path.join(project, "build", "data.ts"), os.path.join(REMOTION, "src", "data.ts"))
    # keep the Reel in the env in step with the skill's template
    shutil.copy(os.path.join(HERE, "..", "template", "src", "Reel.tsx"), os.path.join(REMOTION, "src", "Reel.tsx"))
    cmd = ["npx", "remotion", *args, "--public-dir", os.path.abspath(os.path.join(project, "public")), "--log", "error"]
    subprocess.run(cmd, cwd=REMOTION, check=True)


def frame_of(project, slide, offset):
    txt = open(os.path.join(project, "build", "data.ts"), encoding="utf-8").read()
    tl = json.loads(txt.split("export const TIMELINE = ")[1].split(";\n")[0])
    at = {x["id"]: x["at"] for x in tl}
    return int(round((at[slide] + offset) * FPS)), tl


def preview(project):
    if not os.path.exists(os.path.join(project, "build", "data.ts")):
        build_data(project)
    silent = os.path.abspath(os.path.join(project, "build", "silent.mp4"))
    remotion(project, "render", "src/index.ts", "Wrapped", silent, "--concurrency", "50%")
    _, tl = frame_of(project, "intro", 0)
    ends = [x["at"] for x in tl[1:]] + [None]
    sheet_dir = os.path.join(project, "build", "stills")
    shutil.rmtree(sheet_dir, ignore_errors=True)
    os.makedirs(sheet_dir)
    dur = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", silent],
                               capture_output=True, text=True, check=True).stdout)
    for i, (x, end) in enumerate(zip(tl, ends)):
        t = (end if end else dur) - 0.15  # last moment of the slide: every element is on screen
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", f"{t:.3f}", "-i", silent, "-frames:v", "1",
                        os.path.join(sheet_dir, f"{i:02d}_{x['id']}.png")], check=True)
    sheet = os.path.join(project, "build", "contact_sheet.jpg")
    cols = 5
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-pattern_type", "glob", "-i", os.path.join(sheet_dir, "*.png"),
                    "-vf", f"scale=270:480,drawbox=y=62:w=iw:h=1:color=red@0.8,drawbox=y=380:w=iw:h=1:color=red@0.8,"
                    f"tile={cols}x{math.ceil(len(tl) / cols)}:padding=8:color=white", "-frames:v", "1", sheet], check=True)
    print(json.dumps({"silent": silent, "stills": sheet_dir, "contact_sheet": sheet,
                      "note": "red lines mark the Stories safe area (250 px top, 400 px bottom)"}, indent=1))


def final(project):
    silent = os.path.join(project, "build", "silent.mp4")
    if not os.path.exists(silent):
        preview(project)
    mp = json.load(open(os.path.join(project, "build", "music.json")))
    out_dir = os.path.join(project, "out")
    video = os.path.join(out_dir, "claude-wrapped.mp4")
    subprocess.run([sys.executable, os.path.join(HERE, "audio.py"), "mix", silent, mp["file"],
                    os.path.join(project, "build", "events.json"), video], check=True)
    # share card: the summary slide once everything has landed
    f, tl = frame_of(project, "summary", 0)
    dur_frames = int(float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", silent],
                                          capture_output=True, text=True, check=True).stdout) * FPS)
    card = os.path.join(out_dir, "claude-wrapped-card.png")
    remotion(project, "still", "src/index.ts", "Wrapped", os.path.abspath(card), "--frame", str(min(dur_frames - 20, f + 75)))
    print(json.dumps({"video": video, "card": card, "music": mp["note"]}, indent=1))


if __name__ == "__main__":
    if len(sys.argv) != 3 or sys.argv[1] not in ("data", "preview", "final"):
        sys.exit(__doc__)
    proj = os.path.abspath(os.path.expanduser(sys.argv[2]))
    {"data": build_data, "preview": preview, "final": final}[sys.argv[1]](proj)
