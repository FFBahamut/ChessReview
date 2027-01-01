<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/images/logo-wordmark.svg">
    <source media="(prefers-color-scheme: light)" srcset="docs/images/logo-wordmark-light.svg">
    <img src="docs/images/logo-wordmark.svg" alt="ChessReview" width="320">
  </picture>
</p>

<p align="center">
  <strong>Local-first post-game chess review — engine analysis, move classification, eval graph, plain-English explanations, and retry mode. Works with any UCI engine.</strong>
</p>

<p align="center">
  <img src="https://github.com/FFBahamut/ChessReview/actions/workflows/ci.yml/badge.svg" alt="CI">
  <img src="https://img.shields.io/badge/license-MIT-blue.svg" alt="License: MIT">
  <img src="https://img.shields.io/badge/python-3.10%2B-3776AB.svg" alt="Python 3.10+">
  <img src="https://img.shields.io/badge/dependencies-none%20(stdlib)-22c55e.svg" alt="Local-first / No Dependencies">
</p>

<p align="center">
  <a href="#features">Features</a> &middot;
  <a href="#quick-start">Quick start</a> &middot;
  <a href="#choose-an-engine">Choose an engine</a> &middot;
  <a href="#how-it-works">How it works</a>
</p>

<p align="center">
  <img src="docs/images/chessreview-demo.svg" alt="Animated ChessReview demo showing a full review of the built-in sample game" width="900">
</p>
<p align="center">
  <em>Rendered as pure SVG from a real ChessReview analysis of the built-in fake sample game (not a screen recording).</em>
</p>

---

## Features

- **Bring any UCI engine:** Works with Stockfish, a custom C++ UCI engine, or automatic local discovery.
- **PGN import:** Paste raw Chess.com or Lichess PGNs (headers, `{[%clk ...]}`, comments, variations, castling notations) or upload a `.pgn` file, plus a built-in fake sample game.
- **Live streaming analysis:** Server-Sent Events (SSE) stream each position evaluation with selectable time budgets (**Fast · 150ms**, **Balanced · 400ms**, **Deep · 1000ms**), cancellation, and in-memory caching by game hash and budget.
- **Move classification & summary:** Logistic win-probability loss tags every move as **Best / Great**, **Good**, **Inaccuracy (`?!`)**, **Mistake (`?`)**, or **Blunder (`??`)** with consistent icon-and-colour badges, stacked count bars, and **estimated accuracy** per side.
- **Plain-English "Why?" explanations:** Deterministic offline analysis explains checkmates, missed/allowed mates, hanging pieces, forks, early queen sorties, castling, development, and center control.
- **Interactive board & motion:** Crisp inline SVG pieces, three board palettes (**Green**, **Brown**, **Blue**), Dark/Light themes remembered in `localStorage`, smooth slide/fade/check-pulse animations (disabled under `prefers-reduced-motion`), and synthesized Web Audio sounds with mute toggle.
- **Visual overlays:** Best-move arrow rendered below pieces, circular corner classification badge, wider eval bar synced and flipped with the board, and a dark tanh-scaled clickable/draggable **Eval Graph**.
- **Study tools:** **Show line** step-through preview, **Watch line** auto-playback of the engine's PV, **Critical moments** (`▲!` / `▼!`) jumping, auto-replay (**Play / Pause** with **Slow / Normal / Fast** speeds), and client-side **Try best move** retry mode on mistakes and blunders.
- **Keyboard-first & accessible:** Full shortcuts with a `?` help dialog, ARIA labels, visible focus outlines, skeleton placeholders while loading, and responsive layout down to single-column mobile.

## Quick Start

1. **Clone the repo:**
   ```bash
   git clone https://github.com/FFBahamut/ChessReview.git
   cd ChessReview
   ```
