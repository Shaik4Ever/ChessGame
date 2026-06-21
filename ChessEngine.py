"""
ChessEngine.py
---------------
Core chess rules engine: board state, move generation, check/checkmate/
stalemate detection, castling, en passant and pawn promotion.

CHANGES MADE (see explanation message for full details):
  1. Fixed a critical bug where `self.whiteToMove = True,` was a 1-element
     TUPLE (note the trailing comma) instead of a boolean. This worked by
     accident (a non-empty tuple is truthy) but would break strict boolean
     checks and any AI code that needs a real bool to flip/restore.
  2. Added CastleRights tracking + castling move generation/execution/undo.
  3. Added en passant tracking + move generation/execution/undo.
  4. Added pawn-promotion choice support (engine still defaults to Queen if
     no choice is supplied, so old behaviour / old callers keep working).
  5. Added `Move.isCastleMove` / `Move.isEnpassantMove` flags; existing
     `Move.getChessNotation()` is unchanged for normal moves (keeps
     ChessGame.py's existing usage compatible).
"""

class CastleRights():
        """Tracks whether each side still has the right to castle on each wing."""
        def __init__(self, wks, wqs, bks, bqs):
                self.wks = wks  # white king-side
                self.wqs = wqs  # white queen-side
                self.bks = bks  # black king-side
                self.bqs = bqs  # black queen-side


