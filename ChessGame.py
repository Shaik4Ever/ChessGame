"""
ChessGame.py
-------------
Pygame front-end for the chess game.

CHANGES MADE vs the original PvP-only version (see explanation message for
full details). Summary:
  1. Fixed "images\\icon.ico" (Windows-only backslash) -> "images/icon.ico"
     so the game runs on Linux/Mac too.
  2. Added a main menu (Play vs Computer / Play vs Friend / Exit) and a
     difficulty sub-menu (Easy / Medium / Hard) using a simple state machine
     (`appState`) layered on top of the existing pygame loop - the
     PvP game loop logic itself (drawBoard/drawPieces/animatedMoves/etc.)
     is reused unchanged.
  3. Added AI integration: when it's the computer's turn, ChessAI.findBestMove
     is called and its move is fed into gs.makeMove(), exactly like a human
     click would be - the engine doesn't know or care who "clicked".
  4. UI: last-move highlight, "Check" banner, nicer Checkmate/Stalemate
     banners, and a Restart button + Back-to-menu button drawn at the
     bottom of the window.
  5. Sound effects (move/capture/check/checkmate) via pygame.mixer, loaded
     once at startup from the new sounds/ folder.
  6. Pawn-promotion now keeps using the engine's default-to-Queen behaviour
     for simplicity. The new engine also supports promotionChoice if you
     want to add an underpromotion prompt later (already plumbed through).
"""

import pygame as p
import ChessEngine
import ChessAI

BOARD_WIDTH = BOARD_HEIGHT = 512
MENU_BAR_HEIGHT = 48           # extra strip below the board for buttons
WIDTH = BOARD_WIDTH
HEIGHT = BOARD_HEIGHT + MENU_BAR_HEIGHT
DIMENSIONS = 8
SQ_SIZE = BOARD_HEIGHT // DIMENSIONS
MAX_FPS = 30
IMAGES = {}
SOUNDS = {}

# --- Application states (very small state machine) ------------------------
STATE_MAIN_MENU = "MAIN_MENU"
STATE_DIFFICULTY_MENU = "DIFFICULTY_MENU"
STATE_GAME = "GAME"


import os

def loadImages():
    pieces = ['wp', 'wR', 'wN', 'wB', 'wQ', 'wK',
              'bp', 'bR', 'bN', 'bB', 'bQ', 'bK']

    base_dir = os.path.dirname(os.path.abspath(__file__))

    for piece in pieces:
        image_path = os.path.join(base_dir, "images", piece + ".png")
        IMAGES[piece] = p.transform.scale(
            p.image.load(image_path),
            (SQ_SIZE, SQ_SIZE)
        )


def loadSounds():
    """Load sound effects once. If a file is missing, fail silently so the
    game still runs without sound rather than crashing."""
    soundFiles = {
        "move": "sounds/move.wav",
        "capture": "sounds/capture.wav",
        "check": "sounds/check.wav",
        "checkmate": "sounds/checkmate.wav",
    }
    for name, path in soundFiles.items():
        try:
            SOUNDS[name] = p.mixer.Sound(path)
        except Exception:
            SOUNDS[name] = None


def playSound(name):
    snd = SOUNDS.get(name)
    if snd is not None:
        snd.play()


