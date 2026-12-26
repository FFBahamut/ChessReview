(() => {
  "use strict";

  const FILES = ["a", "b", "c", "d", "e", "f", "g", "h"];
  const SOLID_PAWN = "\u265F\uFE0E";
  const SOLID_KNIGHT = "\u265E\uFE0E";
  const SOLID_BISHOP = "\u265D\uFE0E";
  const SOLID_ROOK = "\u265C\uFE0E";
  const SOLID_QUEEN = "\u265B\uFE0E";
  const SOLID_KING = "\u265A\uFE0E";

  const PIECE_GLYPHS = {
    P: SOLID_PAWN,
    N: SOLID_KNIGHT,
    B: SOLID_BISHOP,
    R: SOLID_ROOK,
    Q: SOLID_QUEEN,
    K: SOLID_KING,
    p: SOLID_PAWN,
    n: SOLID_KNIGHT,
    b: SOLID_BISHOP,
    r: SOLID_ROOK,
    q: SOLID_QUEEN,
    k: SOLID_KING,
  };

  const PIECE_NAMES = {
    P: "white pawn",
    N: "white knight",
    B: "white bishop",
    R: "white rook",
    Q: "white queen",
    K: "white king",
    p: "black pawn",
    n: "black knight",
    b: "black bishop",
    r: "black rook",
    q: "black queen",
    k: "black king",
  };

  const L = window.ChessReviewLogic;
  const START_FEN = "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1";
  const MATE_SCALAR = 10000;
  const SPEED_PRESETS = {
    slow: { slideMs: 420, stepMs: 1500 },
    normal: { slideMs: 150, stepMs: 950 },
    fast: { slideMs: 80, stepMs: 450 },
  };
  const ANIM_EASING = "ease-out";

  // Crisp inline SVG Staunton-inspired pieces (100% local, zero third-party assets)
  function buildPieceSvg(ch) {
    const isWhite = ch === ch.toUpperCase();
    const fill = isWhite ? "#f8fafc" : "#1f2937";
    const stroke = isWhite ? "#1e293b" : "#0f172a";
    const detail = isWhite ? "#1e293b" : "#cbd5e1";
    const t = ch.toLowerCase();
    let body = "";
    if (t === "p") {
      body = `<circle cx="22.5" cy="14" r="5.2" fill="${fill}" stroke="${stroke}" stroke-width="1.8"/>`
        + `<path d="M16 32c0-5 2.5-9.5 6.5-11.5C26.5 22.5 29 27 29 32z" fill="${fill}" stroke="${stroke}" stroke-width="1.8" stroke-linejoin="round"/>`
        + `<path d="M12.5 36.5c0-3 3.5-5 10-5s10 2 10 5H12.5z" fill="${fill}" stroke="${stroke}" stroke-width="1.8" stroke-linejoin="round"/>`;
    } else if (t === "r") {
      body = `<path d="M11 37h23v-3.5H11zm2-3.5l2-15h15l2 15zm-1-15v-7h4v3h3.5v-3h6v3H29v-3h4v7z" fill="${fill}" stroke="${stroke}" stroke-width="1.7" stroke-linejoin="round"/>`
        + `<path d="M14.5 31h16M14.5 21h16" stroke="${detail}" stroke-width="1.2" stroke-linecap="round"/>`;
    } else if (t === "n") {
      body = `<path d="M12 37h21v-3.5l-2-2.5c2-5.5 2-12.5-1.5-17.5C27.5 11 23.5 9 19 9l-1-3-3.5 3.5C12.5 11.5 11.5 15 11.5 18l3 2.5 4.5-2.5c0 3-4.5 5-6 10.5l-1 8.5z" fill="${fill}" stroke="${stroke}" stroke-width="1.7" stroke-linejoin="round"/>`
        + `<circle cx="19" cy="14" r="1.2" fill="${detail}"/>`
        + `<path d="M23.5 11c3.5 3 4.8 9 3.2 15.5" fill="none" stroke="${detail}" stroke-width="1.2" stroke-linecap="round"/>`;
    } else if (t === "b") {
      body = `<circle cx="22.5" cy="9.5" r="2.4" fill="${fill}" stroke="${stroke}" stroke-width="1.6"/>`
        + `<path d="M22.5 12c-5 4-8 9.2-8 14 0 3 2.3 5.5 8 5.5s8-2.5 8-5.5c0-4.8-3-10-8-14z" fill="${fill}" stroke="${stroke}" stroke-width="1.7" stroke-linejoin="round"/>`
        + `<path d="M19.5 22.5l6 0M22.5 19.5l0 6" stroke="${detail}" stroke-width="1.5" stroke-linecap="round"/>`
        + `<path d="M11 37c4-2.5 8-3.2 11.5-3.2s7.5.7 11.5 3.2" fill="none" stroke="${stroke}" stroke-width="2.6" stroke-linecap="round"/>`
        + `<path d="M14 33.5h17" stroke="${stroke}" stroke-width="2" stroke-linecap="round"/>`;
    } else if (t === "q") {
      body = `<circle cx="9.5" cy="13.5" r="2.2" fill="${fill}" stroke="${stroke}" stroke-width="1.5"/>`
        + `<circle cx="16" cy="10.5" r="2.2" fill="${fill}" stroke="${stroke}" stroke-width="1.5"/>`
        + `<circle cx="22.5" cy="9" r="2.2" fill="${fill}" stroke="${stroke}" stroke-width="1.5"/>`
        + `<circle cx="29" cy="10.5" r="2.2" fill="${fill}" stroke="${stroke}" stroke-width="1.5"/>`
        + `<circle cx="35.5" cy="13.5" r="2.2" fill="${fill}" stroke="${stroke}" stroke-width="1.5"/>`
        + `<path d="M10.5 15.5l4.5 14h15l4.5-14-6.5 8.5-5.5-12.5-5.5 12.5z" fill="${fill}" stroke="${stroke}" stroke-width="1.7" stroke-linejoin="round"/>`
        + `<path d="M13 33.5h19v3.5H13z" fill="${fill}" stroke="${stroke}" stroke-width="1.7" stroke-linejoin="round"/>`
        + `<path d="M15 30h15" stroke="${detail}" stroke-width="1.2"/>`;
    } else if (t === "k") {
      body = `<path d="M22.5 6v7.5M18.8 9.2h7.4" stroke="${stroke}" stroke-width="2.2" stroke-linecap="round"/>`
        + `<path d="M13.5 29.5c-4-4-4.5-11 0-14 3.2-2.1 7-.8 9 3 2-3.8 5.8-5.1 9-3 4.5 3 4 10 0 14z" fill="${fill}" stroke="${stroke}" stroke-width="1.7" stroke-linejoin="round"/>`
        + `<path d="M22.5 18.5v11" stroke="${detail}" stroke-width="1.3" stroke-linecap="round"/>`
        + `<path d="M13 33.5h19v3.5H13z" fill="${fill}" stroke="${stroke}" stroke-width="1.7" stroke-linejoin="round"/>`
        + `<path d="M14.5 30h16" stroke="${detail}" stroke-width="1.2"/>`;
    }
    return `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 45 45" aria-hidden="true">${body}</svg>`;
  }

  const SAMPLE_PGN = `[Event "Live Chess"]
[Site "Chess.com"]
[Date "2026.12.20"]
[White "PlayerOne"]
[Black "OpponentTwo"]
[WhiteElo "1520"]
[BlackElo "1495"]
[Result "1-0"]

1. e4 {[%clk 0:09:58]} e5 {[%clk 0:09:57]} 2. Nf3 {[%clk 0:09:55]} Nc6 {[%clk 0:09:54]}
3. Bc4 {[%clk 0:09:51]} Bc5 {[%clk 0:09:49]} 4. O-O {[%clk 0:09:44]} Nf6 {[%clk 0:09:41]}
5. d3 {[%clk 0:09:38]} O-O {[%clk 0:09:34]} 6. Nc3 {[%clk 0:09:30]} d6 {[%clk 0:09:27]}
7. Bg5 {[%clk 0:09:21]} h6 {[%clk 0:09:16]} 8. Bh4 {[%clk 0:09:12]} g5 {[%clk 0:09:05] A risky push weakening the kingside.}
9. Nxg5 {[%clk 0:08:52]} hxg5 {[%clk 0:08:48]} 10. Bxg5 {[%clk 0:08:45]} Kg7 {[%clk 0:08:31]}
11. Nd5 {[%clk 0:08:22]} Nxd5 {[%clk 0:08:05]} 12. Bxd8 {[%clk 0:08:02]} Nf4 {[%clk 0:07:50]}
13. Bg5 {[%clk 0:07:40]} 1-0`;

  const CLASS_META = {
    best: { key: "best", label: "Best", symbol: "★", badgeText: "Best" },
    good: { key: "good", label: "Good", symbol: "✓", badgeText: "Good" },
    inaccuracy: { key: "inaccuracy", label: "Inaccuracy", symbol: "?!", badgeText: "?!" },
    mistake: { key: "mistake", label: "Mistake", symbol: "?", badgeText: "?" },
    blunder: { key: "blunder", label: "Blunder", symbol: "??", badgeText: "??" },
  };

  const state = {
    game: null, // parsed game object from /api/review/start
    evals: {}, // ply -> { ply, evalCp, mateIn, winner, bestMoveUci, bestMoveSan, pvSan, pvUci, depth, nps, timeMs, terminal }
    classifications: {}, // ply -> { key, label, symbol, cpLoss, matchedBest }
    currentPly: 0,
    flipped: false,
    showBadge: true,
    alwaysArrow: false,
    playbackSpeed: "normal",
    muted: false,
    theme: "dark",
    boardTheme: "green",
    activeJobId: null,
    eventSource: null,
    analyzing: false,
    cached: false,
    totalPositions: 0,
    completedPositions: 0,
    preview: null, // { label, baseFen, uci[], san[], step, fens[], isWatch }
    retry: null, // { ply, fenBefore, bestMoveUci, bestMoveSan, gameMoveUci, selectedSq, status, message, revealed }
    draggingGraph: false,
    replayTimer: null,
    watchTimer: null,
    badgeTimer: null,
    animTimer: null,
    animLayer: null,
    animHidden: [],
  };

  // --- DOM refs ---
  const engineStatusEl = document.getElementById("engine-status");
  const boardThemeSelectEl = document.getElementById("board-theme-select");
  const btnThemeEl = document.getElementById("btn-theme");
  const btnMuteEl = document.getElementById("btn-mute");
  const chkShowBadgeEl = document.getElementById("chk-show-badge");
  const chkAlwaysArrowEl = document.getElementById("chk-always-arrow");
  const btnFlipEl = document.getElementById("btn-flip");
  const btnShortcutsEl = document.getElementById("btn-shortcuts");
  const shortcutsDialogEl = document.getElementById("shortcuts-dialog");
  const btnCloseShortcutsEl = document.getElementById("btn-close-shortcuts");

  const boardEl = document.getElementById("board");
  const arrowLayerEl = document.getElementById("arrow-layer");
  const piecesLayerEl = document.getElementById("pieces-layer");
  const badgeLayerEl = document.getElementById("badge-layer");
  const retryBannerEl = document.getElementById("retry-banner");
  const evalBarEl = document.getElementById("eval-bar");
  const evalFillEl = document.getElementById("eval-fill");
  const evalScoreEl = document.getElementById("eval-score");

  const playerTopSwatchEl = document.getElementById("player-top-swatch");
  const playerTopNameEl = document.getElementById("player-top-name");
  const playerTopEloEl = document.getElementById("player-top-elo");
  const playerTopTurnEl = document.getElementById("player-top-turn");
  const playerTopClockEl = document.getElementById("player-top-clock");
  const playerBottomSwatchEl = document.getElementById("player-bottom-swatch");
  const playerBottomNameEl = document.getElementById("player-bottom-name");
  const playerBottomEloEl = document.getElementById("player-bottom-elo");
  const playerBottomTurnEl = document.getElementById("player-bottom-turn");
  const playerBottomClockEl = document.getElementById("player-bottom-clock");

  const btnFirstEl = document.getElementById("btn-first");
  const btnPrevEl = document.getElementById("btn-prev");
  const btnPlayPauseEl = document.getElementById("btn-play-pause");
  const btnCritPrevEl = document.getElementById("btn-crit-prev");
  const btnCritNextEl = document.getElementById("btn-crit-next");
  const navStatusEl = document.getElementById("nav-status");
  const btnNextEl = document.getElementById("btn-next");
  const btnLastEl = document.getElementById("btn-last");
  const speedSelectEl = document.getElementById("speed-select");

  const evalGraphEl = document.getElementById("eval-graph");
  const graphMetaEl = document.getElementById("graph-meta");
  const graphTooltipEl = document.getElementById("graph-tooltip");

  const importCollapsedBarEl = document.getElementById("import-collapsed-bar");
  const collapsedTitleEl = document.getElementById("collapsed-title");
  const btnNewReviewEl = document.getElementById("btn-new-review");
  const importDetailsEl = document.getElementById("import-details");
  const gameResultBadgeEl = document.getElementById("game-result-badge");
  const reviewSummaryBadgeEl = document.getElementById("review-summary-badge");
  const pgnInputEl = document.getElementById("pgn-input");
  const pgnFileEl = document.getElementById("pgn-file");
  const btnSampleEl = document.getElementById("btn-sample");
  const budgetSelectEl = document.getElementById("budget-select");
  const btnStartReviewEl = document.getElementById("btn-start-review");
  const btnCancelReviewEl = document.getElementById("btn-cancel-review");
  const reviewStatusTextEl = document.getElementById("review-status-text");
  const progressWrapEl = document.getElementById("progress-wrap");
  const progressFillEl = document.getElementById("progress-fill");
  const importErrorEl = document.getElementById("import-error");

  const summaryMetaEl = document.getElementById("summary-meta");
  const summaryBarWEl = document.getElementById("summary-bar-w");
  const summaryBarBEl = document.getElementById("summary-bar-b");
  const accWEl = document.getElementById("acc-w");
  const accBEl = document.getElementById("acc-b");

  const movesMetaEl = document.getElementById("moves-meta");
  const moveListEl = document.getElementById("move-list");
  const moveListSkeletonEl = document.getElementById("move-list-skeleton");
  const pvBadgeEl = document.getElementById("pv-badge");
  const pvHeadlineEl = document.getElementById("pv-headline");
  const pvDepthEl = document.getElementById("pv-depth");
  const pvLineEl = document.getElementById("pv-line");
  const btnWatchLineEl = document.getElementById("btn-watch-line");
  const moveCommentEl = document.getElementById("move-comment");
  const explainBoxEl = document.getElementById("explain-box");
  const explainHeadlineEl = document.getElementById("explain-headline");
  const explainBestEl = document.getElementById("explain-best");
  const explainActionsEl = document.getElementById("explain-actions");
  const btnTryBestEl = document.getElementById("btn-try-best");
  const btnPreviewLineEl = document.getElementById("btn-preview-line");
  const btnPreviewAltEl = document.getElementById("btn-preview-alt");
  const previewBarEl = document.getElementById("preview-bar");
  const previewLabelEl = document.getElementById("preview-label");
  const previewStepEl = document.getElementById("preview-step");
  const btnPvPrevEl = document.getElementById("btn-pv-prev");
  const btnPvNextEl = document.getElementById("btn-pv-next");
  const btnPvExitEl = document.getElementById("btn-pv-exit");
  const boardFrameEl = document.querySelector(".board-frame");

  // --- FEN helpers ---
  function parseFen(fen) {
    const parts = (fen || START_FEN).trim().split(/\s+/);
    const board = new Array(64).fill(null);
    const rows = (parts[0] || "").split("/");
    if (rows.length !== 8) return null;
    for (let r = 0; r < 8; r++) {
      let f = 0;
      for (const ch of rows[r]) {
        if (ch >= "1" && ch <= "8") {
          f += Number(ch);
        } else if (PIECE_GLYPHS[ch]) {
          const rankIdx = 7 - r;
          board[rankIdx * 8 + f] = ch;
          f++;
        }
      }
    }
    return { board, turn: parts[1] === "b" ? "b" : "w" };
  }

  function sqName(idx) {
    return FILES[idx & 7] + String((idx >> 3) + 1);
  }

  function sqIndex(name) {
    if (!name || name.length < 2) return -1;
    const f = FILES.indexOf(name[0]);
    const r = Number(name[1]) - 1;
    if (f < 0 || r < 0 || r > 7) return -1;
    return r * 8 + f;
  }

  function pieceColor(ch) {
    if (!ch) return null;
    return ch === ch.toUpperCase() ? "w" : "b";
  }

  function getFenForPly(ply) {
    if (!state.game) return START_FEN;
    return state.game.positions[ply] || state.game.initialFen || START_FEN;
  }

  function getMoveForPly(ply) {
    if (!state.game || ply <= 0) return null;
    return state.game.moves[ply - 1] || null;
  }

  // --- Score & classification helpers ---
  function evalToScalar(ev) {
    if (!ev) return null;
    if (ev.terminal === "checkmate") {
      return ev.winner === "w" ? MATE_SCALAR : -MATE_SCALAR;
    }
    if (ev.mateIn !== null && ev.mateIn !== undefined) {
      if (ev.mateIn > 0) return MATE_SCALAR - ev.mateIn;
      if (ev.mateIn < 0) return -MATE_SCALAR - ev.mateIn;
      return ev.winner === "w" ? MATE_SCALAR : -MATE_SCALAR;
    }
    if (ev.evalCp !== null && ev.evalCp !== undefined) {
      return ev.evalCp;
    }
    return null;
  }

  function moverMate(ev, color) {
    if (!ev) return null;
    if (ev.terminal === "checkmate") {
      return ev.winner === color ? 0.5 : -0.5;
    }
    if (ev.mateIn !== null && ev.mateIn !== undefined) {
      if (ev.mateIn === 0) return null;
      return (color === "w" ? 1 : -1) * ev.mateIn;
    }
    return null;
  }

  function winPctFromCp(cp) {
    return 50 + 50 * (2 / (1 + Math.exp(-0.00368208 * cp)) - 1);
  }

  function formatEvalText(ev) {
    return L.formatEvalDisplay(ev);
  }

  function formatEvalWithSide(ev) {
    return L.formatEvalWithSide(ev);
  }

  function evalToPercent(ev) {
    return L.evalToGraphPercent(ev);
  }

  function classifyMove(ply) {
    const move = getMoveForPly(ply);
    if (!move) return null;
    const prev = state.evals[ply - 1];
    const curr = state.evals[ply];
    if (!prev || !curr) return null;

    if (move.isCheckmate || (curr.terminal === "checkmate" && curr.winner === move.color)) {
      return { ...CLASS_META.best, cpLoss: 0, winLoss: 0, matchedBest: true };
    }

    const sign = move.color === "w" ? 1 : -1;
    const matchedBest = Boolean(prev.bestMoveUci && move.uci === prev.bestMoveUci);
    if (matchedBest) {
      return { ...CLASS_META.best, cpLoss: 0, winLoss: 0, matchedBest: true };
    }

    const beforeS = evalToScalar(prev);
    const afterS = evalToScalar(curr);
    if (beforeS === null || afterS === null) return null;

    const bMover = sign * beforeS;
    const aMover = sign * afterS;
    const cpLoss = Math.max(0, Math.round(bMover - aMover));
    const bMate = moverMate(prev, move.color);
    const aMate = moverMate(curr, move.color);

    const hadWinningMate = bMate !== null && bMate > 0;
    const hasWinningMate = aMate !== null && aMate > 0;
    const wasGettingMated = bMate !== null && bMate < 0;
    const allowsMate = aMate !== null && aMate < 0;

    if (hadWinningMate && !hasWinningMate) {
      return { ...CLASS_META.blunder, cpLoss: Math.max(250, cpLoss), winLoss: 50, matchedBest: false };
    }
    if (!wasGettingMated && allowsMate) {
      return { ...CLASS_META.blunder, cpLoss: Math.max(250, cpLoss), winLoss: 50, matchedBest: false };
    }
    if (hadWinningMate && hasWinningMate) {
      const delay = Math.max(0, aMate - bMate);
      if (delay <= 1) return { ...CLASS_META.best, cpLoss: 0, winLoss: 0, matchedBest: false };
      if (delay <= 3) return { ...CLASS_META.good, cpLoss: 20, winLoss: 3, matchedBest: false };
      return { ...CLASS_META.inaccuracy, cpLoss: 60, winLoss: 7, matchedBest: false };
    }
    if (wasGettingMated && allowsMate) {
      const loss = Math.max(0, Math.round(bMover - aMover));
      if (loss <= 1) return { ...CLASS_META.best, cpLoss: 0, winLoss: 0, matchedBest: false };
      if (loss <= 2) return { ...CLASS_META.good, cpLoss: 25, winLoss: 3.5, matchedBest: false };
      return { ...CLASS_META.mistake, cpLoss: 120, winLoss: 12, matchedBest: false };
    }

    const winLoss = Math.max(0, winPctFromCp(bMover) - winPctFromCp(aMover));
    if (bMover >= 300 && aMover <= -50) {
      return { ...CLASS_META.blunder, cpLoss: Math.max(250, cpLoss), winLoss: Number(winLoss.toFixed(1)), matchedBest: false };
    }

    const wl = Number(winLoss.toFixed(1));
    if (winLoss <= 2.0) return { ...CLASS_META.best, cpLoss, winLoss: wl, matchedBest: false };
    if (winLoss <= 5.0) return { ...CLASS_META.good, cpLoss, winLoss: wl, matchedBest: false };
    if (winLoss <= 10.0) return { ...CLASS_META.inaccuracy, cpLoss, winLoss: wl, matchedBest: false };
    if (winLoss <= 20.0) return { ...CLASS_META.mistake, cpLoss, winLoss: wl, matchedBest: false };
    return { ...CLASS_META.blunder, cpLoss, winLoss: wl, matchedBest: false };
  }

  function recomputeClassificationForPly(ply) {
    if (ply >= 1) {
      const cls = classifyMove(ply);
      if (cls) state.classifications[ply] = cls;
    }
    if (state.game && ply + 1 <= state.game.totalPlies) {
      const nextCls = classifyMove(ply + 1);
      if (nextCls) state.classifications[ply + 1] = nextCls;
    }
  }

  // --- Animations (adapted from ChessEngine) ---
  function prefersReducedMotion() {
    return (
      typeof window.matchMedia === "function" &&
      window.matchMedia("(prefers-reduced-motion: reduce)").matches
    );
  }

  // --- Web Audio API synthesized sounds (no audio files) ---
  let audioCtx = null;
  function getAudioCtx() {
    if (state.muted) return null;
    if (!audioCtx && typeof window !== "undefined") {
      const AC = window.AudioContext || window.webkitAudioContext;
      if (AC) {
        try { audioCtx = new AC(); } catch { return null; }
      }
    }
    if (audioCtx && audioCtx.state === "suspended") {
      audioCtx.resume().catch(() => {});
    }
    return audioCtx;
  }

  function playTone(freqStart, freqEnd, durationMs, gainVal, type, delayMs) {
    const ctx = getAudioCtx();
    if (!ctx) return;
    const t0 = ctx.currentTime + (delayMs || 0) / 1000;
    const dur = durationMs / 1000;
    const osc = ctx.createOscillator();
    const gain = ctx.createGain();
    osc.type = type || "triangle";
    osc.frequency.setValueAtTime(freqStart, t0);
    if (freqEnd !== freqStart) {
      osc.frequency.exponentialRampToValueAtTime(Math.max(40, freqEnd), t0 + dur);
    }
    gain.gain.setValueAtTime(gainVal, t0);
    gain.gain.exponentialRampToValueAtTime(0.0001, t0 + dur);
    osc.connect(gain);
    gain.connect(ctx.destination);
    osc.start(t0);
    osc.stop(t0 + dur + 0.01);
  }

  function playMoveSound(move, cls) {
    if (state.muted || !move) return;
    if (cls && (cls.key === "blunder" || cls.key === "mistake")) {
      playTone(cls.key === "blunder" ? 240 : 285, 165, 145, 0.08, "sine", 0);
      return;
    }
    if (move.isCheckmate || move.inCheck) {
      playTone(540, 760, 120, 0.08, "sine", 0);
      return;
    }
    if (move.san && (move.san.startsWith("O-O"))) {
      playTone(250, 120, 55, 0.09, "triangle", 0);
      playTone(210, 105, 55, 0.08, "triangle", 75);
      return;
    }
    if (move.san && move.san.includes("x")) {
      playTone(195, 78, 75, 0.12, "triangle", 0);
      return;
    }
    playTone(260, 125, 50, 0.08, "triangle", 0);
  }

  function loadPreferences() {
    try {
      const t = window.localStorage.getItem("chessreview_theme");
      if (t === "light" || t === "dark") state.theme = t;
      const b = window.localStorage.getItem("chessreview_board_theme");
      if (b === "green" || b === "brown" || b === "blue") state.boardTheme = b;
      const m = window.localStorage.getItem("chessreview_muted");
      if (m === "true") state.muted = true;
    } catch {
      // Ignore storage errors
    }
    applyPreferences();
  }

  function savePref(key, val) {
    try { window.localStorage.setItem(key, String(val)); } catch {}
  }

  function applyPreferences() {
    document.documentElement.dataset.theme = state.theme;
    document.documentElement.dataset.board = state.boardTheme;
    if (btnThemeEl) {
      btnThemeEl.textContent = state.theme === "dark" ? "Light" : "Dark";
      btnThemeEl.setAttribute("aria-label", state.theme === "dark" ? "Switch to light theme" : "Switch to dark theme");
    }
    if (boardThemeSelectEl) {
      boardThemeSelectEl.value = state.boardTheme;
    }
    if (btnMuteEl) {
      btnMuteEl.textContent = state.muted ? "Muted" : "Sound";
      btnMuteEl.setAttribute("aria-pressed", state.muted ? "true" : "false");
    }
  }

  function toggleTheme() {
    state.theme = state.theme === "dark" ? "light" : "dark";
    savePref("chessreview_theme", state.theme);
    applyPreferences();
    renderEvalGraph();
  }

  function toggleMute() {
    state.muted = !state.muted;
    savePref("chessreview_muted", state.muted);
    applyPreferences();
  }

  function setImportCollapsed(collapsed, titleText) {
    if (collapsed) {
      importDetailsEl.open = false;
      importDetailsEl.classList.add("hidden");
      importCollapsedBarEl.classList.remove("hidden");
      if (titleText) collapsedTitleEl.textContent = titleText;
    } else {
      importDetailsEl.classList.remove("hidden");
      importDetailsEl.open = true;
      importCollapsedBarEl.classList.add("hidden");
    }
  }

  function setSkeletonLoading(flag) {
    if (!moveListSkeletonEl) return;
    moveListSkeletonEl.classList.toggle("hidden", !flag);
  }

  // --- Retry mode ("Try the best move") — 100% client-side, never calls engine ---
  function startRetryMode() {
    if (!state.game || state.currentPly <= 0) return;
    const ply = state.currentPly;
    const move = getMoveForPly(ply);
    const prevEv = state.evals[ply - 1];
    if (!move || !prevEv || !prevEv.bestMoveUci) return;
    stopReplay();
    exitPreview(true);
    state.retry = {
      ply,
      fenBefore: getFenForPly(ply - 1),
      bestMoveUci: prevEv.bestMoveUci,
      bestMoveSan: prevEv.bestMoveSan || prevEv.bestMoveUci,
      gameMoveUci: move.uci,
      selectedSq: null,
      status: "active",
      message: "Find the best move for " + (move.color === "w" ? "White" : "Black"),
      revealed: false,
    };
    renderBoard(null);
    renderRetryBanner();
  }

  function exitRetryMode(skipRender) {
    if (!state.retry) return;
    state.retry = null;
    renderRetryBanner();
    if (!skipRender) {
      renderBoard(null);
    }
  }

  function renderRetryBanner() {
    if (!retryBannerEl) return;
    if (!state.retry) {
      retryBannerEl.classList.add("hidden");
      boardFrameEl.classList.remove("is-retry", "is-retry-success");
      return;
    }
    retryBannerEl.textContent = state.retry.message;
    retryBannerEl.className = "retry-banner"
      + (state.retry.status === "correct" ? " success" : state.retry.status === "wrong" || state.retry.status === "same-blunder" ? " wrong" : "");
    boardFrameEl.classList.toggle("is-retry", state.retry.status !== "correct");
    boardFrameEl.classList.toggle("is-retry-success", state.retry.status === "correct");
  }

  function handleRetrySquareClick(sqStr) {
    if (!state.retry || state.retry.status === "correct") return;
    const pos = parseFen(state.retry.fenBefore);
    if (!pos) return;
    const idx = sqIndex(sqStr);
    if (idx < 0) return;
    const piece = pos.board[idx];
    const pColor = pieceColor(piece);

    if (!state.retry.selectedSq) {
      if (piece && pColor === pos.turn) {
        state.retry.selectedSq = sqStr;
        renderBoard(null);
      }
      return;
    }

    if (sqStr === state.retry.selectedSq) {
      state.retry.selectedSq = null;
      renderBoard(null);
      return;
    }
    if (piece && pColor === pos.turn) {
      state.retry.selectedSq = sqStr;
      renderBoard(null);
      return;
    }

    const fromSq = state.retry.selectedSq;
    const fromPiece = pos.board[sqIndex(fromSq)];
    let uci = fromSq + sqStr;
    if (fromPiece && fromPiece.toLowerCase() === "p" && (sqStr[1] === "8" || sqStr[1] === "1")) {
      uci += "q";
    }
    state.retry.selectedSq = null;

    const result = L.checkRetryMove(uci, state.retry.bestMoveUci, state.retry.gameMoveUci);
    const curEv = state.evals[state.retry.ply];
    const exp = curEv && curEv.explanation ? curEv.explanation : null;
    if (result.correct) {
      state.retry.status = "correct";
      state.retry.message = `Correct! ${state.retry.bestMoveSan} is best`;
      playTone(523, 784, 170, 0.09, "sine", 0);
      renderBoard(null);
      renderRetryBanner();
      window.setTimeout(() => {
        if (state.retry && state.retry.status === "correct") {
          exitRetryMode(false);
        }
      }, 1450);
    } else if (result.status === "same-blunder") {
      state.retry.status = "same-blunder";
      state.retry.message = exp && exp.headline ? `Game move — ${exp.headline}` : "That was the game move. Try again!";
      playTone(250, 170, 130, 0.07, "sine", 0);
      renderBoard(null);
      renderRetryBanner();
    } else {
      state.retry.status = "wrong";
      state.retry.message = exp && exp.headline ? `Not quite — avoid: ${exp.headline}` : "Not the best move — try again!";
      playTone(280, 200, 120, 0.06, "sine", 0);
      renderBoard(null);
      renderRetryBanner();
    }
  }

  function jumpCritical(dir) {
    if (!state.game) return;
    const crit = L.getCriticalPlies(state.classifications, state.game.totalPlies);
    const target = dir > 0 ? L.nextCriticalPly(crit, state.currentPly) : L.prevCriticalPly(crit, state.currentPly);
    if (target !== null) goToPly(target);
  }

  function renderCriticalButtons() {
    if (!state.game) {
      if (btnCritPrevEl) btnCritPrevEl.disabled = true;
      if (btnCritNextEl) btnCritNextEl.disabled = true;
      return;
    }
    const crit = L.getCriticalPlies(state.classifications, state.game.totalPlies);
    if (btnCritPrevEl) btnCritPrevEl.disabled = L.prevCriticalPly(crit, state.currentPly) === null;
    if (btnCritNextEl) btnCritNextEl.disabled = L.nextCriticalPly(crit, state.currentPly) === null;
  }

  function getSpeed() {
    return SPEED_PRESETS[state.playbackSpeed] || SPEED_PRESETS.normal;
  }

  function clearBadgeTimer() {
    if (state.badgeTimer !== null) {
      window.clearTimeout(state.badgeTimer);
      state.badgeTimer = null;
    }
  }

  function renderSquareBadge(delayMs) {
    clearBadgeTimer();
    if (!badgeLayerEl) return;
    badgeLayerEl.textContent = "";
    if (!state.showBadge || state.preview || !state.game || state.currentPly <= 0) return;

    const move = getMoveForPly(state.currentPly);
    const cls = state.classifications[state.currentPly];
    if (!move || !cls || !move.uci || move.uci.length < 4) return;

    const toIdx = sqIndex(move.uci.slice(2, 4));
    if (toIdx < 0) return;
    const rank = toIdx >> 3;
    const file = toIdx & 7;
    const visualCol = state.flipped ? 7 - file : file;
    const visualRow = state.flipped ? rank : 7 - rank;

    const show = (pop) => {
      badgeLayerEl.textContent = "";
      if (!state.showBadge || state.preview || !state.game || state.currentPly !== move.ply) return;
      const badge = document.createElement("span");
      badge.className = `square-badge ${cls.key}${pop ? " pop-in" : ""}`;
      badge.textContent = cls.symbol;
      badge.style.left = `${(visualCol + 1) * 12.5}%`;
      badge.style.top = `${visualRow * 12.5}%`;
      badgeLayerEl.appendChild(badge);
    };

    if (delayMs > 0 && !prefersReducedMotion()) {
      state.badgeTimer = window.setTimeout(() => {
        state.badgeTimer = null;
        show(true);
      }, delayMs);
    } else {
      show(false);
    }
  }

  function stopReplay() {
    if (state.replayTimer !== null) {
      window.clearTimeout(state.replayTimer);
      state.replayTimer = null;
    }
    renderPlayButton();
    renderCriticalButtons();
  }

  function renderPlayButton() {
    if (!btnPlayPauseEl) return;
    const playing = state.replayTimer !== null;
    btnPlayPauseEl.setAttribute("aria-pressed", playing ? "true" : "false");
    btnPlayPauseEl.setAttribute("aria-label", playing ? "Pause auto-replay" : "Play auto-replay");
    btnPlayPauseEl.innerHTML = playing ? "&#10074;&#10074; Pause" : "&#9654; Play";
    btnPlayPauseEl.disabled = !state.game || state.game.totalPlies <= 0;
  }

  function scheduleNextReplayStep() {
    if (state.replayTimer !== null) {
      window.clearTimeout(state.replayTimer);
      state.replayTimer = null;
    }
    if (!state.game || state.currentPly >= state.game.totalPlies) {
      renderPlayButton();
      return;
    }
    state.replayTimer = window.setTimeout(() => {
      state.replayTimer = null;
      if (!state.game || state.currentPly >= state.game.totalPlies) {
        renderPlayButton();
        return;
      }
      goToPly(state.currentPly + 1, { fromReplay: true });
      if (state.currentPly < state.game.totalPlies) {
        scheduleNextReplayStep();
      } else {
        renderPlayButton();
      }
    }, getSpeed().stepMs);
    renderPlayButton();
    renderCriticalButtons();
  }

  function toggleReplay() {
    if (!state.game || state.game.totalPlies <= 0) return;
    if (state.replayTimer !== null) {
      stopReplay();
      return;
    }
    exitPreview(true);
    if (state.currentPly >= state.game.totalPlies) {
      goToPly(0, { fromReplay: true });
    }
    scheduleNextReplayStep();
  }

  function stopWatchLine() {
    if (state.watchTimer !== null) {
      window.clearTimeout(state.watchTimer);
      state.watchTimer = null;
    }
  }

  function startWatchLine(lineObj) {
    if (!lineObj || !Array.isArray(lineObj.uci) || lineObj.uci.length === 0) return;
    stopReplay();
    stopWatchLine();
    const maxMoves = Math.min(5, lineObj.uci.length);
    const trimmed = {
      label: lineObj.label || "Watching line",
      baseFen: lineObj.baseFen,
      uci: lineObj.uci.slice(0, maxMoves),
      san: (lineObj.san || lineObj.uci).slice(0, maxMoves),
    };
    startPreview(trimmed, true);

    const advance = () => {
      if (!state.preview || !state.preview.isWatch) {
        state.watchTimer = null;
        return;
      }
      if (state.preview.step < state.preview.uci.length) {
        stepPreview(1);
        state.watchTimer = window.setTimeout(advance, getSpeed().stepMs);
      } else {
        // Hold final position briefly, then snap cleanly back to the current ply
        state.watchTimer = window.setTimeout(() => {
          state.watchTimer = null;
          if (state.preview && state.preview.isWatch) {
            exitPreview(false);
          }
        }, Math.round(getSpeed().stepMs * 0.9));
      }
    };

    state.watchTimer = window.setTimeout(advance, getSpeed().stepMs);
  }

  function cancelAnim() {
    if (state.animTimer !== null) {
      window.clearTimeout(state.animTimer);
      state.animTimer = null;
    }
    for (const el of state.animHidden) {
      el.style.visibility = "";
    }
    state.animHidden = [];
    if (state.animLayer) {
      state.animLayer.remove();
      state.animLayer = null;
    }
  }

  function animateTransition(prevFen, nextFen) {
    if (prefersReducedMotion() || prevFen === nextFen) return false;
    const prevPos = parseFen(prevFen);
    const nextPos = parseFen(nextFen);
    if (!prevPos || !nextPos) return false;

    const disappeared = [];
    const appeared = [];
    for (let sq = 0; sq < 64; sq++) {
      const a = prevPos.board[sq];
      const b = nextPos.board[sq];
      if (a !== b) {
        if (a) disappeared.push({ sq, piece: a });
        if (b) appeared.push({ sq, piece: b });
      }
    }
    if (disappeared.length > 4 || appeared.length > 4) return false;

    const moves = [];
    const usedFrom = new Set();
    for (const dst of appeared) {
      const match = disappeared.find(
        (src) => src.piece === dst.piece && !usedFrom.has(src.sq)
      );
      if (match) {
        usedFrom.add(match.sq);
        moves.push({ from: match.sq, to: dst.sq, piece: dst.piece });
      }
    }
    const captured = disappeared.filter((src) => !usedFrom.has(src.sq));
    if (moves.length === 0 && captured.length === 0) return false;

    const parent = boardEl.parentElement;
    if (!parent) return false;

    const layer = document.createElement("div");
    layer.className = "board-anim-layer";
    layer.setAttribute("aria-hidden", "true");
    parent.appendChild(layer);
    state.animLayer = layer;

    const layerRect = layer.getBoundingClientRect();
    const fadeEls = [];
    for (const cap of captured) {
      const cell = boardEl.querySelector(`[data-square="${sqName(cap.sq)}"]`);
      if (!cell) continue;
      const rect = cell.getBoundingClientRect();
      const el = document.createElement("span");
      el.className = "anim-piece";
      el.style.left = `${rect.left - layerRect.left}px`;
      el.style.top = `${rect.top - layerRect.top}px`;
      el.style.width = `${rect.width}px`;
      el.style.height = `${rect.height}px`;
      el.style.opacity = "1";
      el.innerHTML = buildPieceSvg(cap.piece);
      layer.appendChild(el);
      fadeEls.push(el);
    }

    const entries = [];
    for (const mv of moves) {
      const fromCell = boardEl.querySelector(`[data-square="${sqName(mv.from)}"]`);
      const toCell = boardEl.querySelector(`[data-square="${sqName(mv.to)}"]`);
      if (!fromCell || !toCell) continue;
      const destPiece = piecesLayerEl.querySelector(`[data-piece-sq="${sqName(mv.to)}"]`);
      if (destPiece) {
        destPiece.style.visibility = "hidden";
        state.animHidden.push(destPiece);
      }
      const fromRect = fromCell.getBoundingClientRect();
      const toRect = toCell.getBoundingClientRect();
      const el = document.createElement("span");
      el.className = "anim-piece";
      el.style.left = `${fromRect.left - layerRect.left}px`;
      el.style.top = `${fromRect.top - layerRect.top}px`;
      el.style.width = `${fromRect.width}px`;
      el.style.height = `${fromRect.height}px`;
      el.style.transform = "translate(0px, 0px)";
      el.innerHTML = buildPieceSvg(mv.piece);
      layer.appendChild(el);
      entries.push({ el, dx: toRect.left - fromRect.left, dy: toRect.top - fromRect.top });
    }

    if (entries.length === 0 && fadeEls.length === 0) {
      cancelAnim();
      return false;
    }

    const slideMs = getSpeed().slideMs;
    void layer.offsetWidth;
    window.requestAnimationFrame(() => {
      for (const e of entries) {
        e.el.style.transition = `transform ${slideMs}ms ${ANIM_EASING}`;
        e.el.style.transform = `translate(${e.dx}px, ${e.dy}px)`;
      }
      for (const fe of fadeEls) {
        fe.style.transition = `opacity ${Math.round(slideMs * 0.9)}ms ease-out`;
        fe.style.opacity = "0";
      }
    });
    state.animTimer = window.setTimeout(cancelAnim, slideMs + 45);
    return true;
  }

  // --- Board preview helper (for "Show line" punishment / best PV playback) ---
  function applyUciToFen(fen, uci) {
    const parts = fen.trim().split(/\s+/);
    const pos = parseFen(fen);
    if (!pos || !uci || uci.length < 4) return fen;
    const from = sqIndex(uci.slice(0, 2));
    const to = sqIndex(uci.slice(2, 4));
    const promo = uci.length >= 5 ? uci[4].toLowerCase() : null;
    if (from < 0 || to < 0) return fen;
    const board = pos.board.slice();
    const piece = board[from];
    if (!piece) return fen;
    const ptype = piece.toLowerCase();
    const turn = pos.turn;

    // En passant capture
    const epSq = parts[3] && parts[3] !== "-" ? sqIndex(parts[3]) : -1;
    if (ptype === "p" && to === epSq && !board[to]) {
      const capSq = ((from >> 3) << 3) | (to & 7);
      board[capSq] = null;
    }

    // Castling rook move
    if (ptype === "k" && Math.abs((to & 7) - (from & 7)) === 2) {
      if (to === 6) { board[5] = board[7]; board[7] = null; }
      else if (to === 2) { board[3] = board[0]; board[0] = null; }
      else if (to === 62) { board[61] = board[63]; board[63] = null; }
      else if (to === 58) { board[59] = board[56]; board[56] = null; }
    }

    board[from] = null;
    board[to] = promo ? (turn === "w" ? promo.toUpperCase() : promo) : piece;

    const rows = [];
    for (let rank = 7; rank >= 0; rank--) {
      let empty = 0;
      let row = "";
      for (let file = 0; file < 8; file++) {
        const ch = board[rank * 8 + file];
        if (!ch) empty++;
        else {
          if (empty) { row += String(empty); empty = 0; }
          row += ch;
        }
      }
      if (empty) row += String(empty);
      rows.push(row);
    }

    let newEp = "-";
    if (ptype === "p" && Math.abs((to >> 3) - (from >> 3)) === 2) {
      newEp = sqName((((from >> 3) + (to >> 3)) >> 1) * 8 + (from & 7));
    }
    const nextTurn = turn === "w" ? "b" : "w";
    return `${rows.join("/")} ${nextTurn} ${parts[2] || "-"} ${newEp} 0 ${parts[5] || "1"}`;
  }

  function startPreview(lineObj, isWatch) {
    if (!lineObj || !Array.isArray(lineObj.uci) || lineObj.uci.length === 0) return;
    stopReplay();
    if (!isWatch) stopWatchLine();
    const fens = [lineObj.baseFen];
    let cur = lineObj.baseFen;
    for (const u of lineObj.uci) {
      cur = applyUciToFen(cur, u);
      fens.push(cur);
    }
    const prevFen = activeBoardFen();
    state.preview = {
      label: lineObj.label || "Preview",
      baseFen: lineObj.baseFen,
      uci: lineObj.uci,
      san: lineObj.san || lineObj.uci,
      step: 1,
      fens,
      isWatch: Boolean(isWatch),
    };
    renderBoard(prevFen);
    renderPreviewBar();
  }

  function stepPreview(delta) {
    if (!state.preview) return;
    const nextStep = Math.max(0, Math.min(state.preview.uci.length, state.preview.step + delta));
    if (nextStep === state.preview.step) return;
    const prevFen = activeBoardFen();
    state.preview.step = nextStep;
    renderBoard(prevFen);
    renderPreviewBar();
  }

  function exitPreview(skipRender) {
    stopWatchLine();
    if (!state.preview) return;
    const prevFen = activeBoardFen();
    state.preview = null;
    if (!skipRender) {
      renderBoard(prevFen);
      renderPreviewBar();
    }
  }

  function activeBoardFen() {
    if (state.retry) {
      return state.retry.fenBefore;
    }
    if (state.preview) {
      return state.preview.fens[state.preview.step] || state.preview.baseFen;
    }
    return getFenForPly(state.currentPly);
  }

  function renderPreviewBar() {
    if (!state.preview) {
      previewBarEl.classList.add("hidden");
      if (boardFrameEl) boardFrameEl.classList.remove("is-preview");
      return;
    }
    previewBarEl.classList.remove("hidden");
    if (boardFrameEl) boardFrameEl.classList.add("is-preview");
    const { label, step, san, uci } = state.preview;
    const moveTxt = step > 0 ? san[step - 1] : "Start";
    previewLabelEl.textContent = `${label}: ${moveTxt}`;
    previewStepEl.textContent = `${step}/${uci.length}`;
    btnPvPrevEl.disabled = step <= 0;
    btnPvNextEl.disabled = step >= uci.length;
  }

  // --- Board & Arrow Rendering ---
  function squareCenterSvg(sqStr) {
    const idx = sqIndex(sqStr);
    if (idx < 0) return null;
    const rank = idx >> 3;
    const file = idx & 7;
    const visualCol = state.flipped ? 7 - file : file;
    const visualRow = state.flipped ? rank : 7 - rank;
    return { x: visualCol * 100 + 50, y: visualRow * 100 + 50 };
  }

  function renderArrow() {
    arrowLayerEl.textContent = "";
    if (!state.game || state.retry) return;

    // Preview mode: draw next move arrow on the previewed board
    if (state.preview) {
      const nextUci = state.preview.uci[state.preview.step];
      if (!nextUci || nextUci.length < 4) return;
      const from = squareCenterSvg(nextUci.slice(0, 2));
      const to = squareCenterSvg(nextUci.slice(2, 4));
      if (!from || !to) return;
      const dx = to.x - from.x;
      const dy = to.y - from.y;
      const len = Math.hypot(dx, dy);
      if (len < 1) return;
      const line = document.createElementNS("http://www.w3.org/2000/svg", "line");
      line.setAttribute("x1", String(from.x + (dx / len) * 18));
      line.setAttribute("y1", String(from.y + (dy / len) * 18));
      line.setAttribute("x2", String(to.x - (dx / len) * 24));
      line.setAttribute("y2", String(to.y - (dy / len) * 24));
      line.setAttribute("stroke", "var(--arrow-best)");
      line.setAttribute("stroke-width", "14");
      line.setAttribute("stroke-linecap", "round");
      line.setAttribute("marker-end", "url(#arrow-head-best)");
      arrowLayerEl.appendChild(line);
      return;
    }

    const ply = state.currentPly;
    const move = getMoveForPly(ply);
    const cls = state.classifications[ply];
    const isError = cls && (cls.key === "inaccuracy" || cls.key === "mistake" || cls.key === "blunder");

    let uci = null;
    let isMissedBest = false;

    if (isError) {
      const prevEv = state.evals[ply - 1];
      if (prevEv && prevEv.bestMoveUci) {
        uci = prevEv.bestMoveUci;
        isMissedBest = true;
      }
    } else if (state.alwaysArrow) {
      const curEv = state.evals[ply];
      if (curEv && curEv.bestMoveUci) {
        uci = curEv.bestMoveUci;
      }
    }

    if (!uci || uci.length < 4) return;
    const from = squareCenterSvg(uci.slice(0, 2));
    const to = squareCenterSvg(uci.slice(2, 4));
    if (!from || !to) return;

    const dx = to.x - from.x;
    const dy = to.y - from.y;
    const len = Math.hypot(dx, dy);
    if (len < 1) return;

    // Shorten start & end slightly so arrowhead sits cleanly inside target square
    // and leaves extra breathing room if a corner badge is rendered on that square.
    const toSqStr = uci.slice(2, 4);
    const badgeSqStr = state.showBadge && move && !state.preview ? move.uci.slice(2, 4) : null;
    const startOff = 18;
    const endOff = toSqStr === badgeSqStr ? 32 : 24;
    const x1 = from.x + (dx / len) * startOff;
    const y1 = from.y + (dy / len) * startOff;
    const x2 = to.x - (dx / len) * endOff;
    const y2 = to.y - (dy / len) * endOff;

    const line = document.createElementNS("http://www.w3.org/2000/svg", "line");
    line.setAttribute("x1", String(x1));
    line.setAttribute("y1", String(y1));
    line.setAttribute("x2", String(x2));
    line.setAttribute("y2", String(y2));
    line.setAttribute("stroke", isMissedBest ? "var(--arrow-error)" : "var(--arrow-best)");
    line.setAttribute("stroke-width", "14");
    line.setAttribute("stroke-linecap", "round");
    line.setAttribute(
      "marker-end",
      isMissedBest ? "url(#arrow-head-error)" : "url(#arrow-head-best)"
    );
    arrowLayerEl.appendChild(line);

    // Subtle origin ring on missed-best move for clarity
    if (move && isMissedBest) {
      const ring = document.createElementNS("http://www.w3.org/2000/svg", "circle");
      ring.setAttribute("cx", String(from.x));
      ring.setAttribute("cy", String(from.y));
      ring.setAttribute("r", "12");
      ring.setAttribute("fill", "none");
      ring.setAttribute("stroke", "var(--arrow-error)");
      ring.setAttribute("stroke-width", "5");
      arrowLayerEl.appendChild(ring);
    }
  }

  function renderBoard(prevFen) {
    cancelAnim();
    const fen = activeBoardFen();
    const pos = parseFen(fen);
    if (!pos) return;

    const previewMoveUci =
      state.preview && state.preview.step > 0 ? state.preview.uci[state.preview.step - 1] : null;
    const move = state.preview || state.retry ? null : getMoveForPly(state.currentPly);
    const lastFrom = previewMoveUci ? previewMoveUci.slice(0, 2) : move ? move.uci.slice(0, 2) : null;
    const lastTo = previewMoveUci ? previewMoveUci.slice(2, 4) : move ? move.uci.slice(2, 4) : null;

    let kingCheckSq = null;
    if (move && (move.inCheck || move.isCheckmate)) {
      const kChar = pos.turn === "w" ? "K" : "k";
      const kIdx = pos.board.indexOf(kChar);
      if (kIdx >= 0) kingCheckSq = sqName(kIdx);
    }

    boardEl.textContent = "";
    if (piecesLayerEl) piecesLayerEl.textContent = "";

    for (let visualRow = 0; visualRow < 8; visualRow++) {
      const rank = state.flipped ? visualRow : 7 - visualRow;
      for (let visualCol = 0; visualCol < 8; visualCol++) {
        const file = state.flipped ? 7 - visualCol : visualCol;
        const idx = rank * 8 + file;
        const name = sqName(idx);
        const piece = pos.board[idx];
        const isLight = (rank + file) % 2 === 1;

        const cell = document.createElement("div");
        cell.className = `square ${isLight ? "light" : "dark"}`;
        cell.dataset.square = name;
        cell.setAttribute("role", "gridcell");
        cell.setAttribute(
          "aria-label",
          piece ? `${name} ${PIECE_NAMES[piece]}` : `${name} empty`
        );

        if (name === lastFrom || name === lastTo) cell.classList.add("last-move");
        if (state.retry && state.retry.selectedSq === name) cell.classList.add("retry-selected");
        if (name === kingCheckSq) {
          cell.classList.add("in-check");
          if (!prefersReducedMotion()) cell.classList.add("pulse-once");
        }

        if (visualCol === 0) {
          const rLbl = document.createElement("span");
          rLbl.className = "coord-rank";
          rLbl.textContent = String(rank + 1);
          cell.appendChild(rLbl);
        }
        if (visualRow === 7) {
          const fLbl = document.createElement("span");
          fLbl.className = "coord-file";
          fLbl.textContent = FILES[file];
          cell.appendChild(fLbl);
        }

        if (state.retry) {
          cell.addEventListener("click", () => handleRetrySquareClick(name));
        }

        boardEl.appendChild(cell);

        if (piece && piecesLayerEl) {
          const pEl = document.createElement("div");
          pEl.className = "svg-piece";
          pEl.dataset.pieceSq = name;
          pEl.style.left = `${visualCol * 12.5}%`;
          pEl.style.top = `${visualRow * 12.5}%`;
          pEl.innerHTML = buildPieceSvg(piece);
          piecesLayerEl.appendChild(pEl);
        }
      }
    }

    let didAnimate = false;
    if (prevFen && !state.retry) {
      didAnimate = Boolean(animateTransition(prevFen, fen));
    }
    renderArrow();
    if (!state.retry) {
      renderSquareBadge(didAnimate ? Math.round(getSpeed().slideMs * 0.9) : 0);
    } else if (badgeLayerEl) {
      badgeLayerEl.textContent = "";
    }
    renderRetryBanner();
  }

  function renderPlayers() {
    const headers = (state.game && state.game.headers) || {};
    const wName = headers.White || "White";
    const bName = headers.Black || "Black";
    const wElo = headers.WhiteElo ? `(${headers.WhiteElo})` : "";
    const bElo = headers.BlackElo ? `(${headers.BlackElo})` : "";

    let wClock = "";
    let bClock = "";
    if (state.game) {
      for (let i = state.currentPly - 1; i >= 0; i--) {
        const m = state.game.moves[i];
        if (!wClock && m.color === "w" && m.clock) wClock = m.clock;
        if (!bClock && m.color === "b" && m.clock) bClock = m.clock;
        if (wClock && bClock) break;
      }
    }

    const top = state.flipped
      ? { color: "white", name: wName, elo: wElo, clock: wClock }
      : { color: "black", name: bName, elo: bElo, clock: bClock };
    const bottom = state.flipped
      ? { color: "black", name: bName, elo: bElo, clock: bClock }
      : { color: "white", name: wName, elo: wElo, clock: wClock };

    const posNow = parseFen(activeBoardFen());
    const sideToMove = posNow ? posNow.turn : "w";

    playerTopSwatchEl.className = `player-swatch ${top.color}`;
    playerTopNameEl.textContent = top.name;
    playerTopEloEl.textContent = top.elo;
    playerTopClockEl.textContent = top.clock;
    if (playerTopTurnEl) {
      playerTopTurnEl.classList.toggle("hidden", !state.game || (top.color === "white" ? "w" : "b") !== sideToMove);
    }

    playerBottomSwatchEl.className = `player-swatch ${bottom.color}`;
    playerBottomNameEl.textContent = bottom.name;
    playerBottomEloEl.textContent = bottom.elo;
    playerBottomClockEl.textContent = bottom.clock;
    if (playerBottomTurnEl) {
      playerBottomTurnEl.classList.toggle("hidden", !state.game || (bottom.color === "white" ? "w" : "b") !== sideToMove);
    }
  }

  function renderEvalBar() {
    const ev = state.evals[state.currentPly];
    const pctWhite = evalToPercent(ev);
    evalBarEl.classList.toggle("flipped", state.flipped);
    evalFillEl.style.height = `${pctWhite}%`;
    const txt = formatEvalText(ev);
    evalScoreEl.textContent = txt;
    const whiteAdvantage = pctWhite >= 50;
    const whiteOnBottom = !state.flipped;
    const showAtBottom = whiteAdvantage === whiteOnBottom;
    evalScoreEl.classList.toggle("pos-bottom", showAtBottom);
    evalScoreEl.classList.toggle("pos-top", !showAtBottom);
    evalScoreEl.classList.toggle("on-white", whiteAdvantage);
    evalScoreEl.classList.toggle("on-black", !whiteAdvantage);
  }

  function renderNav() {
    const total = state.game ? state.game.totalPlies : 0;
    btnFirstEl.disabled = !state.game || state.currentPly <= 0;
    btnPrevEl.disabled = !state.game || state.currentPly <= 0;
    btnNextEl.disabled = !state.game || state.currentPly >= total;
    btnLastEl.disabled = !state.game || state.currentPly >= total;

    if (!state.game || state.currentPly === 0) {
      navStatusEl.textContent = total > 0 ? `Start / ${total}` : "Start";
    } else {
      const m = getMoveForPly(state.currentPly);
      const prefix = m.color === "w" ? `${m.moveNumber}.` : `${m.moveNumber}...`;
      navStatusEl.textContent = `${prefix} ${m.san} (${state.currentPly}/${total})`;
    }
    renderPlayButton();
    renderCriticalButtons();
  }

  function renderMoveList() {
    moveListEl.textContent = "";
    if (!state.game || state.game.moves.length === 0) {
      movesMetaEl.textContent = "0 plies";
      return;
    }

    movesMetaEl.textContent = `${state.game.totalPlies} plies`;
    const moves = state.game.moves;
    let i = 0;
    let rowIdx = 0;

    // Handle starting position where Black moves first (custom FEN)
    while (i < moves.length) {
      const m = moves[i];
      const numEl = document.createElement("span");
      numEl.className = `move-num${rowIdx % 2 === 1 ? " move-row-stripe" : ""}`;
      numEl.textContent = `${m.moveNumber}.`;
      moveListEl.appendChild(numEl);

      if (m.color === "w") {
        moveListEl.appendChild(buildMoveCell(m, rowIdx % 2 === 1));
        i++;
        if (i < moves.length && moves[i].color === "b") {
          moveListEl.appendChild(buildMoveCell(moves[i], rowIdx % 2 === 1));
          i++;
        } else {
          const empty = document.createElement("span");
          if (rowIdx % 2 === 1) empty.className = "move-row-stripe";
          moveListEl.appendChild(empty);
        }
      } else {
        const empty = document.createElement("span");
        empty.className = `move-num${rowIdx % 2 === 1 ? " move-row-stripe" : ""}`;
        empty.textContent = "…";
        moveListEl.appendChild(empty);
        moveListEl.appendChild(buildMoveCell(m, rowIdx % 2 === 1));
        i++;
      }
      rowIdx++;
    }

    scrollActiveMoveIntoView();
  }

  function buildMoveCell(move, striped) {
    const btn = document.createElement("button");
    btn.type = "button";
    btn.className = `move-cell${striped ? " move-row-stripe" : ""}${
      move.ply === state.currentPly ? " active" : ""
    }`;
    btn.dataset.ply = String(move.ply);
    btn.setAttribute("role", "listitem");

    const sanEl = document.createElement("span");
    sanEl.textContent = move.san;
    btn.appendChild(sanEl);

    const cls = state.classifications[move.ply];
    if (cls) {
      const prevEv = state.evals[move.ply - 1] || null;
      const currEv = state.evals[move.ply] || null;
      const badge = document.createElement("span");
      badge.className = `move-badge-icon ${cls.key}`;
      badge.textContent = cls.symbol;
      const tip = L.formatTooltipLoss(cls, prevEv, currEv, move.color);
      badge.title = tip;
      badge.setAttribute("aria-label", tip);
      btn.appendChild(badge);
    }

    btn.addEventListener("click", () => goToPly(move.ply));
    return btn;
  }

  function scrollActiveMoveIntoView() {
    const active = moveListEl.querySelector(".move-cell.active");
    if (active) {
      active.scrollIntoView({ block: "nearest" });
    }
  }

  function renderSummary() {
    const counts = {
      w: { best: 0, good: 0, inaccuracy: 0, mistake: 0, blunder: 0 },
      b: { best: 0, good: 0, inaccuracy: 0, mistake: 0, blunder: 0 },
    };

    if (state.game) {
      for (const m of state.game.moves) {
        const cls = state.classifications[m.ply];
        if (cls && counts[m.color][cls.key] !== undefined) {
          counts[m.color][cls.key]++;
        }
      }
    }

    const keys = ["best", "good", "inaccuracy", "mistake", "blunder"];
    for (const side of ["w", "b"]) {
      for (const k of keys) {
        const el = document.getElementById(`sum-${side}-${k}`);
        if (el) el.textContent = String(counts[side][k]);
      }
    }

    const renderBar = (el, sideCounts) => {
      el.textContent = "";
      const total = keys.reduce((acc, k) => acc + sideCounts[k], 0);
      if (total === 0) return;
      for (const k of keys) {
        if (sideCounts[k] === 0) continue;
        const pct = (sideCounts[k] / total) * 100;
        const seg = document.createElement("div");
        seg.className = `stacked-seg ${k}`;
        seg.style.width = `${pct}%`;
        seg.title = `${CLASS_META[k].label}: ${sideCounts[k]}`;
        if (pct >= 11) {
          seg.textContent = String(sideCounts[k]);
        }
        el.appendChild(seg);
      }
    };

    renderBar(summaryBarWEl, counts.w);
    renderBar(summaryBarBEl, counts.b);

    const acc = state.game
      ? L.computeEstimatedAccuracy(state.game.moves, state.classifications)
      : { w: null, b: null };
    if (accWEl) accWEl.textContent = L.formatAccuracy(acc.w);
    if (accBEl) accBEl.textContent = L.formatAccuracy(acc.b);

    const classifiedTotal =
      keys.reduce((accSum, k) => accSum + counts.w[k] + counts.b[k], 0);
    summaryMetaEl.textContent = state.game
      ? `${classifiedTotal} / ${state.game.totalPlies} classified`
      : "White vs Black";
    renderCriticalButtons();
  }

  let currentPreviewLines = { primary: null, alt: null, watch: null };

  function renderPvPanel() {
    currentPreviewLines = { primary: null, alt: null, watch: null };
    if (!state.game) {
      pvBadgeEl.className = "pv-badge hidden";
      pvHeadlineEl.textContent = "Select a move or start a review";
      pvDepthEl.textContent = "";
      pvLineEl.textContent = "—";
      btnWatchLineEl.classList.add("hidden");
      explainBoxEl.classList.add("hidden");
      moveCommentEl.classList.add("hidden");
      renderPreviewBar();
      return;
    }

    const ply = state.currentPly;
    const move = getMoveForPly(ply);
    const curEv = state.evals[ply];
    const prevEv = ply > 0 ? state.evals[ply - 1] : null;
    const cls = ply > 0 ? state.classifications[ply] : null;
    const exp = curEv && curEv.explanation ? curEv.explanation : null;

    if (move && move.comment) {
      moveCommentEl.textContent = move.comment;
      moveCommentEl.classList.remove("hidden");
    } else {
      moveCommentEl.classList.add("hidden");
    }

    if (cls) {
      pvBadgeEl.className = `pv-badge ${cls.key}`;
      pvBadgeEl.textContent = `${cls.symbol} ${cls.label}`;
    } else {
      pvBadgeEl.className = "pv-badge hidden";
    }

    // Plain-English "Why?" explanation box
    if (exp && exp.headline) {
      explainBoxEl.classList.remove("hidden");
      explainHeadlineEl.textContent = exp.headline;
      if (exp.bestReason) {
        explainBestEl.textContent = `Better: ${exp.bestReason}`;
        explainBestEl.classList.remove("hidden");
      } else {
        explainBestEl.classList.add("hidden");
      }

      const punishLine = exp.punishmentLine || null;
      const bestLine = exp.bestLine || null;
      const canRetry = Boolean(
        cls && (cls.key === "mistake" || cls.key === "blunder") && prevEv && prevEv.bestMoveUci
      );
      if (btnTryBestEl) {
        btnTryBestEl.classList.toggle("hidden", !canRetry);
      }
      if (punishLine) {
        currentPreviewLines.primary = punishLine;
        currentPreviewLines.alt = bestLine;
        btnPreviewLineEl.textContent = "Show line";
        btnPreviewAltEl.textContent = "Show best";
        btnPreviewAltEl.classList.toggle("hidden", !bestLine);
        explainActionsEl.classList.remove("hidden");
      } else if (bestLine || canRetry) {
        currentPreviewLines.primary = bestLine;
        currentPreviewLines.alt = null;
        btnPreviewLineEl.textContent = "Show best line";
        btnPreviewLineEl.classList.toggle("hidden", !bestLine);
        btnPreviewAltEl.classList.add("hidden");
        explainActionsEl.classList.remove("hidden");
      } else {
        btnPreviewLineEl.classList.remove("hidden");
        explainActionsEl.classList.add("hidden");
      }
    } else {
      if (btnTryBestEl) btnTryBestEl.classList.add("hidden");
      explainBoxEl.classList.add("hidden");
    }

    renderPreviewBar();

    const evalSideTxt = curEv ? formatEvalWithSide(curEv) : "";
    const isError = cls && (cls.key === "inaccuracy" || cls.key === "mistake" || cls.key === "blunder");
    if (isError && prevEv && prevEv.bestMoveSan) {
      const lossStr = L.formatLossDisplay(cls, prevEv, curEv, move.color);
      const lossTxt = lossStr ? ` (${lossStr})` : "";
      pvHeadlineEl.textContent = `Played ${move.san}${lossTxt} · ${evalSideTxt} · Best: ${prevEv.bestMoveSan}`;
      pvDepthEl.textContent = prevEv.depth ? `d${prevEv.depth}` : "";
      pvLineEl.textContent = `Best line: ${prevEv.pvSan && prevEv.pvSan.length ? prevEv.pvSan.join(" ") : prevEv.bestMoveSan}`;
      if (prevEv.pvUci && prevEv.pvUci.length > 0 && ply > 0) {
        currentPreviewLines.watch = {
          label: "Watching best line",
          baseFen: getFenForPly(ply - 1),
          uci: prevEv.pvUci,
          san: prevEv.pvSan && prevEv.pvSan.length ? prevEv.pvSan : prevEv.pvUci,
        };
        btnWatchLineEl.classList.remove("hidden");
      } else {
        btnWatchLineEl.classList.add("hidden");
      }
      return;
    }

    if (curEv) {
      if (curEv.terminal === "checkmate") {
        pvHeadlineEl.textContent = `Checkmate (${curEv.winner === "w" ? "White wins" : "Black wins"})`;
        pvDepthEl.textContent = "";
        pvLineEl.textContent = "Game over";
        btnWatchLineEl.classList.add("hidden");
        return;
      }
      if (curEv.terminal === "stalemate" || curEv.terminal === "insufficient") {
        pvHeadlineEl.textContent = curEv.terminal === "stalemate" ? "Stalemate (Draw)" : "Insufficient material (Draw)";
        pvDepthEl.textContent = "";
        pvLineEl.textContent = "Game over";
        btnWatchLineEl.classList.add("hidden");
        return;
      }
      const prefix = move
        ? `${move.san} · ${evalSideTxt}`
        : `Start position · ${evalSideTxt}`;
      pvHeadlineEl.textContent = prefix;
      pvDepthEl.textContent = curEv.depth
        ? `d${curEv.depth}${curEv.nps ? ` · ${Math.round(curEv.nps / 1000)}k nps` : ""}`
        : "";
      const pv = curEv.pvSan && curEv.pvSan.length ? curEv.pvSan.join(" ") : curEv.bestMoveSan || "—";
      pvLineEl.textContent = `Best line: ${pv}`;
      if (curEv.pvUci && curEv.pvUci.length > 0) {
        currentPreviewLines.watch = {
          label: "Watching best line",
          baseFen: getFenForPly(ply),
          uci: curEv.pvUci,
          san: curEv.pvSan && curEv.pvSan.length ? curEv.pvSan : curEv.pvUci,
        };
        btnWatchLineEl.classList.remove("hidden");
      } else {
        btnWatchLineEl.classList.add("hidden");
      }
      return;
    }

    pvHeadlineEl.textContent = move ? `Analyzing ${move.san}…` : "Analyzing position…";
    pvDepthEl.textContent = "";
    pvLineEl.textContent = "—";
    btnWatchLineEl.classList.add("hidden");
  }

  function renderEvalGraph() {
    evalGraphEl.textContent = "";
    const ns = "http://www.w3.org/2000/svg";
    const rect = evalGraphEl.getBoundingClientRect();
    const W = rect.width > 40 ? Math.round(rect.width) : 600;
    const H = rect.height > 20 ? Math.round(rect.height) : 98;
    evalGraphEl.setAttribute("viewBox", `0 0 ${W} ${H}`);
    const midY = H / 2;

    // Dark graph background matching UI
    const bgRect = document.createElementNS(ns, "rect");
    bgRect.setAttribute("x", "0");
    bgRect.setAttribute("y", "0");
    bgRect.setAttribute("width", String(W));
    bgRect.setAttribute("height", String(H));
    bgRect.setAttribute("fill", "var(--graph-bg)");
    evalGraphEl.appendChild(bgRect);

    // Faint zero line
    const midLine = document.createElementNS(ns, "line");
    midLine.setAttribute("x1", "0");
    midLine.setAttribute("y1", String(midY));
    midLine.setAttribute("x2", String(W));
    midLine.setAttribute("y2", String(midY));
    midLine.setAttribute("stroke", "var(--graph-zero)");
    midLine.setAttribute("stroke-width", "1");
    midLine.setAttribute("stroke-dasharray", "3 3");
    evalGraphEl.appendChild(midLine);

    if (!state.game) {
      graphMetaEl.textContent = "Load a PGN to see turning points";
      return;
    }

    const totalPlies = state.game.totalPlies;
    const pts = [];
    for (let ply = 0; ply <= totalPlies; ply++) {
      const ev = state.evals[ply];
      if (!ev) continue;
      const pct = L.evalToGraphPercent(ev); // tanh-scaled 0..100 (100 = White winning)
      const x = totalPlies > 0 ? (ply / totalPlies) * W : W / 2;
      const y = H - (pct / 100) * H;
      pts.push({ ply, x, y, ev });
    }

    if (pts.length === 0) {
      graphMetaEl.textContent = "Waiting for evaluations…";
      return;
    }

    graphMetaEl.textContent = "Click or drag to jump";

    // Subtle filled advantage area anchored to the zero line (no bright white block)
    const areaCoords = [
      `${pts[0].x.toFixed(1)},${midY}`,
      ...pts.map((p) => `${p.x.toFixed(1)},${p.y.toFixed(1)}`),
      `${pts[pts.length - 1].x.toFixed(1)},${midY}`,
    ].join(" ");
    const area = document.createElementNS(ns, "polygon");
    area.setAttribute("points", areaCoords);
    area.setAttribute("fill", "var(--graph-fill-pos)");
    evalGraphEl.appendChild(area);

    // Crisp eval stroke
    const poly = document.createElementNS(ns, "polyline");
    poly.setAttribute(
      "points",
      pts.map((p) => `${p.x.toFixed(1)},${p.y.toFixed(1)}`).join(" ")
    );
    poly.setAttribute("fill", "none");
    poly.setAttribute("stroke", "var(--graph-line)");
    poly.setAttribute("stroke-width", "1.7");
    poly.setAttribute("stroke-linejoin", "round");
    evalGraphEl.appendChild(poly);

    // Mistake & blunder dots
    for (const p of pts) {
      const cls = state.classifications[p.ply];
      if (!cls || (cls.key !== "mistake" && cls.key !== "blunder")) continue;
      const dot = document.createElementNS(ns, "circle");
      dot.setAttribute("cx", p.x.toFixed(1));
      dot.setAttribute("cy", p.y.toFixed(1));
      dot.setAttribute("r", cls.key === "blunder" ? "3.8" : "2.9");
      dot.setAttribute("fill", cls.key === "blunder" ? "var(--cls-blunder)" : "var(--cls-mistake)");
      dot.setAttribute("stroke", "var(--surface)");
      dot.setAttribute("stroke-width", "1");
      evalGraphEl.appendChild(dot);
    }

    // Active ply vertical cursor
    const curX = totalPlies > 0 ? (state.currentPly / totalPlies) * W : W / 2;
    const cursor = document.createElementNS(ns, "line");
    cursor.setAttribute("x1", curX.toFixed(1));
    cursor.setAttribute("y1", "0");
    cursor.setAttribute("x2", curX.toFixed(1));
    cursor.setAttribute("y2", String(H));
    cursor.setAttribute("stroke", "var(--accent)");
    cursor.setAttribute("stroke-width", "2");
    evalGraphEl.appendChild(cursor);
  }

  function renderAll(prevFen) {
    renderBoard(prevFen);
    renderPlayers();
    renderEvalBar();
    renderNav();
    renderPvPanel();
    renderEvalGraph();
    // Update active state in move list without tearing down DOM on pure navigation
    const cells = moveListEl.querySelectorAll(".move-cell");
    for (const cell of cells) {
      cell.classList.toggle("active", Number(cell.dataset.ply) === state.currentPly);
    }
    scrollActiveMoveIntoView();
  }

  function goToPly(ply, opts) {
    if (!state.game) return;
    if (!opts || !opts.fromReplay) {
      stopReplay();
    }
    exitPreview(true);
    exitRetryMode(true);
    const clamped = Math.max(0, Math.min(state.game.totalPlies, ply));
    if (clamped === state.currentPly) {
      renderAll(null);
      return;
    }
    const prevFen = getFenForPly(state.currentPly);
    state.currentPly = clamped;
    renderAll(prevFen);
    if (clamped > 0 && (!opts || !opts.silent)) {
      playMoveSound(getMoveForPly(clamped), state.classifications[clamped]);
    }
  }

  // --- SSE Review Control ---
  function closeEventSource() {
    if (state.eventSource) {
      state.eventSource.close();
      state.eventSource = null;
    }
  }

  function updateProgressUI(statusText) {
    btnCancelReviewEl.disabled = !state.analyzing;
    if (statusText !== undefined) {
      reviewStatusTextEl.textContent = statusText;
    }
    if (state.totalPositions > 0 && (state.analyzing || state.completedPositions > 0)) {
      progressWrapEl.classList.remove("hidden");
      const pct = Math.min(100, (state.completedPositions / state.totalPositions) * 100);
      progressFillEl.style.width = `${pct}%`;
    } else {
      progressWrapEl.classList.add("hidden");
    }
  }

  function setEnginePill(text, mode) {
    engineStatusEl.textContent = text;
    engineStatusEl.classList.toggle("is-busy", mode === "busy");
    engineStatusEl.classList.toggle("is-error", mode === "error");
  }

  function ingestEval(entry) {
    if (!entry || typeof entry.ply !== "number") return;
    state.evals[entry.ply] = entry;
    state.completedPositions = Object.keys(state.evals).length;
    recomputeClassificationForPly(entry.ply);

    renderMoveList();
    renderSummary();
    renderEvalGraph();
    if (entry.ply === state.currentPly || entry.ply === state.currentPly - 1) {
      renderEvalBar();
      renderPvPanel();
      renderArrow();
      renderSquareBadge(0);
    }
  }

  async function startReview() {
    const rawPgn = pgnInputEl.value.trim();
    importErrorEl.textContent = "";
    if (!rawPgn) {
      importErrorEl.textContent = "Please paste a PGN or upload a .pgn file first.";
      return;
    }

    closeEventSource();
    const movetimeMs = Number(budgetSelectEl.value) || 400;

    btnStartReviewEl.disabled = true;
    reviewStatusTextEl.textContent = "Parsing PGN…";

    try {
      const resp = await fetch("/api/review/start", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ pgn: rawPgn, movetimeMs }),
      });
      const data = await resp.json();
      if (!resp.ok) {
        throw new Error(data.error || `Server error (${resp.status})`);
      }

      stopReplay();
      stopWatchLine();
      exitRetryMode(true);
      state.game = data.game;
      state.evals = {};
      state.classifications = {};
      state.preview = null;
      state.currentPly = 0;
      state.activeJobId = data.jobId;
      state.cached = Boolean(data.cached);
      state.totalPositions = data.game.positions.length;
      state.completedPositions = 0;
      setSkeletonLoading(!data.cached && data.status !== "done");
      setImportCollapsed(false);

      if (data.game.result && data.game.result !== "*") {
        gameResultBadgeEl.textContent = data.game.result;
        gameResultBadgeEl.classList.remove("hidden");
        if (reviewSummaryBadgeEl) {
          reviewSummaryBadgeEl.textContent = data.game.result;
          reviewSummaryBadgeEl.classList.remove("hidden");
        }
      } else {
        gameResultBadgeEl.classList.add("hidden");
        if (reviewSummaryBadgeEl) reviewSummaryBadgeEl.classList.add("hidden");
      }

      if (Array.isArray(data.evaluations)) {
        for (const ev of data.evaluations) {
          state.evals[ev.ply] = ev;
        }
        state.completedPositions = Object.keys(state.evals).length;
        for (let p = 1; p <= data.game.totalPlies; p++) {
          recomputeClassificationForPly(p);
        }
      }

      renderMoveList();
      renderSummary();
      renderAll(null);

      if (data.cached || data.status === "done") {
        state.analyzing = false;
        setSkeletonLoading(false);
        const w = (data.game.headers && data.game.headers.White) || "White";
        const b = (data.game.headers && data.game.headers.Black) || "Black";
        setImportCollapsed(true, `${w} vs ${b}`);
        updateProgressUI(`Cached (${state.totalPositions} pos)`);
        setEnginePill("Ready · Cached", "ok");
        return;
      }

      state.analyzing = true;
      updateProgressUI(`0 / ${state.totalPositions}`);
      setEnginePill("Analyzing…", "busy");
      subscribeToStream(data.jobId);
    } catch (err) {
      state.analyzing = false;
      importErrorEl.textContent = err.message || String(err);
      reviewStatusTextEl.textContent = "";
      updateProgressUI("");
      setEnginePill("Error", "error");
    } finally {
      btnStartReviewEl.disabled = false;
    }
  }

  function subscribeToStream(jobId) {
    closeEventSource();
    const es = new EventSource(`/api/review/stream?jobId=${encodeURIComponent(jobId)}`);
    state.eventSource = es;

    es.addEventListener("eval", (ev) => {
      if (state.activeJobId !== jobId) return;
      setSkeletonLoading(false);
      const entry = JSON.parse(ev.data);
      ingestEval(entry);
      updateProgressUI(`${state.completedPositions} / ${state.totalPositions}`);
    });

    es.addEventListener("done", (ev) => {
      if (state.activeJobId !== jobId) return;
      const payload = JSON.parse(ev.data);
      state.analyzing = false;
      setSkeletonLoading(false);
      closeEventSource();
      const secs = (payload.elapsedMs / 1000).toFixed(1);
      updateProgressUI(payload.cached ? "Cached" : `Done in ${secs}s`);
      setEnginePill("Ready", "ok");
      const w = (state.game && state.game.headers && state.game.headers.White) || "White";
      const b = (state.game && state.game.headers && state.game.headers.Black) || "Black";
      setImportCollapsed(true, `${w} vs ${b}`);
      renderMoveList();
      renderSummary();
      renderAll(null);
    });

    es.addEventListener("cancelled", () => {
      if (state.activeJobId !== jobId) return;
      state.analyzing = false;
      setSkeletonLoading(false);
      closeEventSource();
      updateProgressUI(`Cancelled (${state.completedPositions}/${state.totalPositions})`);
      setEnginePill("Ready", "ok");
    });

    es.addEventListener("error", (ev) => {
      if (state.activeJobId !== jobId) return;
      let msg = "Stream disconnected";
      try {
        if (ev.data) msg = JSON.parse(ev.data).message || msg;
      } catch {
        // Ignore parse failures on transport close
      }
      state.analyzing = false;
      setSkeletonLoading(false);
      closeEventSource();
      importErrorEl.textContent = msg;
      updateProgressUI("Stopped");
      setEnginePill("Error", "error");
    });
  }

  async function cancelReview() {
    const jobId = state.activeJobId;
    if (!jobId) return;
    closeEventSource();
    state.analyzing = false;
    btnCancelReviewEl.disabled = true;
    try {
      await fetch("/api/review/cancel", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ jobId }),
      });
    } catch {
      // Ignore network errors while cancelling
    }
    updateProgressUI(`Cancelled (${state.completedPositions}/${state.totalPositions})`);
    setEnginePill("Ready", "ok");
  }

  async function loadServerConfig() {
    try {
      const resp = await fetch("/api/config");
      if (!resp.ok) throw new Error(`HTTP ${resp.status}`);
      const cfg = await resp.json();

      if (Array.isArray(cfg.budgets) && cfg.budgets.length > 0) {
        budgetSelectEl.textContent = "";
        for (const b of cfg.budgets) {
          const opt = document.createElement("option");
          opt.value = String(b.movetimeMs);
          opt.textContent = `${b.label} · ${b.movetimeMs}ms`;
          if (Number(b.movetimeMs) === Number(cfg.defaultMovetimeMs)) {
            opt.selected = true;
          }
          budgetSelectEl.appendChild(opt);
        }
      }

      if (cfg.engineAvailable) {
        setEnginePill(cfg.engineName || "Engine Ready", "ok");
      } else {
        setEnginePill("Engine Unavailable", "error");
        importErrorEl.textContent = cfg.engineError || `Missing engine binary at ${cfg.enginePath}`;
      }
    } catch {
      setEnginePill("Server Offline", "error");
    }
  }

  // --- Event wiring ---
  btnStartReviewEl.addEventListener("click", startReview);
  btnCancelReviewEl.addEventListener("click", cancelReview);
  if (btnNewReviewEl) {
    btnNewReviewEl.addEventListener("click", () => {
      setImportCollapsed(false);
      pgnInputEl.focus();
    });
  }
  if (btnThemeEl) btnThemeEl.addEventListener("click", toggleTheme);
  if (boardThemeSelectEl) {
    boardThemeSelectEl.addEventListener("change", () => {
      const val = boardThemeSelectEl.value;
      if (val === "green" || val === "brown" || val === "blue") {
        state.boardTheme = val;
        savePref("chessreview_board_theme", val);
        applyPreferences();
      }
    });
  }
  if (btnMuteEl) btnMuteEl.addEventListener("click", toggleMute);
  if (btnShortcutsEl && shortcutsDialogEl) {
    btnShortcutsEl.addEventListener("click", () => {
      if (typeof shortcutsDialogEl.showModal === "function") shortcutsDialogEl.showModal();
    });
  }
  if (btnCloseShortcutsEl && shortcutsDialogEl) {
    btnCloseShortcutsEl.addEventListener("click", () => shortcutsDialogEl.close());
  }
  if (btnTryBestEl) btnTryBestEl.addEventListener("click", startRetryMode);
  if (btnCritPrevEl) btnCritPrevEl.addEventListener("click", () => jumpCritical(-1));
  if (btnCritNextEl) btnCritNextEl.addEventListener("click", () => jumpCritical(1));

  btnSampleEl.addEventListener("click", () => {
    pgnInputEl.value = SAMPLE_PGN;
    importErrorEl.textContent = "";
  });

  pgnFileEl.addEventListener("change", () => {
    const file = pgnFileEl.files && pgnFileEl.files[0];
    if (!file) return;
    const reader = new FileReader();
    reader.onload = () => {
      pgnInputEl.value = String(reader.result || "");
      importErrorEl.textContent = "";
      importDetailsEl.open = true;
    };
    reader.readAsText(file);
    pgnFileEl.value = "";
  });

  btnFlipEl.addEventListener("click", () => {
    state.flipped = !state.flipped;
    renderAll(null);
  });

  chkShowBadgeEl.addEventListener("change", () => {
    state.showBadge = Boolean(chkShowBadgeEl.checked);
    renderArrow();
    renderSquareBadge(0);
  });

  chkAlwaysArrowEl.addEventListener("change", () => {
    state.alwaysArrow = Boolean(chkAlwaysArrowEl.checked);
    renderArrow();
  });

  speedSelectEl.addEventListener("change", () => {
    const val = speedSelectEl.value;
    if (SPEED_PRESETS[val]) {
      state.playbackSpeed = val;
    }
  });

  btnPreviewLineEl.addEventListener("click", () => {
    if (currentPreviewLines.primary) startPreview(currentPreviewLines.primary, false);
  });
  btnPreviewAltEl.addEventListener("click", () => {
    if (currentPreviewLines.alt) startPreview(currentPreviewLines.alt, false);
  });
  btnWatchLineEl.addEventListener("click", () => {
    if (currentPreviewLines.watch) startWatchLine(currentPreviewLines.watch);
  });
  btnPvPrevEl.addEventListener("click", () => {
    stopWatchLine();
    stepPreview(-1);
  });
  btnPvNextEl.addEventListener("click", () => {
    stopWatchLine();
    stepPreview(1);
  });
  btnPvExitEl.addEventListener("click", () => exitPreview(false));

  btnFirstEl.addEventListener("click", () => goToPly(0));
  btnPrevEl.addEventListener("click", () => goToPly(state.currentPly - 1));
  btnPlayPauseEl.addEventListener("click", toggleReplay);
  btnNextEl.addEventListener("click", () => goToPly(state.currentPly + 1));
  btnLastEl.addEventListener("click", () => {
    if (state.game) goToPly(state.game.totalPlies);
  });

  document.addEventListener("keydown", (ev) => {
    const tag = (ev.target && ev.target.tagName) || "";
    if (tag === "TEXTAREA" || tag === "INPUT" || tag === "SELECT") return;
    if (ev.key === "Escape") {
      if (shortcutsDialogEl && shortcutsDialogEl.open) {
        shortcutsDialogEl.close();
        return;
      }
      if (state.retry) {
        ev.preventDefault();
        exitRetryMode(false);
        return;
      }
      if (state.preview) {
        ev.preventDefault();
        exitPreview(false);
        return;
      }
      return;
    }
    if (ev.key === "?") {
      if (shortcutsDialogEl && typeof shortcutsDialogEl.showModal === "function") {
        ev.preventDefault();
        if (shortcutsDialogEl.open) shortcutsDialogEl.close();
        else shortcutsDialogEl.showModal();
      }
      return;
    }
    if (ev.key === "f" || ev.key === "F") {
      ev.preventDefault();
      state.flipped = !state.flipped;
      renderAll(null);
      return;
    }
    if (ev.key === "a" || ev.key === "A") {
      ev.preventDefault();
      state.alwaysArrow = !state.alwaysArrow;
      chkAlwaysArrowEl.checked = state.alwaysArrow;
      renderArrow();
      return;
    }
    if (ev.key === "m" || ev.key === "M") {
      ev.preventDefault();
      toggleMute();
      return;
    }
    if (ev.code === "Space" || ev.key === " ") {
      if (state.game && state.game.totalPlies > 0) {
        ev.preventDefault();
        toggleReplay();
      }
      return;
    }
    if (state.preview) {
      if (ev.key === "ArrowLeft") {
        ev.preventDefault();
        stopWatchLine();
        stepPreview(-1);
        return;
      }
      if (ev.key === "ArrowRight") {
        ev.preventDefault();
        stopWatchLine();
        stepPreview(1);
        return;
      }
    }
    if (!state.game) return;
    if (ev.key === "ArrowLeft") {
      ev.preventDefault();
      goToPly(state.currentPly - 1);
    } else if (ev.key === "ArrowRight") {
      ev.preventDefault();
      goToPly(state.currentPly + 1);
    } else if (ev.key === "ArrowUp") {
      ev.preventDefault();
      jumpCritical(-1);
    } else if (ev.key === "ArrowDown") {
      ev.preventDefault();
      jumpCritical(1);
    } else if (ev.key === "Home") {
      ev.preventDefault();
      goToPly(0);
    } else if (ev.key === "End") {
      ev.preventDefault();
      goToPly(state.game.totalPlies);
    }
  });

  function plyFromGraphEvent(ev) {
    if (!state.game || state.game.totalPlies === 0) return 0;
    const rect = evalGraphEl.getBoundingClientRect();
    if (rect.width <= 0) return 0;
    const ratio = Math.max(0, Math.min(1, (ev.clientX - rect.left) / rect.width));
    return Math.round(ratio * state.game.totalPlies);
  }

  function updateGraphTooltip(ev) {
    if (!state.game || state.game.totalPlies === 0) {
      graphTooltipEl.classList.add("hidden");
      return;
    }
    const ply = plyFromGraphEvent(ev);
    const move = getMoveForPly(ply);
    const e = state.evals[ply];
    const label = move
      ? `${move.color === "w" ? move.moveNumber + "." : move.moveNumber + "..."} ${move.san}`
      : "Start";
    graphTooltipEl.textContent = `${label}  ${formatEvalText(e)}`;
    graphTooltipEl.classList.remove("hidden");
    const rect = evalGraphEl.getBoundingClientRect();
    const relX = ev.clientX - rect.left;
    const placeRight = relX < rect.width * 0.65;
    graphTooltipEl.style.left = placeRight ? `${Math.min(rect.width - 110, relX + 10)}px` : "auto";
    graphTooltipEl.style.right = placeRight ? "auto" : `${Math.max(8, rect.width - relX + 10)}px`;
  }

  evalGraphEl.addEventListener("pointerdown", (ev) => {
    if (!state.game) return;
    state.draggingGraph = true;
    try { evalGraphEl.setPointerCapture(ev.pointerId); } catch {}
    goToPly(plyFromGraphEvent(ev), { silent: true });
    updateGraphTooltip(ev);
  });

  evalGraphEl.addEventListener("pointermove", (ev) => {
    updateGraphTooltip(ev);
    if (state.draggingGraph && state.game) {
      goToPly(plyFromGraphEvent(ev), { silent: true });
    }
  });

  evalGraphEl.addEventListener("pointerup", () => { state.draggingGraph = false; });
  evalGraphEl.addEventListener("pointercancel", () => { state.draggingGraph = false; });
  evalGraphEl.addEventListener("pointerleave", () => {
    state.draggingGraph = false;
    graphTooltipEl.classList.add("hidden");
  });

  if (typeof ResizeObserver === "function") {
    const ro = new ResizeObserver(() => {
      if (state.game) renderEvalGraph();
    });
    ro.observe(evalGraphEl);
  }

  // Initial render
  loadPreferences();
  renderAll(null);
  loadServerConfig();
})();
