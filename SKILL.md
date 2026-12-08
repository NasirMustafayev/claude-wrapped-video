---
name: claude-wrapped-video
argument-hint: "[en|ru|tr|az|zh|es]"
description: Make a "Claude Wrapped" year-in-review video in English, Russian, Turkish, Azerbaijani, Chinese or Spanish (1080x1920, 30 fps, about 90 s or a 65 s fast cut, beat-synced, plus a share card) from the user's own Claude Code logs - hours, active days, streak, busiest hour, top model, tool calls, languages, builder type - for Instagram/TikTok Stories and Reels. Called with a language after it (e.g. "/claude-wrapped-video az") it makes the video in that language. Use whenever the user asks for their Claude Wrapped, Claude year in review, Claude stats video, "my year with Claude", or a Spotify-Wrapped-style recap of how they used Claude or Claude Code.
---

# Claude Wrapped video

Turns the user's local Claude Code logs into a vertical, beat-synced motion-graphics video and a PNG
share card. Up to 18 slides: intro, first day, first prompt (opt-in), activity heatmap and streak,
hours, loudest month, golden hour clock, "guess who?" countdown, top model (on the music's drop),
biggest day, receipts (tool calls), API cost, languages, top skills, claude.ai chats (optional),
builder type, summary. Six color themes; one is suggested from how the user works.

The flow: **setup → stats (show them) → questions → config → storyboard OK → preview check → final.**
Every step runs on the user's computer; nothing is uploaded.

Paths used below:
- `<skill>`: this skill's folder.
- `<py>`: `~/.claude-wrapped-video/venv/bin/python` (made by setup).
- `<project>`: a new folder for this video, e.g. `./claude-wrapped-<year>` in the current directory.

## Language

The word after the skill name picks the video's language: `en` (default), `ru`, `tr`, `az`, `zh`
or `es`. Names work too (`russian`, `русский`, `türkçe`, `azərbaycan`, `中文`, `español`). With no
word, use English, unless the user writes to you in one of these languages: then use theirs. Put it
in config.json as `"lang"`, and talk to the user in that language. For another language, say it
isn't supported yet and offer English (languages live in `scripts/locales.py`).

All on-screen words, month and weekday names, dates, number formats (94,9 / 18.807) and plurals
come from `locales.py`. A builder type or chat note the user gives must be in the video's language.
Russian and Azerbaijani use Roboto Flex (Bricolage has no Cyrillic or "ə"); Chinese uses Noto Sans SC.

## Rules (keep all of them)

- **Never invent a number.** Every number on screen comes from `stats.json` or from a count the user
  typed (claude.ai chats). If a stat is missing, hide its slide (`hide`); never estimate.
- **Totals only.** No chat text, project or repo names, file paths, keys, company or customer data.
  `stats.py` reads no message text, with one opt-in exception below; keep it that way if you change it.
- **First prompt: only with the user's yes, after they have read it.** `stats.py --first-prompt` keeps
  the year's first prompt (160 characters, links, paths, emails and key-like strings masked). Show it
  to the user word for word and ask whether it may appear in a video they will post. If it names a
  project, a company, a person or anything private, say so and suggest leaving the slide out or a
  cleaned-up version in their own words (`first_prompt_text`). Never rewrite it into something they
  did not say.
- **API cost is an estimate, not money spent.** It prices the logged tokens at Claude API list
  prices (`api_prices_as_of` in stats.json); subscription users paid their plan, not this. Say so
  when showing it, and leave the slide out if they don't want it (`hide: ["cost"]`).
- **Skill names can be private.** Custom skills are often named after a project or a client: show
  the top-skills list and drop or hide any the user doesn't want public (`hide: ["skills"]`, or ask
  which to remove from `top_skills` in stats.json).
- **No sensitive topics**: nothing about health, job applications, dating or politics, even if
  the user's work involved them.
- If the logs start late in the year, the video says "since <date>" (it does by default).
- **Music and sounds the user may post.** Default: a track and effects from Meta's free Sound
  Collection, in a style the user picks. They are licensed for Meta's apps only (Instagram,
  Facebook), not TikTok or YouTube: say so every time. For anywhere else, the skill synthesizes an
  original track and sounds. Their own files only if they have the rights. Never download a song
  from anywhere else.
- No Spotify logo, fonts or assets. The Claude symbol is Anthropic's trademark: keep it unaltered,
  and don't present the video as made or endorsed by Anthropic.

## 1. Setup (first run)

    sh <skill>/scripts/setup.sh --check

If tools are missing (Node.js 18+, ffmpeg, Python 3.9+), tell the user what to install (the script
prints the commands) and wait. If only the environment is missing, say in one line that it creates
`~/.claude-wrapped-video` (a Python venv with numpy and a Remotion project, about 300 MB, nothing
system-wide), then run `sh <skill>/scripts/setup.sh`. Mention once that Remotion is free for
individuals and small teams, and larger companies need a Remotion company license
(remotion.dev/license).

## 2. Stats: show them before anything else

    mkdir -p <project>
    <py> <skill>/scripts/stats.py --year <year> --out <project>/stats.json --first-prompt

Show the numbers as a short table: first day, active hours, active days, longest streak (dates),
sessions, busiest hour and weekday, biggest day, hours by month, model shares, tool calls, top
languages, top skills, tokens and the API-cost estimate, suggested builder type and theme. Show the
first prompt separately, word for word. Explain in one line how hours are counted (log events on one
timeline, gaps over 5 minutes are idle, local time).