def main():
    p.init()
    try:
        p.mixer.init()
    except Exception:
        pass  # no audio device available - game still works silently

    screen = p.display.set_mode((WIDTH, HEIGHT))
    p.display.set_caption("Chess Game")
    try:
        icon = p.image.load("images/icon.ico")
        p.display.set_icon(icon)
    except Exception:
        pass  # icon is cosmetic only; don't crash if it can't be loaded

    clock = p.time.Clock()
    loadImages()
    loadSounds()

    appState = STATE_MAIN_MENU
    gameMode = None          # "friend" or "computer"
    aiDifficulty = "medium"  # "easy" | "medium" | "hard"
    aiPlaysWhite = False     # human always plays first by default in vs-computer mode

    gs = None
    validMoves = None
    sqSelected = ()
    playerClicks = []
    moveMade = False
    animate = False
    gameOver = False

    running = True
    while running:
        for e in p.event.get():
            if e.type == p.QUIT:
                running = False

            elif appState == STATE_MAIN_MENU:
                if e.type == p.MOUSEBUTTONDOWN:
                    choice = handleMainMenuClick(e.pos)
                    if choice == "computer":
                        appState = STATE_DIFFICULTY_MENU
                    elif choice == "friend":
                        gameMode = "friend"
                        gs, validMoves, sqSelected, playerClicks, gameOver = newGame()
                        appState = STATE_GAME
                    elif choice == "exit":
                        running = False

            elif appState == STATE_DIFFICULTY_MENU:
                if e.type == p.MOUSEBUTTONDOWN:
                    choice = handleDifficultyMenuClick(e.pos)
                    if choice in ("easy", "medium", "hard"):
                        aiDifficulty = choice
                        gameMode = "computer"
                        gs, validMoves, sqSelected, playerClicks, gameOver = newGame()
                        appState = STATE_GAME
                    elif choice == "back":
                        appState = STATE_MAIN_MENU

            elif appState == STATE_GAME:
                humanTurn = (gameMode == "friend") or (gs.whiteToMove != aiPlaysWhite)

                if e.type == p.MOUSEBUTTONDOWN:
                    pos = e.pos
                    if pos[1] >= BOARD_HEIGHT:
                        # Click landed in the bottom button bar
                        action = handleGameBarClick(pos)
                        if action == "restart":
                            gs, validMoves, sqSelected, playerClicks, gameOver = newGame()
                        elif action == "menu":
                            appState = STATE_MAIN_MENU
                    elif not gameOver and humanTurn:
                        col = pos[0] // SQ_SIZE
                        row = pos[1] // SQ_SIZE
                        if sqSelected == (row, col):
                            sqSelected = ()
                            playerClicks = []
                        else:
                            sqSelected = (row, col)
                            playerClicks.append(sqSelected)
                        if len(playerClicks) == 1 and (gs.board[row][col] == "--"):
                            sqSelected = ()
                            playerClicks = []
                        if len(playerClicks) == 2:
                            move = ChessEngine.Move(playerClicks[0], playerClicks[1], gs.board)
                            moveMade = False
                            for i in range(len(validMoves)):
                                if move == validMoves[i]:
                                    gs.makeMove(validMoves[i])
                                    moveMade = True
                                    animate = True
                                    sqSelected = ()
                                    playerClicks = []
                            if not moveMade:
                                playerClicks = [sqSelected]

                elif e.type == p.KEYDOWN:
                    if e.key == p.K_z:
                        gs.undoMove()
                        if gameMode == "computer" and len(gs.moveLog) > 0:
                            gs.undoMove()  # undo the AI's reply too, so it's the human's turn again
                        moveMade = True
                        animate = False
                        gameOver = False
                    if e.key == p.K_r:
                        gs, validMoves, sqSelected, playerClicks, gameOver = newGame()
                        moveMade = False
                        animate = False
                    if e.key == p.K_ESCAPE:
                        appState = STATE_MAIN_MENU

        # --- Per-frame updates for the active game (not menus) -----------
        if appState == STATE_GAME:
            if moveMade:
                if animate:
                    animatedMoves(gs.moveLog[-1], screen, gs.board, clock)
                lastMove = gs.moveLog[-1] if gs.moveLog else None
                if lastMove is not None and lastMove.isCapture:
                    playSound("capture")
                elif lastMove is not None:
                    playSound("move")
                validMoves = gs.getValidMoves()
                moveMade = False
                animate = False
                if gs.checkMate:
                    playSound("checkmate")
                elif gs.inCheckFlag:
                    playSound("check")

            # AI's turn (vs-computer mode only)
            humanTurn = (gameMode == "friend") or (gs.whiteToMove != aiPlaysWhite)
            if gameMode == "computer" and not humanTurn and not gameOver:
                aiMove = ChessAI.findBestMove(gs, validMoves, difficulty=aiDifficulty)
                if aiMove is not None:
                    gs.makeMove(aiMove)
                    moveMade = True
                    animate = True

            drawGameState(screen, gs, validMoves, sqSelected)
            drawGameBar(screen, gameMode, aiDifficulty)

            if gs.checkMate:
                gameOver = True
                winner = 'Black' if gs.whiteToMove else 'White'
                drawBanner(screen, f'Checkmate! {winner} wins')
            elif gs.staleMate:
                gameOver = True
                drawBanner(screen, 'Stalemate - Draw')
            elif gs.inCheckFlag:
                drawCheckTag(screen)

        elif appState == STATE_MAIN_MENU:
            drawMainMenu(screen)
        elif appState == STATE_DIFFICULTY_MENU:
            drawDifficultyMenu(screen)

        clock.tick(MAX_FPS)
        p.display.flip()

    p.quit()


def newGame():
    gs = ChessEngine.GameState()
    validMoves = gs.getValidMoves()
    return gs, validMoves, (), [], False


