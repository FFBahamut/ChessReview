#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PORT=""
HOST=""
ENGINE=""
MOVETIME=""

usage() {
  cat <<'EOF'
Usage: ./run.sh [options]

Start the local ChessReview HTTP server (binds to 127.0.0.1 by default).

Options:
  --port PORT        Port to listen on (default: from config.json or 8080)
  --host HOST        Bind address (default: 127.0.0.1)
  --engine PATH      Path to a UCI chess engine binary
  --movetime MS      Default engine think time per position in ms
  -h, --help         Show this help message and exit

Engine configuration priority:
  1. --engine PATH
  2. CHESS_ENGINE_PATH environment variable
  3. config.json ("enginePath")
  4. config.example.json ("enginePath")
EOF
}

while [[ $# -gt 0 ]]; do
  case "$1" in
    -h|--help)
      usage
      exit 0
      ;;
    --port)
      if [[ $# -lt 2 || -z "${2:-}" ]]; then
        echo "Error: --port requires a port number." >&2
        exit 1
      fi
      PORT="$2"
      shift 2
      ;;
    --port=*)
      PORT="${1#*=}"
      shift
      ;;
    --host)
      if [[ $# -lt 2 || -z "${2:-}" ]]; then
        echo "Error: --host requires a bind address." >&2
        exit 1
      fi
      HOST="$2"
      shift 2
      ;;
    --host=*)
      HOST="${1#*=}"
      shift
      ;;
    --engine)
      if [[ $# -lt 2 || -z "${2:-}" ]]; then
        echo "Error: --engine requires a path to a UCI engine binary." >&2
        exit 1
      fi
      ENGINE="$2"
      shift 2
      ;;
    --engine=*)
      ENGINE="${1#*=}"
      shift
      ;;
    --movetime)
      if [[ $# -lt 2 || -z "${2:-}" ]]; then
        echo "Error: --movetime requires a number of milliseconds." >&2
        exit 1
      fi
      MOVETIME="$2"
      shift 2
      ;;
    --movetime=*)
      MOVETIME="${1#*=}"
      shift
      ;;
    *)
      echo "Error: unknown option '$1'. Run './run.sh --help' for usage." >&2
      exit 1
      ;;
  esac
done

if ! command -v python3 >/dev/null 2>&1; then
  echo "Error: python3 was not found in PATH. Install Python 3.10 or newer and try again." >&2
  exit 1
fi

if [[ ! -f "$SCRIPT_DIR/chessreview/server.py" ]]; then
  echo "Error: chessreview/server.py not found in $SCRIPT_DIR." >&2
  exit 1
fi

ARGS=(-m chessreview)
[[ -n "$HOST" ]] && ARGS+=(--host "$HOST")
[[ -n "$PORT" ]] && ARGS+=(--port "$PORT")
[[ -n "$ENGINE" ]] && ARGS+=(--engine "$ENGINE")
[[ -n "$MOVETIME" ]] && ARGS+=(--movetime "$MOVETIME")

cd "$SCRIPT_DIR"
exec python3 "${ARGS[@]}"
