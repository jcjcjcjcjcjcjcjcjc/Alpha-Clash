# Simplified Clash Royale. One file, pygame plus the standard library.
# Level 11 (tournament standard) for every card and both tower types.
#
# Stats below are the published level-11 numbers, not estimates. Where pages
# disagreed, the note says which source won.
#
# Knight — https://clashroyale.fandom.com/wiki/Knight
#   Cost 3. HP 1766. Damage 202. Hit speed 1.2 s. First hit 0.5 s.
#   Deploy 1 s. Range 1.2 (melee medium). Speed Medium (60). Targets Ground.
#   Sight 5.5 (same page, March 2016 change, still the listed sight).
#   Collision radius 0.5 — https://www.royaletools.com/cards/knight
#
# Archers — https://clashroyale.fandom.com/wiki/Archers
#   Cost 3. Count 2. HP 304 each. Damage 112. Hit speed 0.9 s. First hit 0.5 s.
#   Deploy 1 s. Range 5. Projectile speed 600. Speed Medium (60).
#   The card targets Air & Ground. This arena has no flying troops, so they
#   shoot ground troops and buildings. Sight 5.5. Radius 0.5.
#   https://www.royaletools.com/cards/archers
#
# Giant — https://clashroyale.fandom.com/wiki/Giant
#   Cost 5. HP 3968. Damage 253. Hit speed 1.5 s. First hit 0.5 s. Deploy 1 s.
#   Range 1.2. Speed Slow (45). Targets Buildings. Sight 7.5. Radius 0.75.
#   The 2 Feb 2026 nerf set HP 4090 -> 3968 (-3%). The wiki table matches.
#   https://royaleapi.com/blog/season-80-balance-final-february-2026
#   https://supercell.com/en/games/clashroyale/blog/news/february-balance-changes-26/
#   https://www.royaletools.com/cards/giant
#
# Cannon — the Fandom article https://clashroyale.fandom.com/wiki/Cannon still
#   prints hit speed 0.9 s and level-11 damage 212. That table is stale.
#   RoyaleAPI already listed hit time 1.0 s, HP 824, range 5.5, lifetime 30 s
#   in December 2025, then the April 2026 balance cut damage 212 -> 202:
#   https://royaleapi.com/blog/hero-musketeer-december-2025
#   https://royaleapi.com/blog/season-82-balance-final-april-2026
#   In-game screen as of 20 Nov 2026 agrees (first hit 0.9 s, sight 5.5,
#   projectile 1000, radius 0.6): https://www.royaletools.com/cards/cannon
#   This file uses those RoyaleAPI numbers. Targets ground troops, not buildings.
#   The cannon bolt uses that published projectile speed of 1000.
#
# King Tower — https://clashroyale.fandom.com/wiki/King%27s_Tower
#   Level 11: HP 4824, damage 109, hit speed 1 s, range 7. Footprint 4x4,
#   one tile off the back edge. Starts inactive. Wakes when it takes damage
#   or either princess on its side is destroyed.
#
# Princess Towers — https://clashroyale.fandom.com/wiki/Princess_Towers
#   Level 11: HP 3052, damage 109, hit speed 0.8 s, range 7.5. Footprint 3x3.
#   They shoot from the start. The wiki marks the old name as replaced by the
#   Tower Princess; these are the level-11 combat numbers still published there.
#
# Speed unit — https://clashroyale.fandom.com/wiki/User_blog:AesDragon/Hidden_card_stats:_Projectile_travel_speeds
#   The parenthetical troop speed is tiles per minute. Tiles per second = that / 60.
#   Medium (60) = 1 tile/s. Slow (45) = 0.75 tile/s.
#   Archer arrows are the published projectile speed 600, cannon bolts 1000,
#   on that same scale (10 and 16.7 tiles/s), so the shot is visible in flight.
#   The King and Princess pages above do not list a projectile speed. Tower
#   bolts use 600 as well, the archer figure, so a shot across their range
#   takes a fraction of a second and damage lands when the bolt arrives.
#
# Elixir: start 5, max 10, +1 every 2.8 seconds.
#
# Arena: 18 by 32 tiles. River band is y in [15, 17), bridges included: troops
# may walk the bridges, but nothing can be deployed in that band. Bridge spans
# are x in [2, 5] and [13, 16], under the princesses. King center is (9, 3)
# on the player side (4x4, one tile off the back). Each princess is the 3x3
# just ahead of that face, centers (3.5, 6.5) and (14.5, 6.5). The enemy side
# is the mirror, y -> 32 - y.
#
# Deploy zone, same rule as the live game's pocket: while both enemy princess
# towers stand, drops are only on the player's half. When one falls, that lane
# opens past the river up toward the enemy king, but stops 3 tiles short of
# the king's front face (the king zone stays closed, and so does the other
# lane). The king's faces are x = 7 and x = 11, and its front is y = 27, so
# the pocket's king-side edge is y = 24. Both lanes open the same way if both
# princesses fall. River water and the bridges stay closed.
# The opponent mirrors that zone: their own half, and a pocket on a lane only
# after the player's princess on that lane falls, again 3 tiles short of the
# player's king. They wait a random few seconds, then attempt one of the four
# card types with equal probability. If that card costs more elixir than they
# have, or the tile is illegal, they wait and try again. They do not swap in
# a cheaper card. They do not prefer a lane.
# set_opponent() can replace that random player with a policy callback.
# Human play and --test leave the callback unset, so the random player still runs.
# A cannon is rejected when its footprint would touch or overlap a living
# cannon. Centers must be strictly farther apart than the sum of the two
# radii (the cannon's collision radius). Equal distance is still a touch, so
# it is rejected. The block lasts until that cannon's HP hits 0 or its
# lifetime ends. Every card is also rejected when a spawned body would touch
# a living troop, and a knight, archers, or giant is rejected when a body
# would touch a living cannon on either side. Archers are two bodies; either
# touch rejects the whole drop. Bridges do not waive it. Human drops, the
# random opponent, and the agent all use it.

from __future__ import annotations

import math
import os
import random
import sys
from dataclasses import dataclass

# No audio. Headless runs pass --test, which forces the dummy video driver
# before pygame initializes. A normal launch uses the real display.
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
if "--test" in sys.argv:
    os.environ["SDL_VIDEODRIVER"] = "dummy"

import pygame


TILE = 22
ARENA_X = 18.0
ARENA_Y = 32.0
RIVER_Y0 = 15.0
RIVER_Y1 = 17.0
LEFT_BRIDGE = (2.0, 5.0)
RIGHT_BRIDGE = (13.0, 16.0)
LEFT_BRIDGE_X = (LEFT_BRIDGE[0] + LEFT_BRIDGE[1]) / 2.0
RIGHT_BRIDGE_X = (RIGHT_BRIDGE[0] + RIGHT_BRIDGE[1]) / 2.0

ELIXIR_START = 5.0
ELIXIR_MAX = 10.0
ELIXIR_SECONDS = 2.8

MARGIN = 8
HUD_H = 26
GAP = 6
ELIXIR_H = 24
CARD_H = 92
CARD_GAP = 8

WIDTH = MARGIN + int(ARENA_X) * TILE + MARGIN
HEIGHT = MARGIN + HUD_H + GAP + int(ARENA_Y) * TILE + GAP + ELIXIR_H + GAP + CARD_H + MARGIN

GRASS_PLAYER = (96, 168, 72)
GRASS_ENEMY = (78, 148, 64)
POCKET = (186, 214, 96)
POCKET_EDGE = (250, 210, 60)
ENEMY_POCKET = (196, 130, 120)
ENEMY_POCKET_EDGE = (210, 80, 70)
RIVER = (48, 116, 196)
BRIDGE = (168, 132, 78)
GRID = (70, 120, 58)
PLAYER_TINT = (55, 120, 210)
ENEMY_TINT = (196, 64, 64)
INK = (20, 24, 28)
PAPER = (245, 240, 226)


def king_center(side):
    """4x4 king, one tile off the back. Enemy side mirrors across the arena."""
    y = 3.0 if side == "player" else ARENA_Y - 3.0
    return 9.0, y


def princess_center(side, lane):
    """3x3 princess just ahead of the king's front face, on that flank."""
    x = 3.5 if lane == "left" else 14.5
    y = 6.5 if side == "player" else ARENA_Y - 6.5
    return x, y


def enemy_king_faces():
    """Left face, right face, and front edge of the enemy king's footprint."""
    x, y = king_center("enemy")
    half = 2.0
    return x - half, x + half, y - half


# The open pocket used to run all the way to the king's front. It is 3 tiles
# shorter on that side now: the edge moves back toward the river.
POCKET_PULLBACK = 3.0


def pocket_king_edge():
    """King-side y of the player's open pocket. Smaller y is closer to the river."""
    _left, _right, front = enemy_king_faces()
    return front - POCKET_PULLBACK


def player_king_faces():
    """Left face, right face, and river-facing front of the player's king."""
    x, y = king_center("player")
    half = 2.0
    return x - half, x + half, y + half


def opponent_pocket_edge():
    """King-side y of the opponent's pocket. Larger y is closer to the river."""
    _left, _right, front = player_king_faces()
    return front + POCKET_PULLBACK


@dataclass(frozen=True)
class CardSpec:
    card_id: str
    name: str
    cost: int
    count: int
    hp: int
    damage: int
    hit_speed: float
    first_hit: float
    tiles_per_second: float
    attack_range: float
    sight: float
    radius: float
    target_mode: str  # "ground", "troops", or "buildings"
    lifetime: float | None
    color: tuple
    letter: str


CARDS = {
    "knight": CardSpec(
        "knight", "Knight", 3, 1, 1766, 202, 1.2, 0.5, 60 / 60, 1.2, 5.5, 0.5,
        "ground", None, (196, 168, 96), "K",
    ),
    "archers": CardSpec(
        "archers", "Archers", 3, 2, 304, 112, 0.9, 0.5, 60 / 60, 5.0, 5.5, 0.5,
        "ground", None, (214, 96, 168), "A",
    ),
    "cannon": CardSpec(
        "cannon", "Cannon", 3, 1, 824, 202, 1.0, 0.9, 0.0, 5.5, 5.5, 0.6,
        "troops", 30.0, (120, 124, 132), "C",
    ),
    "giant": CardSpec(
        "giant", "Giant", 5, 1, 3968, 253, 1.5, 0.5, 45 / 60, 1.2, 7.5, 0.75,
        "buildings", None, (214, 122, 64), "G",
    ),
}

KING_HP = 4824
KING_DAMAGE = 109
KING_HIT_SPEED = 1.0
KING_RANGE = 7.0
PRINCESS_HP = 3052
PRINCESS_DAMAGE = 109
PRINCESS_HIT_SPEED = 0.8
PRINCESS_RANGE = 7.5
# Tiles per minute. Tiles per second is the value divided by 60.
ARCHER_PROJECTILE_SPEED = 600
CANNON_PROJECTILE_SPEED = 1000
# Not published on the tower pages. Same visible speed as an archer arrow.
TOWER_PROJECTILE_SPEED = 600
MATCH_SECONDS = 180.0
HAND_ORDER = ("knight", "archers", "cannon", "giant")

# Coarse deploy cells shared with the PPO agent: a 4 by 4 on the player half,
# the four pocket tiles, and the mirror of each on the other side.
_CELL_X = (1.5, 6.0, 12.0, 16.5)
_CELL_Y = (2.0, 9.0, 11.5, 14.0)
_POCKET_CELLS = ((3.0, 18.2), (3.0, 21.5), (15.0, 18.2), (15.0, 21.5))


def _build_coarse_cells():
    cells = []
    for x in _CELL_X:
        for y in _CELL_Y:
            cells.append((x, y))
            cells.append((x, ARENA_Y - y))
    for x, y in _POCKET_CELLS:
        cells.append((x, y))
        cells.append((x, ARENA_Y - y))
    return tuple(cells)


COARSE_CELLS = _build_coarse_cells()


def deploy_cell(x, y):
    """Nearest coarse cell. Exact agent tiles map to themselves."""
    best = COARSE_CELLS[0]
    best_d = (best[0] - x) ** 2 + (best[1] - y) ** 2
    for cell in COARSE_CELLS[1:]:
        dist = (cell[0] - x) ** 2 + (cell[1] - y) ** 2
        if dist < best_d:
            best, best_d = cell, dist
    return best


