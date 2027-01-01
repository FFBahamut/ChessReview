# Contributing to ChessReview

Thank you for helping improve ChessReview! Keep changes small, dependency-free, and strictly offline/local-first.

## Local Setup

1. Ensure Python 3.10+ is installed (standard library only; no `pip install` needed).
2. Run the app locally with any UCI engine (`./run.sh`).

## Running Tests

Run the full engine-free Python test suite with warnings as errors:
```bash
python3 -m compileall -q .
python3 -W error -m unittest discover -s tests -v
```

Check shell scripts:
```bash
bash -n run.sh scripts/setup_engine.sh
```

Run the JavaScript pure-logic tests:
```bash
# macOS JavaScriptCore
/System/Library/Frameworks/JavaScriptCore.framework/Versions/Current/Helpers/jsc tests/test_ui_logic.js
```

## Code Style Notes

- **Zero runtime dependencies:** Stick to Python's standard library and vanilla HTML/CSS/JS. No external CDNs, fonts, analytics, or bundled engines.
- **Privacy:** Never commit `config.json`, `engines/`, personal paths (`/Users/...`), real usernames, or private games. Use public-domain or clearly invented sample games in tests.
- **Python:** Type hints with `from __future__ import annotations`, clear docstrings, and `unittest` for tests.
- **JavaScript / CSS:** Strict mode (`"use strict";`), pure helpers in `web/ui_logic.js`, maintain WCAG contrast and respect `prefers-reduced-motion`.

## Reporting a Bug

Open a GitHub issue using the **Bug Report** template and include:
- OS and Python version (`python3 --version`)
- Configured engine name/type (e.g., Stockfish version)
- Minimal reproduction steps and any anonymized PGN snippet

## Proposing a Feature

Open a GitHub issue using the **Feature Request** template describing the problem you're solving and keeping the local-first, zero-dependency philosophy in mind.
