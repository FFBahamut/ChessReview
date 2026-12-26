# ChessReview

A lightweight, **100% local and offline** post-game PGN review and analysis web app powered by any UCI chess engine (such as Stockfish or your own C++ UCI engine).

Built with only the Python standard library and vanilla HTML, CSS, and JavaScript — no `pip install`, no npm, no external CDNs, and no network calls at runtime.

> **Screenshot:** _Placeholder — add a screenshot of your local review board here._

## Requirements

- **Python 3.10 or newer** (standard library only; no third-party Python packages required)
- **A UCI chess engine binary** installed on your machine (not bundled with this repo):
  - [Stockfish](https://stockfishchess.org/), or
  - Any other UCI-compatible engine (such as a custom C++ engine)

## Setup & Run

1. **Clone this repository:**
   ```bash
   git clone <repository-url>
   cd ChessReview
   ```

2. **Install a UCI chess engine** (if you don't already have one):
   - **macOS (Homebrew):** `brew install stockfish`
     - Common path: `/opt/homebrew/bin/stockfish` (Apple Silicon) or `/usr/local/bin/stockfish` (Intel)
   - **Debian / Ubuntu:** `sudo apt install stockfish`
     - Common path: `/usr/games/stockfish`
   - **Windows:** download the Stockfish binary and note the path to `stockfish.exe`
   - **Custom UCI engine:** point `enginePath` to your compiled executable

3. **Create your local config file** (git-ignored so personal paths stay out of commits):
   ```bash
   cp config.example.json config.json
   ```
   Edit `config.json` and set `"enginePath"` to the path of your UCI engine binary:
   ```json
   {
     "enginePath": "/opt/homebrew/bin/stockfish",
     "host": "127.0.0.1",
     "port": 8080,
     "hashMb": 32,
     "defaultMovetimeMs": 400
   }
   ```
   You can also override the engine path without creating `config.json`:
   - Environment variable: `CHESS_ENGINE_PATH=/path/to/engine ./run.sh`
   - CLI flag: `./run.sh --engine /path/to/engine`

4. **Start the local server:**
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

5. **Open the app in your browser:**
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
- **Eval Graph:** Plots the evaluation across the entire game with White's perspective normalized smoothly so opening nuances stay visible. Click any point or spike to jump directly to that move.

## Privacy

ChessReview binds strictly to **`127.0.0.1`** by default and runs completely locally on your computer:
- No external APIs, CDNs, analytics, or web fonts
- No game data or PGNs ever leave your machine
- `config.json` is listed in `.gitignore` so local paths stay private

## Troubleshooting

- **Engine not found / unavailable:** Make sure the path in `config.json` (or `CHESS_ENGINE_PATH` / `--engine`) points to an executable UCI engine file. Run `which stockfish` on macOS/Linux to find it, and ensure the file has execute permissions (`chmod +x /path/to/engine`).
- **Port already in use:** Stop the existing server process or launch on another port with `./run.sh --port 8090`.
- **Analysis feels slow:** Choose **Fast · 150ms** in the budget selector. Results are cached in memory for the current session so jumping back to a previously reviewed game is instant.

## Running Tests

A smoke test runs without any chess engine installed:
```bash
python3 -m unittest discover -s tests
```

## Credits & Licence

- Released under the **MIT License** — see [LICENSE](LICENSE).
- Copyright (c) 2026 FFBahamut.
- Works with any external UCI chess engine (engines are **not** bundled with this project).
