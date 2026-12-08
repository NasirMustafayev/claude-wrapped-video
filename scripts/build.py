#!/usr/bin/env python3
"""Turn stats.json + config.json into the Wrapped video.

    python build.py data    <project>    timeline, words and numbers -> data.ts; makes music if asked
    python build.py preview <project>    silent render + contact sheet of every slide (check this first)
    python build.py final   <project>    music + sound effects mixed in, share card, files in <project>/out
    python build.py pick    <project> <track> [<track> ...]
                                         rank music candidates for this video: drop strength, lift at the
                                         top-model reveal, silent gaps inside the part used, looping

<project> is a folder holding stats.json (from stats.py) and config.json:

{
  "lang": "en",                  en, ru, tr, az, zh or es (language names work too)
  "name": "Sam",                 optional; shown as "Sam, this is" and "Sam's year"
  "city": "Lisbon",              optional; shown on the ring text and summary card
  "type": "",                    builder type in the video's language; empty = the suggested one, translated
  "type_line": "",
  "chats": null,                 or {"total": 62, "by_month": [["Feb", 7], ...], "note": "Not counting Projects."}
                                 (by_month uses English month abbreviations; note in the video's language)
  "music": "generate",           "generate" (original techno track) or a path to a track you may post
  "music_drop": null,            seconds where the track's drop hits; null = detect it
  "pace": "relaxed",             "relaxed" (about 80 s, time to read every slide) or "fast" (60 s)
  "sfx": null,                   optional: a folder of your own sound effects (sorted into roles by file name:
                                 whoosh/swish, swell/riser, impact/hit, big/boom, glitch/zap, shimmer/chime,
                                 pop, tick/click) or {"whoosh": [files], "swell": [...], ...}; built-in sounds fill gaps
  "use_3d": true,                clay 3D Claude symbol and shapes (pre-rendered loops ship with the skill;
                                 to re-render them, run blender_3d.py into <project>/public/spark and /shapes)
  "theme": "classic",            color theme: classic, midnight, sunset, ocean, matcha or terminal
                                 ("auto" = the one that fits the builder type; stats.json has suggested_theme)
  "first_prompt": false,         true = show the year's first prompt (stats.py --first-prompt; ask the user first)
  "first_prompt_text": "",       optional shorter or cleaned-up version of it, in the user's words
  "hide": []                     slide ids to leave out: "months", "langs", "skills", "cost", "chats", "bigday", "receipts"
}

Every number on screen comes from stats.json or from the chat counts the user typed into config.json.
"""
import calendar, json, math, os, re, shutil, subprocess, sys
from datetime import date

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from locales import EN_MONTHS, L, WEEKDAYS_EN, code as lang_code, plural_index  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
ENV = os.path.expanduser(os.environ.get("CLAUDE_WRAPPED_HOME", "~/.claude-wrapped-video"))
REMOTION = os.path.join(ENV, "remotion")
FPS = 30

# slide id, bars (relaxed, fast), transition into it, transition origin (x, y)
# "relaxed" (default) leaves 2-5 s of reading time after the last line lands; "fast" is the 60 s cut.
SLIDES = [
    ("intro", (3, 3), "cut", [540, 960]),
    ("since", (2, 1), "iris", [930, 430]),
    ("first", (3, 2), "up", [540, 960]),  # only with "first_prompt": true
    ("heat", (4, 3), "bars", [540, 960]),
    ("ask", (1, 1), "zoom", [540, 960]),
    ("hours", (3, 2), "star", [540, 1000]),
    ("months", (3, 2), "up", [540, 960]),
    ("clock", (3, 2), "iris", [980, 440]),
    ("guess", (1, 1), "diag", [540, 960]),  # countdown: must stay one bar
    ("model", (4, 3), "cut", [540, 960]),  # the drop lands here
    ("bigday", (2, 1), "left", [540, 960]),
    ("receipts", (4, 2), "bars", [540, 960]),
    ("cost", (3, 2), "iris", [540, 900]),
    ("langs", (3, 2), "star", [900, 600]),
    ("skills", (3, 2), "left", [540, 960]),
    ("chats", (3, 2), "up", [540, 960]),
    ("type", (3, 2), "iris", [540, 960]),
    ("summary", (4, 4), "zoom", [540, 960]),
]