@dataclass
class Actor:
    kind: str
    side: str
    x: float
    y: float
    hp: int
    max_hp: int
    damage: int
    hit_speed: float
    first_hit: float
    attack_range: float
    sight: float
    speed: float
    radius: float
    target_mode: str
    lane: str
    color: tuple
    letter: str
    size: float = 0.0
    deploy_left: float = 0.0
    cooldown: float = 0.0
    lifetime: float | None = None
    active: bool = True
    alive: bool = True
    engaged: bool = False
    # Set only while an archer is shooting this actor. Other kinds leave it empty.
    locked_target: Actor | None = None

    def footprint(self):
        half = self.size / 2.0
        return (self.x - half, self.y - half, self.x + half, self.y + half)


@dataclass
class Projectile:
    """A shot already in the air. Damage is applied at (tx, ty), not at launch."""

    x: float
    y: float
    tx: float
    ty: float
    speed: float
    damage: int
    side: str
    color: tuple
    target: Actor


def _side_of(y):
    """-1 player bank, 0 river band, +1 enemy bank."""
    if y < RIVER_Y0:
        return -1
    if y >= RIVER_Y1:
        return 1
    return 0


def _river_band(y):
    return RIVER_Y0 <= y < RIVER_Y1


def _on_bridge(x, y):
    if not _river_band(y):
        return False
    left = LEFT_BRIDGE[0] <= x <= LEFT_BRIDGE[1]
    right = RIGHT_BRIDGE[0] <= x <= RIGHT_BRIDGE[1]
    return left or right


def _dist_to_rect(x, y, rect):
    x0, y0, x1, y1 = rect
    cx = min(max(x, x0), x1)
    cy = min(max(y, y0), y1)
    return math.hypot(x - cx, y - cy)


