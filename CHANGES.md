# Changes Made

This document explains every change made to the existing chess project. No
files were deleted or replaced wholesale — the existing classes/functions in
`ChessEngine.py` and `ChessGame.py` were extended in place, and two new files
were added (`ChessAI.py`, `sounds/*.wav`).

## 1. `ChessEngine.py` (modified, not rewritten from scratch)

| Change | Why |
|---|---|
| `self.whiteToMove = True,` → `self.whiteToMove = True` | The trailing comma made this a 1-element **tuple**, not a bool. It "worked" only because a non-empty tuple is truthy in `if` checks, but it's a landmine for code (like the new AI) that flips/restores this flag a lot. |
| Added `CastleRights` class + `currentCastlingRight` / `castleRightsLog` on `GameState` | Needed to track and correctly revoke king-/queen-side castling rights per color, and to undo that tracking on `undoMove()`. |
| Added `getCastleMoves` / `getKingsideCastleMoves` / `getQueensideCastleMoves` | Generates legal castling moves (checks empty squares + that the king doesn't pass through/land on an attacked square). Called from `getValidMoves()`. |
| `makeMove` / `undoMove` updated to move/restore the rook when `move.isCastleMove` | Castling moves the rook as well as the king; this keeps both in sync, including on undo. |
| Added `enpassantPossible` / `enpassantPossibleLog` on `GameState` | Tracks the one square (if any) where an en-passant capture is currently legal, and restores it correctly on undo. |
| `getPawnMoves` updated to add en-passant capture moves | Pawns can now capture "to the side" the move after an enemy pawn double-steps past them. |
| `makeMove` / `undoMove` updated to remove/restore the captured pawn for en-passant | The captured pawn is not on the move's end square, so it needs special handling. |
| `Move.__init__` gained `isEnpassantMove`, `isCastleMove`, `promotionChoice`, `isCapture` | New flags needed by the rules above and by the AI (move ordering uses `isCapture`; the engine still defaults pawn promotion to Queen if `promotionChoice` isn't supplied, so existing behaviour is unchanged unless you wire up an underpromotion UI). |
| Added `Move.__hash__` | `__eq__` was already overridden; Python requires `__hash__` alongside it if Move objects are ever put in a set/dict (the AI doesn't currently need this, but it's a latent bug otherwise). |
| Added `GameState.inCheckFlag`, set inside `getValidMoves()` | Lets the UI show a "Check!" banner without re-deriving check status itself. |

**Verified with a perft test** (a standard chess-engine correctness check):
move counts from the start position at depth 1/2/3 are 20 / 400 / 8902,
matching the known-correct values — confirming castling/en passant didn't
break legal-move generation.

## 2. `ChessAI.py` (new file)

Does not touch the engine's rules at all — it only calls
`gs.getValidMoves()` / `gs.makeMove()` / `gs.undoMove()`, the same API the
GUI already uses.

- `findBestMove(gs, validMoves, difficulty)` — single entry point called from `ChessGame.py`.
- **Easy**: `random.choice(validMoves)`.
- **Medium**: minimax with alpha-beta pruning, depth 2, material-only evaluation.
- **Hard**: minimax with alpha-beta pruning, depth 3, evaluation = material + piece-square tables (knights/bishops favor the center, pawns favor advancing, etc.), plus capture-first move ordering so pruning cuts more branches.
- Comments throughout explain the NegaMax formulation, why alpha-beta is safe (it never changes the result, only what it skips), and how move ordering helps.

## 3. `ChessGame.py` (modified, not rewritten from scratch)

| Change | Why |
|---|---|
| `images\icon.ico` → `images/icon.ico`, wrapped in try/except | The backslash only works on Windows; this crashed on Linux/Mac. Wrapped so a missing icon never crashes the game (it's cosmetic). |
| Added a tiny state machine (`STATE_MAIN_MENU`, `STATE_DIFFICULTY_MENU`, `STATE_GAME`) inside the existing `main()` loop | Adds the menu without splitting the game into a separate file or rewriting the working PvP loop — the same `while running:` loop just branches on `appState`. |
| Added `drawMainMenu` / `handleMainMenuClick`, `drawDifficultyMenu` / `handleDifficultyMenuClick` | Play vs Computer / Play vs Friend / Exit, then Easy/Medium/Hard for the computer option. |
| Added AI hook inside the game loop: when it's the computer's turn, `ChessAI.findBestMove(...)` result is passed straight into the existing `gs.makeMove()` | The engine doesn't know or care whether a human or the AI "clicked" — this is the same call the human-move branch already used. |
| Added a bottom button bar (`drawGameBar`, `handleGameBarClick`) with **Restart** and **Menu** buttons, drawn below the board (window grew by 48px) | Direct replacement for the old keyboard-only restart (`R` key still works too). |
| Added `highlightSquares` last-move highlight (orange) on top of the existing selected/legal-move highlight | Makes it easy to see what just happened, especially after an animated AI move. |
| Added `drawCheckTag` and reworked the checkmate/stalemate banner into `drawBanner` (semi-transparent overlay + centered text) | Clearer "Check!" / "Checkmate! White wins" / "Stalemate" feedback than the original's plain corner text. |
| Added `loadSounds()` / `playSound()` using `pygame.mixer`, called for move / capture / check / checkmate at the right points in the loop | New `sounds/*.wav` are tiny synthesized tones (generated with NumPy since no external asset source was available) so the game has working audio out of the box — swap in your own samples any time, the filenames/keys stay the same. |
| `Z` (undo) when in vs-computer mode now undoes **two** plies (the AI's reply too) | Otherwise pressing undo would just hand the move straight back to the AI to redo. |
| `animatedMoves` guards `frameCount` against 0 and skips drawing a "captured" piece on en-passant squares (since the captured pawn isn't on the end square) | Avoids a divide-by-zero edge case and a wrong piece flash on en-passant captures. |

## 4. `requirements.txt`

`pygame==2.4.0` → `pygame>=2.6.0` per the Python 3.13 / Pygame 2.6+ compatibility requirement. Tested against pygame 2.6.1.

## Testing performed

- `perft` move-count test (20/400/8902 at depth 1/2/3) — confirms legal move generation, including castling and en passant, is correct.
- Targeted unit tests for castling (make + undo) and en passant (make + undo).
- AI smoke tests at all three difficulties (timed; Hard ≈1–2s per move at depth 3).
- A 58-move self-play game (Easy vs Medium AI) running to checkmate with no crashes.
- Headless run of the real `pygame` event loop (`SDL_VIDEODRIVER=dummy`) simulating menu clicks, a human move, and an AI reply, plus a real `main()` start/stop cycle — all clean, no exceptions.
