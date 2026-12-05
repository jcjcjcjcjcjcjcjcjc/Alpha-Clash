"""Two-player chess on one screen, with legal moves enforced by python-chess."""

import pygame
import chess

WINDOW_WIDTH, WINDOW_HEIGHT = 900, 720
BOARD_LEFT, BOARD_TOP = 40, 64
SQUARE_SIZE = 75
BOARD_SIZE = SQUARE_SIZE * 8
BOARD_RECT = pygame.Rect(BOARD_LEFT, BOARD_TOP, BOARD_SIZE, BOARD_SIZE)

LIGHT_SQUARE = (238, 216, 181)
DARK_SQUARE = (119, 149, 86)
BACKGROUND = (30, 34, 39)
PANEL_TEXT = (238, 238, 238)
HIGHLIGHT = (246, 214, 70)
LAST_MOVE = (176, 202, 111)
TARGET = (48, 61, 43)
BUTTON_COLOR = (68, 89, 113)
BUTTON_HOVER = (84, 111, 139)
WHITE_PIECE = (248, 246, 232)
BLACK_PIECE = (37, 42, 48)

PROMOTION_TYPES = (
    (chess.QUEEN, "Queen"),
    (chess.ROOK, "Rook"),
    (chess.BISHOP, "Bishop"),
    (chess.KNIGHT, "Knight"),
)
PROMOTION_BUTTONS = {
    piece_type: pygame.Rect(690, 390 + index * 44, 170, 38)
    for index, (piece_type, _) in enumerate(PROMOTION_TYPES)
}
CLAIM_DRAW_BUTTON = pygame.Rect(680, 570, 180, 42)
NEW_GAME_BUTTON = pygame.Rect(680, 630, 180, 42)


