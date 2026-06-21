"""
ChessAI.py
-----------
Computer opponent for the chess game. NEW FILE - does not modify
ChessEngine.py or ChessGame.py's existing rule logic. It only *reads* a
GameState and the list of legal Move objects (both produced by the
existing engine) and *returns one Move* for ChessGame.py to play with
gs.makeMove(move), exactly like a human click would.

Three difficulty levels:
    EASY   -> picks a uniformly random legal move.
    MEDIUM -> minimax search with alpha-beta pruning, depth 2.
    HARD   -> minimax search with alpha-beta pruning, depth 3, plus a more
              detailed evaluation function (piece-square tables) and simple
              move ordering (captures first) so pruning is more effective.

The search uses the SAME makeMove/undoMove API the GUI uses, so there is
zero duplication of chess rules - the AI can never disagree with what the
engine considers legal.
"""

import random

# --- Material values (in "pawns") ------------------------------------------
PIECE_VALUES = {"K": 0, "Q": 9, "R": 5, "B": 3, "N": 3, "p": 1}

CHECKMATE = 1000
STALEMATE = 0

# --- Piece-square tables (HARD mode only), oriented from White's view -----
KNIGHT_SCORES = [
    [0.0, 0.1, 0.2, 0.2, 0.2, 0.2, 0.1, 0.0],
    [0.1, 0.3, 0.5, 0.5, 0.5, 0.5, 0.3, 0.1],
    [0.2, 0.5, 0.6, 0.65, 0.65, 0.6, 0.5, 0.2],
    [0.2, 0.55, 0.65, 0.7, 0.7, 0.65, 0.55, 0.2],
    [0.2, 0.5, 0.65, 0.7, 0.7, 0.65, 0.5, 0.2],
    [0.2, 0.55, 0.6, 0.65, 0.65, 0.6, 0.55, 0.2],
    [0.1, 0.3, 0.5, 0.55, 0.55, 0.5, 0.3, 0.1],
    [0.0, 0.1, 0.2, 0.2, 0.2, 0.2, 0.1, 0.0]]

BISHOP_SCORES = [
    [0.0, 0.2, 0.2, 0.2, 0.2, 0.2, 0.2, 0.0],
    [0.2, 0.4, 0.4, 0.4, 0.4, 0.4, 0.4, 0.2],
    [0.2, 0.4, 0.5, 0.6, 0.6, 0.5, 0.4, 0.2],
    [0.2, 0.5, 0.5, 0.6, 0.6, 0.5, 0.5, 0.2],
    [0.2, 0.4, 0.6, 0.6, 0.6, 0.6, 0.4, 0.2],
    [0.2, 0.6, 0.6, 0.6, 0.6, 0.6, 0.6, 0.2],
    [0.2, 0.5, 0.4, 0.4, 0.4, 0.4, 0.5, 0.2],
    [0.0, 0.2, 0.2, 0.2, 0.2, 0.2, 0.2, 0.0]]

ROOK_SCORES = [
    [0.25, 0.25, 0.25, 0.25, 0.25, 0.25, 0.25, 0.25],
    [0.5, 0.5, 0.5, 0.5, 0.5, 0.5, 0.5, 0.5],
    [0.0, 0.0, 0.25, 0.25, 0.25, 0.25, 0.0, 0.0],
    [0.0, 0.0, 0.25, 0.25, 0.25, 0.25, 0.0, 0.0],
    [0.0, 0.0, 0.25, 0.25, 0.25, 0.25, 0.0, 0.0],
    [0.0, 0.0, 0.25, 0.25, 0.25, 0.25, 0.0, 0.0],
    [0.0, 0.0, 0.25, 0.25, 0.25, 0.25, 0.0, 0.0],
    [0.25, 0.25, 0.25, 0.5, 0.5, 0.25, 0.25, 0.25]]

QUEEN_SCORES = [
    [0.0, 0.2, 0.2, 0.3, 0.3, 0.2, 0.2, 0.0],
    [0.2, 0.4, 0.4, 0.4, 0.4, 0.4, 0.4, 0.2],
    [0.2, 0.4, 0.5, 0.5, 0.5, 0.5, 0.4, 0.2],
    [0.3, 0.4, 0.5, 0.5, 0.5, 0.5, 0.4, 0.3],
    [0.4, 0.4, 0.5, 0.5, 0.5, 0.5, 0.4, 0.4],
    [0.2, 0.5, 0.5, 0.5, 0.5, 0.5, 0.5, 0.2],
    [0.2, 0.4, 0.5, 0.4, 0.4, 0.4, 0.4, 0.2],
    [0.0, 0.2, 0.2, 0.3, 0.3, 0.2, 0.2, 0.0]]