class Game:
    """Mouse-only arena. Drag a card from the bottom bar onto your territory."""

    def __init__(self, headless=False):
        # Headless training sets the dummy video driver before the first init.
        # A normal launch leaves the real display alone.
        if headless:
            os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
            os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
        pygame.init()
        pygame.display.set_caption("Clash Royale")
        self.screen = pygame.display.set_mode((WIDTH, HEIGHT))
        self.width = WIDTH
        self.height = HEIGHT
        self.arena_left = MARGIN
        self.arena_top = MARGIN + HUD_H + GAP
        self.elixir_top = self.arena_top + int(ARENA_Y) * TILE + GAP
        self.card_top = self.elixir_top + ELIXIR_H + GAP
        self.fonts = {
            14: pygame.font.Font(None, 14),
            16: pygame.font.Font(None, 16),
            18: pygame.font.Font(None, 18),
            22: pygame.font.Font(None, 22),
            28: pygame.font.Font(None, 28),
            48: pygame.font.Font(None, 48),
        }
        self.elixir = ELIXIR_START
        self.hand = list(HAND_ORDER)
        self.enemy_elixir = ELIXIR_START
        self.enemy_hand = list(HAND_ORDER)
        self.enemy_wait = random.uniform(2.0, 5.0)
        # None keeps the random opponent. reset_match leaves a policy callback in place.
        self.opponent_fn = None
        self.ai_on = True
        self.units = []
        self.towers = self._build_towers()
        self.drag_index = None
        self.drag_pos = (0, 0)
        self.result = None
        self.flashes = []
        self.projectiles = []
        self.time_left = MATCH_SECONDS
        # Damage this side has landed on opposing towers, and how many of those
        # towers it has destroyed. The 3:00 clock uses both if both kings stand.
        self.tower_damage = {"player": 0, "enemy": 0}
        self.towers_destroyed = {"player": 0, "enemy": 0}
        # Damage this side has landed on opposing troops (knight, archer, giant).
        self.unit_damage = {"player": 0, "enemy": 0}

    def _build_towers(self):
        towers = []
        plan = []
        for side in ("player", "enemy"):
            x, y = king_center(side)
            plan.append((side, "king", x, y, "", False))
            for lane in ("left", "right"):
                px, py = princess_center(side, lane)
                plan.append((side, "princess", px, py, lane, True))
        for side, kind, x, y, lane, active in plan:
            if kind == "king":
                hp, damage, hit, rng, size, letter = (
                    KING_HP, KING_DAMAGE, KING_HIT_SPEED, KING_RANGE, 4.0, "K",
                )
            else:
                hp, damage, hit, rng, size, letter = (
                    PRINCESS_HP, PRINCESS_DAMAGE, PRINCESS_HIT_SPEED, PRINCESS_RANGE, 3.0, "P",
                )
            color = PLAYER_TINT if side == "player" else ENEMY_TINT
            towers.append(Actor(
                kind=kind, side=side, x=x, y=y, hp=hp, max_hp=hp, damage=damage,
                hit_speed=hit, first_hit=hit, attack_range=rng, sight=rng,
                speed=0.0, radius=0.0, target_mode="troops", lane=lane,
                color=color, letter=letter, size=size, active=active,
            ))
        return towers

    def _king(self, side):
        for tower in self.towers:
            if tower.kind == "king" and tower.side == side and tower.alive and tower.hp > 0:
                return tower
        return None

    def _princess(self, side, lane):
        for tower in self.towers:
            if (
                tower.kind == "princess" and tower.side == side and tower.lane == lane
                and tower.alive and tower.hp > 0
            ):
                return tower
        return None

    def _pocket_open(self, lane):
        return self._princess("enemy", lane) is None

    def _enemy_pocket_open(self, lane):
        return self._princess("player", lane) is None

    def _all(self):
        return self.towers + self.units

    # --- coordinates -------------------------------------------------------

    def arena_to_screen(self, x, y):
        sx = self.arena_left + x * TILE
        sy = self.arena_top + (ARENA_Y - y) * TILE
        return sx, sy

    def screen_to_arena(self, sx, sy):
        x = (sx - self.arena_left) / TILE
        y = ARENA_Y - (sy - self.arena_top) / TILE
        return x, y

    def _arena_rect(self, x0, y0, x1, y1):
        sx0, sy0 = self.arena_to_screen(x0, y0)
        sx1, sy1 = self.arena_to_screen(x1, y1)
        left, right = sorted((sx0, sx1))
        top, bottom = sorted((sy0, sy1))
        return pygame.Rect(left, top, right - left, bottom - top)

    def card_rects(self):
        count = max(1, len(self.hand))
        width = (self.width - 2 * MARGIN - CARD_GAP * (count - 1)) // count
        rects = []
        x = MARGIN
        for _ in self.hand:
            rects.append(pygame.Rect(x, self.card_top, width, CARD_H))
            x += width + CARD_GAP
        return rects

    def card_rect(self, index):
        return self.card_rects()[index]

    def _inside_living_tower(self, x, y):
        for tower in self.towers:
            if not tower.alive or tower.hp <= 0:
                continue
            x0, y0, x1, y1 = tower.footprint()
            if x0 <= x <= x1 and y0 <= y <= y1:
                return True
        return False

    def drop_legal(self, x, y):
        """Own half, plus a lane's pocket once that enemy princess has fallen.

        The river band, including both bridges, never accepts a drop. The pocket
        stops 3 tiles before the king's front. The center, between the king's
        side faces, stays closed even after both princesses fall.
        """
        if self.result is not None:
            return False
        if x < 0 or x > ARENA_X or y < 0 or y > ARENA_Y:
            return False
        if _river_band(y):
            return False
        left_face, right_face, _front = enemy_king_faces()
        edge = pocket_king_edge()
        on_half = y < RIVER_Y0
        on_left = (
            self._pocket_open("left") and x < left_face and RIVER_Y1 <= y < edge
        )
        on_right = (
            self._pocket_open("right") and x > right_face and RIVER_Y1 <= y < edge
        )
        if not (on_half or on_left or on_right):
            return False
        return not self._inside_living_tower(x, y)

    def drop_legal_for(self, side, x, y):
        """Legal deploy tile for that side. River and the king pocket stay closed."""
        if side == "player":
            return self.drop_legal(x, y)
        if self.result is not None:
            return False
        if x < 0 or x > ARENA_X or y < 0 or y > ARENA_Y:
            return False
        if _river_band(y):
            return False
        if self._inside_living_tower(x, y):
            return False
        left_face, right_face, _front = player_king_faces()
        edge = opponent_pocket_edge()
        on_half = y >= RIVER_Y1
        on_left = self._enemy_pocket_open("left") and x < left_face and edge < y < RIVER_Y0
        on_right = self._enemy_pocket_open("right") and x > right_face and edge < y < RIVER_Y0
        return on_half or on_left or on_right

    def enemy_pocket_rects(self):
        left_face, right_face, _front = player_king_faces()
        edge = opponent_pocket_edge()
        rects = []
        if self._enemy_pocket_open("left"):
            rects.append((0.0, edge, left_face, RIVER_Y0))
        if self._enemy_pocket_open("right"):
            rects.append((right_face, edge, ARENA_X, RIVER_Y0))
        return rects

    def pocket_rects(self):
        """Tile rects (x0, y0, x1, y1) of each open pocket, for drawing."""
        left_face, right_face, _front = enemy_king_faces()
        edge = pocket_king_edge()
        rects = []
        if self._pocket_open("left"):
            rects.append((0.0, RIVER_Y1, left_face, edge))
        if self._pocket_open("right"):
            rects.append((right_face, RIVER_Y1, ARENA_X, edge))
        return rects

    # --- input -------------------------------------------------------------

    def handle_event(self, event):
        if event.type == pygame.MOUSEBUTTONDOWN and getattr(event, "button", 1) == 1:
            self._press(event.pos)
        elif event.type == pygame.MOUSEMOTION and self.drag_index is not None:
            self.drag_pos = event.pos
        elif event.type == pygame.MOUSEBUTTONUP and getattr(event, "button", 1) == 1:
            self._release(event.pos)

    def _card_at(self, pos):
        for index, rect in enumerate(self.card_rects()):
            if rect.collidepoint(pos):
                return index
        return None

    def _press(self, pos):
        self.drag_index = None
        if self.result is not None:
            return
        index = self._card_at(pos)
        if index is None:
            return
        if self.elixir < CARDS[self.hand[index]].cost:
            return
        self.drag_index = index
        self.drag_pos = pos

    def _on_card_bar(self, pos):
        bar = pygame.Rect(0, self.card_top, self.width, self.height - self.card_top)
        return bar.collidepoint(pos)

    def _release(self, pos):
        if self.drag_index is None:
            return
        index = self.drag_index
        self.drag_index = None
        if self.result is not None or index >= len(self.hand):
            return
        if self._on_card_bar(pos):
            return
        x, y = self.screen_to_arena(*pos)
        if not self.drop_legal(x, y):
            return
        spec = CARDS[self.hand[index]]
        if self.elixir < spec.cost or self._deploy_blocked(spec, x, y, "player"):
            return
        self.elixir -= spec.cost
        self._deploy(spec, x, y)
        card_id = self.hand.pop(index)
        self.hand.append(card_id)

    def try_deploy(self, hand_index, x, y):
        """Play hand[hand_index] at an arena point. False if the drop is rejected.

        Same rules as a mouse release: the card must be affordable and the point
        must be a legal player tile. A body that would touch a living troop or
        cannon is rejected, and a second cannon on a living cannon is rejected.
        A rejected drop changes nothing.
        """
        if self.result is not None:
            return False
        if hand_index < 0 or hand_index >= len(self.hand):
            return False
        spec = CARDS[self.hand[hand_index]]
        if self.elixir < spec.cost or not self.drop_legal(x, y):
            return False
        if self._deploy_blocked(spec, x, y, "player"):
            return False
        self.elixir -= spec.cost
        self._deploy(spec, x, y, "player")
        card_id = self.hand.pop(hand_index)
        self.hand.append(card_id)
        return True

    def set_opponent(self, callback):
        """Install a policy opponent, or None to restore the random player.

        While a callback is set, update() does not play a random card and does
        not call the callback itself. The trainer calls run_opponent() once per
        decision. Elixir still regenerates. Human play and --test never call this.
        """
        self.opponent_fn = callback

    def run_opponent(self):
        """One policy decision. No effect while the random opponent is installed."""
        if self.opponent_fn is None or self.result is not None:
            return
        self.opponent_fn(self)

    def try_deploy_side(self, side, hand_index, x, y):
        """Deploy for player or enemy. Same cost, tile, and cannon rules as try_deploy."""
        if side == "player":
            return self.try_deploy(hand_index, x, y)
        if self.result is not None:
            return False
        if hand_index < 0 or hand_index >= len(self.enemy_hand):
            return False
        spec = CARDS[self.enemy_hand[hand_index]]
        if self.enemy_elixir < spec.cost or not self.drop_legal_for("enemy", x, y):
            return False
        if self._deploy_blocked(spec, x, y, "enemy"):
            return False
        self.enemy_elixir -= spec.cost
        self._deploy(spec, x, y, "enemy")
        card_id = self.enemy_hand.pop(hand_index)
        self.enemy_hand.append(card_id)
        return True

    def reset_match(self):
        """Start a new match on the existing window. Used by the headless agent."""
        self.elixir = ELIXIR_START
        self.hand = list(HAND_ORDER)
        self.enemy_elixir = ELIXIR_START
        self.enemy_hand = list(HAND_ORDER)
        self.enemy_wait = random.uniform(2.0, 5.0)
        self.ai_on = True
        self.units = []
        self.towers = self._build_towers()
        self.drag_index = None
        self.drag_pos = (0, 0)
        self.result = None
        self.flashes = []
        self.projectiles = []
        self.time_left = MATCH_SECONDS
        self.tower_damage = {"player": 0, "enemy": 0}
        self.towers_destroyed = {"player": 0, "enemy": 0}
        self.unit_damage = {"player": 0, "enemy": 0}

    def _cannon_blocked(self, spec, x, y):
        """True when a new cannon would touch or overlap a living cannon.

        The gap is the sum of the two collision radii. Centers must be strictly
        farther apart than that; touching edges are rejected. A cannon with no
        hitpoints or no lifetime left does not block. Troop spacing is separate.
        """
        if spec.card_id != "cannon":
            return False
        for unit in self.units:
            if unit.kind != "cannon" or not unit.alive or unit.hp <= 0:
                continue
            if unit.lifetime is not None and unit.lifetime <= 0:
                continue
            need = unit.radius + spec.radius
            dx = unit.x - x
            dy = unit.y - y
            # Squared length so a distance equal to the sum still counts as a touch.
            if dx * dx + dy * dy <= need * need:
                return True
        return False

    def _bodies_blocked(self, spec, x, y, side):
        """True when a spawned body would touch a living troop or cannon.

        Cannon-versus-cannon stays in _cannon_blocked. This covers every card
        against living troops, and knight, archers, and giant against living
        cannons on either side. Archers check both bodies. Equal distance is
        a touch. A dead unit, or a cannon with no lifetime left, does not block.
        """
        if spec.card_id == "cannon":
            kinds = ("knight", "archer", "giant")
        else:
            kinds = ("knight", "archer", "giant", "cannon")
        points = self._spawn_points(spec, x, y, side)
        for unit in self.units:
            if unit.kind not in kinds or not unit.alive or unit.hp <= 0:
                continue
            if unit.lifetime is not None and unit.lifetime <= 0:
                continue
            need = unit.radius + spec.radius
            need2 = need * need
            for ax, ay in points:
                dx = unit.x - ax
                dy = unit.y - ay
                if dx * dx + dy * dy <= need2:
                    return True
        return False

    def _deploy_blocked(self, spec, x, y, side):
        """Cannon spacing, plus troop bodies against troops and cannons."""
        return self._cannon_blocked(spec, x, y) or self._bodies_blocked(spec, x, y, side)

    def _spawn_points(self, spec, x, y, side="player"):
        offsets = (0.0,) if spec.count == 1 else (-0.55, 0.55)
        points = []
        for offset in offsets:
            ax = min(ARENA_X - 0.3, max(0.3, x + offset))
            # Keep a pair out of a tower or the closed side of a pocket.
            if not self.drop_legal_for(side, ax, y):
                ax = x
            points.append((ax, y))
        return points

    def _deploy(self, spec, x, y, side="player"):
        lane = "left" if x < ARENA_X / 2.0 else "right"
        kind = "archer" if spec.card_id == "archers" else spec.card_id
        for ax, ay in self._spawn_points(spec, x, y, side):
            self.units.append(Actor(
                kind=kind, side=side, x=ax, y=ay, hp=spec.hp, max_hp=spec.hp,
                damage=spec.damage, hit_speed=spec.hit_speed, first_hit=spec.first_hit,
                attack_range=spec.attack_range, sight=spec.sight,
                speed=spec.tiles_per_second, radius=spec.radius,
                target_mode=spec.target_mode, lane=lane, color=spec.color,
                letter=spec.letter, deploy_left=1.0, lifetime=spec.lifetime,
            ))

    def _random_enemy_tile(self):
        spots = []
        x = 0.8
        while x <= ARENA_X - 0.8:
            y = RIVER_Y1 + 0.6
            while y <= ARENA_Y - 0.8:
                if self.drop_legal_for("enemy", x, y):
                    spots.append((x, y))
                y += 1.4
            if self._enemy_pocket_open("left") or self._enemy_pocket_open("right"):
                y = opponent_pocket_edge() + 0.5
                while y < RIVER_Y0 - 0.3:
                    if self.drop_legal_for("enemy", x, y):
                        spots.append((x, y))
                    y += 1.2
            x += 1.5
        if not spots:
            return None
        return random.choice(spots)

    def _enemy_play(self, dt):
        """Wait a random few seconds, then attempt one of the four card types.

        The draw is uniform over knight, archers, cannon, and giant, including
        a giant that costs more than the current elixir. If that card is not
        in hand, costs too much, or the tile is illegal, wait for the next
        interval. Do not substitute a cheaper card. A policy installed with
        set_opponent() skips this. Combat stats are unchanged either way.
        """
        if not self.ai_on or self.result is not None:
            return
        if self.opponent_fn is not None:
            return
        self.enemy_wait -= dt
        if self.enemy_wait > 0:
            return
        card_id = random.choice(HAND_ORDER)
        spec = CARDS[card_id]
        tile = self._random_enemy_tile()
        if (
            card_id not in self.enemy_hand
            or spec.cost > self.enemy_elixir
            or tile is None
            or self._deploy_blocked(spec, tile[0], tile[1], "enemy")
        ):
            self.enemy_wait = random.uniform(1.0, 2.5)
            return
        self.enemy_elixir -= spec.cost
        self._deploy(spec, tile[0], tile[1], "enemy")
        self.enemy_hand.remove(card_id)
        self.enemy_hand.append(card_id)
        self.enemy_wait = random.uniform(2.0, 5.0)

    # --- simulation --------------------------------------------------------

    def update(self, dt):
        if self.result is not None or dt <= 0:
            return
        self.elixir = min(ELIXIR_MAX, self.elixir + dt / ELIXIR_SECONDS)
        if self.ai_on:
            self.enemy_elixir = min(ELIXIR_MAX, self.enemy_elixir + dt / ELIXIR_SECONDS)
        left = dt
        while left > 1e-9:
            step = min(0.05, left)
            self._enemy_play(step)
            self._tick(step)
            self.time_left = max(0.0, self.time_left - step)
            left -= step
            if self.result is not None:
                break
            if self.time_left <= 0:
                self._resolve_overtime()
                break
        self.flashes = [(a, b, c, d, t - dt) for a, b, c, d, t in self.flashes if t - dt > 0]

    def _tick(self, dt):
        for actor in list(self._all()):
            if actor.alive and actor.hp > 0:
                self._update_actor(actor, dt)
        self._advance_projectiles(dt)
        self._resolve_crowding()
        self._finish_deaths()

    def _update_actor(self, actor, dt):
        if actor.lifetime is not None:
            actor.lifetime -= dt
            if actor.lifetime <= 0:
                actor.hp = 0
                actor.alive = False
                return
        if actor.deploy_left > 0:
            actor.deploy_left = max(0.0, actor.deploy_left - dt)
            return
        target = self._choose_target(actor)
        if target is not None and self._gap(actor, target) <= actor.attack_range:
            self._fire(actor, target, dt)
            return
        actor.engaged = False
        if actor.speed <= 0 or target is None:
            return
        wx, wy = self._waypoint(actor, target)
        self._move_toward(actor, wx, wy, dt)

    def _projectile_speed(self, actor):
        if actor.kind == "archer":
            return ARCHER_PROJECTILE_SPEED / 60.0
        if actor.kind == "cannon":
            return CANNON_PROJECTILE_SPEED / 60.0
        return TOWER_PROJECTILE_SPEED / 60.0

    def _is_ranged(self, actor):
        return actor.kind in ("archer", "cannon", "princess", "king")

    def _muzzle(self, actor, tx, ty):
        if actor.kind in ("king", "princess"):
            x0, y0, x1, y1 = actor.footprint()
            return (min(max(tx, x0), x1), min(max(ty, y0), y1))
        return actor.x, actor.y

    def _fire(self, actor, target, dt):
        if not target.alive or target.hp <= 0:
            return
        if not actor.engaged:
            actor.engaged = True
            actor.cooldown = actor.first_hit
        actor.cooldown -= dt
        if actor.cooldown > 0:
            return
        actor.cooldown += actor.hit_speed
        # Knight and giant connect the moment they are in range.
        if not self._is_ranged(actor):
            self._damage(target, actor.damage, actor.side)
            self.flashes.append((actor.x, actor.y, target.x, target.y, 0.12))
            return
        mx, my = self._muzzle(actor, target.x, target.y)
        self.projectiles.append(Projectile(
            x=mx, y=my, tx=target.x, ty=target.y,
            speed=self._projectile_speed(actor), damage=actor.damage,
            side=actor.side, color=actor.color, target=target,
        ))

    def _advance_projectiles(self, dt):
        kept = []
        for shot in self.projectiles:
            dx = shot.tx - shot.x
            dy = shot.ty - shot.y
            dist = math.hypot(dx, dy)
            step = shot.speed * dt
            if dist <= step or dist < 1e-4:
                shot.x, shot.y = shot.tx, shot.ty
                self._impact(shot)
            else:
                shot.x += dx / dist * step
                shot.y += dy / dist * step
                kept.append(shot)
        self.projectiles = kept

    def _body_contains(self, actor, x, y):
        if actor.kind in ("king", "princess"):
            x0, y0, x1, y1 = actor.footprint()
            return x0 <= x <= x1 and y0 <= y <= y1
        return math.hypot(actor.x - x, actor.y - y) <= actor.radius + 0.05

    def _impact(self, shot):
        """Damage whoever is standing on the aim point. A dead target is a miss."""
        victims = [
            actor for actor in self._all()
            if actor.alive and actor.hp > 0 and actor.side != shot.side
            and self._body_contains(actor, shot.tx, shot.ty)
        ]
        if not victims:
            return
        chosen = shot.target if shot.target in victims else victims[0]
        self._damage(chosen, shot.damage, shot.side)

    def _damage(self, target, amount, attacker_side=None):
        if not target.alive or target.hp <= 0:
            return
        removed = min(amount, target.hp)
        tower_hit = target.kind in ("king", "princess")
        if attacker_side and attacker_side != target.side:
            if tower_hit:
                self.tower_damage[attacker_side] += removed
            elif target.kind in ("knight", "archer", "giant"):
                self.unit_damage[attacker_side] += removed
        target.hp -= amount
        if target.kind == "king":
            target.active = True
        if target.hp <= 0:
            target.hp = 0
            target.alive = False
            if attacker_side and tower_hit and attacker_side != target.side:
                self.towers_destroyed[attacker_side] += 1
            if target.kind == "princess":
                king = self._king(target.side)
                if king is not None:
                    king.active = True

    def _finish_deaths(self):
        player_king = next((t for t in self.towers if t.kind == "king" and t.side == "player"), None)
        enemy_king = next((t for t in self.towers if t.kind == "king" and t.side == "enemy"), None)
        # A fallen king ends the match immediately, even if the clock also hits 0.
        if player_king is not None and player_king.hp <= 0:
            self.result = "defeat"
        elif enemy_king is not None and enemy_king.hp <= 0:
            self.result = "victory"
        self.units = [u for u in self.units if u.alive and u.hp > 0]
        self.towers = [t for t in self.towers if t.alive and t.hp > 0]

    def _resolve_overtime(self):
        """Clock hit 0 with both kings up. Towers taken, then tower damage, else draw."""
        if self.result is not None:
            return
        taken_player = self.towers_destroyed["player"]
        taken_enemy = self.towers_destroyed["enemy"]
        if taken_player != taken_enemy:
            self.result = "victory" if taken_player > taken_enemy else "defeat"
            return
        dealt_player = self.tower_damage["player"]
        dealt_enemy = self.tower_damage["enemy"]
        if dealt_player != dealt_enemy:
            self.result = "victory" if dealt_player > dealt_enemy else "defeat"
            return
        self.result = "draw"

    def _clock_label(self):
        seconds = max(0, int(math.ceil(self.time_left - 1e-9)))
        return "%d:%02d" % (seconds // 60, seconds % 60)

    def _foe_ok(self, actor, other):
        if other is actor or other.side == actor.side or not other.alive or other.hp <= 0:
            return False
        buildings = other.kind in ("cannon", "king", "princess")
        troops = other.kind in ("knight", "archer", "giant")
        if actor.target_mode == "buildings":
            return buildings
        if actor.target_mode == "troops":
            return troops
        return buildings or troops

    def _choose_target(self, actor):
        if actor.kind == "king" and not actor.active:
            return None
        # An archer keeps the unit it is already shooting. A troop that walks
        # closer does not pull the shot off. The next target is chosen only
        # after this one is dead or no longer on the field. Knights, giants,
        # cannons, and towers still pick the nearest legal target every step.
        if actor.kind == "archer":
            locked = actor.locked_target
            if (
                locked is not None
                and locked.side != actor.side
                and locked.alive
                and locked.hp > 0
                and any(other is locked for other in self._all())
            ):
                return locked
            actor.locked_target = None
        enemy = "enemy" if actor.side == "player" else "player"
        troops = []
        buildings = []
        for other in self._all():
            if other.side != enemy or not other.alive or other.hp <= 0:
                continue
            if other.kind in ("knight", "archer", "giant"):
                troops.append(other)
            elif actor.kind == "cannon" and other.kind == "cannon":
                # A cannon shoots an enemy cannon in range the same way it
                # shoots an enemy troop. Its own cannons are already excluded.
                troops.append(other)
            elif other.kind in ("cannon", "king", "princess"):
                buildings.append(other)

        def nearest(group):
            return min(group, key=lambda other: self._gap(actor, other)) if group else None

        # Giant never looks at troops. Everyone else takes a troop when it is
        # closer than the nearest opposing tower or building.
        if actor.target_mode == "buildings":
            seen = [b for b in buildings if self._gap(actor, b) <= actor.sight]
            if seen:
                chosen = nearest(seen)
            else:
                chosen = self._lane_objective(actor)
        else:
            troop = nearest(troops)
            building = nearest(buildings)
            troop_d = self._gap(actor, troop) if troop is not None else None
            building_d = self._gap(actor, building) if building is not None else None
            troop_closer = (
                troop is not None
                and (building is None or troop_d < building_d)
                and troop_d <= max(actor.sight, actor.attack_range)
            )
            if troop_closer:
                chosen = troop
            elif actor.target_mode == "troops":
                if troop is not None and troop_d <= actor.attack_range:
                    chosen = troop
                else:
                    chosen = None
            elif building is not None and building_d <= actor.sight:
                chosen = building
            elif actor.speed <= 0:
                chosen = None
            else:
                chosen = self._lane_objective(actor)
        if (
            actor.kind == "archer"
            and chosen is not None
            and chosen.alive
            and chosen.hp > 0
            and self._gap(actor, chosen) <= actor.attack_range
        ):
            actor.locked_target = chosen
        return chosen

    def _lane_objective(self, actor):
        enemy = "enemy" if actor.side == "player" else "player"
        princess = self._princess(enemy, actor.lane)
        if princess is not None:
            return princess
        king = self._king(enemy)
        if king is not None:
            return king
        for lane in ("left", "right"):
            other = self._princess(enemy, lane)
            if other is not None:
                return other
        return None

    def _gap(self, actor, other):
        """Edge-to-edge distance. Tower range starts at the footprint, not the center."""
        tower = None
        body = None
        if actor.kind in ("king", "princess"):
            tower, body = actor, other
        elif other.kind in ("king", "princess"):
            tower, body = other, actor
        if tower is not None:
            return max(0.0, _dist_to_rect(body.x, body.y, tower.footprint()) - body.radius)
        return max(0.0, math.hypot(actor.x - other.x, actor.y - other.y) - actor.radius - other.radius)

    def _waypoint(self, actor, goal):
        """Next point toward goal. Ground troops cross the river only on a bridge."""
        gx, gy = goal.x, goal.y
        if _side_of(actor.y) == _side_of(gy) and _side_of(actor.y) != 0:
            return gx, gy
        bx = LEFT_BRIDGE_X if actor.lane == "left" else RIGHT_BRIDGE_X
        # A building on the other flank pulls the troop onto that bridge.
        # The king stays on the troop's own bridge.
        if goal.kind != "king" and (goal.kind != "princess" or goal.lane != actor.lane):
            bx = LEFT_BRIDGE_X if gx < ARENA_X / 2.0 else RIGHT_BRIDGE_X
        if actor.y < RIVER_Y0:
            entrance = RIVER_Y0 - 0.2
            if math.hypot(actor.x - bx, actor.y - entrance) < 0.35:
                return bx, RIVER_Y1 + 0.2
            return bx, entrance
        if actor.y >= RIVER_Y1:
            entrance = RIVER_Y1 + 0.2
            if math.hypot(actor.x - bx, actor.y - entrance) < 0.35:
                return bx, RIVER_Y0 - 0.2
            return bx, entrance
        if gy >= RIVER_Y1:
            return bx, RIVER_Y1 + 0.2
        return bx, RIVER_Y0 - 0.2

    def _in_water(self, x, y):
        return _river_band(y) and not _on_bridge(x, y)

    def _blocked(self, x, y, radius=0.0):
        if x < 0.25 or x > ARENA_X - 0.25 or y < 0.25 or y > ARENA_Y - 0.25:
            return True
        if self._in_water(x, y):
            return True
        if self._inside_living_tower(x, y):
            return True
        return self._inside_cannon(x, y, radius)

    def _inside_cannon(self, x, y, radius):
        for unit in self.units:
            if unit.kind != "cannon" or not unit.alive or unit.hp <= 0:
                continue
            if math.hypot(x - unit.x, y - unit.y) < unit.radius + radius:
                return True
        return False

    def _step_toward(self, actor, tx, ty, dt):
        dx = tx - actor.x
        dy = ty - actor.y
        dist = math.hypot(dx, dy)
        if dist < 1e-6:
            return False
        step = min(dist, actor.speed * dt)
        nx = actor.x + dx / dist * step
        ny = actor.y + dy / dist * step
        if self._blocked(nx, ny, actor.radius):
            return False
        actor.x, actor.y = nx, ny
        return True

    def _tower_ahead(self, actor, tx, ty):
        dx = tx - actor.x
        dy = ty - actor.y
        dist = math.hypot(dx, dy)
        if dist < 1e-6:
            return None
        px = actor.x + dx / dist * 0.45
        py = actor.y + dy / dist * 0.45
        for tower in self.towers:
            if not tower.alive or tower.hp <= 0:
                continue
            x0, y0, x1, y1 = tower.footprint()
            if x0 < px < x1 and y0 < py < y1:
                return tower
        return None

    def _move_toward(self, actor, tx, ty, dt):
        if self._step_toward(actor, tx, ty, dt):
            return
        # Own towers (and any other footprint) used to pin a troop that was
        # dropped behind them: the straight step is inside the tower, and
        # sliding on only one axis does nothing when the goal is straight ahead.
        # Step toward the outside corner, which walks them around the footprint.
        blocker = self._tower_ahead(actor, tx, ty)
        if blocker is not None:
            x0, y0, x1, y1 = blocker.footprint()
            margin = actor.radius + 0.2
            corners = (
                (x0 - margin, y0 - margin),
                (x1 + margin, y0 - margin),
                (x0 - margin, y1 + margin),
                (x1 + margin, y1 + margin),
            )
            best = min(
                corners,
                key=lambda c: math.hypot(c[0] - tx, c[1] - ty)
                + 0.2 * math.hypot(c[0] - actor.x, c[1] - actor.y),
            )
            cx = min(ARENA_X - 0.3, max(0.3, best[0]))
            cy = min(ARENA_Y - 0.3, max(0.3, best[1]))
            if self._step_toward(actor, cx, cy, dt) or self._step_toward(actor, cx, actor.y, dt):
                return
        step = actor.speed * dt
        if abs(tx - actor.x) >= abs(ty - actor.y):
            nx = actor.x + math.copysign(step, tx - actor.x)
            if not self._blocked(nx, actor.y, actor.radius):
                actor.x = nx
                return
        ny = actor.y + math.copysign(step, ty - actor.y if ty != actor.y else 1.0)
        if not self._blocked(actor.x, ny, actor.radius):
            actor.y = ny

    def _personal(self, actor):
        """Center clearance. A little past the collision radius so the bodies do not sit on each other."""
        return actor.radius + 0.08

    def _bridge_width(self):
        return LEFT_BRIDGE[1] - LEFT_BRIDGE[0]

    def _is_troop(self, actor):
        return actor.kind in ("knight", "archer", "giant")

    def _in_file_zone(self, actor):
        """On a bridge, or in the mouth, where side-by-side bodies stall the crossing."""
        if _on_bridge(actor.x, actor.y):
            return True
        for x0, x1 in (LEFT_BRIDGE, RIGHT_BRIDGE):
            if not (x0 - 0.5 <= actor.x <= x1 + 0.5):
                continue
            if (RIVER_Y0 - 1.5) <= actor.y < RIVER_Y0:
                return True
            if RIVER_Y1 <= actor.y <= RIVER_Y1 + 1.5:
                return True
        return False

    def _nudge(self, actor, dx, dy):
        if abs(dx) < 1e-8 and abs(dy) < 1e-8:
            return False
        nx = actor.x + dx
        ny = actor.y + dy
        if self._blocked(nx, ny, actor.radius):
            return False
        actor.x, actor.y = nx, ny
        return True

    def _resolve_crowding(self):
        """Troops keep their perimeters clear and slide aside. Cannons stay put."""
        troops = [u for u in self.units if u.alive and u.hp > 0 and self._is_troop(u)]
        cannons = [u for u in self.units if u.alive and u.hp > 0 and u.kind == "cannon"]
        for _ in range(4):
            for cannon in cannons:
                for troop in troops:
                    self._push_off_cannon(troop, cannon)
            for i, a in enumerate(troops):
                for b in troops[i + 1:]:
                    self._separate_pair(a, b)

    def _push_off_cannon(self, troop, cannon):
        dx = troop.x - cannon.x
        dy = troop.y - cannon.y
        dist = math.hypot(dx, dy)
        need = self._personal(troop) + cannon.radius
        if dist >= need:
            return
        if dist < 1e-6:
            dx, dy, dist = 1.0, 0.0, 1.0
        scale = (need - dist) / dist
        self._nudge(troop, dx * scale, dy * scale)

    def _separate_pair(self, a, b):
        dx = b.x - a.x
        dy = b.y - a.y
        dist = math.hypot(dx, dy)
        need = self._personal(a) + self._personal(b)
        if dist >= need - 1e-4:
            return
        a_moves = a.speed > 0 and a.deploy_left <= 0
        b_moves = b.speed > 0 and b.deploy_left <= 0
        both_on_bridge = _on_bridge(a.x, a.y) and _on_bridge(b.x, b.y)
        file_zone = self._in_file_zone(a) and self._in_file_zone(b)
        # Two full bodies side by side do not fit this bridge. Overlap only
        # while both centers are on the bridge tiles; they spread again after.
        if both_on_bridge and (2 * a.radius + 2 * b.radius) >= self._bridge_width():
            return
        if a_moves and b_moves and (both_on_bridge or file_zone):
            self._separate_in_file(a, b, need)
            return
        if dist < 1e-6:
            ux, uy = 1.0, 0.0
            overlap = need
        else:
            ux, uy = dx / dist, dy / dist
            overlap = need - dist
        if a_moves and not b_moves:
            self._slide_around(a, b)
            return
        if b_moves and not a_moves:
            self._slide_around(b, a)
            return
        half = overlap * 0.5
        moved_a = self._nudge(a, -ux * half, -uy * half)
        moved_b = self._nudge(b, ux * half, uy * half)
        if moved_a and not moved_b:
            self._nudge(a, -ux * half, -uy * half)
        elif moved_b and not moved_a:
            self._nudge(b, ux * half, uy * half)
        elif not moved_a and not moved_b:
            px, py = -uy, ux
            if not self._nudge(a, px * half, py * half):
                self._nudge(a, -px * half, -py * half)
            if not self._nudge(b, -px * half, -py * half):
                self._nudge(b, px * half, py * half)

    def _slide_around(self, mover, other):
        """Step sideways just enough to clear a troop that is standing still.

        A full shove each tick walks the mover back into the same body. A short
        tangent step lets him crab around it and keep his forward progress.
        """
        dx = mover.x - other.x
        dy = mover.y - other.y
        dist = math.hypot(dx, dy)
        need = self._personal(mover) + self._personal(other)
        if dist >= need - 1e-6:
            return
        if dist < 1e-6:
            dx, dy, dist = 1.0, 0.0, 1e-6
        tx, ty = -dy / dist, dx / dist
        slide = math.sqrt(max(0.0, need * need - dist * dist)) + 0.04
        bx = LEFT_BRIDGE_X if mover.lane == "left" else RIGHT_BRIDGE_X
        ahead_y = (RIVER_Y1 + 0.3) if mover.y >= RIVER_Y0 else (RIVER_Y0 - 0.2)

        def rank(sign):
            nx = mover.x + tx * sign * slide
            ny = mover.y + ty * sign * slide
            return math.hypot(nx - bx, ny - ahead_y)

        sign = -1.0 if rank(-1.0) < rank(1.0) else 1.0
        if self._nudge(mover, tx * sign * slide, ty * sign * slide):
            return
        if self._nudge(mover, tx * -sign * slide, ty * -sign * slide):
            return
        self._nudge(mover, dx / dist * (need - dist + 0.04), dy / dist * (need - dist + 0.04))

    def _separate_in_file(self, a, b, need):
        """One behind the other. X stays put so nobody is pushed off the bridge."""
        dx_abs = abs(b.x - a.x)
        if dx_abs >= need:
            return
        target_dy = math.sqrt(max(0.0, need * need - dx_abs * dx_abs))
        front, back = (a, b) if a.y >= b.y else (b, a)
        current = front.y - back.y
        if current >= target_dy - 1e-4:
            return
        fix = target_dy - max(current, 0.0)
        half = fix * 0.5
        moved_f = self._nudge(front, 0.0, half)
        moved_b = self._nudge(back, 0.0, -half)
        if moved_f and not moved_b:
            self._nudge(front, 0.0, half)
        elif moved_b and not moved_f:
            self._nudge(back, 0.0, -half)

    # --- drawing -----------------------------------------------------------

    def draw(self):
        self.screen.fill((28, 36, 32))
        self._draw_arena()
        self._draw_actors()
        self._draw_projectiles()
        self._draw_flashes()
        self._draw_ghost()
        self._draw_hud()
        self._draw_clock()
        if self.result is not None:
            self._draw_result()

    def _draw_arena(self):
        self.screen.fill(GRASS_PLAYER, self._arena_rect(0, 0, ARENA_X, RIVER_Y0))
        self.screen.fill(GRASS_ENEMY, self._arena_rect(0, RIVER_Y1, ARENA_X, ARENA_Y))
        for rect in self.pocket_rects():
            self.screen.fill(POCKET, self._arena_rect(*rect))
        for rect in self.enemy_pocket_rects():
            self.screen.fill(ENEMY_POCKET, self._arena_rect(*rect))
        self.screen.fill(RIVER, self._arena_rect(0, RIVER_Y0, ARENA_X, RIVER_Y1))
        for x0, x1 in (LEFT_BRIDGE, RIGHT_BRIDGE):
            self.screen.fill(BRIDGE, self._arena_rect(x0, RIVER_Y0, x1, RIVER_Y1))
        for i in range(int(ARENA_X) + 1):
            x = self.arena_left + i * TILE
            pygame.draw.line(
                self.screen, GRID,
                (x, self.arena_top), (x, self.arena_top + int(ARENA_Y) * TILE),
            )
        for j in range(int(ARENA_Y) + 1):
            y = self.arena_top + j * TILE
            pygame.draw.line(
                self.screen, GRID,
                (self.arena_left, y), (self.arena_left + int(ARENA_X) * TILE, y),
            )
        pygame.draw.rect(
            self.screen, INK,
            pygame.Rect(self.arena_left, self.arena_top, int(ARENA_X) * TILE, int(ARENA_Y) * TILE),
            2,
        )
        # Border after the grid, so the open pocket stays obvious.
        for rect in self.pocket_rects():
            pygame.draw.rect(self.screen, POCKET_EDGE, self._arena_rect(*rect), 3)
        for rect in self.enemy_pocket_rects():
            pygame.draw.rect(self.screen, ENEMY_POCKET_EDGE, self._arena_rect(*rect), 3)

    def _draw_actors(self):
        for tower in self.towers:
            if not tower.alive or tower.hp <= 0:
                continue
            rect = self._arena_rect(*tower.footprint())
            color = tower.color if tower.active else (110, 116, 124)
            pygame.draw.rect(self.screen, color, rect)
            pygame.draw.rect(self.screen, INK, rect, 2)
            name = "King" if tower.kind == "king" else "Princess"
            cx, cy = rect.center
            self._label(name, 16, PAPER, (cx, cy - 10))
            if tower.kind == "king" and not tower.active:
                self._label("idle", 14, (220, 220, 210), (cx, cy + 4))
            bar_w = max(16, rect.width - 8)
            self._draw_hp_bar(cx, rect.bottom - 16, bar_w, 6, tower.hp, tower.max_hp, tower.side)
            self._label(str(tower.hp), 14, PAPER, (cx, rect.bottom - 7), bg=(0, 0, 0))
        for unit in self.units:
            if not unit.alive or unit.hp <= 0:
                continue
            sx, sy = self.arena_to_screen(unit.x, unit.y)
            radius = max(8, int(unit.radius * TILE))
            center = (int(sx), int(sy))
            if unit.kind == "cannon":
                rect = pygame.Rect(0, 0, radius * 2, radius * 2)
                rect.center = center
                pygame.draw.rect(self.screen, unit.color, rect)
                pygame.draw.rect(self.screen, INK, rect, 2)
            else:
                pygame.draw.circle(self.screen, unit.color, center, radius)
                pygame.draw.circle(self.screen, INK, center, radius, 2)
            if unit.deploy_left > 0:
                pygame.draw.circle(self.screen, (240, 210, 70), center, radius + 3, 2)
            self._label(unit.letter, 18, INK, center)
            self._draw_hp_bar(
                center[0], center[1] - radius - 8, max(22, radius * 2), 5,
                unit.hp, unit.max_hp, unit.side,
            )

    def _draw_projectiles(self):
        for shot in self.projectiles:
            sx, sy = self.arena_to_screen(shot.x, shot.y)
            ex, ey = self.arena_to_screen(shot.tx, shot.ty)
            dx, dy = ex - sx, ey - sy
            length = math.hypot(dx, dy) or 1.0
            tail = 10
            pygame.draw.line(
                self.screen, shot.color,
                (int(sx - dx / length * tail), int(sy - dy / length * tail)),
                (int(sx), int(sy)), 3,
            )
            pygame.draw.circle(self.screen, (255, 236, 160), (int(sx), int(sy)), 4)
            pygame.draw.circle(self.screen, INK, (int(sx), int(sy)), 4, 1)

    def _draw_flashes(self):
        for x0, y0, x1, y1, _timer in self.flashes:
            pygame.draw.line(
                self.screen, (255, 236, 160),
                self.arena_to_screen(x0, y0), self.arena_to_screen(x1, y1), 2,
            )

    def _draw_ghost(self):
        if self.drag_index is None:
            return
        spec = CARDS[self.hand[self.drag_index]]
        x, y = self.screen_to_arena(*self.drag_pos)
        legal = self.drop_legal(x, y) and not self._deploy_blocked(spec, x, y, "player")
        color = spec.color if legal else (210, 64, 64)
        if 0 <= x <= ARENA_X and 0 <= y <= ARENA_Y:
            tile_x = min(int(ARENA_X) - 1, max(0, math.floor(min(x, ARENA_X - 0.001))))
            tile_y = min(int(ARENA_Y) - 1, max(0, math.floor(min(y, ARENA_Y - 0.001))))
            tile = self._arena_rect(tile_x, tile_y, tile_x + 1, tile_y + 1)
            if tile.width > 0 and tile.height > 0:
                pygame.draw.rect(self.screen, color, tile, 3)
            for ax, ay in self._spawn_points(spec, x, y):
                sx, sy = self.arena_to_screen(ax, ay)
                radius = max(8, int(spec.radius * TILE))
                self._ghost_mark((int(sx), int(sy)), radius, color, spec.card_id == "cannon")
        else:
            self._ghost_mark(self.drag_pos, 14, color, False)

    def _ghost_mark(self, center, radius, color, square):
        diameter = radius * 2 + 6
        surf = pygame.Surface((diameter, diameter), pygame.SRCALPHA)
        mid = diameter // 2
        fill = (*color, 90)
        edge = (*color, 230)
        if square:
            rect = pygame.Rect(3, 3, diameter - 6, diameter - 6)
            pygame.draw.rect(surf, fill, rect)
            pygame.draw.rect(surf, edge, rect, 3)
        else:
            pygame.draw.circle(surf, fill, (mid, mid), radius)
            pygame.draw.circle(surf, edge, (mid, mid), radius, 3)
        self.screen.blit(surf, (int(center[0]) - mid, int(center[1]) - mid))

    def _draw_hud(self):
        title = self.fonts[22].render("Elixir  %d / 10" % int(self.elixir), True, PAPER)
        self.screen.blit(title, (MARGIN, MARGIN))
        if self._pocket_open("left") and self._pocket_open("right"):
            hint_text = "Both pockets open"
        elif self._pocket_open("left"):
            hint_text = "Left pocket open"
        elif self._pocket_open("right"):
            hint_text = "Right pocket open"
        else:
            hint_text = "Drag a card onto your half"
        hint = self.fonts[16].render(hint_text, True, (210, 214, 200))
        self.screen.blit(hint, (WIDTH - hint.get_width() - MARGIN, MARGIN + 4))

        bar = pygame.Rect(MARGIN, self.elixir_top, self.width - 2 * MARGIN, ELIXIR_H)
        pygame.draw.rect(self.screen, (36, 24, 48), bar)
        fill = bar.copy()
        fill.width = int(bar.width * (self.elixir / ELIXIR_MAX))
        pygame.draw.rect(self.screen, (196, 86, 214), fill)
        for i in range(1, int(ELIXIR_MAX)):
            x = bar.left + int(bar.width * i / ELIXIR_MAX)
            pygame.draw.line(self.screen, (40, 16, 48), (x, bar.top), (x, bar.bottom))
        pygame.draw.rect(self.screen, INK, bar, 2)
        pip = self.fonts[22].render(str(int(self.elixir)), True, PAPER)
        self.screen.blit(pip, pip.get_rect(center=bar.center))

        for index, rect in enumerate(self.card_rects()):
            spec = CARDS[self.hand[index]]
            affordable = self.elixir >= spec.cost and self.result is None
            base = (64, 78, 112) if affordable else (32, 34, 38)
            pygame.draw.rect(self.screen, base, rect, border_radius=6)
            outline = (240, 210, 70) if index == self.drag_index else INK
            pygame.draw.rect(self.screen, outline, rect, 2, border_radius=6)
            pygame.draw.circle(
                self.screen,
                (150, 70, 190) if affordable else (70, 70, 78),
                (rect.x + 16, rect.y + 16),
                11,
            )
            cost = self.fonts[18].render(str(spec.cost), True, PAPER)
            self.screen.blit(cost, cost.get_rect(center=(rect.x + 16, rect.y + 16)))
            name = self.fonts[18].render(spec.name, True, PAPER if affordable else (160, 160, 160))
            self.screen.blit(name, name.get_rect(center=(rect.centerx, rect.centery + 8)))
            sub = self.fonts[14].render("Lv 11", True, (200, 206, 198))
            self.screen.blit(sub, sub.get_rect(center=(rect.centerx, rect.bottom - 14)))

    def _draw_clock(self):
        label = self.fonts[28].render(self._clock_label(), True, PAPER)
        plate = label.get_rect(topright=(self.arena_left + int(ARENA_X) * TILE - 6, self.arena_top + 6))
        pygame.draw.rect(self.screen, (16, 20, 18), plate.inflate(10, 4))
        pygame.draw.rect(self.screen, PAPER, plate.inflate(10, 4), 1)
        self.screen.blit(label, plate)

    def _draw_result(self):
        banner = pygame.Rect(0, 0, 280, 70)
        banner.center = (self.width // 2, self.arena_top + int(ARENA_Y) * TILE // 2)
        if self.result == "victory":
            fill, word = (20, 90, 40), "VICTORY"
        elif self.result == "defeat":
            fill, word = (120, 32, 32), "DEFEAT"
        else:
            fill, word = (48, 52, 64), "DRAW"
        pygame.draw.rect(self.screen, fill, banner)
        pygame.draw.rect(self.screen, PAPER, banner, 3)
        label = self.fonts[48].render(word, True, PAPER)
        self.screen.blit(label, label.get_rect(center=banner.center))

    def _hp_color(self, frac, side):
        frac = max(0.0, min(1.0, frac))
        if side == "player":
            return (int(20 + 50 * frac), int(40 + 110 * frac), int(90 + 145 * frac))
        return (int(120 + 110 * frac), int(24 + 46 * frac), int(20 + 40 * frac))

    def _draw_hp_bar(self, cx, cy, width, height, hp, max_hp, side):
        frac = 0.0 if max_hp <= 0 else max(0.0, min(1.0, hp / float(max_hp)))
        bar = pygame.Rect(0, 0, int(width), int(height))
        bar.center = (int(cx), int(cy))
        pygame.draw.rect(self.screen, (24, 24, 24), bar)
        if frac > 0:
            fill = bar.copy()
            fill.width = max(1, int(bar.width * frac))
            pygame.draw.rect(self.screen, self._hp_color(frac, side), fill)
        pygame.draw.rect(self.screen, INK, bar, 1)

    def _label(self, text, size, color, center, bg=None):
        image = self.fonts[size].render(text, True, color)
        rect = image.get_rect(center=(int(center[0]), int(center[1])))
        if bg is not None:
            pygame.draw.rect(self.screen, bg, rect.inflate(4, 2))
        self.screen.blit(image, rect)


def _drag(game, start, end):
    game.handle_event(pygame.event.Event(pygame.MOUSEBUTTONDOWN, pos=start, button=1))
    game.handle_event(pygame.event.Event(
        pygame.MOUSEMOTION, pos=end, buttons=(1, 0, 0), rel=(0, 0),
    ))
    game.draw()
    pygame.display.flip()
    game.handle_event(pygame.event.Event(pygame.MOUSEBUTTONUP, pos=end, button=1))


def _card_center(game, card_id):
    return game.card_rect(game.hand.index(card_id)).center


def _fresh():
    game = Game()
    # The historical checks assume a quiet opponent. The AI test turns it on.
    game.ai_on = False
    game.draw()
    pygame.display.flip()
    return game


def test_knight_drag_and_march():
    """The original check: enemy half cancels, a legal drop spends 3, then he walks."""
    game = _fresh()
    assert game.hand[0] == "knight"
    assert game.elixir == 5.0
    assert game.units == []
    knight = _card_center(game, "knight")
    enemy = game.arena_to_screen(4.5, 22.0)
    assert not game.drop_legal(4.5, 22.0)
    _drag(game, knight, enemy)
    assert game.units == [], [u.kind for u in game.units]
    assert game.elixir == 5.0
    assert game.hand[0] == "knight"

    assert game.drop_legal(4.5, 10.5)
    legal = game.arena_to_screen(4.5, 10.5)
    ax, ay = game.screen_to_arena(*legal)
    assert game.drop_legal(ax, ay), (ax, ay)
    _drag(game, knight, legal)
    knights = [u for u in game.units if u.kind == "knight"]
    assert len(knights) == 1, [u.kind for u in game.units]
    unit = knights[0]
    assert unit.hp == 1766
    assert game.elixir == 2.0, game.elixir
    start = (unit.x, unit.y)
    assert abs(start[0] - 4.5) < 1e-6 and abs(start[1] - 10.5) < 1e-6

    for _ in range(240):
        game.update(1.0 / 60.0)
        if _river_band(unit.y) and not _on_bridge(unit.x, unit.y):
            raise AssertionError("knight walked in the river at %s" % ((unit.x, unit.y),))
    end = (unit.x, unit.y)
    assert unit.alive and unit in game.units
    assert end[1] > start[1] + 1.0, (start, end)
    river_point = (LEFT_BRIDGE_X, RIVER_Y0)
    start_d = math.hypot(start[0] - river_point[0], start[1] - river_point[1])
    end_d = math.hypot(end[0] - river_point[0], end[1] - river_point[1])
    assert end_d < start_d, (start_d, end_d, start, end)
    assert unit.hp == 1766, unit.hp


def test_all_four_cards_elixir_and_rejects():
    game = _fresh()
    game.elixir = 10
    spots = {
        "knight": (4.5, 10.5),
        "archers": (12.0, 11.0),
        "cannon": (8.5, 12.0),
        "giant": (14.5, 9.0),
    }
    expected = {"knight": 1, "archer": 2, "cannon": 1, "giant": 1}
    # Enemy half, the card bar, off the arena, and a short elixir bar all cancel.
    for card_id in HAND_ORDER:
        before = len(game.units)
        elixir = game.elixir
        _drag(game, _card_center(game, card_id), game.arena_to_screen(4.5, 22.0))
        _drag(game, _card_center(game, card_id), _card_center(game, card_id))
        _drag(game, _card_center(game, card_id), (1, 1))
        assert len(game.units) == before
        assert game.elixir == elixir

    for card_id, spot in spots.items():
        spec = CARDS[card_id]
        if game.elixir < spec.cost:
            game.elixir = 10
        assert game.drop_legal(*spot), spot
        before_elixir = game.elixir
        _drag(game, _card_center(game, card_id), game.arena_to_screen(*spot))
        assert game.elixir == before_elixir - spec.cost, (card_id, game.elixir, before_elixir)
    kinds = {}
    for unit in game.units:
        kinds[unit.kind] = kinds.get(unit.kind, 0) + 1
    assert kinds == expected, kinds
    assert all(u.hp == u.max_hp for u in game.units)
    knight = next(u for u in game.units if u.kind == "knight")
    archers = [u for u in game.units if u.kind == "archer"]
    cannon = next(u for u in game.units if u.kind == "cannon")
    giant = next(u for u in game.units if u.kind == "giant")
    assert knight.hp == 1766 and knight.lane == "left"
    assert len(archers) == 2 and all(a.hp == 304 for a in archers)
    assert abs(archers[0].x - archers[1].x) > 0.5
    assert cannon.hp == 824 and cannon.lifetime == 30 and cannon.speed == 0
    assert giant.hp == 3968 and giant.target_mode == "buildings" and giant.lane == "right"
    # A 3-cost card will not leave the bar when elixir is short, and it does not cycle.
    game.elixir = 2.5
    hand = list(game.hand)
    _drag(game, _card_center(game, "knight"), game.arena_to_screen(6.0, 10.0))
    assert game.hand == hand
    assert game.elixir == 2.5
    assert not any(u.x == 6.0 and u.y == 10.0 for u in game.units)


def test_elixir_regen_and_cap():
    game = _fresh()
    game.update(ELIXIR_SECONDS)
    assert abs(game.elixir - 6.0) < 1e-9, game.elixir
    game.elixir = 9.5
    game.update(ELIXIR_SECONDS)
    assert game.elixir == ELIXIR_MAX


def test_cannon_lifetime_and_targets():
    game = _fresh()
    game.elixir = 5
    _drag(game, _card_center(game, "cannon"), game.arena_to_screen(8.5, 12.0))
    cannon = next(u for u in game.units if u.kind == "cannon")
    origin = (cannon.x, cannon.y)
    # Silence the towers so the only shots on the dummy are the cannon's.
    for tower in game.towers:
        if tower.kind == "princess":
            tower.damage = 0
    dummy = Actor(
        kind="knight", side="enemy", x=8.5, y=14.0, hp=2000, max_hp=2000, damage=0,
        hit_speed=1.2, first_hit=0.5, attack_range=1.2, sight=5.5, speed=0.0,
        radius=0.5, target_mode="ground", lane="right", color=ENEMY_TINT, letter="K",
    )
    game.units.append(dummy)
    for _ in range(160):
        game.update(0.05)
    assert (cannon.x, cannon.y) == origin, (cannon.x, cannon.y)
    assert cannon in game.units
    assert abs(cannon.lifetime - 22.0) < 0.25, cannon.lifetime
    lost = 2000 - dummy.hp
    assert lost > 0 and lost % 202 == 0, dummy.hp
    # A cannon does not shoot the princess tower behind that troop.
    princess = game._princess("enemy", "right")
    assert princess.hp == PRINCESS_HP
    cannon.lifetime = 0.02
    game.update(0.05)
    assert cannon not in game.units

    game = _fresh()
    game.elixir = 5
    _drag(game, _card_center(game, "cannon"), game.arena_to_screen(8.5, 12.0))
    cannon = game.units[0]
    game._damage(cannon, cannon.hp)
    game.update(0.05)
    assert game.units == []


def test_giant_ignores_troops_and_uses_right_bridge():
    game = _fresh()
    game.elixir = 5
    _drag(game, _card_center(game, "giant"), game.arena_to_screen(14.5, 10.0))
    giant = game.units[0]
    assert giant.kind == "giant" and giant.lane == "right"
    for tower in game.towers:
        tower.damage = 0
    dummy = Actor(
        kind="knight", side="enemy", x=14.5, y=12.2, hp=800, max_hp=800, damage=0,
        hit_speed=1.2, first_hit=0.5, attack_range=1.2, sight=5.5, speed=0.0,
        radius=0.5, target_mode="ground", lane="right", color=ENEMY_TINT, letter="K",
    )
    game.units.append(dummy)
    crossed = False
    for _ in range(16 * 20):
        game.update(0.05)
        if dummy.hp != 800:
            raise AssertionError("giant hit a troop, hp %s" % dummy.hp)
        if _river_band(giant.y):
            if not (RIGHT_BRIDGE[0] <= giant.x <= RIGHT_BRIDGE[1]):
                raise AssertionError("giant off the right bridge at %s" % ((giant.x, giant.y),))
            crossed = True
        if giant.y >= RIVER_Y1 and crossed:
            break
    else:
        raise AssertionError("giant never crossed, at %s" % ((giant.x, giant.y),))
    assert dummy.hp == 800
    assert giant.y > 12.2


def test_walk_around_own_tower():
    """A knight dropped behind his own princess used to stick to the footprint."""
    game = _fresh()
    game.elixir = 5
    assert game.drop_legal(3.5, 2.0)
    _drag(game, _card_center(game, "knight"), game.arena_to_screen(3.5, 2.0))
    unit = game.units[0]
    for _ in range(12 * 20):
        game.update(0.05)
        if _river_band(unit.y) and not _on_bridge(unit.x, unit.y):
            raise AssertionError("off-bridge water %s" % ((unit.x, unit.y),))
    assert unit.y > 8.5, (unit.x, unit.y)
    assert not game._inside_living_tower(unit.x, unit.y)


def test_tower_targeting_and_king():
    game = _fresh()
    game.elixir = 5
    _drag(game, _card_center(game, "knight"), game.arena_to_screen(4.5, 10.5))
    unit = game.units[0]
    left = game._princess("enemy", "left")
    right = game._princess("enemy", "right")
    king = game._king("enemy")
    assert not king.active
    used_bridge = False
    ok = False
    for _ in range(18 * 60):
        game.update(1.0 / 60.0)
        if not unit.alive:
            break
        if _river_band(unit.y):
            if not (LEFT_BRIDGE[0] <= unit.x <= LEFT_BRIDGE[1]):
                raise AssertionError("wrong crossing %s" % ((unit.x, unit.y),))
            used_bridge = True
        if king.active:
            raise AssertionError("king woke early")
        if right.hp != PRINCESS_HP:
            raise AssertionError("right princess was hit")
        if unit.hp < 1766 and left.hp < PRINCESS_HP and used_bridge:
            ok = True
            break
    assert ok, "no lane fight knight=%s left=%s pos=%s" % (unit.hp, left.hp, (unit.x, unit.y))
    assert not king.active and king.hp == KING_HP

    # King stays asleep while a troop is already in range, then wakes on the
    # princess falling and shoots for 109.
    quiet = _fresh()
    for tower in quiet.towers:
        if tower.kind == "princess":
            tower.damage = 0
    enemy_king = quiet._king("enemy")
    bait = Actor(
        kind="knight", side="player", x=9.0, y=21.0, hp=5000, max_hp=5000, damage=0,
        hit_speed=1.2, first_hit=0.5, attack_range=1.2, sight=5.5, speed=0.0,
        radius=0.5, target_mode="ground", lane="left", color=PLAYER_TINT, letter="K",
    )
    quiet.units.append(bait)
    quiet.update(2.0)
    assert bait.hp == 5000, bait.hp
    assert not enemy_king.active
    left = quiet._princess("enemy", "left")
    quiet._damage(left, left.hp)
    quiet.update(0.05)
    assert quiet._princess("enemy", "left") is None
    assert enemy_king.active
    assert quiet._king("player").active is False
    quiet.update(2.0)
    lost = 5000 - bait.hp
    assert lost > 0 and lost % KING_DAMAGE == 0, bait.hp

    wounded = _fresh()
    player_king = wounded._king("player")
    assert not player_king.active
    wounded._damage(player_king, 40)
    assert player_king.active and player_king.hp == KING_HP - 40


def test_win_lose_and_stop():
    game = _fresh()
    game.elixir = 5
    _drag(game, _card_center(game, "knight"), game.arena_to_screen(4.5, 10.5))
    unit = game.units[0]
    unit.deploy_left = 0
    game._king("enemy").hp = 0
    game.update(2.0)
    assert game.result == "victory"
    assert math.hypot(unit.x - 4.5, unit.y - 10.5) < 0.08, (unit.x, unit.y)
    game.elixir = 10
    count = len(game.units)
    _drag(game, _card_center(game, "archers"), game.arena_to_screen(6.0, 10.0))
    assert len(game.units) == count
    game.draw()

    lost = _fresh()
    lost._king("player").hp = 0
    lost.update(0.05)
    assert lost.result == "defeat"
    lost.elixir = 10
    _drag(lost, _card_center(lost, "knight"), lost.arena_to_screen(4.5, 10.5))
    assert lost.units == []
    lost.draw()


def test_pocket_after_left_princess_falls():
    game = _fresh()
    assert game.pocket_rects() == []
    assert not game.drop_legal(3.5, 17.4)
    assert not game.drop_legal(14.5, 17.4)
    left = game._princess("enemy", "left")
    game._damage(left, left.hp)
    game.update(0.05)
    assert game.result is None
    assert game._king("enemy").active
    assert game._pocket_open("left") and not game._pocket_open("right")
    assert len(game.pocket_rects()) == 1

    game.elixir = 10
    left_spot = (LEFT_BRIDGE_X, RIVER_Y1 + 0.4)  # just past the left bridge, on grass
    right_spot = (RIGHT_BRIDGE_X, RIVER_Y1 + 0.4)
    edge = pocket_king_edge()
    assert abs(game.pocket_rects()[0][3] - edge) < 1e-6
    assert game.drop_legal(LEFT_BRIDGE_X, edge - 0.5), edge  # inside the shortened pocket
    # Three tiles closer to the king than that new edge stays closed.
    assert not game.drop_legal(LEFT_BRIDGE_X, edge + 3.0), edge
    assert game.drop_legal(*left_spot), left_spot
    assert not game.drop_legal(*right_spot), right_spot
    assert not game.drop_legal(LEFT_BRIDGE_X, 16.0)  # river / bridge, still closed
    assert not game.drop_legal(9.0, 20.0)  # king zone, still closed
    assert game.drop_legal(4.5, 10.5)  # own half still open

    _drag(game, _card_center(game, "knight"), game.arena_to_screen(*left_spot))
    knights = [u for u in game.units if u.kind == "knight"]
    assert len(knights) == 1, [u.kind for u in game.units]
    assert abs(knights[0].x - left_spot[0]) < 0.2 and abs(knights[0].y - left_spot[1]) < 0.2
    assert game.elixir == 7.0

    before = len(game.units)
    _drag(game, _card_center(game, "archers"), game.arena_to_screen(*right_spot))
    assert len(game.units) == before
    assert not any(u.kind == "archer" for u in game.units)
    assert game.elixir == 7.0
    _drag(game, _card_center(game, "archers"), game.arena_to_screen(LEFT_BRIDGE_X, 16.0))
    assert len(game.units) == before

    # The pocket unit is already on the enemy bank, so it walks on to the king
    # without crossing back through the water.
    unit = knights[0]
    unit.deploy_left = 0
    for _ in range(40):
        game.update(0.05)
        if _in_water_unit(unit):
            raise AssertionError("pocket troop entered the river at %s" % ((unit.x, unit.y),))
    assert unit.y > left_spot[1]

    right = game._princess("enemy", "right")
    game._damage(right, right.hp)
    game.update(0.05)
    assert game._pocket_open("right")
    assert game.drop_legal(*right_spot)
    assert not game.drop_legal(9.0, 20.0)
    assert not game.drop_legal(9.0, 28.0)
    game.draw()
    pygame.display.flip()


def _in_water_unit(unit):
    return _river_band(unit.y) and not _on_bridge(unit.x, unit.y)


def test_knights_do_not_stack():
    """Two knights dropped on the same point slide apart to at least their perimeters."""
    game = _fresh()
    game.elixir = 10
    spot = game.arena_to_screen(6.5, 10.5)
    _drag(game, _card_center(game, "knight"), spot)
    _drag(game, _card_center(game, "knight"), spot)
    knights = [u for u in game.units if u.kind == "knight"]
    assert len(knights) == 2, [u.kind for u in game.units]
    stacked = math.hypot(knights[0].x - knights[1].x, knights[0].y - knights[1].y)
    assert stacked < 0.05, stacked
    need = knights[0].radius + knights[1].radius
    for _ in range(40):
        game.update(0.05)
        dist = math.hypot(knights[0].x - knights[1].x, knights[0].y - knights[1].y)
        assert dist + 1e-3 >= need, (dist, need, knights[0].x, knights[0].y, knights[1].x, knights[1].y)
        for unit in knights:
            if _in_water_unit(unit):
                raise AssertionError("separated into the river at %s" % ((unit.x, unit.y),))


def test_archers_cross_the_bridge():
    """Both archers from one card get past each bridge, then stand apart again."""
    for spot, bridge in (((4.0, 10.0), LEFT_BRIDGE), ((14.0, 10.0), RIGHT_BRIDGE)):
        game = _fresh()
        game.elixir = 5
        for tower in game.towers:
            tower.damage = 0
        _drag(game, _card_center(game, "archers"), game.arena_to_screen(*spot))
        archers = [u for u in game.units if u.kind == "archer"]
        assert len(archers) == 2
        need = archers[0].radius + archers[1].radius
        reached = False
        for _ in range(25 * 20):
            game.update(0.05)
            for unit in archers:
                if _in_water_unit(unit):
                    raise AssertionError("archer in the water at %s" % ((unit.x, unit.y),))
                if _river_band(unit.y) and not (bridge[0] <= unit.x <= bridge[1]):
                    raise AssertionError("archer on the wrong bridge at %s" % ((unit.x, unit.y),))
            if all(unit.y >= RIVER_Y1 for unit in archers):
                reached = True
                break
        assert reached, [(unit.x, unit.y) for unit in archers]
        for _ in range(80):
            game.update(0.05)
            for unit in archers:
                if _in_water_unit(unit):
                    raise AssertionError("archer in the water at %s" % ((unit.x, unit.y),))
        dist = math.hypot(archers[0].x - archers[1].x, archers[0].y - archers[1].y)
        assert dist + 1e-3 >= need, (dist, need, [(u.x, u.y) for u in archers])


def test_projectile_and_clock():
    """A tower bolt does not hurt until it arrives. The clock can end the match."""
    game = _fresh()
    assert game.time_left == MATCH_SECONDS
    assert game._clock_label() == "3:00"
    princess = game._princess("enemy", "left")
    for tower in game.towers:
        if tower is not princess:
            tower.damage = 0
    bait = Actor(
        kind="knight", side="player", x=3.5, y=18.0, hp=5000, max_hp=5000, damage=0,
        hit_speed=1.2, first_hit=0.5, attack_range=1.2, sight=5.5, speed=0.0,
        radius=0.5, target_mode="ground", lane="left", color=PLAYER_TINT, letter="K",
    )
    game.units.append(bait)
    fired = False
    for _ in range(40):
        game.update(0.05)
        if game.projectiles:
            fired = True
            assert bait.hp == 5000, bait.hp
            break
    assert fired, "princess never loosed a bolt"
    assert bait.hp == 5000
    game.update(1.2)
    assert bait.hp < 5000, bait.hp
    assert (5000 - bait.hp) % PRINCESS_DAMAGE == 0, bait.hp
    game.draw()

    quiet = _fresh()
    assert quiet.result is None
    quiet.update(1.0)
    assert quiet.result is None
    assert quiet.time_left < MATCH_SECONDS
    quiet.time_left = 0.05
    quiet.update(0.05)
    assert quiet.time_left == 0
    assert quiet.result == "draw", quiet.result
    quiet.draw()

    # One tower taken beats a side that only scratched a tower.
    decided = _fresh()
    enemy_left = decided._princess("enemy", "left")
    player_left = decided._princess("player", "left")
    decided._damage(enemy_left, enemy_left.hp, "player")
    decided._damage(player_left, 400, "enemy")
    assert decided.towers_destroyed["player"] == 1
    assert decided.towers_destroyed["enemy"] == 0
    assert decided.tower_damage["enemy"] == 400
    assert decided.result is None
    decided.time_left = 0.05
    decided.update(0.05)
    assert decided.result == "victory", decided.result
    decided.draw()


def test_opponent_and_retarget():
    """Opponent spends elixir on its half. A knight peels onto a nearer troop; a giant does not."""
    game = _fresh()
    game.ai_on = True
    game.enemy_wait = 0.05
    start = game.enemy_elixir
    for _ in range(20):
        tile = game._random_enemy_tile()
        assert tile is not None
        assert game.drop_legal_for("enemy", tile[0], tile[1]), tile
        assert not _river_band(tile[1])
        assert tile[1] >= RIVER_Y1
    for _ in range(30):
        game.update(0.05)
    spawned = [u for u in game.units if u.side == "enemy"]
    assert spawned, "opponent never deployed"
    assert game.enemy_elixir < start, game.enemy_elixir
    for unit in spawned:
        assert unit.y >= RIVER_Y1, (unit.kind, unit.x, unit.y)
        assert not _in_water_unit(unit)
    # Their pocket stays shut until a player princess falls, then only that lane.
    assert not game.drop_legal_for("enemy", 3.5, 12.0)
    game._damage(game._princess("player", "left"), game._princess("player", "left").hp, "enemy")
    game.update(0.05)
    edge = opponent_pocket_edge()
    assert game.drop_legal_for("enemy", 3.5, edge + 0.6)
    assert not game.drop_legal_for("enemy", 3.5, edge - 3.0)
    assert not game.drop_legal_for("enemy", 14.5, edge + 0.6)
    assert not game.drop_legal_for("enemy", 9.0, 12.0)
    assert not game.drop_legal_for("enemy", 3.5, 16.0)

    quiet = _fresh()
    for tower in quiet.towers:
        tower.damage = 0
    knight = Actor(
        kind="knight", side="player", x=8.0, y=10.0, hp=1766, max_hp=1766, damage=202,
        hit_speed=1.2, first_hit=0.5, attack_range=1.2, sight=5.5, speed=1.0,
        radius=0.5, target_mode="ground", lane="left", color=PLAYER_TINT, letter="K",
    )
    troop = Actor(
        kind="knight", side="enemy", x=8.2, y=12.4, hp=800, max_hp=800, damage=0,
        hit_speed=1.2, first_hit=0.5, attack_range=1.2, sight=5.5, speed=0.0,
        radius=0.5, target_mode="ground", lane="left", color=ENEMY_TINT, letter="K",
    )
    quiet.units.extend([knight, troop])
    assert quiet._choose_target(knight) is troop
    quiet.update(2.5)
    assert troop.hp < 800, troop.hp
    assert knight.y > 10.2

    giant_game = _fresh()
    for tower in giant_game.towers:
        tower.damage = 0
    giant = Actor(
        kind="giant", side="player", x=8.0, y=10.0, hp=3968, max_hp=3968, damage=253,
        hit_speed=1.5, first_hit=0.5, attack_range=1.2, sight=7.5, speed=0.75,
        radius=0.75, target_mode="buildings", lane="left", color=(214, 122, 64), letter="G",
    )
    blocker = Actor(
        kind="knight", side="enemy", x=8.0, y=12.2, hp=800, max_hp=800, damage=0,
        hit_speed=1.2, first_hit=0.5, attack_range=1.2, sight=5.5, speed=0.0,
        radius=0.5, target_mode="ground", lane="left", color=ENEMY_TINT, letter="K",
    )
    giant_game.units.extend([giant, blocker])
    assert giant_game._choose_target(giant).kind in ("princess", "king", "cannon")
    for _ in range(8 * 20):
        giant_game.update(0.05)
        assert blocker.hp == 800, blocker.hp
        if giant.y > blocker.y + 0.4:
            break
    else:
        raise AssertionError("giant did not walk past the troop, at %s" % ((giant.x, giant.y),))


def test_archer_locks_current_target():
    """An archer keeps shooting its current unit. A closer troop does not steal it."""
    game = _fresh()
    game.ai_on = False
    for tower in game.towers:
        tower.damage = 0
    archer = Actor(
        kind="archer", side="player", x=8.0, y=10.0, hp=304, max_hp=304, damage=112,
        hit_speed=0.9, first_hit=0.5, attack_range=5.0, sight=5.5, speed=1.0,
        radius=0.5, target_mode="ground", lane="left", color=(214, 96, 168), letter="A",
    )
    far = Actor(
        kind="knight", side="enemy", x=8.0, y=13.5, hp=800, max_hp=800, damage=0,
        hit_speed=1.2, first_hit=0.5, attack_range=1.2, sight=5.5, speed=0.0,
        radius=0.5, target_mode="ground", lane="left", color=ENEMY_TINT, letter="K",
    )
    game.units.extend([archer, far])
    assert game._gap(archer, far) <= archer.attack_range
    assert game._choose_target(archer) is far
    assert archer.locked_target is far
    for _ in range(30):
        game.update(0.05)
        if far.hp < 800:
            break
    else:
        raise AssertionError("archer never hit the first troop")
    held = far.hp
    near = Actor(
        kind="knight", side="enemy", x=8.0, y=11.0, hp=800, max_hp=800, damage=0,
        hit_speed=1.2, first_hit=0.5, attack_range=1.2, sight=5.5, speed=0.0,
        radius=0.5, target_mode="ground", lane="left", color=ENEMY_TINT, letter="K",
    )
    game.units.append(near)
    assert game._gap(archer, near) < game._gap(archer, far)
    assert game._choose_target(archer) is far
    for _ in range(40):
        game.update(0.05)
    assert near.hp == 800, near.hp
    assert far.hp < held, far.hp
    # A knight on the same spots still peels onto the closer troop.
    knight = Actor(
        kind="knight", side="player", x=8.0, y=10.0, hp=1766, max_hp=1766, damage=202,
        hit_speed=1.2, first_hit=0.5, attack_range=1.2, sight=5.5, speed=1.0,
        radius=0.5, target_mode="ground", lane="left", color=PLAYER_TINT, letter="K",
    )
    game.units.append(knight)
    assert game._choose_target(knight) is near
    far.hp = 0
    far.alive = False
    game.update(0.05)
    assert far not in game.units
    assert game._choose_target(archer) is near
    assert archer.locked_target is near

    # A cannon and a princess still switch to whichever troop is closer.
    cannon_game = _fresh()
    for tower in cannon_game.towers:
        tower.damage = 0
    cannon = Actor(
        kind="cannon", side="player", x=8.0, y=10.0, hp=824, max_hp=824, damage=202,
        hit_speed=1.0, first_hit=0.9, attack_range=5.5, sight=5.5, speed=0.0,
        radius=0.6, target_mode="troops", lane="left", color=(120, 124, 132), letter="C",
        lifetime=30.0,
    )
    far_c = Actor(
        kind="knight", side="enemy", x=8.0, y=13.5, hp=800, max_hp=800, damage=0,
        hit_speed=1.2, first_hit=0.5, attack_range=1.2, sight=5.5, speed=0.0,
        radius=0.5, target_mode="ground", lane="left", color=ENEMY_TINT, letter="K",
    )
    cannon_game.units.extend([cannon, far_c])
    assert cannon_game._choose_target(cannon) is far_c
    near_c = Actor(
        kind="knight", side="enemy", x=8.0, y=11.0, hp=800, max_hp=800, damage=0,
        hit_speed=1.2, first_hit=0.5, attack_range=1.2, sight=5.5, speed=0.0,
        radius=0.5, target_mode="ground", lane="left", color=ENEMY_TINT, letter="K",
    )
    cannon_game.units.append(near_c)
    assert cannon_game._choose_target(cannon) is near_c
    princess = cannon_game._princess("player", "left")
    princess.damage = 0
    assert cannon_game._gap(princess, far_c) <= princess.attack_range
    assert cannon_game._gap(princess, near_c) < cannon_game._gap(princess, far_c)
    assert cannon_game._choose_target(princess) is near_c
    near_c.hp = 0
    near_c.alive = False
    assert cannon_game._choose_target(princess) is far_c


def test_cannon_spacing():
    """A cannon whose edge would touch another living cannon is rejected."""
    game = _fresh()
    game.ai_on = False
    game.elixir = 10
    radius = CARDS["cannon"].radius
    need = radius + radius
    assert game.try_deploy(game.hand.index("cannon"), 1.5, 2.0)
    elixir = game.elixir
    touch_x = 1.5 + need
    while (touch_x - 1.5) ** 2 > need * need:
        touch_x = math.nextafter(touch_x, 1.5)
    assert (touch_x - 1.5) ** 2 <= need * need
    assert game.try_deploy(game.hand.index("cannon"), touch_x, 2.0) is False
    assert game.try_deploy(game.hand.index("cannon"), 1.5, 2.0) is False
    assert game.elixir == elixir
    assert sum(unit.kind == "cannon" for unit in game.units) == 1
    far_x = 6.0
    assert math.hypot(far_x - 1.5, 0.0) > need
    game.elixir = 10
    assert game.try_deploy(game.hand.index("cannon"), far_x, 2.0)
    game.elixir = 10
    # A troop that would touch a living cannon is rejected. A clear tile is not.
    assert game.try_deploy(game.hand.index("knight"), 1.5, 2.0) is False
    assert game.elixir == 10
    assert game.try_deploy(game.hand.index("knight"), 1.5, 8.0)
    # HP 0 frees the first footprint, so a touching drop is legal again.
    first = next(unit for unit in game.units if unit.kind == "cannon" and abs(unit.x - 1.5) < 0.05)
    first.hp = 0
    first.alive = False
    game.update(0.05)
    game.elixir = 10
    assert game.try_deploy(game.hand.index("cannon"), touch_x, 2.0)
    placed = next(unit for unit in game.units if unit.kind == "cannon" and abs(unit.x - touch_x) < 0.05)
    placed.lifetime = 0.01
    game.update(0.05)
    assert not any(unit.alive and unit.kind == "cannon" and abs(unit.x - touch_x) < 0.05 for unit in game.units)

    enemy = _fresh()
    enemy.ai_on = True
    enemy.enemy_elixir = 10
    enemy.enemy_hand = ["cannon", "cannon", "cannon", "cannon"]
    enemy._random_enemy_tile = lambda: (1.5, 30.0)
    saved_choice = random.choice
    random.choice = lambda options: "cannon"
    try:
        enemy.enemy_wait = 0.0
        enemy.update(0.05)
        assert sum(unit.kind == "cannon" and unit.side == "enemy" for unit in enemy.units) == 1
        enemy.enemy_elixir = 10
        enemy.enemy_wait = 0.0
        enemy._random_enemy_tile = lambda: (touch_x, 30.0)
        enemy.update(0.05)
        assert sum(unit.kind == "cannon" and unit.side == "enemy" for unit in enemy.units) == 1
        assert enemy.enemy_elixir == 10
        enemy.enemy_hand = ["knight", "knight", "knight", "knight"]
        enemy.enemy_elixir = 10
        enemy.enemy_wait = 0.0
        enemy._random_enemy_tile = lambda: (1.5, 22.0)
        random.choice = lambda options: "knight"
        enemy.update(0.05)
        assert any(unit.kind == "knight" and unit.side == "enemy" for unit in enemy.units)
    finally:
        random.choice = saved_choice


def run_headless_tests():
    probe = Game()
    assert pygame.display.get_driver() == "dummy", pygame.display.get_driver()
    del probe
    tests = [
        test_knight_drag_and_march,
        test_all_four_cards_elixir_and_rejects,
        test_elixir_regen_and_cap,
        test_cannon_lifetime_and_targets,
        test_giant_ignores_troops_and_uses_right_bridge,
        test_walk_around_own_tower,
        test_knights_do_not_stack,
        test_archers_cross_the_bridge,
        test_tower_targeting_and_king,
        test_win_lose_and_stop,
        test_pocket_after_left_princess_falls,
        test_projectile_and_clock,
        test_opponent_and_retarget,
        test_archer_locks_current_target,
        test_cannon_spacing,
    ]
    for fn in tests:
        try:
            fn()
        except Exception as exc:
            print("FAIL", fn.__name__)
            raise
        print("PASS", fn.__name__)
    print("ALL PASS", len(tests))
    pygame.quit()


def run_window_smoke():
    """Scripted play on the real display. Same asserts as the pocket and knight drops."""
    game = Game()
    driver = pygame.display.get_driver()
    if driver == "dummy":
        raise SystemExit("window smoke got the dummy video driver")
    game.draw()
    pygame.display.flip()
    pygame.image.save(game.screen, "/tmp/clash_window_start.png")

    _drag(game, _card_center(game, "knight"), game.arena_to_screen(4.5, 10.5))
    assert len(game.units) == 1 and game.elixir == 2.0
    for _ in range(90):
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                raise SystemExit("window closed")
            game.handle_event(event)
        game.update(1.0 / 60.0)
        game.draw()
        pygame.display.flip()
    assert game.units[0].y > 10.5
    pygame.image.save(game.screen, "/tmp/clash_window_walk.png")

    game._damage(game._princess("enemy", "left"), game._princess("enemy", "left").hp)
    game.update(0.05)
    game.elixir = 10
    game.draw()
    pygame.display.flip()
    pygame.image.save(game.screen, "/tmp/clash_window_pocket.png")
    _drag(game, _card_center(game, "knight"), game.arena_to_screen(LEFT_BRIDGE_X, RIVER_Y1 + 0.4))
    assert any(abs(u.y - (RIVER_Y1 + 0.4)) < 0.2 for u in game.units)
    before = len(game.units)
    elixir = game.elixir
    _drag(game, _card_center(game, "cannon"), game.arena_to_screen(RIGHT_BRIDGE_X, RIVER_Y1 + 0.4))
    assert len(game.units) == before and game.elixir == elixir
    for _ in range(20):
        pygame.event.pump()
        game.draw()
        pygame.display.flip()
    print("WINDOW PASS", driver)
    pygame.quit()


def main():
    game = Game()
    clock = pygame.time.Clock()
    running = True
    while running:
        dt = clock.tick(60) / 1000.0
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False
            else:
                game.handle_event(event)
        game.update(dt)
        game.draw()
        pygame.display.flip()
    pygame.quit()


if __name__ == "__main__":
    if "--test" in sys.argv:
        run_headless_tests()
    elif "--window-smoke" in sys.argv:
        run_window_smoke()
    else:
        main()
