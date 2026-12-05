"""Phone-sized tap counter. A click that starts and ends on the button adds 1."""

import pygame

WIDTH, HEIGHT = 390, 844
BUTTON = pygame.Rect(45, 292, 300, 260)

BG = (17, 17, 24)
BUTTON_COLOR = (99, 102, 241)
BUTTON_DOWN = (79, 70, 229)
WHITE = (255, 255, 255)


class TapGame:
    def __init__(self):
        pygame.init()
        self.screen = pygame.display.set_mode((WIDTH, HEIGHT))
        pygame.display.set_caption("Tap")
        self.clock = pygame.time.Clock()
        self.font = pygame.font.Font(None, 128)
        self.small = pygame.font.Font(None, 40)
        self.count = 0
        self.holding = False

    def handle(self, event):
        if event.type == pygame.QUIT:
            return False
        if event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
            return False
        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            self.holding = BUTTON.collidepoint(event.pos)
        elif event.type == pygame.MOUSEBUTTONUP and event.button == 1:
            if self.holding and BUTTON.collidepoint(event.pos):
                self.count += 1
            self.holding = False
        return True

    def draw(self):
        self.screen.fill(BG)
        color = BUTTON_DOWN if self.holding else BUTTON_COLOR
        pygame.draw.rect(self.screen, color, BUTTON, border_radius=40)
        title = self.small.render("TAP", True, WHITE)
        number = self.font.render(str(self.count), True, WHITE)
        cx, cy = BUTTON.center
        self.screen.blit(title, title.get_rect(center=(cx, cy - 46)))
        self.screen.blit(number, number.get_rect(center=(cx, cy + 28)))
        pygame.display.flip()

    def tick(self):
        alive = True
        for event in pygame.event.get():
            alive = self.handle(event) and alive
        self.draw()
        self.clock.tick(60)
        return alive


def main():
    game = TapGame()
    while game.tick():
        pass
    pygame.quit()


if __name__ == "__main__":
    main()
