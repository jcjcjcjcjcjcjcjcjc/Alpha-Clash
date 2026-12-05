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
#   (hidden stats, in-game values as of 20 Nov 2026).
#
# Archers — https://clashroyale.fandom.com/wiki/Archers
#   Cost 3. Count 2. HP 304 each. Damage 112. Hit speed 0.9 s. First hit 0.5 s.
#   Deploy 1 s. Range 5. Projectile speed 600. Speed Medium (60).
#   The card targets Air & Ground. This arena has no air troops, so they shoot
#   ground units and buildings. Sight 5.5 (wiki history + RoyaleTools).
#   Collision radius 0.5 — https://www.royaletools.com/cards/archers
#
# Giant — https://clashroyale.fandom.com/wiki/Giant
#   Cost 5. HP 3968. Damage 253. Hit speed 1.5 s. First hit 0.5 s. Deploy 1 s.
#   Range 1.2. Speed Slow (45). Targets Buildings. Sight 7.5 (wiki history).
#   Collision radius 0.75 — https://www.royaletools.com/cards/giant
#   The 2 Feb 2026 nerf set HP 4090 -> 3968 (-3%). The wiki table matches that
#   result. https://royaleapi.com/blog/season-80-balance-final-february-2026
#   https://supercell.com/en/games/clashroyale/blog/news/february-balance-changes-26/
#
# Cannon — the Fandom article https://clashroyale.fandom.com/wiki/Cannon still
#   prints hit speed 0.9 s and level-11 damage 212 (DPS 235). That table is
#   stale. RoyaleAPI's December 2025 building comparison already lists Cannon
#   hit time 1.0 s, HP 824, range 5.5, lifetime 30 s:
#   https://royaleapi.com/blog/hero-musketeer-december-2025
#   The April 2026 balance then cut damage 212 -> 202:
#   https://royaleapi.com/blog/season-82-balance-final-april-2026
#   The in-game screen as of 20 Nov 2026 agrees (HP 824, damage 202, DPS 202,
#   hit speed 1 s, lifetime 30 s, range 5.5, first hit 0.9 s, deploy 1 s,
#   sight 5.5, projectile speed 1000, collision radius 0.6):
#   https://www.royaletools.com/cards/cannon
#   This file uses the RoyaleAPI numbers: cost 3, HP 824, damage 202,
#   hit speed 1.0 s, first hit 0.9 s, lifetime 30 s, range 5.5. Targets Ground
#   troops (including tanks). It does not shoot buildings.
#
# King Tower — https://clashroyale.fandom.com/wiki/King%27s_Tower
#   Level 11: HP 4824, damage 109, hit speed 1 s, range 7, targets Air & Ground.
#   This game extends its sight and attack range to 8 tiles.
#   Footprint 4x4, centered on the back, 1 tile off the back edge.
#   Starts inactive. Wakes when it takes damage or either princess on its side
#   is destroyed. Until then it does not shoot.
#
# Princess Towers — https://clashroyale.fandom.com/wiki/Princess_Towers
#   Level 11: HP 3052, damage 109, hit speed 0.8 s, range 7.5, targets
#   Air & Ground. Footprint 3x3. They shoot from the start of the battle.
#   (The page marks the old "princess tower" name as replaced by the Tower
#   Princess troop; the level-11 combat numbers are the ones still published
#   there and they match the tower used in battle.)
#
# Speed unit — https://clashroyale.fandom.com/wiki/User_blog:AesDragon/Hidden_card_stats:_Projectile_travel_speeds
#   The parenthetical speed is tiles per minute. Tiles per second = that / 60.
#   Medium (60) = 1 tile/s. Slow (45) = 0.75 tile/s.
#   A 2023 frame count on Reddit argued for /50 (1.2 and 0.9 tile/s). The wiki
#   definition is the one used here.
#
# Elixir, as specified for this arena and matching the live battle rate:
#   start 5, max 10, +1 every 2.8 seconds.
#
# Arena: 18 by 32 tiles. River is the center band y in [15, 17). Bridges are
# 4 tiles wide under each princess (x in [1.5, 5.5] and [12.5, 16.5]).
# King center is (9, 3) on the player side so the 4x4 sits one tile off the
# back. Each princess is the 3x3 just ahead of that king's front face: centers
# (3.5, 6.5) and (14.5, 6.5). The enemy side is the mirror (y -> 32 - y).

