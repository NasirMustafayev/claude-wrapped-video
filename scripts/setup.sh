#!/bin/sh
# Render environment for claude-wrapped-video. Installs nothing system-wide.
#   sh setup.sh --check   report what is there and what is missing
#   sh setup.sh           create ~/.claude-wrapped-video (Python venv with numpy, Remotion project with npm install)
# Needs: Node.js 18+ (npx), ffmpeg + ffprobe, Python 3.9+. Blender 4.2+ is optional (only to re-render the bundled 3D loops).
set -e
HERE="$(cd "$(dirname "$0")" && pwd)"
HOME_DIR="${CLAUDE_WRAPPED_HOME:-$HOME/.claude-wrapped-video}"
missing=""

have() { command -v "$1" >/dev/null 2>&1; }
if have node; then
  major=$(node -p 'process.versions.node.split(".")[0]')
  [ "$major" -ge 18 ] || missing="$missing node>=18(found $major)"
else missing="$missing node"; fi
have npx || missing="$missing npx"
have ffmpeg || missing="$missing ffmpeg"
have ffprobe || missing="$missing ffprobe"
have python3 || missing="$missing python3"
if have blender; then blender_state="found"; elif [ -x /Applications/Blender.app/Contents/MacOS/Blender ]; then blender_state="found (/Applications/Blender.app)"; else blender_state="not found (optional)"; fi

ready=no
[ -x "$HOME_DIR/venv/bin/python" ] && [ -d "$HOME_DIR/remotion/node_modules/remotion" ] && ready=yes

if [ "$1" = "--check" ]; then
  echo "missing tools: ${missing:-none}"
  echo "blender: $blender_state"
  echo "environment ($HOME_DIR): $ready"
  exit 0
fi

if [ -n "$missing" ]; then
  echo "Missing:$missing"
  echo "Install them first, for example:"
  echo "  macOS:   brew install node ffmpeg python"
  echo "  Ubuntu:  sudo apt install nodejs npm ffmpeg python3 python3-venv"
  echo "  Windows: winget install OpenJS.NodeJS.LTS Gyan.FFmpeg Python.Python.3.12  (then use Git Bash or WSL)"
  exit 1
fi

mkdir -p "$HOME_DIR"
if [ ! -x "$HOME_DIR/venv/bin/python" ]; then
  python3 -m venv "$HOME_DIR/venv"
fi
"$HOME_DIR/venv/bin/python" -m pip install --quiet --upgrade pip
"$HOME_DIR/venv/bin/python" -m pip install --quiet "numpy>=1.24"

mkdir -p "$HOME_DIR/remotion/src"
cp "$HERE/../template/package.json" "$HOME_DIR/remotion/package.json"
cp "$HERE/../template/src/"*.ts* "$HOME_DIR/remotion/src/"
(cd "$HOME_DIR/remotion" && npm install --no-audit --no-fund --loglevel=error)
echo "Ready: $HOME_DIR"
echo "Python for the scripts: $HOME_DIR/venv/bin/python"
