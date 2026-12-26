#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
APP_DIR="$(cd "$SCRIPT_DIR/.." && pwd)"
ENGINES_DIR="$APP_DIR/engines"
TARGET_DIR="$ENGINES_DIR/ChessEngine"
BINARY_PATH="$TARGET_DIR/engine/build/engine"
DEFAULT_REPO_URL="https://github.com/FFBahamut/ChessEngine.git"
REPO_URL="${CHESSENGINE_REPO_URL:-$DEFAULT_REPO_URL}"
DRY_RUN=0

usage() {
  cat <<'EOF'
Usage: ./scripts/setup_engine.sh [options] [REPO_URL]

Clone and build the optional ChessEngine C++17 UCI engine inside ./engines/ChessEngine,
then verify it replies to UCI commands ("uci" -> "uciok", "isready" -> "readyok").

Options:
  --dry-run      Print every action without creating, cloning, or building anything
  -h, --help     Show this help message and exit

Environment variables:
  CHESSENGINE_REPO_URL   Override the git repository URL to clone

Nothing is written outside ./engines/.
EOF
}

while [[ $# -gt 0 ]]; do
  case "$1" in
    -h|--help)
      usage
      exit 0
      ;;
    --dry-run)
      DRY_RUN=1
      shift
      ;;
    -*)
      echo "Error: unknown option '$1'. Run './scripts/setup_engine.sh --help' for usage." >&2
      exit 1
      ;;
    *)
      REPO_URL="$1"
      shift
      ;;
  esac
done

check_tools() {
  local missing=0
  if ! command -v git >/dev/null 2>&1; then
    echo "Missing tool: git" >&2
    missing=1
  fi
  if ! command -v make >/dev/null 2>&1; then
    echo "Missing tool: make" >&2
    missing=1
  fi
  if ! command -v clang++ >/dev/null 2>&1; then
    echo "Missing tool: clang++ (required by ChessEngine/engine/Makefile)" >&2
    missing=1
  fi
  if [[ "$missing" -ne 0 ]]; then
    echo "" >&2
    echo "Install hints:" >&2
    echo "  macOS:          xcode-select --install" >&2
    echo "  Debian/Ubuntu:  sudo apt update && sudo apt install -y git make clang" >&2
    echo "  Fedora:         sudo dnf install -y git make clang" >&2
    echo "" >&2
    echo "Alternatively, skip building and install Stockfish (e.g. 'brew install stockfish')." >&2
    exit 1
  fi
}

if [[ "$DRY_RUN" -eq 1 ]]; then
  echo "[dry-run] Would verify required tools: git, make, clang++"
  echo "[dry-run] Would ask for confirmation before cloning and building"
  echo "[dry-run] Would create directory: ./engines"
  echo "[dry-run] Would clone repository: $REPO_URL -> ./engines/ChessEngine"
  echo "[dry-run] Would build engine: make -C ./engines/ChessEngine/engine"
  echo "[dry-run] Would verify UCI handshake: send 'uci' and 'isready' to ./engines/ChessEngine/engine/build/engine (expect 'uciok' and 'readyok')"
  echo "[dry-run] No files or directories were created or modified."
  exit 0
fi

check_tools

echo "This script will:"
echo "  1. Create ./engines/ (if needed)"
echo "  2. Clone $REPO_URL into ./engines/ChessEngine"
echo "  3. Build the C++17 UCI binary with: make -C ./engines/ChessEngine/engine"
echo "  4. Verify the binary answers 'uciok' and 'readyok'"
echo ""
read -r -p "Continue? [y/N] " reply
case "$reply" in
  y|Y|yes|YES)
    ;;
  *)
    echo "Cancelled. Nothing was changed."
    exit 0
    ;;
esac

mkdir -p "$ENGINES_DIR"

if [[ -d "$TARGET_DIR/.git" ]]; then
  echo "Repository already exists at ./engines/ChessEngine — skipping clone."
elif [[ -e "$TARGET_DIR" ]]; then
  echo "Error: ./engines/ChessEngine already exists and is not a git repository." >&2
  exit 1
else
  echo "Cloning $REPO_URL into ./engines/ChessEngine ..."
  if ! git clone "$REPO_URL" "$TARGET_DIR"; then
    echo "" >&2
    echo "Clone failed." >&2
    echo "If this repository is private or you do not have access yet:" >&2
    echo "  - Request access from the repository owner, or pass a mirror/fork URL via CHESSENGINE_REPO_URL or an argument." >&2
    echo "  - Or install Stockfish instead (e.g. 'brew install stockfish' on macOS)." >&2
    exit 1
  fi
fi

echo "Building ChessEngine..."
make -C "$TARGET_DIR/engine"

if [[ ! -x "$BINARY_PATH" ]]; then
  echo "Error: expected executable not found at ./engines/ChessEngine/engine/build/engine after build." >&2
  exit 1
fi

echo "Verifying UCI handshake..."
UCI_OUTPUT="$(printf 'uci\nisready\nquit\n' | "$BINARY_PATH")"
if ! grep -qx 'uciok' <<<"$UCI_OUTPUT" || ! grep -qx 'readyok' <<<"$UCI_OUTPUT"; then
  echo "Error: engine binary did not reply with both 'uciok' and 'readyok'." >&2
  exit 1
fi

echo "Success! ChessEngine is ready at ./engines/ChessEngine/engine/build/engine"
echo "ChessReview will discover it automatically when you run ./run.sh"