from __future__ import annotations

import math
import os
import heapq
from dataclasses import dataclass, field

# Headless runs set SDL_VIDEODRIVER=dummy before import. No sound is used.
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

import pygame


TILE = 22
ARENA_X = 18.0
ARENA_Y = 32.0
PATH_STEP = 0.5
PROJECTILE_RADIUS = 3 / TILE
RIVER_Y0 = 15.0
RIVER_Y1 = 17.0
LEFT_BRIDGE = (1.5, 5.5)
RIGHT_BRIDGE = (12.5, 16.5)
LEFT_BRIDGE_X = 3.5
RIGHT_BRIDGE_X = 14.5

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
RIVER = (48, 116, 196)
BRIDGE = (168, 132, 78)
GRID = (70, 120, 58)
PLAYER_TINT = (55, 120, 210)
ENEMY_TINT = (196, 64, 64)
INK = (20, 24, 28)
PAPER = (245, 240, 226)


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
    target_mode: str  # "ground" (troops and buildings), "troops", "buildings"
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
KING_RANGE = 8.0
PRINCESS_HP = 3052
PRINCESS_DAMAGE = 109
PRINCESS_HIT_SPEED = 0.8
PRINCESS_RANGE = 7.5
ARROW_SPEED = 600 / TILE

HAND_ORDER = ("knight", "archers", "cannon", "giant")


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
    path: list[tuple[float, float]] = field(default_factory=list, repr=False)
    path_goal: tuple[int, int] | None = None

    def footprint(self):
        half = self.size / 2.0
        return (self.x - half, self.y - half, self.x + half, self.y + half)


@dataclass
class Projectile:
    x: float
    y: float
    target: Actor
    damage: int
    speed: float
    color: tuple


def _side_of(y):
    """-1 player bank, 0 river band, +1 enemy bank."""
    if y < RIVER_Y0:
        return -1
    if y >= RIVER_Y1:
        return 1
    return 0


