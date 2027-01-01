/* Pure, dependency-free display & interaction helpers for ChessReview.
 * Works both in the browser (window.ChessReviewLogic) and in standalone JS
 * test runners (JavaScriptCore / Node via globalThis or module.exports).
 */
(function (root) {
  "use strict";

  var PSEUDO_MATE_GUARD = 9000;

  function moverMateFromWhite(ev, color) {
    if (!ev) return null;
    if (ev.terminal === "checkmate") {
      return ev.winner === color ? 0.5 : -0.5;
    }
    if (ev.mateIn !== null && ev.mateIn !== undefined && ev.mateIn !== 0) {
      return color === "w" ? ev.mateIn : -ev.mateIn;
    }
    return null;
  }

  function formatSignedOneDecimal(cp) {
    var pawns = cp / 100;
    var fixed = pawns.toFixed(1);
    if (fixed === "-0.0" || fixed === "0.0") return "0.0";
    return pawns > 0 ? "+" + fixed : fixed;
  }

  /**
   * Format an evaluation from White's perspective for display everywhere:
   *  - Mate: "M7" / "-M7" (or "1-0" / "0-1" on terminal checkmate)
   *  - Centipawns: "+1.6", "-0.8", "0.0" (one decimal place, signed)
   * Never prints a raw pseudo-centipawn mate value.
   */
  function formatEvalDisplay(ev) {
    if (!ev) return "—";
    if (ev.terminal === "checkmate") {
      return ev.winner === "w" ? "1-0" : "0-1";
    }
    if (ev.mateIn !== null && ev.mateIn !== undefined) {
      var m = ev.mateIn;
      if (m === 0) return "#";
      return m > 0 ? "M" + Math.abs(m) : "-M" + Math.abs(m);
    }
    if (ev.evalCp !== null && ev.evalCp !== undefined) {
      if (Math.abs(ev.evalCp) >= PSEUDO_MATE_GUARD) {
        return ev.evalCp > 0 ? "M" : "-M";
      }
      return formatSignedOneDecimal(ev.evalCp);
    }
    return "0.0";
  }

  function formatEvalWithSide(ev) {
    var raw = formatEvalDisplay(ev);
    if (!ev || raw === "—") return "—";
    if (ev.terminal === "checkmate") {
      return ev.winner === "w" ? "White wins" : "Black wins";
    }
    if (ev.mateIn !== null && ev.mateIn !== undefined) {
      if (ev.mateIn === 0) return "Mate";
      return ev.mateIn > 0 ? "White " + raw : "Black " + raw;
    }
    if (ev.evalCp !== null && ev.evalCp !== undefined) {
      if (raw === "0.0") return "Equal 0.0";
      return ev.evalCp > 0 ? "White " + raw : "Black " + raw;
    }
    return raw;
  }

  /**
   * Human-readable loss string for coach line & tooltips.
   * Converts mate transitions into "Missed mate in N" / "Allowed mate in N"
   * instead of printing raw pseudo-centipawn numbers like "-96.55".
   */
  function formatLossDisplay(cls, prevEv, currEv, moveColor) {
    if (!cls) return "";
    var bMate = moverMateFromWhite(prevEv, moveColor);
    var aMate = moverMateFromWhite(currEv, moveColor);
    var hadWinMate = bMate !== null && bMate > 0;
    var hasWinMate = aMate !== null && aMate > 0;
    var wasGettingMated = bMate !== null && bMate < 0;
    var allowsMate = aMate !== null && aMate < 0;

    if (hadWinMate && !hasWinMate) {
      var missedN = Math.max(1, Math.round(bMate));
      return "Missed mate in " + missedN;
    }
    if (!wasGettingMated && allowsMate) {
      var allowedN = Math.max(1, Math.round(Math.abs(aMate)));
      return "Allowed mate in " + allowedN;
    }
    if (hadWinMate && hasWinMate && aMate > bMate) {
      return "Mate M" + Math.round(bMate) + " → M" + Math.round(aMate);
    }
    if (wasGettingMated && allowsMate) {
      return "Forced mate in " + Math.round(Math.abs(aMate));
    }
    if (cls.cpLoss > 0 && cls.cpLoss < PSEUDO_MATE_GUARD) {
      return "−" + (cls.cpLoss / 100).toFixed(1);
    }
    return "";
  }

  function formatTooltipLoss(cls, prevEv, currEv, moveColor) {
    if (!cls) return "";
    var lossStr = formatLossDisplay(cls, prevEv, currEv, moveColor);
    if (lossStr && (lossStr.indexOf("mate") !== -1 || lossStr.indexOf("Mate") !== -1)) {
      return cls.label + " — " + lossStr;
    }
    var parts = [];
    if (cls.winLoss !== undefined && cls.winLoss !== null && cls.winLoss > 0) {
      parts.push(cls.winLoss + "% win loss");
    }
    if (lossStr) {
      parts.push(lossStr + " eval");
    }
    return parts.length > 0 ? cls.label + " (" + parts.join(", ") + ")" : cls.label;
  }

  /**
   * Display-only tanh scaling for the Eval Graph (0..100, 100 = White winning).
   * Keeps early opening moves visibly distinct while pinning forced mates to the edge.
   */
  function evalToGraphPercent(ev) {
    if (!ev) return 50;
    if (ev.terminal === "checkmate") {
      return ev.winner === "w" ? 98 : 2;
    }
    if (ev.mateIn !== null && ev.mateIn !== undefined) {
      if (ev.mateIn === 0) return ev.winner === "w" ? 98 : 2;
      return ev.mateIn > 0 ? 98 : 2;
    }
    if (ev.evalCp !== null && ev.evalCp !== undefined) {
      if (Math.abs(ev.evalCp) >= PSEUDO_MATE_GUARD) {
        return ev.evalCp > 0 ? 98 : 2;
      }
      var scaled = Math.tanh(ev.evalCp / 400);
      return Math.max(4, Math.min(96, 50 + 46 * scaled));
    }
    return 50;
  }

  /**
   * Single-move estimated accuracy derived strictly from existing centipawn loss:
   *   accuracy = clamp(0, 100, 103.1668 * exp(-0.004354 * effectiveCpl) - 3.1669)
   * Mate pseudo-cp values (>= 9000) are capped to 600 cp so they do not skew
   * averages with artificial -10000 swings.
   */
  function moveAccuracyFromCpLoss(cpLoss, matchedBest) {
    if (matchedBest) return 100;
    var cpl = Math.max(0, Number(cpLoss) || 0);
    if (cpl >= PSEUDO_MATE_GUARD) cpl = 600;
    else cpl = Math.min(600, cpl);
    var acc = 103.1668 * Math.exp(-0.004354 * cpl) - 3.1669;
    return Math.max(0, Math.min(100, acc));
  }

  function computeEstimatedAccuracy(moves, classifications) {
    var sums = { w: 0, b: 0 };
    var counts = { w: 0, b: 0 };
    if (Array.isArray(moves) && classifications) {
      for (var i = 0; i < moves.length; i++) {
        var m = moves[i];
        var cls = classifications[m.ply];
        if (!cls || (m.color !== "w" && m.color !== "b")) continue;
        sums[m.color] += moveAccuracyFromCpLoss(cls.cpLoss, Boolean(cls.matchedBest));
        counts[m.color] += 1;
      }
    }
    return {
      w: counts.w > 0 ? Math.round((sums.w / counts.w) * 10) / 10 : null,
      b: counts.b > 0 ? Math.round((sums.b / counts.b) * 10) / 10 : null,
    };
  }

  function formatAccuracy(val) {
    if (val === null || val === undefined || isNaN(val)) return "—";
    return Number(val).toFixed(1) + "%";
  }

  function getCriticalPlies(classifications, totalPlies) {
    var out = [];
    if (!classifications || !totalPlies) return out;
    for (var ply = 1; ply <= totalPlies; ply++) {
      var cls = classifications[ply];
      if (cls && (cls.key === "mistake" || cls.key === "blunder")) {
        out.push(ply);
      }
    }
    return out;
  }

  function nextCriticalPly(criticalPlies, currentPly) {
    if (!Array.isArray(criticalPlies) || criticalPlies.length === 0) return null;
    for (var i = 0; i < criticalPlies.length; i++) {
      if (criticalPlies[i] > currentPly) return criticalPlies[i];
    }
    return null;
  }

  function prevCriticalPly(criticalPlies, currentPly) {
    if (!Array.isArray(criticalPlies) || criticalPlies.length === 0) return null;
    for (var i = criticalPlies.length - 1; i >= 0; i--) {
      if (criticalPlies[i] < currentPly) return criticalPlies[i];
    }
    return null;
  }

  function normalizeUci(uci) {
    return typeof uci === "string" ? uci.trim().toLowerCase() : "";
  }

  function checkRetryMove(playedUci, bestMoveUci, gameMoveUci) {
    var played = normalizeUci(playedUci);
    var best = normalizeUci(bestMoveUci);
    var orig = normalizeUci(gameMoveUci);
    if (!played || !best) {
      return { status: "wrong", correct: false };
    }
    // Strip promotion difference only if non-promotion move matches
    if (played === best || (played.length === 4 && best.length === 5 && best.slice(0, 4) === played)) {
      return { status: "correct", correct: true };
    }
    if (orig && played === orig) {
      return { status: "same-blunder", correct: false };
    }
    return { status: "wrong", correct: false };
  }

  var api = {
    PSEUDO_MATE_GUARD: PSEUDO_MATE_GUARD,
    formatEvalDisplay: formatEvalDisplay,
    formatEvalWithSide: formatEvalWithSide,
    formatLossDisplay: formatLossDisplay,
    formatTooltipLoss: formatTooltipLoss,
    evalToGraphPercent: evalToGraphPercent,
    moveAccuracyFromCpLoss: moveAccuracyFromCpLoss,
    computeEstimatedAccuracy: computeEstimatedAccuracy,
    formatAccuracy: formatAccuracy,
    getCriticalPlies: getCriticalPlies,
    nextCriticalPly: nextCriticalPly,
    prevCriticalPly: prevCriticalPly,
    checkRetryMove: checkRetryMove,
  };

  if (typeof module !== "undefined" && module.exports) {
    module.exports = api;
  }
  if (root) {
    root.ChessReviewLogic = api;
  }
})(typeof globalThis !== "undefined" ? globalThis : this);