class ChessGame:
    def __init__(self):
        pygame.init()
        self.screen = pygame.display.set_mode((WINDOW_WIDTH, WINDOW_HEIGHT))
        pygame.display.set_caption("Two-Player Chess")
        self.clock = pygame.time.Clock()
        self.title_font = pygame.font.Font(None, 36)
        self.piece_font = pygame.font.Font(None, 52)
        self.body_font = pygame.font.Font(None, 27)
        self.small_font = pygame.font.Font(None, 22)
        self.button_font = pygame.font.Font(None, 25)
        self.new_game()

    def new_game(self):
        self.board = chess.Board()
        self.selected_square = None
        self.legal_targets = set()
        self.pending_promotion = None
        self.last_move = None
        self.last_notation = "None"
        self.message = ""
        self.claimed_draw = False

    def game_over(self):
        return self.claimed_draw or self.board.is_game_over()

    def status_text(self):
        if self.claimed_draw:
            return "Draw claimed"
        if self.board.is_checkmate():
            winner = "Black" if self.board.turn == chess.WHITE else "White"
            return f"Checkmate. {winner} wins."
        if self.board.is_stalemate():
            return "Draw by stalemate"
        if self.board.is_insufficient_material():
            return "Draw: insufficient material"
        if self.board.is_seventyfive_moves() or self.board.is_fivefold_repetition():
            return "Draw by automatic rule"
        side = "White" if self.board.turn == chess.WHITE else "Black"
        return f"{side} to move" + (" - check" if self.board.is_check() else "")

    def clear_selection(self):
        self.selected_square = None
        self.legal_targets.clear()
        self.pending_promotion = None

    def select_square(self, square):
        piece = self.board.piece_at(square)
        if piece is None or piece.color != self.board.turn:
            self.clear_selection()
            side = "White" if self.board.turn == chess.WHITE else "Black"
            self.message = f"Select a {side} piece."
            return
        self.selected_square = square
        self.legal_targets = {
            move.to_square
            for move in self.board.legal_moves
            if move.from_square == square
        }
        self.message = ""

    def play_move(self, from_square, to_square, promotion=None):
        move = chess.Move(from_square, to_square, promotion=promotion)
        if move not in self.board.legal_moves:
            return False
        self.last_notation = self.board.san(move)
        self.board.push(move)
        self.last_move = move
        self.message = ""
        self.clear_selection()
        return True

    def handle_square_click(self, square):
        if self.game_over() or self.pending_promotion is not None:
            return

        if self.selected_square is None:
            self.select_square(square)
            return

        if square == self.selected_square:
            self.clear_selection()
            self.message = ""
            return

        matching_moves = [
            move
            for move in self.board.legal_moves
            if move.from_square == self.selected_square and move.to_square == square
        ]
        if any(move.promotion for move in matching_moves):
            self.pending_promotion = (self.selected_square, square)
            self.message = "Choose a promotion piece."
            return
        if matching_moves:
            self.play_move(self.selected_square, square)
            return

        piece = self.board.piece_at(square)
        if piece is not None and piece.color == self.board.turn:
            self.select_square(square)
        else:
            self.message = "That is not a legal move."

    def handle(self, event):
        if event.type == pygame.QUIT:
            return False
        if event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
            return False
        if event.type != pygame.MOUSEBUTTONDOWN or event.button != 1:
            return True

        if NEW_GAME_BUTTON.collidepoint(event.pos):
            self.new_game()
            return True
        if self.pending_promotion is not None:
            for piece_type, button in PROMOTION_BUTTONS.items():
                if button.collidepoint(event.pos):
                    from_square, to_square = self.pending_promotion
                    self.play_move(from_square, to_square, piece_type)
                    return True
        if CLAIM_DRAW_BUTTON.collidepoint(event.pos):
            if not self.game_over() and self.board.can_claim_draw():
                self.claimed_draw = True
                self.clear_selection()
            return True
        if BOARD_RECT.collidepoint(event.pos):
            file_index = (event.pos[0] - BOARD_LEFT) // SQUARE_SIZE
            row_index = (event.pos[1] - BOARD_TOP) // SQUARE_SIZE
            square = chess.square(file_index, 7 - row_index)
            self.handle_square_click(square)
        return True

    def draw_text(self, text, font, color, position):
        image = font.render(text, True, color)
        self.screen.blit(image, position)

    def draw_wrapped_text(self, text, font, color, x, y, max_width):
        line = ""
        for word in text.split():
            candidate = f"{line} {word}".strip()
            if font.size(candidate)[0] > max_width and line:
                self.draw_text(line, font, color, (x, y))
                y += font.get_linesize()
                line = word
            else:
                line = candidate
        if line:
            self.draw_text(line, font, color, (x, y))

    def draw_board(self):
        for rank in range(8):
            for file_index in range(8):
                square = chess.square(file_index, rank)
                screen_row = 7 - rank
                rect = pygame.Rect(
                    BOARD_LEFT + file_index * SQUARE_SIZE,
                    BOARD_TOP + screen_row * SQUARE_SIZE,
                    SQUARE_SIZE,
                    SQUARE_SIZE,
                )
                color = LIGHT_SQUARE if (file_index + rank) % 2 else DARK_SQUARE
                if self.last_move and square in (
                    self.last_move.from_square,
                    self.last_move.to_square,
                ):
                    color = LAST_MOVE
                pygame.draw.rect(self.screen, color, rect)

                if square == self.selected_square:
                    pygame.draw.rect(self.screen, HIGHLIGHT, rect, width=5)

                if square in self.legal_targets:
                    if self.board.piece_at(square):
                        pygame.draw.circle(
                            self.screen, TARGET, rect.center, SQUARE_SIZE // 2 - 5, 5
                        )
                    else:
                        pygame.draw.circle(self.screen, TARGET, rect.center, 9)

                piece = self.board.piece_at(square)
                if piece:
                    fill = WHITE_PIECE if piece.color == chess.WHITE else BLACK_PIECE
                    ink = BLACK_PIECE if piece.color == chess.WHITE else WHITE_PIECE
                    pygame.draw.circle(self.screen, fill, rect.center, 27)
                    pygame.draw.circle(self.screen, ink, rect.center, 27, 2)
                    letter = piece.symbol().upper()
                    image = self.piece_font.render(letter, True, ink)
                    self.screen.blit(image, image.get_rect(center=rect.center))

        for file_index in range(8):
            x = BOARD_LEFT + file_index * SQUARE_SIZE + SQUARE_SIZE // 2 - 5
            self.draw_text(
                chess.FILE_NAMES[file_index],
                self.small_font,
                PANEL_TEXT,
                (x, BOARD_TOP + BOARD_SIZE + 5),
            )
        for rank in range(8):
            y = BOARD_TOP + (7 - rank) * SQUARE_SIZE + 5
            self.draw_text(
                str(rank + 1),
                self.small_font,
                PANEL_TEXT,
                (BOARD_LEFT - 20, y),
            )

    def draw_button(self, rect, label, enabled=True):
        mouse_over = rect.collidepoint(pygame.mouse.get_pos())
        color = BUTTON_HOVER if mouse_over and enabled else BUTTON_COLOR
        if not enabled:
            color = (65, 68, 72)
        pygame.draw.rect(self.screen, color, rect, border_radius=6)
        image = self.button_font.render(label, True, PANEL_TEXT)
        self.screen.blit(image, image.get_rect(center=rect.center))

    def draw_panel(self):
        panel_x = 680
        self.draw_text("CHESS", self.title_font, PANEL_TEXT, (panel_x, 72))
        self.draw_wrapped_text(
            self.status_text(), self.body_font, PANEL_TEXT, panel_x, 130, 190
        )
        if self.message:
            self.draw_wrapped_text(
                self.message, self.small_font, HIGHLIGHT, panel_x, 205, 190
            )
        self.draw_text("Last move:", self.small_font, PANEL_TEXT, (panel_x, 285))
        self.draw_text(self.last_notation, self.body_font, PANEL_TEXT, (panel_x, 311))
        if self.pending_promotion is not None:
            self.draw_text("Promote to:", self.small_font, PANEL_TEXT, (panel_x, 365))
            for piece_type, label in PROMOTION_TYPES:
                self.draw_button(PROMOTION_BUTTONS[piece_type], label)
        else:
            self.draw_wrapped_text(
                "Click a piece, then a highlighted legal square.",
                self.small_font,
                PANEL_TEXT,
                panel_x,
                350,
                190,
            )

        can_claim = not self.game_over() and self.board.can_claim_draw()
        self.draw_button(CLAIM_DRAW_BUTTON, "Claim draw", can_claim)
        self.draw_button(NEW_GAME_BUTTON, "New game")

    def draw(self):
        self.screen.fill(BACKGROUND)
        self.draw_board()
        self.draw_panel()
        pygame.display.flip()

    def tick(self):
        for event in pygame.event.get():
            if not self.handle(event):
                return False
        self.draw()
        self.clock.tick(60)
        return True


def main():
    game = ChessGame()
    try:
        while game.tick():
            pass
    finally:
        pygame.quit()


if __name__ == "__main__":
    main()
