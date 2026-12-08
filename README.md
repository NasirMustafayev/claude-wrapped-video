# Claude Wrapped video

A [Claude Code](https://claude.com/claude-code) skill that turns your own Claude Code logs into a
Spotify-Wrapped-style year-in-review video for Instagram and TikTok Stories and Reels.

<p align="center">
  <img src="docs/preview.gif" width="300" alt="Preview: intro, hours, top model, API cost, skills and summary slides">
  &nbsp;&nbsp;
  <img src="docs/card.jpg" width="300" alt="The share card">
</p>

<p align="center"><b><a href="https://github.com/NasirMustafayev/claude-wrapped-video/raw/main/docs/example.mp4">▶ Watch a full example with sound</a></b> (90 s, the original generated music)</p>

- 1080x1920, 30 fps, about 90 seconds (or a 65-second fast cut), plus a PNG share card
- every cut lands on the beat, and the top-model reveal hits on the music's drop
- 6 languages: English, Russian, Turkish, Azerbaijani, Chinese, Spanish
- music and sound effects from Meta's free Sound Collection in the style you pick (Instagram and
  Facebook), or an original track synthesized for you (post anywhere)
- clay 3D Claude symbol and shapes, pre-rendered in Blender; you don't need Blender
- 6 color themes, with one suggested from how you work
- runs entirely on your computer and reads only totals from your logs

**Slides:** intro · first day · your first prompt (only if you say yes) · activity heatmap and
streak · hours · loudest month · golden-hour clock · "guess who?" countdown · top model · biggest
day · receipts (tool calls) · what your year would have cost at API prices · languages · top skills ·
claude.ai chats (optional, counts you type in) · builder type · summary card.

## Every slide

![All the slides of an example video](docs/slides.jpg)

## Themes

![The hours slide in all six themes](docs/themes-hours.jpg)
![The API-cost slide in all six themes](docs/themes-cost.jpg)

Your builder type comes from your usage (mostly terminal commands, late nights, lots of reading,
lots of writing, or a bit every day), and each type suggests a theme. You can pick any of them.

| Theme | Look | Suggested for |
|---|---|---|
| `classic` | cream paper, violet, pink, sun, lime | anyone |
| `midnight` | deep navy and neon | The Night Builder |
| `sunset` | coral, peach, plum | The Rapid Shipper |
| `ocean` | blues, teal, sand | The Deep Reader |
| `matcha` | greens and warm yellow | The Steady Builder |
| `terminal` | black and terminal green | The Terminal Tinkerer |

## Install

```bash
git clone https://github.com/NasirMustafayev/claude-wrapped-video ~/.claude/skills/claude-wrapped-video
```

Or download the repo as a ZIP and put the `claude-wrapped-video` folder in `~/.claude/skills/`.

## Use

In Claude Code, type `/claude-wrapped-video` with a language after it, or just ask
**"Make my Claude Wrapped video."**

| Command | Video language |
|---|---|
| `/claude-wrapped-video` or `/claude-wrapped-video en` | English |
| `/claude-wrapped-video ru` | Russian |
| `/claude-wrapped-video tr` | Turkish |
| `/claude-wrapped-video az` | Azerbaijani |
| `/claude-wrapped-video zh` | Chinese (Simplified) |
| `/claude-wrapped-video es` | Spanish |

![The hours slide in all six languages](docs/languages.jpg)

Full language names work too (`/claude-wrapped-video Spanish`).

Claude then:
1. checks the tools and sets up the render environment (first run only);
2. shows you your stats first;
3. asks a few questions: name, builder type, where you'll post, music style, 3D, pace, anything to
   leave out;
4. downloads a few Meta tracks in that style and the sound-effect pack (with your OK, through your
   browser and Facebook login, or you download them), then picks the track whose drop fits best;
5. shows a storyboard and a preview contact sheet;
6. renders the final video and share card.

**Requirements:** Node.js 18+, ffmpeg, Python 3.9+. Optional: Blender 4.2+, only to re-render the 3D
loops in your own colors. For Meta music, a Facebook account (and ideally the Claude in Chrome
extension so Claude can download the files).
Setup creates `~/.claude-wrapped-video` (a Python venv with numpy and a Remotion project, about
300 MB). Nothing is installed system-wide.

## Manual use

```bash
sh scripts/setup.sh
PY=~/.claude-wrapped-video/venv/bin/python
mkdir my-wrapped && $PY scripts/stats.py --out my-wrapped/stats.json
# write my-wrapped/config.json (see the top of scripts/build.py), e.g. {"lang": "es", "name": "Ana"}
$PY scripts/build.py pick my-wrapped tracks/*   # optional: rank music candidates for this video
$PY scripts/build.py data my-wrapped      # storyboard and timing
$PY scripts/build.py preview my-wrapped   # silent preview + contact sheet in my-wrapped/build/
$PY scripts/build.py final my-wrapped     # my-wrapped/out/claude-wrapped.mp4 + card
```

## Privacy

`stats.py` reads only timestamps, model names, token counts, tool and skill names and file extensions
from `~/.claude/projects/**/*.jsonl`. It never reads replies or file contents, never outputs paths or
project names, and sends nothing anywhere. Prompts are not read either, except your first prompt of
the year when you ask for it (`--first-prompt`): it is masked (links, paths, emails, keys), Claude
shows it to you, and it appears in the video only if you say yes. Everything renders on your computer.

The API-cost slide is an estimate: your token usage priced at Claude API list prices. If you're on a
subscription, it's not what you paid.

## Music and sound effects

By default the skill asks for a music style (techno, house, drum & bass, synthwave, trap, cinematic)
and uses a track and transition effects from Meta's free
[Sound Collection](https://www.facebook.com/sound/collection). These are licensed for Meta's apps
only: post that version on Instagram or Facebook, **not TikTok or YouTube**. `build.py pick` ranks the
candidate tracks by how well their drop lands on the top-model reveal and flags silent gaps.

For TikTok, YouTube or anywhere else, the skill synthesizes an original techno track in the video's
tempo plus designed transition sounds, which you can post anywhere. You can also use your own track
and sound files (`"music"` and `"sfx"` in config.json) if you have the right to post them. No music
or sound files are included in this repo.

## Adding a language

Copy the `en` block in `scripts/locales.py`, translate it, and add the code to `ALIASES`. Check the
preview contact sheet for overflowing words and missing letters.

## Credits and licenses

- Code: MIT (see LICENSE).
- Design ideas (palette, card layout) are inspired by
  [nateherkai/claude-wrapped](https://github.com/nateherkai/claude-wrapped) (MIT). No code from it is used.
- 3D loops in `assets/3d` were rendered with `scripts/blender_3d.py` and are covered by the MIT license.
- Fonts: Bricolage Grotesque, JetBrains Mono, Roboto Flex and Noto Sans SC, SIL Open Font License,
  via Fontsource.
- Rendering: [Remotion](https://www.remotion.dev). Free for individuals and small companies; larger
  companies need a Remotion company license, see remotion.dev/license.
- Claude symbol path from [Simple Icons](https://simpleicons.org) (CC0 data). Claude and the Claude
  symbol are trademarks of Anthropic. This project is not made by, affiliated with, or endorsed by
  Anthropic or Spotify.