2. **Install a UCI engine** (for example Stockfish):
   ```bash
   brew install stockfish   # macOS (or: sudo apt install stockfish on Debian/Ubuntu)
   ```
   See [Choose an Engine](#choose-an-engine) for `ChessEngine`, Windows, and custom path options.
3. **Run the server and open `http://127.0.0.1:8080`:**
   ```bash
   ./run.sh
   ```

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
python -m chessreview --engine C:\path\to\stockfish.exe
```
Building `ChessEngine` on Windows requires a C++17 compiler and CMake (or Make).

### Example `config.json` Options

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

Override examples without editing `config.json`:
```bash
# 1. CLI flag (highest priority)
./run.sh --engine /path/to/engine --engine-name "Stockfish"

# 2. Environment variable
CHESS_ENGINE_PATH=/path/to/engine ./run.sh

# 3. Automatic discovery (uses ./engines/ChessEngine, ../ChessEngine, or stockfish on PATH)
./run.sh --port 8090
```

## Keyboard Shortcuts

| Key | Action |
| :--- | :--- |
| `←` / `→` | Previous / next move |
| `Home` / `End` | Jump to start / end of game |
| `↑` / `↓` | Jump to previous / next mistake or blunder |
| `Space` | Play / pause auto-replay |
| `F` | Flip board orientation |
| `A` | Toggle best-move arrow |
| `M` | Mute / unmute synthesized sounds |
| `Esc` | Exit line preview, retry mode, or shortcuts dialog |
| `?` | Open keyboard shortcuts dialog |

## Importing a PGN

- **Chess.com:** Open a finished game → **Share** → **PGN** tab → copy or download `.pgn`.
- **Lichess:** Open a finished game → **FEN & PGN** tab below the board → copy or download `.pgn`.
- Paste into **Import PGN** (or click **Upload .pgn**), choose a budget, and click **Start Review**. Once analysis completes, the import card collapses to a one-line bar with a **New review** button.

## How It Works

```mermaid
flowchart LR
  PGN["PGN Text / File"] --> Server["server.py (127.0.0.1)"]
  Server --> Core["chess_core.py (parse & FENs)"]
  Core --> Engine["Local UCI Engine (via uci_client.py)"]
  Engine --> Explain["explainer.py (Why? notes & PV)"]
  Explain --> SSE["SSE Stream → Browser UI"]
  SSE --> Classify["ui_logic.js (win%, eval graph, retry)"]
```

- **Engine analysis:** For each position, the Python server sends `position fen <fen>` and `go movetime <ms>` to your UCI engine subprocess. Centipawn and mate scores are normalized to **White's perspective**, streamed over SSE, and cached in memory by canonical game hash + budget.
- **Move classification:** Uses the logistic win-probability curve `winPct = 50 + 50 * (2 / (1 + exp(-0.00368208 * cp)) - 1)` so fluctuations when already far ahead don't trigger false blunders (`<= 2%` Best, `<= 5%` Good, `<= 10%` Inaccuracy, `<= 20%` Mistake, `> 20%` or mate/win flip Blunder).
- **Mate display & eval graph:** Evaluations display as `M7` / `-M7` for mates and signed 1-decimal centipawns (`+1.6`, `-0.8`, `0.0`). The Eval Graph applies tanh display scaling (`50 + 46 * tanh(cp / 400)`) so opening nuances stay clear while mates sit at the edges.
- **Estimated accuracy:** Derived solely from per-move centipawn loss: `clamp(0, 100, 103.1668 * exp(-0.004354 * cpl) - 3.1669)` (mate pseudo-cp swings capped at `600 cp`).
- **Explanations:** A deterministic offline analyzer walks the board deltas and PV lines to explain mate threats, hanging pieces, forks, castling, development, and center control.

See [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) for the module overview and data flow.

## Project Structure

```text
ChessReview/
├── chessreview/               # Pure-Python backend package (`python3 -m chessreview`)
│   ├── __init__.py
│   ├── __main__.py
│   ├── server.py              # Local HTTP + SSE server, engine discovery, caching
│   ├── uci_client.py          # Thread-safe, cancellable stdlib UCI subprocess wrapper
│   ├── chess_core.py          # Pure-Python chess rules, FEN/SAN/UCI, PGN parser
│   └── explainer.py           # Deterministic tactical & positional move explainer
├── web/                       # Zero-dependency browser frontend
│   ├── index.html             # Single-page UI layout
│   ├── styles.css             # Dark/Light & Green/Brown/Blue themes, animations
│   ├── ui_logic.js            # Pure JS display formatters, graph scaling, accuracy, retry helpers
│   └── app.js                 # Board rendering, SVG pieces, Web Audio, shortcuts, SSE client
├── config.example.json        # Example config (copy to git-ignored config.json)
├── run.sh                     # Launcher script (--port, --host, --engine, --movetime)
├── scripts/
│   ├── setup_engine.sh        # Optional helper to clone, build & verify ChessEngine
│   └── make_readme_animation.py # Regenerates sample-review.json & chessreview-demo.svg
├── docs/
│   ├── ARCHITECTURE.md        # Plain-English architecture & data flow
│   ├── data/sample-review.json # Committed real-engine review of the fake sample game
│   └── images/                # Original SVG logo, wordmark, social preview & demo
├── tests/
│   ├── test_smoke.py          # Engine-free import, PGN parsing & checkmate smoke tests
│   ├── test_logic.py          # Mate-loss explainer wording unit tests
│   ├── test_engine_discovery.py # Discovery order & setup_engine.sh --dry-run tests
│   └── test_ui_logic.js       # Pure JS logic unit tests
├── .github/
│   ├── CONTRIBUTING.md
│   ├── SECURITY.md
│   ├── ISSUE_TEMPLATE/
│   ├── PULL_REQUEST_TEMPLATE.md
│   └── workflows/ci.yml
├── CHANGELOG.md
└── LICENSE
```

## Privacy

ChessReview binds strictly to **`127.0.0.1`** by default and makes **zero external network requests** at runtime:
- No CDNs, external APIs, analytics, or web fonts
- No PGNs or games ever leave your machine
- `config.json` and `engines/` are listed in `.gitignore`

See [.github/SECURITY.md](.github/SECURITY.md) for vulnerability reporting and security notes, and [.github/CONTRIBUTING.md](.github/CONTRIBUTING.md) for contributing guidelines.

## FAQ

- **Does this need `pip install` or `npm install`?** No — Python 3.10+ standard library and vanilla HTML/CSS/JS only.
- **Does it bundle Stockfish or another engine?** No. Install Stockfish or build an engine yourself (see [Choose an Engine](#choose-an-engine)).
- **Does my review stay private?** Yes. Everything runs locally on `127.0.0.1`.
- **Does "Try best move" run the engine again?** No. It checks your move strictly against the already-stored review data.
- **Why does accuracy say `(est.)`?** It is a derived estimate from per-move centipawn loss, not a Chess.com or Lichess official rating metric.

## Roadmap

- Multi-game PGN import selector when uploading multi-game `.pgn` files
- Persistent optional on-disk cache for reviewed games
- Opening name detection from a local public-domain ECO file
- Optional MultiPV (top 2–3 candidate lines) comparison in the coach panel

## Troubleshooting

- **Engine not found:** Run `./scripts/setup_engine.sh`, install Stockfish, or pass `--engine /path/to/engine`. Verify execute permission (`chmod +x /path/to/engine`).
- **Engine does not answer UCI:** Test manually with `printf 'uci\nisready\nquit\n' | /path/to/engine` and confirm it prints `uciok` and `readyok`.
- **Port already in use:** Stop the running process or start on another port with `./run.sh --port 8090`.
- **Analysis feels slow:** Switch the budget selector to **Fast · 150ms**. Re-opening a reviewed game in the same session is instant via memory cache.

## Credits & Licence

- Released under the **MIT License** — see [LICENSE](LICENSE).
- Inline SVG pieces, brand marks, animated demo, and Web Audio synthesized sound effects are original and self-contained (zero third-party assets).
- Works with any external UCI chess engine (not bundled).
