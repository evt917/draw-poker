import random
import sys
from collections import Counter

import pygame

pygame.init()
pygame.display.set_caption("Draw Poker")
WIDTH, HEIGHT = 1400, 900
SCREEN = pygame.display.set_mode((WIDTH, HEIGHT))
CLOCK = pygame.time.Clock()
FONT_NAME = "Segoe UI"
FONT = pygame.font.SysFont(FONT_NAME, 20)
BOLD_FONT = pygame.font.SysFont(FONT_NAME, 20, bold=True)
BIG_FONT = pygame.font.SysFont(FONT_NAME, 32, bold=True)
TABLE_RECT = pygame.Rect(90, 80, WIDTH - 180, HEIGHT - 260)
CONTROLS_RECT = pygame.Rect(WIDTH // 2 - 420, HEIGHT - 140, 840, 120)
SUITS = ["♠", "♥", "♦", "♣"]
RANKS = ["2", "3", "4", "5", "6", "7", "8", "9", "T", "J", "Q", "K", "A"]
RANK_VALUES = {rank: value for value, rank in enumerate(RANKS, 2)}
HAND_NAMES = {
    0: "High Card", 1: "Pair", 2: "Two Pair", 3: "Three of a Kind",
    4: "Straight", 5: "Flush", 6: "Full House", 7: "Four of a Kind",
    8: "Straight Flush", 9: "Royal Flush",
}
PAYOUTS = {0: 0, 1: 1, 2: 2, 3: 3, 4: 4, 5: 6, 6: 9, 7: 25, 8: 50, 9: 250}
PAYTABLE_NAMES = {
    0: "No Win",
    1: "Jacks or Better", 2: "Two Pair", 3: "Three of a Kind",
    4: "Straight", 5: "Flush", 6: "Full House", 7: "Four of a Kind",
    8: "Straight Flush", 9: "Royal Flush",
}


def create_deck():
    return [(rank, suit) for suit in SUITS for rank in RANKS]


def evaluate_hand(cards):
    values = sorted((RANK_VALUES[rank] for rank, _ in cards), reverse=True)
    counts = Counter(values)
    groups = sorted(counts.items(), key=lambda item: (item[1], item[0]), reverse=True)
    flush = len({suit for _, suit in cards}) == 1
    unique = sorted(set(values))
    straight_high = None
    if len(unique) == 5:
        if unique == [2, 3, 4, 5, 14]:
            straight_high = 5
        elif unique[-1] - unique[0] == 4:
            straight_high = unique[-1]
    if flush and straight_high == 14:
        return (9, (14,))
    if flush and straight_high:
        return (8, (straight_high,))
    if groups[0][1] == 4:
        return (7, (groups[0][0], groups[1][0]))
    if groups[0][1] == 3 and groups[1][1] == 2:
        return (6, (groups[0][0], groups[1][0]))
    if flush:
        return (5, tuple(values))
    if straight_high:
        return (4, (straight_high,))
    if groups[0][1] == 3:
        triple = groups[0][0]
        return (3, (triple,) + tuple(value for value in values if value != triple))
    if groups[0][1] == 2 and groups[1][1] == 2:
        pairs = sorted((groups[0][0], groups[1][0]), reverse=True)
        kicker = next(value for value in values if value not in pairs)
        return (2, tuple(pairs) + (kicker,))
    if groups[0][1] == 2:
        pair = groups[0][0]
        return (1, (pair,) + tuple(value for value in values if value != pair))
    return (0, tuple(values))


def hand_name(cards):
    score, values = evaluate_hand(cards)
    if score == 0 or (score == 1 and values[0] < RANK_VALUES["J"]):
        return "No Win"
    return HAND_NAMES[score]


def payout_for_hand(cards):
    score, values = evaluate_hand(cards)
    if score == 1 and values[0] < RANK_VALUES["J"]:
        return 0
    if score == 9:
        return 800
    return {7: 25, 8: 50}.get(score, PAYOUTS[score])


class Button:
    def __init__(self, rect, text):
        self.rect = pygame.Rect(rect)
        self.text = text

    def draw(self, surface):
        pygame.draw.rect(surface, (60, 60, 60), self.rect)
        pygame.draw.rect(surface, (200, 200, 200), self.rect, 2)
        label = FONT.render(self.text, True, (255, 255, 255))
        surface.blit(label, label.get_rect(center=self.rect.center))

    def clicked(self, position):
        return self.rect.collidepoint(position)


class TextInput:
    def __init__(self, rect, text="1"):
        self.rect = pygame.Rect(rect)
        self.text = text
        self.active = False

    def handle_event(self, event):
        if event.type == pygame.MOUSEBUTTONDOWN:
            self.active = self.rect.collidepoint(event.pos)
        elif event.type == pygame.KEYDOWN and self.active:
            if event.key == pygame.K_BACKSPACE:
                self.text = self.text[:-1]
            elif event.key == pygame.K_RETURN:
                self.active = False
            elif event.unicode.isdigit() and len(self.text) < 5:
                self.text += event.unicode

    def value(self):
        try:
            return int(self.text)
        except ValueError:
            return 0

    def is_integer(self):
        return self.text.isdigit() and self.value() >= 1

    def draw(self, surface):
        color = (255, 255, 255) if self.active else (180, 180, 180)
        pygame.draw.rect(surface, (30, 30, 30), self.rect)
        pygame.draw.rect(surface, color, self.rect, 2)
        surface.blit(FONT.render(self.text or "1", True, (255, 255, 255)), (self.rect.x + 8, self.rect.y + 7))


class FadingText:
    def __init__(self, text, duration=1400, color=(255, 150, 150)):
        self.text = text
        self.duration = duration
        self.color = color
        self.started = pygame.time.get_ticks()

    def draw(self, surface, position):
        elapsed = pygame.time.get_ticks() - self.started
        if elapsed >= self.duration:
            return False
        alpha = 255 - int(255 * elapsed / self.duration)
        label = FONT.render(self.text, True, self.color)
        label.set_alpha(alpha)
        surface.blit(label, label.get_rect(center=position))
        return True


class PokerGame:
    def __init__(self):
        self.coins = 200
        self.bet = 1
        self.cards = []
        self.holds = set()
        self.deck = []
        self.phase = "Bet"
        self.message = "Enter your bet to deal a hand."
        self.next_hand_time = None
        self.show_paytable = False
        self.fading_texts = []

    def start_hand(self, bet):
        self.bet = min(max(1, bet), self.coins)
        if self.coins < 1:
            self.message = "Out of coins."
            return
        self.coins -= self.bet
        self.deck = create_deck()
        random.shuffle(self.deck)
        self.cards = [self.deck.pop() for _ in range(5)]
        self.holds = set()
        self.phase = "Draw"
        self.message = "Select cards to hold, then draw."
        self.next_hand_time = None

    def draw_cards(self):
        if self.phase != "Draw":
            return
        for index in set(range(5)) - self.holds:
            self.cards[index] = self.deck.pop()
        score = evaluate_hand(self.cards)[0]
        payout = self.bet * payout_for_hand(self.cards)
        self.coins += payout
        self.phase = "Result"
        self.message = f"{hand_name(self.cards)}  pays {payout} coins"
        self.next_hand_time = pygame.time.get_ticks() + 4200

    def update(self):
        if self.phase == "Result" and pygame.time.get_ticks() >= self.next_hand_time:
            if self.coins < 1:
                self.phase = "Loss"
                self.message = "You ran out of coins."
            else:
                self.phase = "Bet"
                self.message = "Enter your bet to deal a hand."

    def keep_going(self):
        self.coins = 200
        self.bet = 1
        self.phase = "Bet"
        self.message = "Enter your bet to deal a hand."

    def add_fading_text(self, text):
        self.fading_texts.append(FadingText(text))

    def draw_card(self, surface, card, position, selected=False):
        x, y = position
        width, height = 116, 174
        rect = pygame.Rect(x, y, width, height)
        pygame.draw.rect(surface, (255, 220, 100) if selected else (255, 255, 255), rect)
        pygame.draw.rect(surface, (0, 0, 0), rect, 3)
        rank, suit = card
        color = (200, 0, 0) if suit in ["♥", "♦"] else (0, 0, 0)
        rank_font = pygame.font.SysFont(FONT_NAME, 34, bold=True)
        suit_font = pygame.font.SysFont(FONT_NAME, 54)
        surface.blit(rank_font.render(rank, True, color), (x + 12, y + 10))
        surface.blit(suit_font.render(suit, True, color), (x + 35, y + 55))

    def draw_paytable(self, surface):
        tab = pygame.Rect(WIDTH - 48, HEIGHT // 2 - 52, 48, 104)
        pygame.draw.rect(surface, (60, 60, 60), tab)
        pygame.draw.rect(surface, (220, 220, 220), tab, 2)
        tab_label = pygame.font.SysFont(FONT_NAME, 17, bold=True).render("PAY", True, (255, 255, 255))
        surface.blit(tab_label, tab_label.get_rect(center=(tab.centerx, tab.centery - 12)))
        tab_label = pygame.font.SysFont(FONT_NAME, 17, bold=True).render("TABLE", True, (255, 255, 255))
        surface.blit(tab_label, tab_label.get_rect(center=(tab.centerx, tab.centery + 12)))
        if not self.show_paytable:
            return
        panel = pygame.Rect(WIDTH - 285, HEIGHT // 2 - 230, 235, 460)
        pygame.draw.rect(surface, (0, 55, 0), panel)
        pygame.draw.rect(surface, (220, 220, 220), panel, 2)
        surface.blit(BOLD_FONT.render("PAYTABLE", True, (255, 255, 255)), (panel.x + 20, panel.y + 16))
        for index in range(9, -1, -1):
            payout = 800 if index == 9 else {7: 25, 8: 50}.get(index, PAYOUTS[index])
            label = f"{PAYTABLE_NAMES[index]}   x{payout}"
            surface.blit(FONT.render(label, True, (255, 255, 255)), (panel.x + 16, panel.y + 54 + (9 - index) * 38))

    def draw(self, surface):
        surface.fill((20, 80, 20))
        pygame.draw.rect(surface, (20, 80, 20), TABLE_RECT)
        info = pygame.Rect(10, 10, 350, 88)
        pygame.draw.rect(surface, (0, 90, 0), info)
        pygame.draw.rect(surface, (200, 200, 200), info, 2)
        surface.blit(BOLD_FONT.render(f"Coins: {self.coins}", True, (255, 255, 255)), (20, 20))
        surface.blit(FONT.render(f"Bet: {self.bet}    {self.phase}", True, (255, 255, 255)), (20, 54))
        message = BIG_FONT.render(self.message, True, (255, 255, 255))
        surface.blit(message, message.get_rect(center=(WIDTH // 2, TABLE_RECT.top + 90)))
        start_x = WIDTH // 2 - 290
        card_y = TABLE_RECT.centery - 95
        for index, card in enumerate(self.cards):
            self.draw_card(surface, card, (start_x + index * 145, card_y), index in self.holds)
        pygame.draw.rect(surface, (0, 90, 0), CONTROLS_RECT)
        pygame.draw.rect(surface, (200, 200, 200), CONTROLS_RECT, 2)
        self.draw_paytable(surface)
        self.fading_texts = [fading for fading in self.fading_texts
                             if fading.draw(surface, (WIDTH // 2, TABLE_RECT.bottom - 40))]

    def draw_loss_screen(self, surface, keep_button):
        surface.fill((20, 80, 20))
        title = BIG_FONT.render("Game Over", True, (255, 255, 255))
        surface.blit(title, title.get_rect(center=(WIDTH // 2, HEIGHT // 2 - 100)))
        subtitle = FONT.render("You ran out of coins.", True, (220, 220, 220))
        surface.blit(subtitle, subtitle.get_rect(center=(WIDTH // 2, HEIGHT // 2 - 50)))
        keep_button.draw(surface)
        self.fading_texts = [fading for fading in self.fading_texts
                             if fading.draw(surface, (WIDTH // 2, HEIGHT // 2 + 120))]


def main():
    game = PokerGame()
    bet_input = TextInput((WIDTH // 2 - 80, CONTROLS_RECT.y + 43, 100, 38))
    deal_button = Button((WIDTH // 2 - 80, HEIGHT // 2 + 85, 160, 44), "Deal Hand")
    draw_button = Button((WIDTH // 2 + 55, CONTROLS_RECT.y + 40, 160, 44), "Draw Cards")
    keep_button = Button((WIDTH // 2 - 90, HEIGHT // 2 + 20, 180, 48), "Keep Going")
    paytable_tab = pygame.Rect(WIDTH - 48, HEIGHT // 2 - 52, 48, 104)
    running = True
    while running:
        CLOCK.tick(60)
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False
            if game.phase == "Bet":
                bet_input.handle_event(event)
            if event.type == pygame.MOUSEBUTTONDOWN:
                if paytable_tab.collidepoint(event.pos):
                    game.show_paytable = not game.show_paytable
                elif game.phase == "Loss" and keep_button.clicked(event.pos):
                    game.keep_going()
                elif game.phase == "Bet" and deal_button.clicked(event.pos):
                    if not bet_input.is_integer() or bet_input.value() > game.coins:
                        game.add_fading_text("Invalid bet")
                    else:
                        game.start_hand(bet_input.value())
                elif game.phase == "Draw":
                    start_x = WIDTH // 2 - 290
                    card_y = TABLE_RECT.centery - 95
                    clicked_card = False
                    for index in range(5):
                        rect = pygame.Rect(start_x + index * 145, card_y, 116, 174)
                        if rect.collidepoint(event.pos):
                            clicked_card = True
                            if index in game.holds:
                                game.holds.remove(index)
                            else:
                                game.holds.add(index)
                    if not clicked_card and draw_button.clicked(event.pos):
                        game.draw_cards()
        game.update()
        if game.phase == "Loss":
            game.draw_loss_screen(SCREEN, keep_button)
        elif game.phase == "Bet":
            SCREEN.fill((20, 80, 20))
            pygame.draw.rect(SCREEN, (20, 80, 20), TABLE_RECT)
            title = BIG_FONT.render("Draw Poker", True, (255, 255, 255))
            SCREEN.blit(title, title.get_rect(center=(WIDTH // 2, 175)))
            coins = FONT.render(f"Coins: {game.coins}", True, (255, 255, 255))
            SCREEN.blit(coins, coins.get_rect(center=(WIDTH // 2, 225)))
            prompt = FONT.render("Enter your bet", True, (220, 220, 220))
            SCREEN.blit(prompt, prompt.get_rect(center=(WIDTH // 2, 285)))
            bet_input.rect.center = (WIDTH // 2, 350)
            deal_button.rect.center = (WIDTH // 2, 435)
            bet_input.draw(SCREEN)
            deal_button.draw(SCREEN)
            game.draw_paytable(SCREEN)
            game.fading_texts = [fading for fading in game.fading_texts
                                 if fading.draw(SCREEN, (WIDTH // 2, HEIGHT // 2 + 155))]
        else:
            game.draw(SCREEN)
        if game.phase == "Draw":
            draw_button.draw(SCREEN)
            SCREEN.blit(FONT.render("Click cards to hold", True, (220, 220, 220)),
                        (CONTROLS_RECT.x + 20, CONTROLS_RECT.y + 17))
        pygame.display.flip()
    pygame.quit()
    sys.exit()


if __name__ == "__main__":
    main()