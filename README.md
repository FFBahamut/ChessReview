# ChessReview

A lightweight, **100% local and offline** post-game PGN review and analysis web app powered by any UCI chess engine (such as Stockfish or your own C++ UCI engine).

Built with only the Python standard library and vanilla HTML, CSS, and JavaScript — no `pip install`, no npm, no external CDNs, and no network calls at runtime.

> **Screenshot:** _Placeholder — add a screenshot of your local review board here._

## Requirements

- **Python 3.10 or newer** (standard library only; no third-party Python packages required)
- **A UCI chess engine binary** installed on your machine (not bundled with this repo):
  - [Stockfish](https://stockfishchess.org/), or
  - Any other UCI-compatible engine (such as a custom C++ engine)

## Choose an Engine

ChessReview does not bundle a chess engine binary. At startup, it automatically searches for the first usable executable in this order:

1. `--engine <path>` CLI flag
2. `CHESS_ENGINE_PATH` environment variable
3. `"enginePath"` in `config.json` (copied from `config.example.json`)
4. `./engines/ChessEngine/engine/build/engine` (created by `./scripts/setup_engine.sh`)
5. `../ChessEngine/engine/build/engine` (sibling checkout)
6. `stockfish` on `PATH`

**Option A — Custom `ChessEngine` (optional):**
- If the repository is private, request access from the author first (or supply a fork/mirror URL via `CHESSENGINE_REPO_URL`).
- Requires `git`, `make`, and `clang++` (C++17). On macOS run `xcode-select --install`; on Debian/Ubuntu run `sudo apt install git make clang`.
- Preview the steps without changing anything:
  ```bash
  ./scripts/setup_engine.sh --dry-run
  ```
- Clone, build (`make -C engine`), and verify the UCI handshake inside `./engines/ChessEngine` (git-ignored):
  ```bash
  ./scripts/setup_engine.sh
  ```

**Option B — Stockfish (recommended for strongest reviews):**
- **macOS (Homebrew):** `brew install stockfish`
- **Debian / Ubuntu:** `sudo apt install stockfish`
- **Windows:** download the official Stockfish binary from https://stockfishchess.org/download/ and note the path to `stockfish.exe`.

> **Strength note:** Review labels and evaluations depend on the strength of the engine you choose. **Stockfish is much stronger** than a hobby engine; `ChessEngine` is a custom C++17 engine that is fun, fast, and clean to explore, while Stockfish gives deeper tactical accuracy.

**Windows note:** `run.sh` and `scripts/setup_engine.sh` are bash scripts. On Windows, run the server directly with Python:
```powershell
python server.py --engine C:\path\to\stockfish.exe
```
Building `ChessEngine` on Windows requires a C++17 compiler and CMake (or Make).

### Example `config.json` options

Copy `config.example.json` to `config.json` (git-ignored so local paths stay private) and edit `"enginePath"`:

```bash
cp config.example.json config.json
```

```json
{
  "enginePath": "/opt/homebrew/bin/stockfish",
  "host": "127.0.0.1",
  "port": 8080,
  "hashMb": 32,
  "defaultMovetimeMs": 400
}
```

Examples for overriding without editing `config.json`:
```bash
# 1. CLI flag (highest priority)
./run.sh --engine /path/to/engine
# Optional custom display name in the startup log and UI header:
./run.sh --engine /path/to/engine --engine-name "Stockfish"

# 2. Environment variable
CHESS_ENGINE_PATH=/path/to/engine ./run.sh

# 3. Automatic discovery (if ./engines/ChessEngine, ../ChessEngine, or stockfish on PATH exists)
./run.sh
```

## Setup & Run

1. **Clone this repository:**
   ```bash
   git clone <repository-url>
   cd ChessReview
   ```

2. **Choose an engine** (see [Choose an Engine](#choose-an-engine) above).

3. **Start the local server:**
   ```bash
   ./run.sh
   ```
   Or directly with Python:
   ```bash
   python3 server.py
   ```
   To use a different port:
   ```bash
   ./run.sh --port 8090
   ```

4. **Open the app in your browser:**
   ```
   http://127.0.0.1:8080
   ```

## Importing a PGN from Chess.com or Lichess

- **Chess.com:** Open a completed game → click **Share** → **PGN** tab → copy the PGN text (or download the `.pgn` file).
- **Lichess:** Open a completed game → open the **FEN & PGN** tab below the board → copy or download the PGN.
- In ChessReview, paste the PGN into the **Import PGN** box (or click **Upload .pgn**), choose a time budget (**Fast · 150ms**, **Balanced · 400ms**, or **Deep · 1000ms**), and click **Start Review**.
- Headers, `{[%clk ...]}` clock tags, prose comments, variations, and castling notations (`O-O` / `0-0`) are handled automatically.

## How It Works

- **Engine Analysis:** For every position in the game, the Python server sends `position fen <fen>` and `go movetime <ms>` to your configured UCI engine subprocess. Centipawn and mate scores are normalized to **White's perspective**, and results are streamed live to the browser via Server-Sent Events (SSE) and cached in memory by game hash + budget.
- **Move Classification:** Moves are compared against the engine's top choice using the logistic win-probability curve `winPct = 50 + 50 * (2 / (1 + exp(-0.00368208 * cp)) - 1)`. Win-probability loss separates moves into **Best**, **Good**, **Inaccuracy (`?!`)**, **Mistake (`?`)**, and **Blunder (`??`)** (plus forced-mate flips), so late-game fluctuations when already far ahead don't trigger false blunders.
- **Plain-English Explanations:** A deterministic offline analyzer inspects the board before/after each move and the engine's principal variation (PV) to highlight checkmates, missed/allowed mates, hanging pieces, forks, castling, development, and center control.
- **Eval Graph:** Plots the evaluation across the entire game using a tanh display scaling (`50 + 46 * tanh(cp / 400)`) so opening nuances stay visible while forced mates sit at the edges. Click or drag anywhere on the graph to jump directly to that move.
- **Estimated Accuracy:** Each side's **Accuracy (est.)** percentage is derived solely from the existing per-move centipawn loss: `clamp(0, 100, 103.1668 * exp(-0.004354 * cpl) - 3.1669)` (best moves score `100%`; mate swings are capped at `600 cp` so artificial `±10000` pseudo-scores don't skew the average).

## Keyboard Shortcuts

- `←` / `→` — previous / next move
- `Home` / `End` — start / end of game
- `↑` / `↓` — previous / next critical moment (mistake or blunder)
- `Space` — play / pause auto-replay
- `F` — flip board orientation
- `A` — toggle best-move arrow
- `M` — mute / unmute synthesized Web Audio sounds
- `?` — open shortcuts dialog
- `Esc` — exit line preview, retry mode, or dialog

## Themes & Assets

- Dark theme is default, with a Light theme toggle and three board palettes (**Green**, **Brown**, **Blue**), all remembered in `localStorage`.
- Chess pieces are inline original geometric SVG silhouettes and sounds are synthesized offline via the Web Audio API (no third-party assets or audio files).

## Privacy

ChessReview binds strictly to **`127.0.0.1`** by default and runs completely locally on your computer:
- No external APIs, CDNs, analytics, or web fonts
- No game data or PGNs ever leave your machine
- `config.json` is listed in `.gitignore` so local paths stay private

## Troubleshooting

- **Engine not found:** Run `./scripts/setup_engine.sh` to build `ChessEngine` into `./engines/ChessEngine`, install Stockfish (`brew install stockfish` / `sudo apt install stockfish`), or pass `--engine /path/to/engine` (or set `CHESS_ENGINE_PATH` / `"enginePath"` in `config.json`). Ensure the file exists and is executable (`chmod +x /path/to/engine`).
- **Engine does not answer UCI:** Verify the configured path points to a **UCI** chess engine binary (not a directory, wrapper script expecting extra arguments, or GUI app). Test it manually with:
  ```bash
  printf 'uci\nisready\nquit\n' | /path/to/engine
  ```
  It should print `uciok` and `readyok`.
- **Port already in use:** Stop the existing server process or launch on another port with `./run.sh --port 8090`.
- **Analysis feels slow:** Choose **Fast · 150ms** in the budget selector. Results are cached in memory for the current session so jumping back to a previously reviewed game is instant.

## Running Tests

Python engine-free smoke & explainer tests:
```bash
python3 -m unittest discover -s tests
```
JavaScript pure-logic tests (works with Node.js or macOS JavaScriptCore):
```bash
/System/Library/Frameworks/JavaScriptCore.framework/Versions/Current/Helpers/jsc tests/test_ui_logic.js
```

## Credits & Licence

- Released under the **MIT License** — see [LICENSE](LICENSE).
- Copyright (c) 2026 FFBahamut.
- Works with any external UCI chess engine (engines are **not** bundled with this project).
