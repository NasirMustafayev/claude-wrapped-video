---
name: claude-wrapped-video
argument-hint: "[en|ru|tr|az|zh|es]"
description: Make a "Claude Wrapped" year-in-review video in English, Russian, Turkish, Azerbaijani, Chinese or Spanish (1080x1920, 30 fps, about 80 s or a 60 s fast cut, beat-synced, plus a share card) from the user's own Claude Code logs - hours, active days, streak, busiest hour, top model, tool calls, languages, builder type - for Instagram/TikTok Stories and Reels. Called with a language after it (e.g. "/claude-wrapped-video az") it makes the video in that language. Use whenever the user asks for their Claude Wrapped, Claude year in review, Claude stats video, "my year with Claude", or a Spotify-Wrapped-style recap of how they used Claude or Claude Code.
---

# Claude Wrapped video

Reads the local Claude Code logs, shows the user the totals, then renders a vertical, beat-synced
motion-graphics video in 15 slides (intro, first day, activity heatmap, hours, loudest month, golden
hour clock, top-model countdown and reveal on the music's drop, biggest day, receipts, languages,
claude.ai chats, builder type, summary card) and a PNG share card.

## Language

The word after the skill name picks the video's language: `en` (default), `ru`, `tr`, `az`, `zh`
or `es`. Language names work too (`russian`, `русский`, `türkçe`, `azərbaycan`, `中文`, `español`).
Examples: `/claude-wrapped-video ru`, `/claude-wrapped-video Spanish`. With no word, use English,
unless the user writes to you in one of these languages: then use theirs. Put it in config.json as
`"lang"`, and talk to the user in that language too. Another language: say it isn't supported yet
and offer English (new languages are added in `scripts/locales.py`).

All on-screen words, month and weekday names, dates, number formats (94,9 / 18.807) and plurals
come from `scripts/locales.py`. A builder type or chat note the user gives must be written in the
video's language. Russian and Azerbaijani use the Roboto Flex font (Bricolage has no Cyrillic or
"ə"); Chinese characters use Noto Sans SC.

`<skill>` is this skill's folder. `<py>` is `~/.claude-wrapped-video/venv/bin/python` after setup.
`<project>` is a new folder for this video, e.g. `./claude-wrapped-<year>` in the current directory.

## Rules (keep all of them)

- **Never invent a number.** Every number on screen comes from `stats.json` or from a count the
  user typed (claude.ai chats). If a stat is missing, leave its slide out (`hide`), don't estimate.
- **Totals only.** No prompts, chat text, project or repo names, file paths, keys, company or
  customer data. `stats.py` never reads message text; keep it that way if you change it.
- **No sensitive topics**: nothing about health, money, job applications, dating or politics, even
  if the user's work involved them.
- If the logs start late in the year, the video says "since <date>" (it does by default).
- Music: only a track the user may post. Default is the original track `audio.py make` generates
  (theirs to use anywhere). Meta Sound Collection tracks are fine for Instagram/Facebook only, not
  TikTok. Never download a song from the internet for them.
- No Spotify logo, fonts or assets. The Claude symbol is Anthropic's trademark: keep it unaltered,
  and don't present the video as made or endorsed by Anthropic.

## 1. Setup (first run)

    sh <skill>/scripts/setup.sh --check

If tools are missing, tell the user what to install (the script prints the commands) and wait. If
only the environment is missing, say in one line that it creates `~/.claude-wrapped-video` (a Python
venv with numpy and a Remotion project, about 300 MB, nothing system-wide) and run
`sh <skill>/scripts/setup.sh`. Remotion is free for individuals and small teams; companies above
its size limit need a Remotion company license (remotion.dev/license) - mention it once.

## 2. Stats - show them before anything else

    mkdir -p <project>
    <py> <skill>/scripts/stats.py --year <year> --out <project>/stats.json

Show the numbers as a short table: first day, active hours, active days, longest streak (dates),
sessions, busiest hour and weekday, biggest day, hours by month, model shares, tool calls, top
languages, suggested builder type. Explain in one line how hours are counted (log events on one
timeline, gaps over 5 minutes are idle, local time).

In the same message ask, as short questions:
1. Name to show (optional, first name or handle) and city (optional). In Russian, Turkish and
   Azerbaijani the name is not inflected, so a plain first name works best.