class GameState:

        def __init__(self):
                self.board = [
                        ["bR", "bN", "bB", "bQ", "bK", "bB", "bN", "bR"],
                        ["bp", "bp", "bp", "bp", "bp", "bp", "bp", "bp"],
                        ["--", "--", "--", "--", "--", "--", "--", "--"],
                        ["--", "--", "--", "--", "--", "--", "--", "--"],
                        ["--", "--", "--", "--", "--", "--", "--", "--"],
                        ["--", "--", "--", "--", "--", "--", "--", "--"],
                        ["wp", "wp", "wp", "wp", "wp", "wp", "wp", "wp"],
                        ["wR", "wN", "wB", "wQ", "wK", "wB", "wN", "wR"]]
                self.moveFunctions = {'p': self.getPawnMoves, 'R': self.getRookMoves, 'N': self.getKnightMoves,
                                      'B': self.getBishopMoves, 'Q': self.getQueenMoves, 'K': self.getKingMoves}
                # BUGFIX: was "self.whiteToMove = True," (a tuple). Now a real bool.
                self.whiteToMove = True
                self.moveLog = []
                self.whiteKingLocation = (7, 4)
                self.blackKingLocation = (0, 4)
                self.checkMate = False
                self.staleMate = False
                self.inCheckFlag = False  # exposed for the UI to show a "Check" banner

                # --- En passant tracking ---
                self.enpassantPossible = ()  # square (row, col) where en-passant capture is currently legal
                self.enpassantPossibleLog = [self.enpassantPossible]

                # --- Castling rights tracking ---
                self.currentCastlingRight = CastleRights(True, True, True, True)
                self.castleRightsLog = [CastleRights(self.currentCastlingRight.wks, self.currentCastlingRight.wqs,
                                                       self.currentCastlingRight.bks, self.currentCastlingRight.bqs)]

        def makeMove(self, move):
                self.board[move.startRow][move.startCol] = "--"
                self.board[move.endRow][move.endCol] = move.pieceMoved
                self.moveLog.append(move)
                self.whiteToMove = not self.whiteToMove
                if move.pieceMoved == "wK":
                        self.whiteKingLocation = (move.endRow, move.endCol)
                elif move.pieceMoved == "bK":
                        self.blackKingLocation = (move.endRow, move.endCol)

                # Pawn promotion: default to Queen unless the caller specified a piece
                if move.isPawnPromotion:
                        promoteTo = move.promotionChoice if move.promotionChoice else "Q"
                        self.board[move.endRow][move.endCol] = move.pieceMoved[0] + promoteTo

                # En passant capture: remove the captured pawn (it is not on the end square)
                if move.isEnpassantMove:
                        self.board[move.startRow][move.endCol] = "--"

                # Update en-passant-possible square: only set right after a 2-square pawn push
                if move.pieceMoved[1] == 'p' and abs(move.startRow - move.endRow) == 2:
                        self.enpassantPossible = ((move.startRow + move.endRow) // 2, move.startCol)
                else:
                        self.enpassantPossible = ()
                self.enpassantPossibleLog.append(self.enpassantPossible)

                # Castling move: also move the rook
                if move.isCastleMove:
                        if move.endCol - move.startCol == 2:  # king-side
                                self.board[move.endRow][move.endCol - 1] = self.board[move.endRow][move.endCol + 1]
                                self.board[move.endRow][move.endCol + 1] = "--"
                        else:  # queen-side
                                self.board[move.endRow][move.endCol + 1] = self.board[move.endRow][move.endCol - 2]
                                self.board[move.endRow][move.endCol - 2] = "--"

                # Update castling rights whenever a king/rook moves, or a rook is captured
                self.updateCastleRights(move)
                self.castleRightsLog.append(CastleRights(self.currentCastlingRight.wks, self.currentCastlingRight.wqs,
                                                           self.currentCastlingRight.bks, self.currentCastlingRight.bqs))

        def undoMove(self):
                if len(self.moveLog) != 0:
                        move = self.moveLog.pop()
                        self.board[move.startRow][move.startCol] = move.pieceMoved
                        self.board[move.endRow][move.endCol] = move.pieceCaptured
                        self.whiteToMove = not self.whiteToMove
                        if move.pieceMoved == "wK":
                                self.whiteKingLocation = (move.startRow, move.startCol)
                        if move.pieceMoved == "bK":
                                self.blackKingLocation = (move.startRow, move.startCol)

                        # Undo en passant: restore the captured pawn
                        if move.isEnpassantMove:
                                self.board[move.endRow][move.endCol] = "--"
                                self.board[move.startRow][move.endCol] = move.pieceCaptured

                        # Restore en-passant-possible state
                        self.enpassantPossibleLog.pop()
                        self.enpassantPossible = self.enpassantPossibleLog[-1]

                        # Undo castling rights
                        self.castleRightsLog.pop()
                        rights = self.castleRightsLog[-1]
                        self.currentCastlingRight = CastleRights(rights.wks, rights.wqs, rights.bks, rights.bqs)

                        # Undo the rook move from castling
                        if move.isCastleMove:
                                if move.endCol - move.startCol == 2:  # king-side
                                        self.board[move.endRow][move.endCol + 1] = self.board[move.endRow][move.endCol - 1]
                                        self.board[move.endRow][move.endCol - 1] = "--"
                                else:  # queen-side
                                        self.board[move.endRow][move.endCol - 2] = self.board[move.endRow][move.endCol + 1]
                                        self.board[move.endRow][move.endCol + 1] = "--"

                        self.checkMate = False
                        self.staleMate = False

        def updateCastleRights(self, move):
                """Revoke castling rights when a king/rook moves or a rook is captured."""
                if move.pieceMoved == "wK":
                        self.currentCastlingRight.wks = False
                        self.currentCastlingRight.wqs = False
                elif move.pieceMoved == "bK":
                        self.currentCastlingRight.bks = False
                        self.currentCastlingRight.bqs = False
                elif move.pieceMoved == "wR":
                        if move.startRow == 7:
                                if move.startCol == 0:
                                        self.currentCastlingRight.wqs = False
                                elif move.startCol == 7:
                                        self.currentCastlingRight.wks = False
                elif move.pieceMoved == "bR":
                        if move.startRow == 0:
                                if move.startCol == 0:
                                        self.currentCastlingRight.bqs = False
                                elif move.startCol == 7:
                                        self.currentCastlingRight.bks = False

                # A captured rook also loses castling rights for its side
                if move.pieceCaptured == "wR":
                        if move.endRow == 7 and move.endCol == 0:
                                self.currentCastlingRight.wqs = False
                        elif move.endRow == 7 and move.endCol == 7:
                                self.currentCastlingRight.wks = False
                elif move.pieceCaptured == "bR":
                        if move.endRow == 0 and move.endCol == 0:
                                self.currentCastlingRight.bqs = False
                        elif move.endRow == 0 and move.endCol == 7:
                                self.currentCastlingRight.bks = False

        """
        All moves considering checks
        """
        def getValidMoves(self):
                tempEnpassantPossible = self.enpassantPossible
                tempCastleRights = CastleRights(self.currentCastlingRight.wks, self.currentCastlingRight.wqs,
                                                 self.currentCastlingRight.bks, self.currentCastlingRight.bqs)

                moves = self.getAllPossibleMoves()
                if self.whiteToMove:
                        self.getCastleMoves(self.whiteKingLocation[0], self.whiteKingLocation[1], moves)
                else:
                        self.getCastleMoves(self.blackKingLocation[0], self.blackKingLocation[1], moves)

                for i in range(len(moves)-1, -1, -1):
                        self.makeMove(moves[i])
                        self.whiteToMove = not self.whiteToMove
                        if self.inCheck():
                                moves.remove(moves[i])
                        self.whiteToMove = not self.whiteToMove
                        self.undoMove()

                self.inCheckFlag = self.inCheck()

                if len(moves) == 0:
                        if self.inCheckFlag:
                                self.checkMate = True
                        else:
                                self.staleMate = True
                else:
                        self.checkMate = False
                        self.staleMate = False

                self.enpassantPossible = tempEnpassantPossible
                self.currentCastlingRight = tempCastleRights

                return moves

        def inCheck(self):
                if self.whiteToMove:
                        return self.squareUnderAttack(self.whiteKingLocation[0], self.whiteKingLocation[1])
                else:
                        return self.squareUnderAttack(self.blackKingLocation[0], self.blackKingLocation[1])

        def squareUnderAttack(self, r, c):
                self.whiteToMove = not self.whiteToMove
                oppMoves = self.getAllPossibleMoves()
                self.whiteToMove  = not self.whiteToMove
                for move in oppMoves:
                        if move.endRow == r and move.endCol == c:
                                return True
                return False

        """
        All moves without considering checks
        """
        def getAllPossibleMoves(self):
                moves = []
                for r in range(len(self.board)):
                        for c in range(len(self.board[r])):
                                turn = self.board[r][c][0] # b or w based on turn
                                if(turn == 'w' and self.whiteToMove) or (turn == 'b' and not self.whiteToMove):
                                        piece = self.board[r][c][1]
                                        self.moveFunctions[piece](r,c, moves)
                return moves

        def getPawnMoves(self, r, c, moves):
                if self.whiteToMove:
                        if self.board[r-1][c] == "--":
                                moves.append(Move((r, c),(r-1, c), self.board))
                                if r == 6 and self.board[r-2][c] == "--":
                                        moves.append(Move((r, c),(r-2, c), self.board))
                        if c-1 >= 0:
                                if self.board[r-1][c-1][0] == 'b':
                                        moves.append(Move((r, c),(r-1, c-1), self.board))
                                elif (r-1, c-1) == self.enpassantPossible:
                                        moves.append(Move((r, c),(r-1, c-1), self.board, isEnpassantMove=True))
                        if c+1 <= 7:
                                if self.board[r-1][c+1][0] == 'b':
                                        moves.append(Move((r, c),(r-1, c+1), self.board))
                                elif (r-1, c+1) == self.enpassantPossible:
                                        moves.append(Move((r, c),(r-1, c+1), self.board, isEnpassantMove=True))

                else:
                        if self.board[r+1][c] == "--":
                                moves.append(Move((r, c),(r+1, c), self.board))
                                if r == 1 and self.board[r+2][c] == "--":
                                        moves.append(Move((r, c),(r+2, c), self.board))
                        if c-1 >= 0:
                                if self.board[r+1][c-1][0] == 'w':
                                        moves.append(Move((r, c),(r+1, c-1), self.board))
                                elif (r+1, c-1) == self.enpassantPossible:
                                        moves.append(Move((r, c),(r+1, c-1), self.board, isEnpassantMove=True))
                        if c+1 <= 7:
                                if self.board[r+1][c+1][0] == 'w':
                                        moves.append(Move((r, c),(r+1, c+1), self.board))
                                elif (r+1, c+1) == self.enpassantPossible:
                                        moves.append(Move((r, c),(r+1, c+1), self.board, isEnpassantMove=True))

        def getRookMoves(self, r, c, moves):
                directions = ((-1, 0), (0, -1), (1, 0), (0, 1))
                enemyColor = "b" if self.whiteToMove else "w"
                for d in directions:
                        for i in range(1, 8):
                                endRow = r + d[0] * i
                                endCol = c + d[1] * i
                                if 0 <= endRow < 8 and 0 <= endCol < 8:
                                        endPiece = self.board[endRow][endCol]
                                        if endPiece == "--":
                                                moves.append(Move((r,c), (endRow, endCol), self.board))
                                        elif endPiece[0] == enemyColor:
                                                moves.append(Move((r,c), (endRow, endCol), self.board))
                                                break
                                        else:
                                                break
                                else:
                                        break

        def getKnightMoves(self, r,c,moves):
                knightMoves = ((-2, -1), (-2, 1), (-1, -2), (-1, 2), (1, -2), (1, 2), (2, -1), (2,1))
                allyColor = "w" if self.whiteToMove else "b"
                for m in knightMoves:
                        endRow = r + m[0]
                        endCol = c + m[1]
                        if 0 <= endRow < 8 and 0 <= endCol < 8:
                                endPiece = self.board[endRow][endCol]
                                if endPiece[0] != allyColor:
                                        moves.append(Move((r,c), (endRow, endCol), self.board))

        def getBishopMoves(self, r,c,moves):
                directions = ((-1, -1), (-1, 1), (1, -1), (1, 1))
                enemyColor = "b" if self.whiteToMove else "w"
                for d in directions:
                        for i in range(1, 8):
                                endRow = r + d[0] * i
                                endCol = c + d[1] * i
                                if 0 <= endRow < 8 and 0 <= endCol < 8:
                                        endPiece = self.board[endRow][endCol]
                                        if endPiece == "--":
                                                moves.append(Move((r,c), (endRow, endCol), self.board))
                                        elif endPiece[0] == enemyColor:
                                                moves.append(Move((r,c), (endRow, endCol), self.board))
                                                break
                                        else:
                                                break
                                else:
                                        break

        def getQueenMoves(self, r,c,moves):
                self.getRookMoves(r, c, moves)
                self.getBishopMoves(r, c, moves)

        def getKingMoves(self, r,c,moves):
                kingMoves = ((-1, -1), (-1, 0), (-1, 1), (0, -1), (0, 1), (1, -1), (1, 0), (1,1) )
                allyColor = "w" if self.whiteToMove else "b"
                for i in range(8):
                        endRow = r + kingMoves[i][0]
                        endCol = c + kingMoves[i][1]
                        if 0 <= endRow < 8 and 0 <= endCol < 8:
                                endPiece = self.board[endRow][endCol]
                                if endPiece[0] != allyColor:
                                        moves.append(Move((r,c), (endRow, endCol), self.board))

        def getCastleMoves(self, r, c, moves):
                """Generate castling moves for the king at (r, c), if legal right now."""
                if self.squareUnderAttack(r, c):
                        return  # can't castle while in check
                if (self.whiteToMove and self.currentCastlingRight.wks) or \
                   (not self.whiteToMove and self.currentCastlingRight.bks):
                        self.getKingsideCastleMoves(r, c, moves)
                if (self.whiteToMove and self.currentCastlingRight.wqs) or \
                   (not self.whiteToMove and self.currentCastlingRight.bqs):
                        self.getQueensideCastleMoves(r, c, moves)

        def getKingsideCastleMoves(self, r, c, moves):
                if self.board[r][c+1] == "--" and self.board[r][c+2] == "--":
                        if not self.squareUnderAttack(r, c+1) and not self.squareUnderAttack(r, c+2):
                                moves.append(Move((r, c), (r, c+2), self.board, isCastleMove=True))

        def getQueensideCastleMoves(self, r, c, moves):
                if self.board[r][c-1] == "--" and self.board[r][c-2] == "--" and self.board[r][c-3] == "--":
                        if not self.squareUnderAttack(r, c-1) and not self.squareUnderAttack(r, c-2):
                                moves.append(Move((r, c), (r, c-2), self.board, isCastleMove=True))


class Move():

        ranksToRow = {"1": 7, "2": 6, "3": 5, "4": 4,
                      "5": 3, "6": 2, "7": 1, "8": 0}
        rowsToRanks = {v: k for k, v in ranksToRow.items()}
        filesToCols = {"a": 0, "b": 1, "c": 2, "d": 3,
                      "e": 4, "f": 5, "g": 6, "h": 7}
        colsToFiles = {v: k for k, v in filesToCols.items()}

        def __init__(self, startSq, endSq, board, isEnpassantMove=False, isCastleMove=False, promotionChoice=None):
                self.startRow = startSq[0]
                self.startCol = startSq[1]
                self.endRow = endSq[0]
                self.endCol = endSq[1]
                self.pieceMoved = board[self.startRow][self.startCol]
                self.pieceCaptured = board[self.endRow][self.endCol]
                self.isPawnPromotion = False
                if (self.pieceMoved == 'wp' and self.endRow == 0) or (self.pieceMoved == 'bp' and self.endRow == 7):
                        self.isPawnPromotion = True
                # Piece to promote to ("Q", "R", "B", or "N"); None = default to Queen
                self.promotionChoice = promotionChoice

                # En passant: the captured pawn is not on the end square, so record it explicitly
                self.isEnpassantMove = isEnpassantMove
                if self.isEnpassantMove:
                        self.pieceCaptured = "bp" if self.pieceMoved == "wp" else "wp"

                self.isCastleMove = isCastleMove

                self.isCapture = self.pieceCaptured != "--"

                self.moveID = self.startRow * 1000 + self.startCol * 100 + self.endRow * 10 + self.endCol

        def __eq__(self, other):
                if isinstance(other, Move):
                        return self.moveID  == other.moveID
                return False

        def __hash__(self):
                return hash(self.moveID)

        def getChessNotation(self):
                return self.getRankFile(self.startRow, self.startCol) + self.getRankFile(self.endRow, self.endCol)

        def getRankFile(self, r, c):
                return  self.colsToFiles[c] + self.rowsToRanks[r]