class Game:
    """Mouse-only arena. Drag a card from the bottom bar onto your half."""

    def __init__(self):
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
            13: pygame.font.Font(None, 13),
            16: pygame.font.Font(None, 16),
            18: pygame.font.Font(None, 18),
            22: pygame.font.Font(None, 22),
            28: pygame.font.Font(None, 28),
            48: pygame.font.Font(None, 48),
        }
        self.elixir = ELIXIR_START
        self.hand = list(HAND_ORDER)
        self.units = []
        self.towers = self._build_towers()
        self.unlocked_deployment_pockets = {}
        self.drag_index = None
        self.drag_pos = (0, 0)
        self.result = None  # "victory" or "defeat"
        self.flashes = []
        self.projectiles = []

    def _build_towers(self):
        towers = []
        layout = (
            ("player", "king", 9.0, 3.0, "", False),
            ("player", "princess", 3.5, 6.5, "left", True),
            ("player", "princess", 14.5, 6.5, "right", True),
            ("enemy", "king", 9.0, 29.0, "", False),
            ("enemy", "princess", 3.5, 25.5, "left", True),
            ("enemy", "princess", 14.5, 25.5, "right", True),
        )
        for side, kind, x, y, lane, active in layout:
            if kind == "king":
                hp, dmg, hit, rng, size = KING_HP, KING_DAMAGE, KING_HIT_SPEED, KING_RANGE, 4.0
                letter = "K"
            else:
                hp, dmg, hit, rng, size = (
                    PRINCESS_HP, PRINCESS_DAMAGE, PRINCESS_HIT_SPEED, PRINCESS_RANGE, 3.0,
                )
                letter = "P"
            color = PLAYER_TINT if side == "player" else ENEMY_TINT
            towers.append(Actor(
                kind=kind, side=side, x=x, y=y, hp=hp, max_hp=hp, damage=dmg,
                hit_speed=hit, first_hit=hit, attack_range=rng, sight=rng,
                speed=0.0, radius=0.0, target_mode="troops", lane=lane,
                color=color, letter=letter, size=size, active=active,
            ))
        return towers

    def _king(self, side):
        for tower in self.towers:
            if tower.kind == "king" and tower.side == side and tower.alive:
                return tower
        return None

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
        width = (self.width - 2 * MARGIN - CARD_GAP * (len(self.hand) - 1)) // len(self.hand)
        rects = []
        x = MARGIN
        for _ in self.hand:
            rects.append(pygame.Rect(x, self.card_top, width, CARD_H))
            x += width + CARD_GAP
        return rects

    def card_rect(self, index):
        return self.card_rects()[index]

    def drop_legal(self, x, y):
        """Allow drops on the player half or inside a destroyed enemy-princess pocket."""
        in_arena = 0 <= x <= ARENA_X and 0 <= y < ARENA_Y
        in_player_half = in_arena and y < RIVER_Y0
        in_unlocked_pocket = any(
            x0 <= x <= x1 and y0 <= y <= y1
            for x0, y0, x1, y1 in self.unlocked_deployment_pockets.values()
        )
        if not (in_player_half or in_unlocked_pocket):
            return False
        for tower in self.towers:
            if not tower.alive:
                continue
            x0, y0, x1, y1 = tower.footprint()
            if x0 <= x <= x1 and y0 <= y <= y1:
                return False
        return True

    def _deployment_positions(self, spec, x, y):
        offsets = (0.0,) if spec.count == 1 else (-0.55, 0.55)
        return [
            (min(ARENA_X - 0.4, max(0.4, x + offset)), y)
            for offset in offsets
        ]

    def _deployment_clear(self, spec, x, y):
        positions = self._deployment_positions(spec, x, y)
        for index, (ax, ay) in enumerate(positions):
            if (
                ax - spec.radius < 0.2
                or ax + spec.radius > ARENA_X - 0.2
                or ay - spec.radius < 0.2
                or ay + spec.radius > ARENA_Y - 0.2
            ):
                return False
            for tower in self.towers:
                if tower.alive and _dist_to_rect(ax, ay, tower.footprint()) < spec.radius:
                    return False
            for unit in self.units:
                if (
                    unit.alive
                    and math.hypot(ax - unit.x, ay - unit.y) < spec.radius + unit.radius
                ):
                    return False
            for bx, by in positions[:index]:
                if math.hypot(ax - bx, ay - by) < spec.radius * 2:
                    return False
        return True

    # --- input -------------------------------------------------------------

    def handle_event(self, event):
        if event.type == pygame.MOUSEBUTTONDOWN and getattr(event, "button", 1) == 1:
            self._press(event.pos)
        elif event.type == pygame.MOUSEMOTION:
            if self.drag_index is not None:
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
        if self.result:
            return
        index = self._card_at(pos)
        if index is None:
            return
        spec = CARDS[self.hand[index]]
        if self.elixir < spec.cost:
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
        if self.result or index >= len(self.hand):
            return
        # Opponent half, the river, off the arena, or back on the card bar.
        if self._on_card_bar(pos):
            return
        x, y = self.screen_to_arena(*pos)
        spec = CARDS[self.hand[index]]
        if not self.drop_legal(x, y):
            return
        if self.elixir < spec.cost:
            return
        if not self._deployment_clear(spec, x, y):
            return
        self.elixir -= spec.cost
        self._deploy(spec, x, y)
        card_id = self.hand.pop(index)
        self.hand.append(card_id)

    def _deploy(self, spec, x, y):
        lane = "left" if x < ARENA_X / 2.0 else "right"
        for ax, ay in self._deployment_positions(spec, x, y):
            kind = "archer" if spec.card_id == "archers" else spec.card_id
            self.units.append(Actor(
                kind=kind, side="player", x=ax, y=ay, hp=spec.hp, max_hp=spec.hp,
                damage=spec.damage, hit_speed=spec.hit_speed, first_hit=spec.first_hit,
                attack_range=spec.attack_range, sight=spec.sight,
                speed=spec.tiles_per_second, radius=spec.radius,
                target_mode=spec.target_mode, lane=lane, color=spec.color,
                letter=spec.letter, deploy_left=1.0, lifetime=spec.lifetime,
            ))

    # --- simulation --------------------------------------------------------

    def update(self, dt):
        if self.result or dt <= 0:
            return
        self.elixir = min(ELIXIR_MAX, self.elixir + dt / ELIXIR_SECONDS)
        # Small steps so a troop cannot tunnel across the river.
        left = dt
        while left > 1e-8:
            step = min(0.05, left)
            self._tick(step)
            left -= step
        self.flashes = [(a, b, c, d, t - dt) for a, b, c, d, t in self.flashes if t - dt > 0]

    def _tick(self, dt):
        for actor in list(self._all()):
            if actor.alive:
                self._update_actor(actor, dt)
        self._update_projectiles(dt)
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

    def _fire(self, actor, target, dt):
        if not actor.engaged:
            actor.engaged = True
            actor.cooldown = actor.first_hit
        actor.cooldown -= dt
        if actor.cooldown > 0:
            return
        if actor.kind in ("archer", "princess"):
            color = (248, 224, 150) if actor.kind == "archer" else (255, 246, 204)
            self.projectiles.append(Projectile(
                x=actor.x,
                y=actor.y,
                target=target,
                damage=actor.damage,
                speed=ARROW_SPEED,
                color=color,
            ))
        else:
            self._damage(target, actor.damage)
            self.flashes.append((actor.x, actor.y, target.x, target.y, 0.12))
        actor.cooldown += actor.hit_speed

    def _update_projectiles(self, dt):
        remaining = []
        for projectile in self.projectiles:
            target = projectile.target
            if not target.alive or target.hp <= 0:
                continue
            dx = target.x - projectile.x
            dy = target.y - projectile.y
            distance = math.hypot(dx, dy)
            travel = min(distance, projectile.speed * dt)
            next_x = projectile.x
            next_y = projectile.y
            if distance > 0:
                next_x += dx / distance * travel
                next_y += dy / distance * travel
            if target.size == 0:
                hit = math.hypot(next_x - target.x, next_y - target.y) <= (
                    target.radius + PROJECTILE_RADIUS
                )
            else:
                hit = _dist_to_rect(next_x, next_y, target.footprint()) <= PROJECTILE_RADIUS
            if hit:
                self._damage(target, projectile.damage)
                continue
            projectile.x = next_x
            projectile.y = next_y
            remaining.append(projectile)
        self.projectiles = remaining

    def _damage(self, target, amount):
        if not target.alive:
            return
        target.hp -= amount
        if target.kind == "king":
            target.active = True
        if target.hp <= 0:
            target.hp = 0
            target.alive = False
            if target.kind == "princess":
                king = self._king(target.side)
                if target.side == "enemy" and king is not None:
                    lane_left, lane_right = (
                        (0.0, ARENA_X / 2.0)
                        if target.lane == "left"
                        else (ARENA_X / 2.0, ARENA_X)
                    )
                    pocket_top = RIVER_Y1
                    pocket_bottom = king.y - king.size / 2.0 - 3.0
                    if pocket_bottom > pocket_top:
                        self.unlocked_deployment_pockets[target.lane] = (
                            lane_left,
                            pocket_top,
                            lane_right,
                            pocket_bottom,
                        )
                if king is not None:
                    king.active = True

    def _finish_deaths(self):
        player_king = next((t for t in self.towers if t.kind == "king" and t.side == "player"), None)
        enemy_king = next((t for t in self.towers if t.kind == "king" and t.side == "enemy"), None)
        if player_king is not None and player_king.hp <= 0:
            self.result = "defeat"
        elif enemy_king is not None and enemy_king.hp <= 0:
            self.result = "victory"
        self.units = [u for u in self.units if u.alive and u.hp > 0]
        self.towers = [t for t in self.towers if t.alive and t.hp > 0]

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
        foes = [other for other in self._all() if self._foe_ok(actor, other)]
        seen = [other for other in foes if self._gap(actor, other) <= actor.sight]
        if actor.target_mode == "buildings":
            if seen:
                return min(seen, key=lambda other: self._gap(actor, other))
            return self._lane_objective(actor)
        if seen:
            return min(seen, key=lambda other: self._gap(actor, other))
        if actor.speed <= 0:
            return None
        return self._lane_objective(actor)

    def _lane_objective(self, actor):
        enemy = "enemy" if actor.side == "player" else "player"
        for tower in self.towers:
            if (
                tower.alive and tower.side == enemy and tower.kind == "princess"
                and tower.lane == actor.lane
            ):
                return tower
        king = self._king(enemy)
        if king is not None:
            return king
        for tower in self.towers:
            if tower.alive and tower.side == enemy and tower.kind == "princess":
                return tower
        return None

    def _gap(self, actor, other):
        """Distance from actor's center to the other body's edge."""
        if other.kind in ("king", "princess"):
            return _dist_to_rect(actor.x, actor.y, other.footprint())
        return max(0.0, math.hypot(actor.x - other.x, actor.y - other.y) - other.radius)

    def _waypoint(self, actor, goal):
        """Next step toward goal. Ground units cross only on a bridge."""
        gx, gy = goal.x, goal.y
        if _side_of(actor.y) == _side_of(gy) and _side_of(actor.y) != 0:
            return gx, gy
        bx = LEFT_BRIDGE_X if actor.lane == "left" else RIGHT_BRIDGE_X
        # A building on the other flank (a cannon, the far princess) pulls
        # the troop onto that flank's bridge. The king stays on the home bridge.
        if goal.kind != "king" and (goal.kind != "princess" or goal.lane != actor.lane):
            bx = LEFT_BRIDGE_X if gx < ARENA_X / 2.0 else RIGHT_BRIDGE_X
        alignment_radius = max(0.35, actor.radius + 0.1)
        if actor.y < RIVER_Y0:
            entrance = RIVER_Y0 - 0.2
            if math.hypot(actor.x - bx, actor.y - entrance) < alignment_radius:
                return bx, RIVER_Y1 + 0.2
            return bx, entrance
        if actor.y >= RIVER_Y1:
            entrance = RIVER_Y1 + 0.2
            if math.hypot(actor.x - bx, actor.y - entrance) < alignment_radius:
                return bx, RIVER_Y0 - 0.2
            return bx, entrance
        if gy >= RIVER_Y1:
            return bx, RIVER_Y1 + 0.2
        return bx, RIVER_Y0 - 0.2

    def _in_water(self, x, y):
        if y < RIVER_Y0 or y >= RIVER_Y1:
            return False
        on_left = LEFT_BRIDGE[0] <= x <= LEFT_BRIDGE[1]
        on_right = RIGHT_BRIDGE[0] <= x <= RIGHT_BRIDGE[1]
        return not (on_left or on_right)

    def _blocked(self, x, y, actor):
        radius = actor.radius
        if (
            x - radius < 0.2
            or x + radius > ARENA_X - 0.2
            or y - radius < 0.2
            or y + radius > ARENA_Y - 0.2
        ):
            return True
        if self._in_water(x, y):
            return True
        for tower in self.towers:
            if not tower.alive:
                continue
            if _dist_to_rect(x, y, tower.footprint()) < radius:
                return True
        for other in self.units:
            if other is actor or not other.alive:
                continue
            if math.hypot(x - other.x, y - other.y) < radius + other.radius:
                return True
        return False

    def _try_move(self, actor, tx, ty, dt):
        dx = tx - actor.x
        dy = ty - actor.y
        dist = math.hypot(dx, dy)
        if dist < 1e-6:
            return True
        step = min(dist, actor.speed * dt)
        if step <= 0:
            return False
        nx = actor.x + dx / dist * step
        ny = actor.y + dy / dist * step
        if not self._blocked(nx, ny, actor):
            actor.x, actor.y = nx, ny
            return True
        if abs(dx) > 1e-6 and not self._blocked(nx, actor.y, actor):
            actor.x = nx
            return True
        if abs(dy) > 1e-6 and not self._blocked(actor.x, ny, actor):
            actor.y = ny
            return True
        return False

    def _find_path(self, actor, tx, ty):
        columns = int(ARENA_X / PATH_STEP)
        rows = int(ARENA_Y / PATH_STEP)
        open_nodes = []
        for row in range(rows):
            y = (row + 0.5) * PATH_STEP
            for column in range(columns):
                x = (column + 0.5) * PATH_STEP
                if not self._blocked(x, y, actor):
                    open_nodes.append((column, row, x, y))
        if not open_nodes:
            return []

        def distance_to(node, x, y):
            return (node[2] - x) ** 2 + (node[3] - y) ** 2

        start = min(open_nodes, key=lambda node: distance_to(node, actor.x, actor.y))
        goal = min(open_nodes, key=lambda node: distance_to(node, tx, ty))
        start_cell = (start[0], start[1])
        goal_cell = (goal[0], goal[1])
        open_cells = {(node[0], node[1]) for node in open_nodes}

        def heuristic(cell):
            return math.hypot(goal_cell[0] - cell[0], goal_cell[1] - cell[1])

        frontier = [(heuristic(start_cell), start_cell)]
        came_from = {}
        costs = {start_cell: 0.0}
        directions = (
            (-1, 0), (1, 0), (0, -1), (0, 1),
            (-1, -1), (-1, 1), (1, -1), (1, 1),
        )
        while frontier:
            priority, current = heapq.heappop(frontier)
            if priority > costs[current] + heuristic(current) + 1e-9:
                continue
            if current == goal_cell:
                break
            for dx, dy in directions:
                neighbor = (current[0] + dx, current[1] + dy)
                if neighbor not in open_cells:
                    continue
                if dx and dy and (
                    (current[0] + dx, current[1]) not in open_cells
                    or (current[0], current[1] + dy) not in open_cells
                ):
                    continue
                move_cost = math.sqrt(2) if dx and dy else 1.0
                new_cost = costs[current] + move_cost
                if new_cost >= costs.get(neighbor, float("inf")):
                    continue
                costs[neighbor] = new_cost
                came_from[neighbor] = current
                heapq.heappush(frontier, (new_cost + heuristic(neighbor), neighbor))
        if goal_cell not in came_from and goal_cell != start_cell:
            return []

        path = []
        cell = goal_cell
        while cell != start_cell:
            path.append(((cell[0] + 0.5) * PATH_STEP, (cell[1] + 0.5) * PATH_STEP))
            cell = came_from[cell]
        path.reverse()
        return path

    def _move_toward(self, actor, tx, ty, dt):
        if dt <= 0:
            return
        goal_key = (round(tx / PATH_STEP), round(ty / PATH_STEP))
        if actor.path_goal != goal_key:
            actor.path.clear()
            actor.path_goal = None
        while actor.path and math.hypot(
            actor.path[0][0] - actor.x, actor.path[0][1] - actor.y
        ) < 0.02:
            actor.path.pop(0)
        if actor.path:
            if self._try_move(actor, *actor.path[0], dt):
                if math.hypot(
                    actor.path[0][0] - actor.x, actor.path[0][1] - actor.y
                ) < 0.02:
                    actor.path.pop(0)
                return
            actor.path.clear()
            actor.path_goal = None
        if self._try_move(actor, tx, ty, dt):
            return
        actor.path = self._find_path(actor, tx, ty)
        actor.path_goal = goal_key
        if actor.path and self._try_move(actor, *actor.path[0], dt):
            if math.hypot(
                actor.path[0][0] - actor.x, actor.path[0][1] - actor.y
            ) < 0.02:
                actor.path.pop(0)

    # --- drawing -----------------------------------------------------------

    def draw(self):
        self.screen.fill((28, 36, 32))
        self._draw_arena()
        self._draw_actors()
        self._draw_projectiles()
        self._draw_flashes()
        self._draw_ghost()
        self._draw_hud()
        if self.result:
            self._draw_result()

    def _draw_arena(self):
        self.screen.fill(GRASS_PLAYER, self._arena_rect(0, 0, ARENA_X, RIVER_Y0))
        self.screen.fill(GRASS_ENEMY, self._arena_rect(0, RIVER_Y1, ARENA_X, ARENA_Y))
        river = self._arena_rect(0, RIVER_Y0, ARENA_X, RIVER_Y1)
        self.screen.fill(RIVER, river)
        for x0, x1 in (LEFT_BRIDGE, RIGHT_BRIDGE):
            self.screen.fill(BRIDGE, self._arena_rect(x0, RIVER_Y0, x1, RIVER_Y1))
        deploy_zones = [
            (0.0, 0.0, ARENA_X, RIVER_Y0),
            *self.unlocked_deployment_pockets.values(),
        ]
        for zone in deploy_zones:
            zone_rect = self._arena_rect(*zone)
            overlay = pygame.Surface(zone_rect.size, pygame.SRCALPHA)
            overlay.fill((*PLAYER_TINT, 55))
            self.screen.blit(overlay, zone_rect.topleft)
            pygame.draw.rect(self.screen, PLAYER_TINT, zone_rect, 1)
        for pocket in self.unlocked_deployment_pockets.values():
            pocket_rect = self._arena_rect(*pocket)
            self._label("DEPLOY", 13, PAPER, pocket_rect.center)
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

    def _draw_actors(self):
        for tower in self.towers:
            rect = self._arena_rect(*tower.footprint())
            color = tower.color if tower.active else (110, 116, 124)
            pygame.draw.rect(self.screen, color, rect)
            pygame.draw.rect(self.screen, INK, rect, 2)
            name = "King" if tower.kind == "king" else "Princess"
            if tower.kind == "king" and not tower.active:
                name = "King idle"
            cx, cy = rect.center
            self._label(name, 16, PAPER, (cx, cy - 8))
            self._label(str(tower.hp), 16, PAPER, (cx, cy + 10))
        for unit in self.units:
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
            bar_width = max(24, radius * 2 + 8)
            health_bar = pygame.Rect(
                center[0] - bar_width // 2,
                center[1] - radius - 9,
                bar_width,
                5,
            )
            pygame.draw.rect(self.screen, (48, 40, 42), health_bar)
            health_fraction = max(0.0, min(1.0, unit.hp / unit.max_hp))
            if health_fraction:
                fill = health_bar.copy()
                fill.width = round(health_bar.width * health_fraction)
                pygame.draw.rect(self.screen, (92, 210, 102), fill)
            pygame.draw.rect(self.screen, INK, health_bar, 1)

    def _draw_flashes(self):
        for x0, y0, x1, y1, _timer in self.flashes:
            pygame.draw.line(
                self.screen, (255, 236, 160),
                self.arena_to_screen(x0, y0), self.arena_to_screen(x1, y1), 2,
            )

    def _draw_projectiles(self):
        for projectile in self.projectiles:
            sx, sy = self.arena_to_screen(projectile.x, projectile.y)
            center = (int(sx), int(sy))
            tx, ty = projectile.target.x, projectile.target.y
            dx, dy = projectile.x - tx, projectile.y - ty
            distance = math.hypot(dx, dy)
            if distance > 0:
                tail = self.arena_to_screen(
                    projectile.x + dx / distance * 0.3,
                    projectile.y + dy / distance * 0.3,
                )
                pygame.draw.line(self.screen, projectile.color, center, tail, 3)
            pygame.draw.circle(self.screen, PAPER, center, 3)

    def _draw_ghost(self):
        if self.drag_index is None:
            return
        spec = CARDS[self.hand[self.drag_index]]
        x, y = self.screen_to_arena(*self.drag_pos)
        legal = (
            self.drop_legal(x, y)
            and self.elixir >= spec.cost
            and self._deployment_clear(spec, x, y)
        )
        color = spec.color if legal else (180, 60, 60)
        if 0 <= x <= ARENA_X and 0 <= y <= ARENA_Y:
            for ax, ay in self._deployment_positions(spec, x, y):
                sx, sy = self.arena_to_screen(ax, ay)
                radius = max(8, int(spec.radius * TILE))
                center = (int(sx), int(sy))
                if spec.card_id == "cannon":
                    rect = pygame.Rect(0, 0, radius * 2, radius * 2)
                    rect.center = center
                    pygame.draw.rect(self.screen, color, rect, 2)
                else:
                    pygame.draw.circle(self.screen, color, center, radius, 2)
        else:
            pygame.draw.circle(self.screen, color, self.drag_pos, 14, 2)

    def _draw_hud(self):
        title = self.fonts[22].render("Elixir  %d / 10" % int(self.elixir), True, PAPER)
        self.screen.blit(title, (MARGIN, MARGIN))
        hint = self.fonts[16].render(
            "Drag a card onto your half or an unlocked pocket",
            True,
            (210, 214, 200),
        )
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
            base = (64, 78, 112) if affordable else (58, 60, 64)
            pygame.draw.rect(self.screen, base, rect, border_radius=6)
            outline = (240, 210, 70) if index == self.drag_index else INK
            pygame.draw.rect(self.screen, outline, rect, 2, border_radius=6)
            pygame.draw.circle(self.screen, (150, 70, 190), (rect.x + 16, rect.y + 16), 11)
            cost = self.fonts[18].render(str(spec.cost), True, PAPER)
            self.screen.blit(cost, cost.get_rect(center=(rect.x + 16, rect.y + 16)))
            name = self.fonts[18].render(spec.name, True, PAPER if affordable else (160, 160, 160))
            self.screen.blit(name, name.get_rect(center=(rect.centerx, rect.centery + 8)))
            sub = self.fonts[13].render("Lv 11", True, (200, 206, 198))
            self.screen.blit(sub, sub.get_rect(center=(rect.centerx, rect.bottom - 14)))

    def _draw_result(self):
        banner = pygame.Rect(0, 0, 280, 70)
        banner.center = (self.width // 2, self.arena_top + int(ARENA_Y) * TILE // 2)
        won = self.result == "victory"
        pygame.draw.rect(self.screen, (20, 90, 40) if won else (120, 32, 32), banner)
        pygame.draw.rect(self.screen, PAPER, banner, 3)
        text = "VICTORY" if won else "DEFEAT"
        label = self.fonts[48].render(text, True, PAPER)
        self.screen.blit(label, label.get_rect(center=banner.center))

    def _label(self, text, size, color, center):
        image = self.fonts[size].render(text, True, color)
        rect = image.get_rect(center=(int(center[0]), int(center[1])))
        self.screen.blit(image, rect)


def _dist_to_rect(x, y, rect):
    x0, y0, x1, y1 = rect
    cx = min(max(x, x0), x1)
    cy = min(max(y, y0), y1)
    return math.hypot(x - cx, y - cy)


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
    main()