# Color themes. Every theme fills the same roles, so each slide keeps its contrast:
#   light (ink text on them): cream, pink, sun, lime, sky, mint     mid (cream or ink text): violet, orange
#   dark (cream text on them): ink, forest, night
# "shapes" is a CSS filter for the pre-rendered 3D shapes; the Claude symbol keeps its own color.
THEMES = {
    "classic": dict(cream="#F3EEE3", ink="#161412", violet="#6C4BFF", pink="#FF7AB8", sun="#FFC53D", lime="#C8F43A",
                    orange="#E2653A", forest="#0F3B2D", night="#1A1240", sky="#55C6F5", mint="#A3F0C4", shapes="none"),
    "midnight": dict(cream="#DCD8FF", ink="#0B0A1A", violet="#5B3BFF", pink="#FF4FD8", sun="#FFE14D", lime="#5CFFC8",
                     orange="#FF4D6D", forest="#101C44", night="#140B33", sky="#3DF2FF", mint="#A8FFE4",
                     shapes="hue-rotate(-30deg) saturate(1.3)"),
    "sunset": dict(cream="#FFF0E5", ink="#22110D", violet="#A3305F", pink="#FF9AA8", sun="#FFB648", lime="#FFDB70",
                   orange="#EE5A2F", forest="#40142A", night="#2B0F2E", sky="#FFB08A", mint="#FFE2B8",
                   shapes="hue-rotate(-25deg)"),
    "ocean": dict(cream="#EAF5F6", ink="#071923", violet="#2457D6", pink="#8ADCEB", sun="#F7D36B", lime="#93F0D0",
                  orange="#178CB5", forest="#0A3540", night="#0A1A3A", sky="#86C9FF", mint="#BDF5E5",
                  shapes="hue-rotate(170deg)"),
    "matcha": dict(cream="#F2F0E3", ink="#151A10", violet="#3E7A4E", pink="#CDE6A2", sun="#F1CF6A", lime="#B9E25C",
                   orange="#D07A3C", forest="#173220", night="#1D2A17", sky="#AEDBB5", mint="#DDF3C6",
                   shapes="hue-rotate(70deg) saturate(0.8)"),
    "terminal": dict(cream="#E9F5E1", ink="#0A0F0A", violet="#1F3B26", pink="#B7F5C0", sun="#3DFF7A", lime="#C6FF4D",
                     orange="#17A34A", forest="#0E2416", night="#07140C", sky="#9CF0B5", mint="#8DFFB0",
                     shapes="hue-rotate(110deg) saturate(0.7)"),
}
THEME_FOR_TYPE = {"terminal": "terminal", "night": "midnight", "reader": "ocean", "shipper": "sunset", "steady": "matcha"}


def theme_of(cfg, s):
    name = (cfg.get("theme") or "classic").lower()
    if name == "auto":
        name = THEME_FOR_TYPE.get(s.get("suggested_type_id"), "classic")
    if name not in THEMES:
        sys.exit(f"Unknown theme '{name}'. Choose one of: {', '.join(THEMES)}, auto")
    return name, dict(THEMES[name], claude="#D97757")