# ============================================================================
# Menus
# ============================================================================
def _button(screen, rect, text, font, base_color=(70, 70, 70), text_color=(255, 255, 255)):
    p.draw.rect(screen, base_color, rect, border_radius=8)
    p.draw.rect(screen, (20, 20, 20), rect, width=2, border_radius=8)
    label = font.render(text, True, text_color)
    label_rect = label.get_rect(center=rect.center)
    screen.blit(label, label_rect)
    return rect


def _mainMenuButtons():
    btnW, btnH, gap = 280, 60, 24
    startY = HEIGHT // 2 - (btnH * 3 + gap * 2) // 2
    centerX = WIDTH // 2
    return {
        "computer": p.Rect(centerX - btnW // 2, startY, btnW, btnH),
        "friend": p.Rect(centerX - btnW // 2, startY + btnH + gap, btnW, btnH),
        "exit": p.Rect(centerX - btnW // 2, startY + 2 * (btnH + gap), btnW, btnH),
    }


def drawMainMenu(screen):
    screen.fill(p.Color(30, 30, 30))
    titleFont = p.font.SysFont("Helvetica", 48, True, False)
    btnFont = p.font.SysFont("Helvetica", 28, True, False)

    title = titleFont.render("Chess Game", True, p.Color("white"))
    screen.blit(title, title.get_rect(center=(WIDTH // 2, HEIGHT // 4)))

    buttons = _mainMenuButtons()
    _button(screen, buttons["computer"], "Play vs Computer", btnFont)
    _button(screen, buttons["friend"], "Play vs Friend", btnFont)
    _button(screen, buttons["exit"], "Exit", btnFont, base_color=(120, 40, 40))


def handleMainMenuClick(pos):
    buttons = _mainMenuButtons()
    for name, rect in buttons.items():
        if rect.collidepoint(pos):
            return name
    return None


def _difficultyMenuButtons():
    btnW, btnH, gap = 280, 60, 24
    startY = HEIGHT // 2 - (btnH * 4 + gap * 3) // 2
    centerX = WIDTH // 2
    return {
        "easy": p.Rect(centerX - btnW // 2, startY, btnW, btnH),
        "medium": p.Rect(centerX - btnW // 2, startY + btnH + gap, btnW, btnH),
        "hard": p.Rect(centerX - btnW // 2, startY + 2 * (btnH + gap), btnW, btnH),
        "back": p.Rect(centerX - btnW // 2, startY + 3 * (btnH + gap), btnW, btnH),
    }


def drawDifficultyMenu(screen):
    screen.fill(p.Color(30, 30, 30))
    titleFont = p.font.SysFont("Helvetica", 40, True, False)
    btnFont = p.font.SysFont("Helvetica", 28, True, False)

    title = titleFont.render("Choose Difficulty", True, p.Color("white"))
    screen.blit(title, title.get_rect(center=(WIDTH // 2, HEIGHT // 4)))

    buttons = _difficultyMenuButtons()
    _button(screen, buttons["easy"], "Easy", btnFont, base_color=(60, 110, 60))
    _button(screen, buttons["medium"], "Medium", btnFont, base_color=(110, 100, 50))
    _button(screen, buttons["hard"], "Hard", btnFont, base_color=(120, 50, 50))
    _button(screen, buttons["back"], "Back", btnFont, base_color=(70, 70, 70))


def handleDifficultyMenuClick(pos):
    buttons = _difficultyMenuButtons()
    for name, rect in buttons.items():
        if rect.collidepoint(pos):
            return name
    return None


# ============================================================================
# In-game bottom bar (Restart / Back to menu) + banners
# ============================================================================
def _gameBarButtons():
    barY = BOARD_HEIGHT
    btnW, btnH, margin = 140, 36, 8
    return {
        "restart": p.Rect(margin, barY + (MENU_BAR_HEIGHT - btnH) // 2, btnW, btnH),
        "menu": p.Rect(WIDTH - btnW - margin, barY + (MENU_BAR_HEIGHT - btnH) // 2, btnW, btnH),
    }


def drawGameBar(screen, gameMode, aiDifficulty):
    barRect = p.Rect(0, BOARD_HEIGHT, WIDTH, MENU_BAR_HEIGHT)
    p.draw.rect(screen, p.Color(40, 40, 40), barRect)

    font = p.font.SysFont("Helvetica", 18, True, False)
    buttons = _gameBarButtons()
    _button(screen, buttons["restart"], "Restart", font, base_color=(60, 110, 60))
    _button(screen, buttons["menu"], "Menu", font, base_color=(70, 70, 70))

    if gameMode == "computer":
        label = font.render(f"vs Computer ({aiDifficulty.capitalize()})", True, p.Color("white"))
    else:
        label = font.render("vs Friend", True, p.Color("white"))
    screen.blit(label, label.get_rect(center=(WIDTH // 2, BOARD_HEIGHT + MENU_BAR_HEIGHT // 2)))


def handleGameBarClick(pos):
    buttons = _gameBarButtons()
    for name, rect in buttons.items():
        if rect.collidepoint(pos):
            return name
    return None


def drawCheckTag(screen):
    font = p.font.SysFont("Helvetica", 22, True, False)
    tag = font.render("Check!", True, p.Color("red"))
    bg = p.Rect(8, 8, tag.get_width() + 12, tag.get_height() + 8)
    p.draw.rect(screen, p.Color(255, 255, 255), bg, border_radius=6)
    screen.blit(tag, (bg.x + 6, bg.y + 4))


def drawBanner(screen, text):
    font = p.font.SysFont("Helvetica", 34, True, False)
    overlay = p.Surface((BOARD_WIDTH, BOARD_HEIGHT))
    overlay.set_alpha(160)
    overlay.fill(p.Color("black"))
    screen.blit(overlay, (0, 0))

    textObject = font.render(text, True, p.Color('white'))
    textLocation = textObject.get_rect(center=(BOARD_WIDTH // 2, BOARD_HEIGHT // 2))
    screen.blit(textObject, textLocation)


# ============================================================================
# Board drawing (mostly unchanged from the original, plus highlights)
# ============================================================================
def highlightSquares(screen, gs, validMoves, sqSelected):
    # Highlight the previous move's start/end squares so it's easy to follow
    if len(gs.moveLog) > 0:
        lastMove = gs.moveLog[-1]
        s = p.Surface((SQ_SIZE, SQ_SIZE))
        s.set_alpha(90)
        s.fill(p.Color('orange'))
        screen.blit(s, (lastMove.startCol * SQ_SIZE, lastMove.startRow * SQ_SIZE))
        screen.blit(s, (lastMove.endCol * SQ_SIZE, lastMove.endRow * SQ_SIZE))

    if sqSelected != ():
        r, c = sqSelected
        if gs.board[r][c][0] == ('w' if gs.whiteToMove else 'b'):
            s = p.Surface((SQ_SIZE, SQ_SIZE))
            s.set_alpha(100)
            s.fill(p.Color('blue'))
            screen.blit(s, (c * SQ_SIZE, r * SQ_SIZE))
            s.fill(p.Color("yellow"))
            for moves in validMoves:
                if moves.startRow == r and moves.startCol == c:
                    screen.blit(s, (SQ_SIZE * moves.endCol, SQ_SIZE * moves.endRow))


def drawGameState(screen, gs, validMoves, sqSelected):
    drawBoard(screen)
    highlightSquares(screen, gs, validMoves, sqSelected)
    drawPieces(screen, gs.board)


def drawBoard(screen):
    global colors
    colors = [p.Color("white"), p.Color("grey")]
    for r in range(DIMENSIONS):
        for c in range(DIMENSIONS):
            color = colors[(r + c) % 2]
            p.draw.rect(screen, color, p.Rect(c * SQ_SIZE, r * SQ_SIZE, SQ_SIZE, SQ_SIZE))


def drawPieces(screen, board):
    for r in range(DIMENSIONS):
        for c in range(DIMENSIONS):
            piece = board[r][c]
            if piece != "--":
                screen.blit(IMAGES[piece], p.Rect(c * SQ_SIZE, r * SQ_SIZE, SQ_SIZE, SQ_SIZE))


def animatedMoves(move, screen, board, clock):
    global colors
    dR = move.endRow - move.startRow
    dC = move.endCol - move.startCol
    framesPerSquare = 5
    frameCount = (abs(dR) + abs(dC)) * framesPerSquare
    frameCount = max(frameCount, 1)
    for frame in range(frameCount + 1):
        r, c = (move.startRow + dR * frame / frameCount, move.startCol + dC * frame / frameCount)
        drawBoard(screen)
        drawPieces(screen, board)
        color = colors[(move.endRow + move.endCol) % 2]
        endSquare = p.Rect(move.endCol * SQ_SIZE, move.endRow * SQ_SIZE, SQ_SIZE, SQ_SIZE)
        p.draw.rect(screen, color, endSquare)
        if move.pieceCaptured != "--" and not move.isEnpassantMove:
            screen.blit(IMAGES[move.pieceCaptured], endSquare)

        screen.blit(IMAGES[move.pieceMoved], p.Rect(c * SQ_SIZE, r * SQ_SIZE, SQ_SIZE, SQ_SIZE))
        p.display.flip()
        clock.tick(60)


if __name__ == "__main__":
    main()
