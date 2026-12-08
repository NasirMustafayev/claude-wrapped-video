# Claude Wrapped video

A [Claude Code](https://claude.com/claude-code) skill that turns your own Claude Code logs into a
Spotify-Wrapped-style year-in-review video: 1080x1920, 30 fps, about 80 seconds (or a 60-second fast cut), cut on the beat,
with the top-model reveal landing on the music's drop, plus a share card.

Slides: intro · first day · activity heatmap and streak · hours · loudest month · golden-hour clock ·
"guess who?" countdown · top model · biggest day · receipts (tool calls) · languages ·
claude.ai chats (optional, counts you type in) · builder type · summary card.

## Install

```bash
git clone <this repo> ~/.claude/skills/claude-wrapped-video
```

Then ask Claude Code: **"Make my Claude Wrapped video."** or type `/claude-wrapped-video` with a
language after it:

| Command | Video language |
|---|---|
| `/claude-wrapped-video` or `/claude-wrapped-video en` | English |
| `/claude-wrapped-video ru` | Russian |
| `/claude-wrapped-video tr` | Turkish |
| `/claude-wrapped-video az` | Azerbaijani |
| `/claude-wrapped-video zh` | Chinese (Simplified) |
| `/claude-wrapped-video es` | Spanish |

Full language names work too (`/claude-wrapped-video Spanish`). To add a language, copy the `en`
block in `scripts/locales.py` and translate it.

 The skill checks the tools, shows you your
stats first, asks a few questions (name, builder type, music, 3D), shows a preview contact sheet, and
renders the final video.

Requirements: Node.js 18+, ffmpeg, Python 3.9+. Optional: Blender 4.2+ for the clay 3D elements.
Setup creates `~/.claude-wrapped-video` (a Python venv with numpy and a Remotion project); nothing is
installed system-wide.

Manual use:

```bash
sh scripts/setup.sh
PY=~/.claude-wrapped-video/venv/bin/python
mkdir my-wrapped && $PY scripts/stats.py --out my-wrapped/stats.json
# write my-wrapped/config.json (see the top of scripts/build.py), e.g. {"lang": "es"}
$PY scripts/build.py data my-wrapped
$PY scripts/build.py preview my-wrapped   # contact sheet in my-wrapped/build/
$PY scripts/build.py final my-wrapped     # my-wrapped/out/claude-wrapped.mp4 + card
```

## Privacy

`stats.py` reads only timestamps, model names, tool names and file extensions from
`~/.claude/projects/**/*.jsonl`. It never reads prompts, replies or file contents, never outputs
paths or project names, and sends nothing anywhere. Everything renders on your computer.

## Music

By default `audio.py make` synthesizes an original techno track in the video's tempo, so you can post
the video anywhere. You can use your own track instead; only use music you have the right to post.
(Tracks from Meta's Sound Collection are allowed on Instagram and Facebook only.) No music or sound files are bundled: the transition sounds are synthesized too.

## Credits and licenses

- Code: MIT (see LICENSE).
- Design ideas (palette, card layout) are inspired by
  [nateherkai/claude-wrapped](https://github.com/nateherkai/claude-wrapped) (MIT). No code from it is used.
- Fonts: Bricolage Grotesque, JetBrains Mono, Roboto Flex and Noto Sans SC, SIL Open Font License, via Fontsource.
- Rendering: [Remotion](https://www.remotion.dev). Free for individuals and small companies; larger
  companies need a Remotion company license, see remotion.dev/license.
- Claude symbol path from [Simple Icons](https://simpleicons.org) (CC0 data). Claude and the Claude
  symbol are trademarks of Anthropic. This project is not made, affiliated with, or endorsed by
  Anthropic or Spotify.