class Text:
    """Language-aware formatting of the strings in locales.py."""

    def __init__(self, lang):
        self.lang = lang
        self.L = L[lang]

    def up(self, s):
        if self.lang in ("tr", "az"):
            s = s.replace("i", "İ").replace("ı", "I")
        return s.upper()

    def num(self, n):
        return f"{n:,}".replace(",", self.L["thou"])

    def dec(self, x):
        return f"{x:,.1f}".replace(",", "\0").replace(".", self.L["dec"]).replace("\0", self.L["thou"])

    def pct(self, p):
        p = round(p) if p >= 1 else p
        return self.L["pct"].format(p=self.dec(p) if isinstance(p, float) else p)

    def date(self, iso):
        d = date.fromisoformat(iso)
        return self.L["date"].format(mon=self.L["abbr"][d.month - 1], d=d.day, m=d.month)

    def f(self, key_or_text, n=None, **kw):
        s = self.L.get(key_or_text, key_or_text) if isinstance(key_or_text, str) else key_or_text
        if isinstance(s, list):
            return [self.f(x, n, **kw) for x in s]

        def word(m):
            forms = self.L["plural"][m.group(1)]
            return forms[min(plural_index(self.lang, n if n is not None else 2), len(forms) - 1)]

        s = re.sub(r"\{(\w+)_w\}", word, s)
        if n is not None and "n" not in kw:
            kw["n"] = self.dec(n) if isinstance(n, float) else self.num(n)
        return s.format(**kw)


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
    if w[0].lower() in ("the", "el", "la"):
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
                "drop_time": res["drop_time"], "first_beat": 0.0, "prepend_bars": 0, "loop": None, "tonal": True}
    track = os.path.abspath(os.path.expanduser(track))
    if not os.path.exists(track):
        sys.exit(f"Music file not found: {track}")
    a = json.loads(subprocess.run([py, os.path.join(HERE, "audio.py"), "analyze", track], capture_output=True, text=True,
                                  check=True).stdout)
    bpm = float(cfg.get("bpm") or a["bpm"])
    bar = 240 / bpm
    model_at = model_bar * bar
    drop = cfg.get("music_drop")
    if drop is None:
        drops = a.get("drops") or [[a["drop_time"], a["drop_rise_db"]]]
        late = [d for d in drops if d[0] >= model_at and d[1] >= 0.6 * a["drop_rise_db"]]
        drop = max(late, key=lambda d: d[1])[0] if late else a["drop_time"]
    drop = float(drop)
    start, prepend = drop - model_at, 0
    note = f"drop at {drop:.2f}s of the track lands on the top-model reveal"
    if start < 0:  # repeat the track's opening bars first so the drop still lands on the reveal
        prepend = math.ceil(-start / bar)
        start += prepend * bar
        note += f" ({prepend} intro bars repeated at the start)"
    total = total_bars * bar + 0.05
    loop = None
    if a["duration"] + prepend * bar - start < total:
        lo = drop if drop + 8 * bar <= a["duration"] else max(a["first_beat"], a["duration"] - 10 * bar)
        loop = [round(lo, 3), round(lo + 8 * bar, 3)]
        note += "; an 8-bar groove section repeats so the track lasts to the end"
    return {"file": track, "bpm": round(bpm, 2), "music_start": round(start, 3), "prepend_bars": prepend,
            "loop": loop, "first_beat": a["first_beat"], "note": note, "tonal": False,
            "detected": {k: a[k] for k in ("bpm", "first_beat", "drop_time", "duration", "drops")}}


def plan_slides(s, cfg):
    """Slides left after hiding, with bars for the chosen pace; the bar where the top model lands; total bars."""
    hide = set(cfg.get("hide") or [])
    if len(s["hours_by_month"]) < 2:
        hide.add("months")
    if not s.get("languages_by_edits"):
        hide.add("langs")
    if not cfg.get("chats"):
        hide.add("chats")
    if not (cfg.get("first_prompt") and (s.get("first_prompt") or cfg.get("first_prompt_text"))):
        hide.add("first")
    if not s.get("top_skills"):
        hide.add("skills")
    if not s.get("api_cost_usd"):
        hide.add("cost")
    pace = 1 if (cfg.get("pace") or "relaxed") == "fast" else 0
    slides = [(sid, bars[pace], kind, origin) for sid, bars, kind, origin in SLIDES
              if sid not in hide or sid in ("intro", "since", "hours", "guess", "model", "summary")]
    model_bar = sum(b for sid, b, _, _ in slides[: [x[0] for x in slides].index("model")])
    return hide, slides, model_bar, sum(b for _, b, _, _ in slides)