PAWN_SCORES = [
    [0.8, 0.8, 0.8, 0.8, 0.8, 0.8, 0.8, 0.8],
    [0.7, 0.7, 0.7, 0.7, 0.7, 0.7, 0.7, 0.7],
    [0.3, 0.3, 0.4, 0.5, 0.5, 0.4, 0.3, 0.3],
    [0.25, 0.25, 0.3, 0.45, 0.45, 0.3, 0.25, 0.25],
    [0.2, 0.2, 0.2, 0.4, 0.4, 0.2, 0.2, 0.2],
    [0.25, 0.15, 0.1, 0.2, 0.2, 0.1, 0.15, 0.25],
    [0.25, 0.3, 0.3, 0.0, 0.0, 0.3, 0.3, 0.25],
    [0.2, 0.2, 0.2, 0.2, 0.2, 0.2, 0.2, 0.2]]

PIECE_POSITION_SCORES = {"N": KNIGHT_SCORES, "B": BISHOP_SCORES, "Q": QUEEN_SCORES,
                          "R": ROOK_SCORES, "p": PAWN_SCORES}


# ============================================================================
# Public entry point used by ChessGame.py
# ============================================================================
def findBestMove(gs, validMoves, difficulty="medium"):
    """
    Returns a Move for the AI to play (or None if there are no legal moves).

    gs         : ChessEngine.GameState  (current game state)
    validMoves : list[ChessEngine.Move] - legal moves for the side to move,
                 exactly what gs.getValidMoves() already returned to the GUI
    difficulty : "easy" | "medium" | "hard"
    """
    if not validMoves:
        return None

    if difficulty == "easy":
        return findRandomMove(validMoves)
    elif difficulty == "hard":
        return _AlphaBetaSearch(depth=3, useAdvancedEval=True).search(gs, validMoves)
    else:  # "medium" default
        return _AlphaBetaSearch(depth=2, useAdvancedEval=False).search(gs, validMoves)


def findRandomMove(validMoves):
    """EASY mode: a uniformly random legal move."""
    return random.choice(validMoves)


# ============================================================================
# Minimax with alpha-beta pruning (MEDIUM / HARD), NegaMax formulation
# ============================================================================
class _AlphaBetaSearch:
    """
    Small stateful helper so we don't need fragile module-level globals.
    One instance == one search call from the GUI.
    """
    def __init__(self, depth, useAdvancedEval):
        self.rootDepth = depth
        self.useAdvancedEval = useAdvancedEval
        self.bestMove = None

    def search(self, gs, validMoves):
        turnMultiplier = 1 if gs.whiteToMove else -1
        orderedMoves = self._orderMoves(validMoves)
        self._negaMax(gs, orderedMoves, self.rootDepth, -CHECKMATE * 10, CHECKMATE * 10, turnMultiplier)
        if self.bestMove is None:
            # Safety net: guarantees the AI always returns a legal move.
            self.bestMove = random.choice(validMoves)
        return self.bestMove

    @staticmethod
    def _orderMoves(moves):
        # Move ordering: try captures first so alpha-beta prunes more
        # branches. This never changes the final result, only the speed.
        return sorted(moves, key=lambda m: m.isCapture, reverse=True)

    def _negaMax(self, gs, validMoves, depth, alpha, beta, turnMultiplier):
        if depth == 0:
            return turnMultiplier * self._scoreBoard(gs)

        maxScore = -CHECKMATE * 10
        for move in validMoves:
            gs.makeMove(move)
            nextMoves = self._orderMoves(gs.getValidMoves())
            score = -self._negaMax(gs, nextMoves, depth - 1, -beta, -alpha, -turnMultiplier)
            gs.undoMove()

            if score > maxScore:
                maxScore = score
                if depth == self.rootDepth:
                    self.bestMove = move

            alpha = max(alpha, maxScore)
            if alpha >= beta:
                break  # alpha-beta cutoff: opponent already has a better option elsewhere

        return maxScore

    def _scoreBoard(self, gs):
        """
        Positive favors White, negative favors Black.
        MEDIUM uses plain material counting; HARD adds piece-square tables.
        """
        if gs.checkMate:
            return -CHECKMATE if gs.whiteToMove else CHECKMATE
        elif gs.staleMate:
            return STALEMATE

        score = 0
        for r in range(8):
            for c in range(8):
                square = gs.board[r][c]
                if square == "--":
                    continue
                color, piece = square[0], square[1]
                pieceValue = PIECE_VALUES[piece]

                positionalBonus = 0.0
                if self.useAdvancedEval and piece in PIECE_POSITION_SCORES:
                    table = PIECE_POSITION_SCORES[piece]
                    tableRow = r if color == "w" else 7 - r
                    positionalBonus = table[tableRow][c]

                pieceScore = pieceValue + positionalBonus
                score += pieceScore if color == "w" else -pieceScore

        return score