2. Builder type: the suggested one (shown in the video's language), or their own name and
   one-line description in that language.
3. claude.ai saved chats: Claude Code logs don't include them. If they want that slide, they give
   the total and per-month counts (they can count them on claude.ai); otherwise it is left out.
4. Music and sound effects: the original generated track and built-in sounds (default, post
   anywhere), or their own files. For Instagram/Facebook-only videos, offer Meta's free Sound
   Collection (see "Meta Sound Collection" below).
5. 3D elements (needs Blender 4.2+): clay 3D Claude symbol and floating shapes, or the flat version.
6. Anything to leave out (months, languages, biggest day, receipts).
7. Pace: "relaxed" (default, about 80 s, 2-5 s to read each slide) or "fast" (60 s, fits one
   Instagram Story; the relaxed cut is split into two Stories but plays whole as a Reel or TikTok).

## 3. Config and plan

Write `<project>/config.json` (format at the top of `scripts/build.py`), then:

    <py> <skill>/scripts/build.py data <project>

It prints the length, BPM, slide times and how the music lines up (the track's drop lands on the
top-model reveal; when the drop comes too early it repeats intro bars first, and when the track is
too short it repeats an 8-bar groove section). Show the user that storyboard in a few lines and wait for an OK.

With 3D on, render the loops (about 2-6 minutes each; check one `--still 30` first):

    blender -b --factory-startup --python <skill>/scripts/blender_3d.py -- --mode spark --out <project>/public/spark
    blender -b --factory-startup --python <skill>/scripts/blender_3d.py -- --mode shapes --out <project>/public/shapes

On macOS Blender may be at `/Applications/Blender.app/Contents/MacOS/Blender`. Run `build.py data`
again afterwards so `has3d` turns on.

## 4. Preview - check every slide

    <py> <skill>/scripts/build.py preview <project>

Renders the silent video (1-3 minutes) and `build/contact_sheet.jpg` plus one PNG per slide in
`build/stills/`. Look at the sheet and at any slide that looks off at full size. Check:
- no text overlaps another text, shape or chart; nothing runs off the sides;
- text stays between the red lines (top 250 px and bottom 400 px are covered by Stories UI);
- every number matches `stats.json`;
- in a non-English video, no English is left except Claude, model and programming-language names,
  "Claude Wrapped" and #CLAUDEWRAPPED, and no letter falls back to a different-looking font;
- no personal data slipped in.
Fix layout problems in `<skill>/template/src/Reel.tsx` (build.py copies it into the render folder
on every run), then preview again.

## 5. Final

    <py> <skill>/scripts/build.py final <project>

Mixes the music with designed transition sounds, one per transition kind: risers that stop on the
cut, sub impacts, stereo pass-by swipes, snare stutters, a bell arpeggio (in the key of the generated
track; left out for other tracks), card blips, countdown knocks and a big hit on the drop, all through
one reverb, with the music dipping briefly on each hit. `audio.py demo <out.mp4>` plays them all in a
row. The result goes to
`<project>/out/claude-wrapped.mp4` and `<project>/out/claude-wrapped-card.png`. Send both. Tell the
user where the music came from and where they may post it (the generated track: anywhere; Meta
Sound Collection: Instagram/Facebook only).

## Meta Sound Collection (Instagram and Facebook only)

Meta's free library (facebook.com/sound/collection, needs a Facebook login) has real techno tracks
and studio transition sounds. Its license allows them only in videos posted on Meta's apps, so offer
it only for Instagram/Facebook, say so plainly, and keep the files in the user's project. Never put
them in this skill, a repo or a shared folder. If you have a browser where the user is signed in, you
may download from it with their OK; otherwise send them the link and what to search for, and use the
files they give you.

- **Music**: search "techno", "electronic", "tech house"; prefer "(Instrumental)" versions at least
  20 s longer than the video. Run `audio.py analyze` on each and pick one whose big drop (in `drops`,
  +8 dB or more) comes after a quieter breakdown: build.py puts the breakdown under the first half
  and the drop on the top-model reveal.
- **Effects**: search "doppler whoosh", "swell", "stinger", "impact", "glitch", "shimmer", "pop",
  "switch". Put them in config.json as `"sfx"`: a folder (files are sorted into roles by name) or
  `{"whoosh": [...], "swell": [...], "impact": [...], "big": [...], "glitch": [...], "shimmer": [...],
  "pop": [...], "tick": [...]}`. The loudest moment of each file lands on the cut; files in a role
  take turns; built-in sounds fill missing roles. Swells are used in order: the zoom transitions
  first, the top-model drop last, so list the biggest swell last.

Chrome may allow only one automatic download per page: open each download link in the tab one
after another instead of clicking several at once.

## Changing the look

All slides, colors and transitions live in `template/src/Reel.tsx` (palette `C`, slide components,
`Transition`). Slide order, length in bars and transitions are in `SLIDES` in `scripts/build.py`;
the top-model slide must stay right after `guess` (its countdown leads into the drop). Words on
screen come from `build_data()` in `build.py`.
