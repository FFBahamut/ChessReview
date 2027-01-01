/* Dependency-free unit tests for ui_logic.js.
 * Runnable with macOS JavaScriptCore (`jsc`) or Node.js.
 */
(function () {
  "use strict";

  var isNode = typeof require === "function" && typeof module !== "undefined";
  var L;
  if (isNode) {
    L = require("../web/ui_logic.js");
  } else {
    load("web/ui_logic.js");
    L = globalThis.ChessReviewLogic;
  }

  var passed = 0;
  function assertEq(actual, expected, name) {
    if (actual !== expected) {
      throw new Error(name + ": expected " + JSON.stringify(expected) + ", got " + JSON.stringify(actual));
    }
    passed++;
  }

  function assertTrue(cond, name) {
    if (!cond) {
      throw new Error(name + ": assertion failed");
    }
    passed++;
  }

  // 1. Mate & centipawn display formatting (1 decimal, signed, never raw pseudo-cp)
  assertEq(L.formatEvalDisplay(null), "—", "null eval");
  assertEq(L.formatEvalDisplay({ evalCp: 0, mateIn: null }), "0.0", "zero cp");
  assertEq(L.formatEvalDisplay({ evalCp: -2, mateIn: null }), "0.0", "negative zero rounded");
  assertEq(L.formatEvalDisplay({ evalCp: 162, mateIn: null }), "+1.6", "positive cp");
  assertEq(L.formatEvalDisplay({ evalCp: -85, mateIn: null }), "-0.8", "negative cp");
  assertEq(L.formatEvalDisplay({ evalCp: null, mateIn: 7 }), "M7", "white mate 7");
  assertEq(L.formatEvalDisplay({ evalCp: null, mateIn: -7 }), "-M7", "black mate 7");
  assertEq(L.formatEvalDisplay({ evalCp: null, mateIn: 0, winner: "b", terminal: "checkmate" }), "0-1", "checkmate");
  assertEq(L.formatEvalDisplay({ evalCp: -9655, mateIn: null }), "-M", "pseudo-mate guard");

  assertEq(L.formatEvalWithSide({ evalCp: 160, mateIn: null }), "White +1.6", "side white cp");
  assertEq(L.formatEvalWithSide({ evalCp: -120, mateIn: null }), "Black -1.2", "side black cp");
  assertEq(L.formatEvalWithSide({ evalCp: null, mateIn: -3 }), "Black -M3", "side black mate");

  // 2. Mate-related loss strings (never "-96.55")
  assertEq(
    L.formatLossDisplay({ cpLoss: 9655, label: "Blunder" }, { mateIn: 7 }, { evalCp: 345, mateIn: null }, "w"),
    "Missed mate in 7",
    "white missed mate in 7"
  );
  assertEq(
    L.formatLossDisplay({ cpLoss: 9655, label: "Blunder" }, { evalCp: 50, mateIn: null }, { mateIn: -3 }, "w"),
    "Allowed mate in 3",
    "white allowed mate in 3"
  );
  assertEq(
    L.formatLossDisplay({ cpLoss: 9655, label: "Blunder" }, { mateIn: -7 }, { evalCp: -200, mateIn: null }, "b"),
    "Missed mate in 7",
    "black missed mate in 7"
  );
  assertEq(
    L.formatLossDisplay({ cpLoss: 146, label: "Mistake" }, { evalCp: 50 }, { evalCp: -96 }, "w"),
    "−1.5",
    "normal cp loss 1 decimal"
  );
  assertEq(
    L.formatLossDisplay({ cpLoss: 9655, label: "Blunder" }, { evalCp: 0 }, { evalCp: 0 }, "w"),
    "",
    "raw pseudo-cp suppressed"
  );
  assertTrue(
    L.formatTooltipLoss({ label: "Blunder", cpLoss: 9655, winLoss: 50 }, { mateIn: 7 }, { evalCp: 100 }, "w")
      .indexOf("Missed mate in 7") !== -1,
    "tooltip shows missed mate"
  );

  // 3. Eval graph tanh scaling
  assertEq(L.evalToGraphPercent({ evalCp: 0 }), 50, "graph 0 cp = 50%");
  assertTrue(L.evalToGraphPercent({ evalCp: 100 }) > 58 && L.evalToGraphPercent({ evalCp: 100 }) < 66, "graph +1 visible");
  assertTrue(L.evalToGraphPercent({ evalCp: -100 }) < 42 && L.evalToGraphPercent({ evalCp: -100 }) > 34, "graph -1 visible");
  assertEq(L.evalToGraphPercent({ mateIn: 4 }), 98, "graph +mate at top edge");
  assertEq(L.evalToGraphPercent({ mateIn: -4 }), 2, "graph -mate at bottom edge");
  assertEq(L.evalToGraphPercent({ terminal: "checkmate", winner: "b" }), 2, "graph checkmate edge");

  // 4. Estimated accuracy calculation & formatting
  assertEq(L.moveAccuracyFromCpLoss(0, true), 100, "best move 100%");
  assertTrue(L.moveAccuracyFromCpLoss(15, false) > 90, "15cp loss > 90%");
  assertTrue(L.moveAccuracyFromCpLoss(250, false) < 40, "250cp loss < 40%");
  var acc = L.computeEstimatedAccuracy(
    [
      { ply: 1, color: "w" },
      { ply: 2, color: "b" },
      { ply: 3, color: "w" },
    ],
    {
      1: { cpLoss: 0, matchedBest: true },
      2: { cpLoss: 9655, matchedBest: false },
      3: { cpLoss: 50, matchedBest: false },
    }
  );
  assertTrue(acc.w > 85 && acc.w < 95, "white accuracy sane");
  assertTrue(acc.b >= 0 && acc.b < 15, "black pseudo-cp capped cleanly");
  assertEq(L.formatAccuracy(84.2), "84.2%", "accuracy formatting");
  assertEq(L.formatAccuracy(null), "—", "null accuracy");

  // 5. Critical moment navigation
  var crits = L.getCriticalPlies(
    { 1: { key: "best" }, 2: { key: "mistake" }, 3: { key: "inaccuracy" }, 4: { key: "blunder" }, 5: { key: "good" } },
    5
  );
  assertEq(crits.join(","), "2,4", "critical plies");
  assertEq(L.nextCriticalPly(crits, 0), 2, "next from start");
  assertEq(L.nextCriticalPly(crits, 2), 4, "next from 2");
  assertEq(L.nextCriticalPly(crits, 4), null, "next from last");
  assertEq(L.prevCriticalPly(crits, 5), 4, "prev from 5");
  assertEq(L.prevCriticalPly(crits, 4), 2, "prev from 4");
  assertEq(L.prevCriticalPly(crits, 2), null, "prev from first");

  // 6. Retry-mode move checking
  assertEq(L.checkRetryMove("e2e4", "e2e4", "f2f3").status, "correct", "exact best move");
  assertEq(L.checkRetryMove("e7e8", "e7e8q", "a7a6").status, "correct", "promotion prefix accepted");
  assertEq(L.checkRetryMove("f2f3", "e2e4", "f2f3").status, "same-blunder", "replayed game blunder");
  assertEq(L.checkRetryMove("d2d3", "e2e4", "f2f3").status, "wrong", "other wrong move");

  (typeof print === "function" ? print : console.log)("UI_LOGIC_TESTS_PASSED: " + passed + " assertions");
})();