def pick_music(project, tracks):
    """Try each track as this video's music: where its drop lands, whether it loops, and any silent gap inside
    the part the video uses. Best first."""
    import numpy as np
    import audio
    s, cfg = load(project)
    _, slides, model_bar, total_bars = plan_slides(s, cfg)
    res = []
    for tr in tracks:
        try:
            mp = music_plan(project, dict(cfg, music=tr, music_drop=None, bpm=None), model_bar, total_bars)
        except Exception as e:  # noqa: BLE001
            res.append({"track": os.path.basename(tr), "error": str(e)[:200]}); continue
        bar = 240 / mp["bpm"]
        n = int((total_bars * bar + 0.05) * audio.SR)
        m = audio.prepare_music(audio.decode(mp["file"], mono=True), mp, n)
        w = int(0.1 * audio.SR)
        db = 20 * np.log10(np.sqrt(np.mean(m[: len(m) // w * w].reshape(-1, w) ** 2, axis=1)) + 1e-9)
        quiet = db < np.percentile(db, 90) - 30
        gaps, i = [], 0
        while i < len(quiet):
            if quiet[i]:
                j = i
                while j < len(quiet) and quiet[j]:
                    j += 1
                pre_drop = model_bar * bar - 2 * bar <= i * 0.1 <= model_bar * bar + 0.2  # the pause before the drop is fine
                if j - i >= 3 and i * 0.1 < len(m) / audio.SR - 1.5 and not pre_drop:
                    gaps.append([round(i * 0.1, 1), round((j - i) * 0.1, 1)])
                i = j
            else:
                i += 1
        a = mp.get("detected", {})
        rise = max([d[1] for d in a.get("drops", [])] or [0])
        model_at = model_bar * bar
        before = float(np.mean(db[: int(model_at * 10)])); after = float(np.mean(db[int(model_at * 10):]))
        score = (min(rise, 14) + min(max(after - before, 0), 8) - sum(12 if g[1] >= 0.8 else 4 for g in gaps)
                 - (3 if mp["loop"] else 0) - min(mp["prepend_bars"], 10))
        res.append({"track": os.path.basename(tr), "path": os.path.abspath(tr), "bpm": mp["bpm"], "length": a.get("duration"),
                    "drop_db": rise, "lift_at_reveal_db": round(after - before, 1), "silent_gaps_in_video": gaps,
                    "loops": bool(mp["loop"]), "intro_bars_repeated": mp["prepend_bars"], "score": round(score, 1)})
    res.sort(key=lambda r: -r.get("score", -999))
    print(json.dumps(res, indent=1, ensure_ascii=False))
    return res


def setup_3d(project):
    """Use the project's own Blender renders (PNG) when both exist, else the WebP loops bundled with the skill."""
    pub = os.path.join(project, "public")
    if all(os.path.isfile(os.path.join(pub, m, "f_0120.png")) for m in ("spark", "shapes")):
        return "png"
    for mode in ("spark", "shapes"):
        dst = os.path.join(pub, mode)
        if not os.path.isfile(os.path.join(dst, "f_0120.webp")):
            shutil.rmtree(dst, ignore_errors=True)
            shutil.copytree(os.path.join(HERE, "..", "assets", "3d", mode), dst)
    return "webp"


def build_data(project):
    s, cfg = load(project)
    T = Text(lang_code(cfg.get("lang")))
    lang = T.lang
    os.makedirs(os.path.join(project, "build"), exist_ok=True)
    os.makedirs(os.path.join(project, "public"), exist_ok=True)
    os.makedirs(os.path.join(project, "out"), exist_ok=True)
    ext3d = setup_3d(project) if cfg.get("use_3d", True) else None
    year = int(s["year"])
    hide, slides, model_bar, total_bars = plan_slides(s, cfg)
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
    since = T.date(s["first_day"])
    first = date.fromisoformat(s["first_day"])
    last = date.fromisoformat(s["last_day"])
    hours = float(s["active_hours"])
    full_days = hours / 24
    if full_days >= 1.5:
        hl1 = T.f("hours_nearly", math.ceil(full_days)) if full_days % 1 >= 0.75 else T.f("hours_over", int(full_days))
    else:
        hl1 = T.f("hours_small")
    months = s["hours_by_month"]
    top = max(months, key=lambda m: m[1])
    top_i = EN_MONTHS.index(top[0])
    peak = int(s["busiest_hour"][:2])
    mood = T.f("mood_night" if peak >= 21 or peak <= 3 else "mood_early" if peak <= 11 else "mood_day" if peak <= 17 else "mood_evening")
    weekday = T.L["weekdays"][WEEKDAYS_EN.index(s["busiest_weekday"])]
    models = [[m, p, T.pct(p)] for m, p in s["model_share_pct"] if p > 0] or [["Claude", 100.0, T.pct(100)]]
    tools = dict(s["top_tools"])
    receipts = [{"n": T.num(s["tool_calls_total"]), "l": T.f("r_tools"), "foot": T.f("f_tools")}]
    for key, k in (("Bash", "bash"), ("Read", "read"), ("Write", "write"), ("Edit", "edit")):
        if tools.get(key):
            receipts.append({"n": T.num(tools[key]), "l": T.f("r_" + k), "foot": T.f("f_" + k)})
    receipts.append({"n": T.num(s["sessions"]), "l": T.f("r_sessions"), "foot": T.f("f_sessions", date=since)})
    receipts = receipts[:6]
    langs = [[l, n, T.f("edits", n)] for l, n in (s.get("languages_by_edits") or [])]
    streak = s["longest_streak_days"]
    streak_lines = (T.f("streak", streak, a=T.date(s["streak_from"]), b=T.date(s["streak_to"]))
                    if streak > 1 else [T.f("streak_one", s["active_days"])])
    heat = []
    for m in range(first.month, last.month + 1):
        n = calendar.monthrange(year, m)[1]
        heat.append({"m": m - 1, "name": T.up(T.L["abbr"][m - 1]), "from": first.day if m == first.month else 1,
                     "to": last.day if m == last.month else n})
    tid = s.get("suggested_type_id") or "steady"
    type_name = cfg.get("type") or T.L["types"][tid][0]
    type_line = cfg.get("type_line") or ("" if cfg.get("type") else T.L["types"][tid][1])
    tl = type_lines(type_name)
    core = T.up(max(type_name.split(), key=len))
    if len(core) > 12:
        core = "".join(ch for ch in core if ch.isalnum())
    if len(core) > 12:
        core = T.up(tl[-1])[:12]
    tiles = list(core)
    theme_name, theme = theme_of(cfg, s)
    fp = (cfg.get("first_prompt_text") or (s.get("first_prompt") or {}).get("text") or "").strip()
    fp_date = T.date((s.get("first_prompt") or {}).get("date") or s["first_day"])
    skills = [[k, n, T.f("runs", n)] for k, n in (s.get("top_skills") or [])][:4]
    usd = float(s.get("api_cost_usd") or 0)
    tok = int((s.get("tokens") or {}).get("total") or 0)
    tok_s = ""
    for unit, fmt in T.L["tok_units"]:
        if tok >= unit:
            v = tok / unit if unit else tok
            tok_s = fmt.format(n=T.dec(round(v, 1)) if unit and v < 100 else T.num(round(v)))
            break
    chats = None
    if cfg.get("chats"):
        c = cfg["chats"]
        cm = []
        for m, v in c.get("by_month", []):
            i = EN_MONTHS.index(m[:3].title()) if m[:3].title() in EN_MONTHS else None
            cm.append([T.up(T.L["abbr"][i]) if i is not None else m, int(v)])
        chats = {"total": int(c["total"]), "months": cm, "note": c.get("note") or T.f("chats_note"),
                 "post": T.f("chats_post", int(c["total"]))}
    tiles6 = [[T.dec(hours), T.f("t_hours")], [T.num(s["active_days"]), T.f("t_days")],
              [T.num(s["tool_calls_total"]), T.f("t_tools")], [s["busiest_hour"], T.f("t_golden")],
              [T.f("t_streak_val", streak), T.f("t_streak")]]
    tiles6.append([T.num(chats["total"]), T.f("t_chats")] if chats else [T.num(s["sessions"]), T.f("t_sessions")])
    since_up = T.up(T.f("since_prefix", date=since))
    ring = " · ".join(x for x in ["CLAUDE WRAPPED", since_up, T.up(city)] if x) + " · "
    while len(ring) < 44:
        ring += ring
    t = {  # fixed words on the slides
        "introLabel": T.f("intro_label_name", name=name) if name else T.f("intro_label"),
        "introTitle": T.f("intro_title", year=year), "introBody": T.f("intro_body"),
        "sinceLabel": T.f("since_label"), "sinceTitle": T.f("since_title"),
        "heatLabel": T.f("heat_label"), "heatTitle": T.f("heat_title"), "heatWord": T.f("heat_word", s["active_days"]),
        "ask": T.f("ask"), "hoursLabel": T.f("hours_label"), "hoursPre": T.f("hours_pre"),
        "hoursPost": T.f("hours_post", hours), "monthsLabel": T.f("months_label"), "clockLabel": T.f("clock_label"),
        "modelLabel": T.f("model_label"), "guess": T.f("guess"), "lineup": T.f("lineup"),
        "bigdayLabel": T.f("bigday_label"), "bigdayPost": T.f("bigday_post", float(s["biggest_day_hours"])),
        "receiptsLabel": T.f("receipts_label"), "receiptsTitle": T.f("receipts_title"),
        "langsLabel": T.f("langs_label"), "langsTitle": T.f("langs_title"), "chatsLabel": T.f("chats_label"),
        "peak": T.up(T.f("peak")), "typeLabel": T.f("type_label"),
        "sumType": T.up(T.f("sum_type")), "sumModels": T.up(T.f("sum_models")), "sumLangs": T.up(T.f("sum_langs")),
        "madeWith": T.up(T.f("made_with")),
        "firstLabel": T.f("first_label"), "firstTitle": T.f("first_title"),
        "skillsLabel": T.f("skills_label"), "skillsTitle": T.f("skills_title"),
        "costLabel": T.f("cost_label"), "costPre": T.f("cost_pre"),
    }
    data = {
        "lang": lang, "font": T.L["font"], "dec": T.L["dec"], "t": t,
        "year": year, "name": name, "has3d": bool(ext3d), "ext3d": ext3d or "png",
        "ringText": ring[:60], "sinceLabel": since, "sinceLine": T.f("since_line"),
        "activeDates": s["active_dates"], "heatMonths": heat, "days": T.num(s["active_days"]),
        "streakFrom": s["streak_from"], "streakTo": s["streak_to"], "streakLines": streak_lines,
        "hours": T.dec(hours), "hoursLines": [hl1, T.f("hours_sessions", s["sessions"])],
        "topMonthFull": T.L["months"][top_i], "monthHours": [[T.up(T.L["abbr"][EN_MONTHS.index(m)]), h] for m, h in months],
        "topMonthLine": T.f("top_month_line", float(top[1]), month_in=T.L["month_in"][top_i]),
        "hourly": s["events_by_hour"], "peakHour": s["busiest_hour"],
        "hourLines": [mood, T.f("weekday_line", day=weekday)],
        "models": models, "modelLines": T.f("model_lines", p=models[0][2], m=models[0][0]),
        "bigDayLabel": T.date(s["biggest_day"]), "bigDayHours": T.dec(float(s["biggest_day_hours"])),
        "receipts": receipts, "langs": langs, "langLine": T.f("lang_line", lang=langs[0][0]) if langs else "",
        "chats": chats, "typeTiles": tiles, "typeLines": tl, "typeLineSplit": split2(type_line), "typeName": type_name,
        "summaryTitle": T.f("sum_title_name", name=name) if name else T.f("sum_title"),
        "summarySub": " · ".join(x for x in [since_up, T.up(city)] if x), "summaryTiles": tiles6,
        "theme": theme, "firstPrompt": fp, "firstLine": T.f("first_line", date=fp_date),
        "skills": skills, "skillLine": T.f("skill_line", skill=skills[0][0]) if skills else "",
        "cost": T.L["cost_fmt"].format(n=T.num(round(usd))), "costLines": T.f("cost_line", tokens=tok_s),
    }
    ts = ("// Written by scripts/build.py. Do not edit by hand: change config.json and run build.py data again.\n"
          f"export const BEAT = {beat!r};\nexport const DURATION = {duration!r};\n"
          f"export const TIMELINE = {json.dumps(timeline)};\n"
          f"export const DATA = {json.dumps(data, ensure_ascii=False)};\n")
    with open(os.path.join(project, "build", "data.ts"), "w", encoding="utf-8") as f:
        f.write(ts)

    # sound effects on the picture's events
    t = {x["id"]: x["at"] for x in timeline}
    ev = {k: mp[k] for k in ("bpm", "first_beat", "music_start", "prepend_bars", "loop", "tonal")}
    sfx = cfg.get("sfx")
    if isinstance(sfx, str):
        sfx = os.path.abspath(os.path.expanduser(sfx))
        if not os.path.isdir(sfx):
            sys.exit(f"Sound folder not found: {sfx}")
    ev["sfx"] = sfx
    ev.update({"transitions": [[x["at"], x["kind"]] for x in timeline[1:] if x["kind"] != "cut"],
               "hit": [t["model"]], "tick": [round(t["guess"] + beat * k, 3) for k in (1, 2, 3)],
               "pop": [[round(t["intro"] + bar, 3), 0.0]]})
    if "skills" in t:
        ev["pop"] += [[round(t["skills"] + beat * (1.5 + i), 3), -0.3 if i % 2 else 0.3] for i in range(len(skills))]
    if "cost" in t:
        ev["pop"] += [[round(t["cost"] + beat * 2 + 0.9, 3), 0.0]]
    if "receipts" in t:
        ev["pop"] += [[round(t["receipts"] + beat * (1 + i * 0.75), 3), -0.35 if i % 2 == 0 else 0.35] for i in range(len(receipts))]
    json.dump(ev, open(os.path.join(project, "build", "events.json"), "w"), indent=1)
    json.dump(mp, open(os.path.join(project, "build", "music.json"), "w"), indent=1)
    summary = {"lang": lang, "duration_s": round(duration, 2), "bpm": mp["bpm"], "music": mp["note"], "slides": " | ".join(f"{x['id']} {x['at']:.1f}s" for x in timeline),
               "has3d": data["has3d"], "theme": theme_name, "hidden": sorted(hide)}
    print(json.dumps(summary, indent=1))
    return summary


def remotion(project, *args):
    if not os.path.isdir(os.path.join(REMOTION, "node_modules")):
        sys.exit("Render environment missing. Run scripts/setup.sh first.")
    want = json.load(open(os.path.join(HERE, "..", "template", "package.json")))["dependencies"]
    have = json.load(open(os.path.join(REMOTION, "package.json")))["dependencies"]
    if want != have:
        sys.exit("The skill was updated and needs new packages. Run scripts/setup.sh again.")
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
    if len(sys.argv) >= 4 and sys.argv[1] == "pick":
        sys.exit(0 if pick_music(os.path.abspath(os.path.expanduser(sys.argv[2])), sys.argv[3:]) else 1)
    if len(sys.argv) != 3 or sys.argv[1] not in ("data", "preview", "final"):
        sys.exit(__doc__)
    proj = os.path.abspath(os.path.expanduser(sys.argv[2]))
    {"data": build_data, "preview": preview, "final": final}[sys.argv[1]](proj)
