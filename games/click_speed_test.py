"""A five-second click speed test using Pygame."""

import pygame

WIDTH, HEIGHT = 390, 844
TEST_DURATION_MS = 5_000
BUTTON = pygame.Rect(35, 455, 320, 210)

BG = (17, 17, 24)
BUTTON_COLOR = (99, 102, 241)
BUTTON_DOWN = (79, 70, 229)
WHITE = (255, 255, 255)
MUTED = (190, 190, 205)


class ClickSpeedTest:
    def __init__(self):
        pygame.init()
        self.screen = pygame.display.set_mode((WIDTH, HEIGHT))
        pygame.display.set_caption("Click Speed Test")
        self.clock = pygame.time.Clock()
        self.title_font = pygame.font.Font(None, 52)
        self.large_font = pygame.font.Font(None, 104)
        self.button_font = pygame.font.Font(None, 56)
        self.body_font = pygame.font.Font(None, 34)
        self.small_font = pygame.font.Font(None, 28)
        self.state = "ready"
        self.started_at = 0
        self.clicks = 0
        self.holding = False

    def start_test(self):
        self.state = "running"
        self.started_at = pygame.time.get_ticks()
        self.clicks = 0
        self.holding = False

    def handle(self, event):
        if event.type == pygame.QUIT:
            return False
        if event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
            return False
        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            if not BUTTON.collidepoint(event.pos):
                return True
            if self.state == "ready" or self.state == "results":
                self.start_test()
            elif self.state == "running":
                elapsed = pygame.time.get_ticks() - self.started_at
                if elapsed < TEST_DURATION_MS:
                    self.clicks += 1
                    self.holding = True
        elif event.type == pygame.MOUSEBUTTONUP and event.button == 1:
            self.holding = False
        return True

    def update(self):
        if self.state == "running":
            elapsed = pygame.time.get_ticks() - self.started_at
            if elapsed >= TEST_DURATION_MS:
                self.state = "results"
                self.holding = False

    def draw_text(self, text, font, color, y):
        image = font.render(text, True, color)
        self.screen.blit(image, image.get_rect(center=(WIDTH // 2, y)))

    def draw(self):
        self.screen.fill(BG)
        self.draw_text("CLICK SPEED TEST", self.title_font, WHITE, 100)

        if self.state == "ready":
            self.draw_text("How many times can you click?", self.body_font, MUTED, 285)
            self.draw_text("5-second test", self.small_font, MUTED, 710)
            button_text = "START"
        elif self.state == "running":
            elapsed = pygame.time.get_ticks() - self.started_at
            seconds_left = max(0, (TEST_DURATION_MS - elapsed + 999) // 1000)
            self.draw_text(f"Time left: {seconds_left}", self.body_font, MUTED, 285)
            self.draw_text(f"Clicks: {self.clicks}", self.body_font, WHITE, 710)
            button_text = "CLICK!"
        else:
            cps = self.clicks / (TEST_DURATION_MS / 1000)
            self.draw_text(f"{cps:.2f}", self.large_font, WHITE, 255)
            self.draw_text("clicks per second", self.body_font, MUTED, 330)
            self.draw_text(f"Total clicks: {self.clicks}", self.body_font, WHITE, 395)
            button_text = "TRY AGAIN"

        color = BUTTON_DOWN if self.holding else BUTTON_COLOR
        pygame.draw.rect(self.screen, color, BUTTON, border_radius=36)
        label = self.button_font.render(button_text, True, WHITE)
        self.screen.blit(label, label.get_rect(center=BUTTON.center))
        pygame.display.flip()

    def tick(self):
        alive = True
        for event in pygame.event.get():
            alive = self.handle(event) and alive
        self.update()
        self.draw()
        self.clock.tick(60)
        return alive


def main():
    game = ClickSpeedTest()
    try:
        while game.tick():
            pass
    finally:
        pygame.quit()


if __name__ == "__main__":
    main()