In the same message, ask these short questions:
1. **Name and city** to show (both optional). In Russian, Turkish and Azerbaijani the name is not
   inflected, so a plain first name works best.
2. **Builder type**: the suggested one (in the video's language), or their own name and one-line
   description.
3. **claude.ai chats**: Claude Code logs don't include them. For that slide they give the total and
   per-month counts (counted on claude.ai); otherwise it is left out.
4. **Where they will post** and **music style**. Offer the styles from
   `references/meta-sound-collection.md` (techno is the default) and say that Meta's tracks and
   effects are for Instagram and Facebook only. For TikTok or YouTube, offer the original generated
   track (post anywhere), or both versions. They can also bring a track they own.
5. **First prompt**: may it be shown? (see Rules; default no).
6. **Theme**: the suggested one (`suggested_theme`) or another:
   - `classic`: cream paper, violet, pink, sun and lime (the original Wrapped look)
   - `midnight`: deep navy and neon (night builders)
   - `sunset`: warm coral, peach and plum (fast shippers)
   - `ocean`: blues, teal and sand (deep readers)
   - `matcha`: greens and warm yellow (steady builders)
   - `terminal`: black and terminal green (terminal tinkerers)
   It sets `"theme"`; `"auto"` picks the one that fits their builder type.
7. **3D**: clay 3D Claude symbol and floating shapes (default; pre-rendered loops ship with the
   skill, no Blender needed), or the flat 2D version (`"use_3d": false`).
8. **Anything to leave out** (months, languages, skills, cost, biggest day, receipts).
9. **Pace**: "relaxed" (default, about 85-95 s, 2-5 s to read each slide) or "fast" (about 65-70 s;
   for one 60 s Instagram Story, also leave out two or three slides). The relaxed cut plays whole as
   a Reel or TikTok.

## 3. Music, config and storyboard

For Meta music, read `references/meta-sound-collection.md` and follow it: download 4-6 tracks in the
chosen style and the effect pack into `<project>/meta/` (with the user's OK to use their browser and
Facebook login, or from files they download), then rank the tracks for this video:

    <py> <skill>/scripts/build.py pick <project> <project>/meta/music/*

Use the top track unless it has silent gaps, and name the next two so the user can switch.


Write `<project>/config.json` (all keys are documented at the top of `scripts/build.py`), then:

    <py> <skill>/scripts/build.py data <project>

It prints the length, BPM, slide times and how the music lines up: the track's drop lands on the
top-model reveal. If the drop comes too early it repeats intro bars; if the track is too short it
repeats an 8-bar groove. Show the user this storyboard in a few lines and wait for an OK.

The 3D loops come pre-rendered in `assets/3d` (WebP, copied into `<project>/public`). Only to change
them (colors, shapes) re-render with Blender 4.2+, 2-6 minutes each (check one with `--still 30`):

    blender -b --factory-startup --python <skill>/scripts/blender_3d.py -- --mode spark --out <project>/public/spark
    blender -b --factory-startup --python <skill>/scripts/blender_3d.py -- --mode shapes --out <project>/public/shapes

Your own PNG renders win over the bundled loops when both folders have them. On macOS Blender may be
at `/Applications/Blender.app/Contents/MacOS/Blender`.

## 4. Preview: check every slide

    <py> <skill>/scripts/build.py preview <project>

Renders the silent video (1-3 minutes), `build/contact_sheet.jpg`, and one PNG per slide in
`build/stills/`. Look at the sheet, and at full size at any slide that looks off. Check that:
- no text overlaps other text, a shape or a chart, and nothing runs off the sides;
- text stays between the red lines (Stories UI covers the top 250 px and bottom 400 px);
- every number matches `stats.json`;
- in a non-English video, no English is left except Claude, model and programming-language names,
  "Claude Wrapped" and #CLAUDEWRAPPED, and no letter falls back to a different-looking font;
- no personal data slipped in.

Fix layout problems in `<skill>/template/src/Reel.tsx` (build.py copies it into the render folder on
every run), then preview again.

## 5. Final

    <py> <skill>/scripts/build.py final <project>

Mixes the music with one designed sound per transition kind: risers that stop on the cut, sub
impacts, stereo pass-by swipes, snare stutters, a bell arpeggio (in the generated track's key; left
out for other tracks), card blips, countdown knocks and a big hit on the drop, through one reverb,
with the music dipping on each hit. With `"sfx"` set (the Meta pack), those files are used instead,
each lined up so its loudest moment lands on the cut. `<py> <skill>/scripts/audio.py demo <out.mp4>`
plays the built-in ones.

Send `<project>/out/claude-wrapped.mp4` and `<project>/out/claude-wrapped-card.png`, and tell the
user which track and effects were used and where they may post it (Meta: Instagram and Facebook
only). Videos over about 30 MB may not open on a phone: also send a smaller copy
(`ffmpeg -i in.mp4 -c:v libx264 -crf 24 -preset slow -c:a aac -b:a 160k out.mp4`).

## Changing the look

Slides, colors and transitions are in `template/src/Reel.tsx` (palette `C`, slide components,
`Transition`). Slide order, length in bars (relaxed, fast) and transition kinds are in `SLIDES` in
`scripts/build.py`; the top-model slide must stay right after `guess`, whose countdown leads into the
drop. On-screen words come from `scripts/locales.py`.
