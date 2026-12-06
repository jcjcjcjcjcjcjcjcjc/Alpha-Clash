"""PPO agent for the pygame Clash Royale simulator.

`python train_clash.py` loads docs/clash_ppo2.zip and keeps training. It does
not start a new network. `--play` loads that same zip.

The default trainer's opponent is the random player already in the game: it
waits a random few seconds, then plays a random affordable card on a random
legal tile. That timer still runs inside the sim. Combat, projectiles, and
elixir are not skipped.

`python train_clash.py --self-play` does not use that random opponent. It
loads this same zip, then plays one Gaussian perturbation of the current
parent against that unperturbed parent. The noise scale is
SELF_PLAY_ENT_COEF, the same constant assigned to the self-play model's
ent_coef. The random-bot trainer uses ENT_COEF.
Each trial samples one child. The previous loop played two matches per
trial and stopped at `timesteps` decision steps or `minutes` of wall clock.
This loop starts half that many trials. Each trial is five matches, so the
decision-step cap is 5/4 of `timesteps` and the wall-clock cap is 5/4 of
`minutes`. The random-bot trainer still uses the full `timesteps` and
`minutes`. The child replaces the parent only when it wins at least 4 of
the 5 matches. A draw is not a win. Otherwise the parent stays. The run
prints how many of those 5-game series were won, meaning children with 4
or 5 wins. The two best distinct kept children are also written to
clash_ppo2_a.zip and clash_ppo2_b.zip when that run finishes.
clash_ppo2.zip is overwritten only when a fresh 20-match eval against the
random bot wins more games than the same eval of the weights loaded at the
start. Clean wins do not count. Importing this file does not start that loop.

`python train_clash.py --watch-top2` loads those two zips and plays one
windowed match, A on the player side and B as the mirrored opponent. It does
not train.

Hyperparameters. Random-bot ent_coef is ENT_COEF. Self-play ent_coef is
SELF_PLAY_ENT_COEF, also the standard deviation of the Gaussian noise on
self-play child weights. train() assigns gamma and ent_coef after PPO.load:

    algorithm     Stable-Baselines3 PPO, MlpPolicy
    learning_rate 3e-4
    n_steps       4096
    batch_size    512
    n_epochs      10
    gamma         0.93
    gae_lambda    0.95
    clip_range    0.2
    ent_coef      0.12 for the random-bot trainer
    self-play     ent_coef 0.24 for model.ent_coef and child noise
    vf_coef       0.5

Each env step advances 2.0 seconds of match time. Action 0 plays nothing.
The other actions pick one of the four hand slots and a deploy point:
a 4 by 4 grid on the player half, plus four pocket tiles.

Reward, per step, same shaping as before, plus a small explore bonus and a
clear perfect-win bonus:
    + opposing tower HP removed / 1000
    - own tower HP removed / 500
    + opposing troop HP removed / 250    (knight, archer, giant)
    - own troop HP removed / 8000
    - 0.05 while elixir is capped at 10
    - 0.10 for an illegal action, including a cannon dropped on a blocked cell
    - 3.0 for each player tower destroyed this step
    + 1.12 when a legal deploy's card differs from the previous legal deploy
    + 0.168 when a legal deploy's tile differs from the previous legal deploy
    + 0.10 for each decision a card has gone unused, paid when it is played
    - 0.30 for a legal deploy with no enemy troop inside that card's range,
      unless elixir is already at 10
    + 1 victory / -1 defeat / 0 draw when the match ends
    + 8 extra when the match is a win and all 3 player towers are standing
The card-variety bonus is 1.12. A card left unused keeps stacking 0.10 per decision until it is played.

`python train_clash.py` loads clash_ppo2.zip and trains about 200_000 more
steps, or about 30 minutes, whichever is shorter. Before and after that
session it plays 20 deterministic matches against the random opponent. The
zip is overwritten only when the new win count is strictly higher. Otherwise
the file on disk is left as-is. `--play` always loads clash_ppo2.zip.

Observation is one flat Box in [-1, 1]: both elixirs, time left, six tower
HP fractions, four hand costs, a one-hot of the four cards in hand, two
pocket-open flags, then 16 padded units (x, y, hp fraction, side, kind).
"""

from __future__ import annotations

import argparse
import importlib.util
import os
import sys
import time

import numpy as np

GAME_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "Clash_Simulator.py")
MODEL_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "clash_ppo2.zip")
CHAMPION_A_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "clash_ppo2_a.zip")
CHAMPION_B_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "clash_ppo2_b.zip")

# 4 x 4 on the player's half. Checked against the towers so a fresh match
# accepts every one of these. y grows toward the opponent.
HALF_POSITIONS = tuple(
    (x, y)
    for x in (1.5, 6.0, 12.0, 16.5)
    for y in (2.0, 9.0, 11.5, 14.0)
)
# Used only once that lane's enemy princess has fallen. Until then the game
# rejects them and the env punishes the action.
POCKET_POSITIONS = (
    (3.0, 18.2),
    (3.0, 21.5),
    (15.0, 18.2),
    (15.0, 21.5),
)
POSITIONS = HALF_POSITIONS + POCKET_POSITIONS

STEP_SECONDS = 2.0
MAX_UNITS = 16
UNIT_FEATURES = 8  # x, y, hp fraction, side, four kind bits
KINDS = ("knight", "archer", "giant", "cannon")

# elixir, enemy elixir, time, 6 towers, 4 costs, 16 one-hot, 2 pockets, units
OBS_DIM = 2 + 1 + 6 + 4 + (4 * 4) + 2 + MAX_UNITS * UNIT_FEATURES

TOWER_SCALE = 1000.0
# Damage to our towers costs twice the enemy-tower chip weight.
TAKEN_TOWER_SCALE = 500.0
# Split from the old shared 1/2000 troop weight.
# Enemy troop HP removed is 1/250; own troop HP lost stays 1/8000.
ENEMY_TROOP_SCALE = 250.0
OWN_TROOP_SCALE = 8000.0
LEAK_PENALTY = 0.05
ILLEGAL_PENALTY = 0.10
WIN_BONUS = 1.0
LOSS_PENALTY = 1.0
# Extra end-of-match bonus: a win that still has king and both princesses.
PERFECT_WIN_BONUS = 8.0
# Charged once, on the step a player tower actually falls.
TOWER_LOST_PENALTY = 3.0
# Legal-deploy variety. The idle bonus stacks once per decision the card sits out.
EXPLORE_CARD = 1.12
EXPLORE_TILE = 0.168
IDLE_PER_STEP = 0.10
# A deploy with no enemy troop in that card's range. Skipped while elixir is full.
NO_TARGET_PENALTY = 0.30

LEARNING_RATE = 3e-4
N_STEPS = 4096
BATCH_SIZE = 512
N_EPOCHS = 10
GAMMA = 0.93
GAE_LAMBDA = 0.95
CLIP_RANGE = 0.2
ENT_COEF = 0.12
# Self-play only. The random-bot trainer keeps ENT_COEF.
SELF_PLAY_ENT_COEF = 0.24
VF_COEF = 0.5
TOTAL_TIMESTEPS = 200_000
EVAL_MATCHES = 20
WALL_MINUTES = 30.0
# One self-play trial. The child plays the unperturbed parent this many
# times and replaces it only with at least SERIES_WINS_TO_KEEP wins.
SERIES_MATCHES = 5
SERIES_WINS_TO_KEEP = 4


def configure_display(play):
    """Training never opens a window. --play and --watch-top2 use DISPLAY when it exists."""
    os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
    if play and os.environ.get("DISPLAY"):
        os.environ.pop("SDL_VIDEODRIVER", None)
        return
    os.environ.setdefault("SDL_VIDEODRIVER", "dummy")


def load_game():
    spec = importlib.util.spec_from_file_location("clash_royale_game", GAME_PATH)
    module = importlib.util.module_from_spec(spec)
    # dataclass looks the class up in sys.modules while the file is loading.
    sys.modules["clash_royale_game"] = module
    spec.loader.exec_module(module)
    return module


def observe(game):
    """Flat float vector. Empty unit slots stay at 0."""
    return observe_side(game, "player")


def observe_side(game, side):
    """Same vector as observe(), from that side's point of view.

    The enemy view is mirrored across the river: its elixir, towers, and hand
    come first, and unit y is measured from its own back edge.
    """
    own = "enemy" if side == "enemy" else "player"
    other = "player" if side == "enemy" else "enemy"
    own_elixir = game.enemy_elixir if side == "enemy" else game.elixir
    other_elixir = game.elixir if side == "enemy" else game.enemy_elixir
    values = [
        own_elixir / game_mod.ELIXIR_MAX,
        other_elixir / game_mod.ELIXIR_MAX,
        game.time_left / game_mod.MATCH_SECONDS,
    ]
    for tower_side, kind, lane in (
        (own, "king", ""),
        (own, "princess", "left"),
        (own, "princess", "right"),
        (other, "king", ""),
        (other, "princess", "left"),
        (other, "princess", "right"),
    ):
        values.append(_tower_fraction(game, tower_side, kind, lane))
    hand = list(game.enemy_hand if side == "enemy" else game.hand)
    for card_id in hand:
        values.append(game_mod.CARDS[card_id].cost / 5.0)
    for card_id in hand:
        for name in game_mod.HAND_ORDER:
            values.append(1.0 if card_id == name else 0.0)
    if side == "enemy":
        values.append(1.0 if game._enemy_pocket_open("left") else 0.0)
        values.append(1.0 if game._enemy_pocket_open("right") else 0.0)
    else:
        values.append(1.0 if game._pocket_open("left") else 0.0)
        values.append(1.0 if game._pocket_open("right") else 0.0)

    def view_y(unit):
        if side == "enemy":
            return game_mod.ARENA_Y - unit.y
        return unit.y

    units = [unit for unit in game.units if unit.alive and unit.hp > 0]
    units.sort(key=lambda unit: (abs(view_y(unit) - 16.0), 0 if unit.side == own else 1))
    for unit in units[:MAX_UNITS]:
        kind_bits = [1.0 if unit.kind == name else 0.0 for name in KINDS]
        values.extend((
            unit.x / game_mod.ARENA_X,
            view_y(unit) / game_mod.ARENA_Y,
            0.0 if unit.max_hp <= 0 else unit.hp / float(unit.max_hp),
            1.0 if unit.side == own else -1.0,
            *kind_bits,
        ))
    values.extend([0.0] * UNIT_FEATURES * (MAX_UNITS - min(len(units), MAX_UNITS)))
    obs = np.asarray(values, dtype=np.float32)
    if obs.shape != (OBS_DIM,):
        raise RuntimeError("observation length %s != %s" % (obs.shape, OBS_DIM))
    return obs


def _tower_fraction(game, side, kind, lane):
    for tower in game.towers:
        if tower.side != side or tower.kind != kind:
            continue
        if kind == "princess" and tower.lane != lane:
            continue
        if tower.max_hp <= 0:
            return 0.0
        return tower.hp / float(tower.max_hp)
    return 0.0


def player_towers_standing(game):
    """How many of the player's king and two princess towers are still up."""
    standing = 0
    for kind, lane in (("king", ""), ("princess", "left"), ("princess", "right")):
        if _tower_fraction(game, "player", kind, lane) > 0.0:
            standing += 1
    return standing


def _action_choice(action):
    """Hand slot and tile for a deploy action. None when the action plays nothing."""
    action = int(action)
    if action <= 0:
        return None
    index = action - 1
    npos = len(POSITIONS)
    if index < 0 or index >= 4 * npos:
        return None
    return index // npos, POSITIONS[index % npos]


def _enemy_in_range(game, card_id, x, y):
    """True when an enemy troop is inside this card's attack range of the drop.

    Enemy cannons count only for the cannon card, which can shoot them.
    """
    reach = game_mod.CARDS[card_id].attack_range
    for unit in game.units:
        if unit.side != "enemy" or not unit.alive or unit.hp <= 0:
            continue
        if unit.kind == "cannon" and card_id != "cannon":
            continue
        dx = unit.x - x
        dy = unit.y - y
        if (dx * dx + dy * dy) ** 0.5 <= reach + unit.radius:
            return True
    return False


def apply_action(game, action):
    """Return True when the action is legal. Action 0 is always legal."""
    return apply_action_side(game, action, "player")


def apply_action_side(game, action, side):
    """Wait, or a hand slot plus a tile. The enemy uses the mirrored tile."""
    action = int(action)
    if action == 0:
        return True
    index = action - 1
    npos = len(POSITIONS)
    if index < 0 or index >= 4 * npos:
        return False
    hand_index = index // npos
    x, y = POSITIONS[index % npos]
    if side == "enemy":
        y = game_mod.ARENA_Y - y
        return game.try_deploy_side("enemy", hand_index, x, y)
    return game.try_deploy(hand_index, x, y)


def step_reward(game, before_towers, before_units, before_towers_lost, illegal):
    dealt_towers = game.tower_damage["player"] - before_towers["player"]
    taken_towers = game.tower_damage["enemy"] - before_towers["enemy"]
    dealt_troops = game.unit_damage["player"] - before_units["player"]
    taken_troops = game.unit_damage["enemy"] - before_units["enemy"]
    reward = dealt_towers / TOWER_SCALE - taken_towers / TAKEN_TOWER_SCALE
    reward += dealt_troops / ENEMY_TROOP_SCALE
    reward -= taken_troops / OWN_TROOP_SCALE
    towers_lost = game.towers_destroyed["enemy"] - before_towers_lost
    if towers_lost > 0:
        reward -= TOWER_LOST_PENALTY * towers_lost
    if game.elixir >= game_mod.ELIXIR_MAX - 1e-6:
        reward -= LEAK_PENALTY
    if illegal:
        reward -= ILLEGAL_PENALTY
    if game.result == "victory":
        reward += WIN_BONUS
        if player_towers_standing(game) == 3:
            reward += PERFECT_WIN_BONUS
    elif game.result == "defeat":
        reward -= LOSS_PENALTY
    return float(reward)


# Filled in by main() before the env class is instantiated.
game_mod = None


def _require_game():
    if game_mod is None:
        raise RuntimeError("game module is not loaded")
    return game_mod


class ClashEnv:
    """Built after gymnasium is imported so this file can document itself cheaply."""


def build_env_class():
    import gymnasium as gym
    from gymnasium import spaces

    class Env(gym.Env):
        metadata = {"render_modes": ["human", "rgb_array"]}

        def __init__(self, render_mode=None):
            _require_game()
            super().__init__()
            self.render_mode = render_mode
            self.game = game_mod.Game(headless=render_mode != "human")
            self.action_space = spaces.Discrete(1 + 4 * len(POSITIONS))
            self.observation_space = spaces.Box(
                low=-1.0, high=1.0, shape=(OBS_DIM,), dtype=np.float32,
            )
            self.prev_card = None
            self.prev_cell = None
            self.card_idle = {name: 0 for name in KINDS}

        def reset(self, *, seed=None, options=None):
            super().reset(seed=seed)
            if seed is not None:
                import random
                random.seed(seed)
            self.game.reset_match()
            self.prev_card = None
            self.prev_cell = None
            self.card_idle = {name: 0 for name in KINDS}
            return observe(self.game), {}

        def step(self, action):
            choice = _action_choice(action)
            card_id = None
            cell = None
            if choice is not None:
                hand_index, cell = choice
                if 0 <= hand_index < len(self.game.hand):
                    card_id = self.game.hand[hand_index]
            leaking = self.game.elixir >= game_mod.ELIXIR_MAX - 1e-6
            legal = apply_action(self.game, action)
            before_towers = dict(self.game.tower_damage)
            before_units = dict(self.game.unit_damage)
            before_towers_lost = self.game.towers_destroyed["enemy"]
            self.game.update(STEP_SECONDS)
            reward = step_reward(
                self.game, before_towers, before_units, before_towers_lost, not legal,
            )
            if legal and card_id is not None:
                if self.prev_card is not None and card_id != self.prev_card:
                    reward += EXPLORE_CARD
                if self.prev_cell is not None and cell != self.prev_cell:
                    reward += EXPLORE_TILE
                reward += IDLE_PER_STEP * self.card_idle.get(card_id, 0)
                if (
                    not leaking
                    and cell is not None
                    and not _enemy_in_range(self.game, card_id, cell[0], cell[1])
                ):
                    reward -= NO_TARGET_PENALTY
                for name in KINDS:
                    self.card_idle[name] = self.card_idle.get(name, 0) + 1
                self.card_idle[card_id] = 0
                self.prev_card = card_id
                self.prev_cell = cell
            terminated = self.game.result is not None
            info = {
                "illegal": not legal,
                "result": self.game.result,
                "elixir": self.game.elixir,
            }
            return observe(self.game), reward, terminated, False, info

        def render(self):
            self.game.draw()
            if self.render_mode == "human":
                import pygame
                pygame.display.flip()
            return np.transpose(pygame_surface_array(self.game), (1, 0, 2))

        def close(self):
            return None

    return Env


def pygame_surface_array(game):
    import pygame
    return pygame.surfarray.array3d(game.screen)


def smoke(env_cls):
    """Reset, take one random action, and confirm a legal drop is accepted."""
    env = env_cls()
    obs, _info = env.reset(seed=0)
    assert env.observation_space.contains(obs), obs.shape
    action = int(env.action_space.sample())
    obs2, reward, terminated, truncated, info = env.step(action)
    assert env.observation_space.contains(obs2)
    assert not truncated
    # Hand slot 0 is the knight at the start of a match, and the first grid
    # point sits on open player grass.
    env.reset()
    _obs3, reward_ok, _term, _trunc, info_ok = env.step(1)
    assert info_ok["illegal"] is False, info_ok
    assert info_ok["elixir"] < 5.0
    print(
        "SMOKE ok  obs", tuple(obs.shape),
        "random_action", action,
        "reward", round(reward, 4),
        "terminated", terminated,
        "legal_drop_reward", round(reward_ok, 4),
        flush=True,
    )
    env.close()


def _save_main_if_more_wins(model, before_wins, after_wins):
    """Overwrite clash_ppo2.zip only when the new win count is strictly higher.

    Clean wins are ignored. A tie or a drop leaves the file untouched and
    does not write a fallback zip.
    """
    if after_wins > before_wins:
        model.save(MODEL_PATH)
        print(
            "SAVED", MODEL_PATH,
            "wins %d -> %d" % (before_wins, after_wins),
            flush=True,
        )
        return True
    print(
        "KEPT", MODEL_PATH,
        "wins %d -> %d" % (before_wins, after_wins),
        flush=True,
    )
    return False


def train(env_cls, timesteps, minutes):
    from stable_baselines3 import PPO
    from stable_baselines3.common.callbacks import BaseCallback
    from stable_baselines3.common.monitor import Monitor
    from stable_baselines3.common.vec_env import DummyVecEnv

    if not os.path.exists(MODEL_PATH):
        raise SystemExit("missing model to continue: %s" % MODEL_PATH)

    class Continue(BaseCallback):
        def __init__(self, start_ts, budget):
            super().__init__()
            self.start_ts = start_ts
            self.budget = budget
            self.t0 = time.time()
            self.stop_reason = None

        def _on_step(self):
            if time.time() - self.t0 >= self.budget:
                self.stop_reason = "time"
                return False
            return True

        def _on_rollout_end(self):
            buffer = self.model.ep_info_buffer
            if buffer is None or len(buffer) == 0:
                print("ep_rew_mean n/a (no finished episode yet)", flush=True)
                return True
            rewards = [float(ep["r"]) for ep in buffer]
            print(
                "ep_rew_mean %.3f  episodes %d  last %.3f"
                % (float(np.mean(rewards)), len(rewards), rewards[-1]),
                flush=True,
            )
            return True

    def make():
        return Monitor(env_cls())

    env = DummyVecEnv([make])
    model = PPO.load(MODEL_PATH, env=env, device="cpu")
    model.gamma = GAMMA
    model.ent_coef = ENT_COEF
    before_wins, before_clean = evaluate(model, env_cls)
    print(
        "BEFORE", MODEL_PATH,
        "wins=%d/%d clean=%d (clean ignored)"
        % (before_wins, EVAL_MATCHES, before_clean),
        flush=True,
    )
    start_ts = int(model.num_timesteps)
    print("CONTINUE from", MODEL_PATH, "loaded_timesteps", start_ts, flush=True)
    started = time.time()
    callback = Continue(start_ts, minutes * 60.0)
    model.learn(
        total_timesteps=start_ts + timesteps,
        callback=callback,
        progress_bar=False,
        reset_num_timesteps=False,
    )
    added = int(model.num_timesteps) - start_ts
    stop_reason = callback.stop_reason or "timesteps"
    wins, clean = evaluate(model, env_cls)
    print(
        "AFTER", MODEL_PATH,
        "wins=%d/%d clean=%d (clean ignored)" % (wins, EVAL_MATCHES, clean),
        flush=True,
    )
    kept = _save_main_if_more_wins(model, before_wins, wins)
    elapsed = time.time() - started
    print(
        "DONE added=%d stop=%s before_wins=%d after_wins=%d/%d kept=%s play=%s seconds=%.1f zip_bytes=%d"
        % (
            added, stop_reason, before_wins, wins, EVAL_MATCHES,
            kept, MODEL_PATH, elapsed, os.path.getsize(MODEL_PATH),
        ),
        flush=True,
    )
    env.close()
    return wins, clean, kept


def evaluate(model, env_cls, n=EVAL_MATCHES):
    """Twenty deterministic matches. Returns (wins, clean_wins)."""
    import random

    rng_state = random.getstate()
    np_state = np.random.get_state()
    env = env_cls()
    wins = 0
    clean = 0
    try:
        for i in range(n):
            obs, _info = env.reset(seed=20_000 + i)
            terminated = False
            truncated = False
            info = {}
            while not (terminated or truncated):
                action, _state = model.predict(obs, deterministic=True)
                obs, _reward, terminated, truncated, info = env.step(action)
            standing = player_towers_standing(env.game)
            if info.get("result") == "victory":
                wins += 1
                if standing == 3:
                    clean += 1
    finally:
        env.close()
        random.setstate(rng_state)
        np.random.set_state(np_state)
    return wins, clean


def play():
    """One windowed match. The policy picks an action every STEP_SECONDS."""
    import pygame
    from stable_baselines3 import PPO

    if not os.path.exists(MODEL_PATH):
        raise SystemExit("missing model: %s" % MODEL_PATH)
    model = PPO.load(MODEL_PATH, device="cpu")
    show = os.environ.get("SDL_VIDEODRIVER") != "dummy" and bool(os.environ.get("DISPLAY"))
    game = game_mod.Game(headless=not show)
    game.reset_match()
    clock = pygame.time.Clock()
    until_decision = 0.0
    running = True
    while running and game.result is None:
        if until_decision <= 0.0:
            action, _state = model.predict(observe(game), deterministic=True)
            apply_action(game, action)
            until_decision = STEP_SECONDS
        dt = clock.tick(60) / 1000.0
        if not show:
            dt = 1.0 / 60.0
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False
        game.update(dt)
        until_decision -= dt
        game.draw()
        pygame.display.flip()
    print("PLAY result", game.result, "driver", pygame.display.get_driver(), flush=True)
    pygame.quit()


def _policy_snapshot(model):
    """Floating policy tensors, in state-dict order. Optimizer state is left alone."""
    import torch

    state = model.policy.state_dict()
    keys = []
    vectors = []
    for key, tensor in state.items():
        if torch.is_floating_point(tensor):
            keys.append(key)
            vectors.append(tensor.detach().cpu().numpy().copy())
    return keys, vectors


def _load_policy_vectors(model, keys, vectors):
    import torch

    state = model.policy.state_dict()
    for key, values in zip(keys, vectors):
        current = state[key]
        state[key] = torch.as_tensor(values, device=current.device, dtype=current.dtype)
    model.policy.load_state_dict(state)


def _copy_vectors(vectors):
    return [values.copy() for values in vectors]


def _perturb_parameters(vectors, rng):
    """Independent Gaussian weight noise. The scale is SELF_PLAY_ENT_COEF."""
    noisy = []
    for values in vectors:
        noise = rng.normal(0.0, float(SELF_PLAY_ENT_COEF), size=values.shape)
        noisy.append((values + noise).astype(values.dtype, copy=False))
    return noisy


def _child_match_won(result):
    """True only when the child, playing the player side, won the match.

    A draw is not a win. A defeat is not a win.
    """
    return result == "victory"


def _series_replaces_parent(child_wins):
    """True when the child won at least 4 of the 5 matches."""
    return child_wins >= SERIES_WINS_TO_KEEP


def _self_play_limits(timesteps, minutes):
    """Decision steps and seconds for half as many trials as the old loop.

    The previous loop played two matches per trial and stopped at `timesteps`
    decision steps or `minutes` of wall clock. Each trial here plays
    SERIES_MATCHES matches, so both caps scale by
    SERIES_MATCHES / 2 / 2 (five matches in place of two, then half the
    trials). With five matches that factor is 5/4. train() does not use
    these limits.
    """
    # Two matches per old trial, and half as many trials.
    old_matches_per_trial = 2
    denom = old_matches_per_trial * 2
    scaled_steps = (int(timesteps) * SERIES_MATCHES) // denom
    scaled_seconds = float(minutes) * 60.0 * float(SERIES_MATCHES) / float(denom)
    return scaled_steps, scaled_seconds


def _as_action(action):
    return int(np.asarray(action).reshape(-1)[0])


def _play_self_match(model, game, keys, left, right):
    """One match. Both sides move from the position before either deploy.

    The random opponent does not act. Left plays the player side. Right is
    the mirrored opponent and uses the same wait / card / tile actions.
    Returns how many decisions were taken.
    """
    game.reset_match()
    chosen = {"action": 0}

    def _opponent(arena):
        apply_action_side(arena, chosen["action"], "enemy")

    game.set_opponent(_opponent)
    steps = 0
    limit = int(game_mod.MATCH_SECONDS / STEP_SECONDS) + 1
    while game.result is None and steps < limit:
        obs_left = observe_side(game, "player")
        obs_right = observe_side(game, "enemy")
        _load_policy_vectors(model, keys, left)
        action_left, _state = model.predict(obs_left, deterministic=True)
        _load_policy_vectors(model, keys, right)
        action_right, _state = model.predict(obs_right, deterministic=True)
        apply_action_side(game, _as_action(action_left), "player")
        chosen["action"] = _as_action(action_right)
        game.run_opponent()
        game.update(STEP_SECONDS)
        steps += 1
    return steps


def _same_vectors(left, right):
    if len(left) != len(right):
        return False
    return all(np.array_equal(a, b) for a, b in zip(left, right))


def _consider_winner(winners, vectors, rank):
    """Keep distinct children that won a 5-game series. Same weights keep the better rank."""
    win, towers, damage = rank
    record = {
        "vectors": _copy_vectors(vectors),
        "win": int(win),
        "towers": int(towers),
        "damage": float(damage),
    }
    score = (record["win"], record["towers"], record["damage"])
    for existing in winners:
        if _same_vectors(existing["vectors"], record["vectors"]):
            old = (existing["win"], existing["towers"], existing["damage"])
            if score > old:
                existing["win"] = record["win"]
                existing["towers"] = record["towers"]
                existing["damage"] = record["damage"]
            return
    winners.append(record)


def _save_top_champions(model, keys, winners):
    """Write the two best distinct kept children. Does not touch clash_ppo2.zip."""
    ranked = sorted(
        winners,
        key=lambda rec: (rec["win"], rec["towers"], rec["damage"]),
        reverse=True,
    )
    paths = (CHAMPION_A_PATH, CHAMPION_B_PATH)
    for path, rec in zip(paths, ranked):
        _load_policy_vectors(model, keys, rec["vectors"])
        model.save(path)
        print(
            "WROTE", path,
            "win=%d towers=%d damage=%s" % (rec["win"], rec["towers"], rec["damage"]),
            flush=True,
        )
    if len(ranked) < 2:
        missing = paths[len(ranked):]
        print(
            "SELF-PLAY champions %d < 2; did not write %s"
            % (len(ranked), " ".join(missing)),
            flush=True,
        )
    return len(ranked)


def train_self_play(env_cls, timesteps, minutes):
    """Play one noisy child against the unperturbed parent for five matches.

    Not called on import, and not what the default trainer runs. Does not call
    model.learn(). The random opponent does not act in these matches. Each
    trial perturbs the current parent once. Gaussian noise uses
    SELF_PLAY_ENT_COEF, the same constant as the self-play model's ent_coef.
    The child replaces the parent only
    when it wins at least 4 of 5 matches. A draw is not a win. Otherwise the
    parent stays. The loop runs half as many trials as the previous loop,
    which played two matches per trial. The step and wall-clock caps are
    5/4 of `timesteps` and `minutes` so that count stays at half after each
    trial grew from two matches to five. train() still uses the full timestep
    and minute budget. The two best distinct kept children are written to
    clash_ppo2_a.zip and clash_ppo2_b.zip when the run finishes.
    clash_ppo2.zip is overwritten only when the new 20-match win count against
    the random bot is strictly higher than the count for the weights loaded
    at the start. The number of series won (4 or 5 child wins) is printed
    at the end.
    """
    from stable_baselines3 import PPO

    _require_game()
    if not os.path.exists(MODEL_PATH):
        raise SystemExit("missing model to continue: %s" % MODEL_PATH)

    model = PPO.load(MODEL_PATH, device="cpu")
    model.ent_coef = SELF_PLAY_ENT_COEF
    before_wins, before_clean = evaluate(model, env_cls)
    print(
        "BEFORE", MODEL_PATH,
        "wins=%d/%d clean=%d (clean ignored)"
        % (before_wins, EVAL_MATCHES, before_clean),
        flush=True,
    )
    keys, parent = _policy_snapshot(model)
    winners = []
    steps = 0
    trials = 0
    series_won = 0
    started = time.time()
    step_budget, time_budget = _self_play_limits(timesteps, minutes)
    rng = np.random.default_rng()
    game = game_mod.Game(headless=True)
    print(
        "SELF-PLAY from", MODEL_PATH,
        "noise", SELF_PLAY_ENT_COEF,
        "step_budget", step_budget,
        "seconds", round(time_budget, 1),
        flush=True,
    )
    try:
        while steps < step_budget and (time.time() - started) < time_budget:
            # One child. The parent it faces is not perturbed.
            child = _perturb_parameters(parent, rng)
            child_wins = 0
            towers = 0
            damage = 0.0
            for _match in range(SERIES_MATCHES):
                steps += _play_self_match(model, game, keys, child, parent)
                if _child_match_won(game.result):
                    child_wins += 1
                towers += int(game.towers_destroyed["player"])
                damage += float(game.tower_damage["player"])
            trials += 1
            if _series_replaces_parent(child_wins):
                parent = _copy_vectors(child)
                series_won += 1
                _consider_winner(winners, parent, (child_wins, towers, damage))
                reason = "child"
            else:
                reason = "parent"
            print(
                "SELF-PLAY steps %d/%d trials %d reason %s child_wins %d/%d series_won %d"
                % (
                    steps, step_budget, trials, reason,
                    child_wins, SERIES_MATCHES, series_won,
                ),
                flush=True,
            )
        _save_top_champions(model, keys, winners)
        _load_policy_vectors(model, keys, parent)
        wins, clean = evaluate(model, env_cls)
        print(
            "AFTER", MODEL_PATH,
            "wins=%d/%d clean=%d (clean ignored)" % (wins, EVAL_MATCHES, clean),
            flush=True,
        )
        kept = _save_main_if_more_wins(model, before_wins, wins)
        elapsed = time.time() - started
        print(
            "SELF-PLAY DONE steps=%d trials=%d series_won=%d winners=%d before_wins=%d after_wins=%d/%d kept=%s play=%s seconds=%.1f"
            % (
                steps, trials, series_won, len(winners), before_wins, wins, EVAL_MATCHES,
                kept, MODEL_PATH, elapsed,
            ),
            flush=True,
        )
        print(
            "SELF-PLAY series won %d (children with 4 or 5 wins out of 5)"
            % series_won,
            flush=True,
        )
        return wins, clean, kept
    finally:
        game.set_opponent(None)


def watch_top2():
    """One windowed match. A plays the player side, B the mirrored opponent.

    Does not train. Opens a display the same way play() does.
    """
    import pygame
    from stable_baselines3 import PPO

    if not os.path.exists(CHAMPION_B_PATH):
        if os.path.exists(CHAMPION_A_PATH):
            raise SystemExit(
                "missing second champion %s. Fewer than two distinct winners were saved."
                % CHAMPION_B_PATH
            )
        raise SystemExit(
            "missing second champion %s (and %s). Self-play has not saved two winners."
            % (CHAMPION_B_PATH, CHAMPION_A_PATH)
        )
    if not os.path.exists(CHAMPION_A_PATH):
        raise SystemExit("missing champion %s" % CHAMPION_A_PATH)

    model_a = PPO.load(CHAMPION_A_PATH, device="cpu")
    model_b = PPO.load(CHAMPION_B_PATH, device="cpu")
    show = os.environ.get("SDL_VIDEODRIVER") != "dummy" and bool(os.environ.get("DISPLAY"))
    game = game_mod.Game(headless=not show)
    game.reset_match()
    chosen = {"action": 0}

    def _opponent(arena):
        apply_action_side(arena, chosen["action"], "enemy")

    game.set_opponent(_opponent)
    clock = pygame.time.Clock()
    until_decision = 0.0
    running = True
    while running and game.result is None:
        if until_decision <= 0.0:
            obs_a = observe_side(game, "player")
            obs_b = observe_side(game, "enemy")
            action_a, _state = model_a.predict(obs_a, deterministic=True)
            action_b, _state = model_b.predict(obs_b, deterministic=True)
            apply_action_side(game, _as_action(action_a), "player")
            chosen["action"] = _as_action(action_b)
            game.run_opponent()
            until_decision = STEP_SECONDS
        dt = clock.tick(60) / 1000.0
        if not show:
            dt = 1.0 / 60.0
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False
        game.update(dt)
        until_decision -= dt
        game.draw()
        pygame.display.flip()
    print(
        "WATCH result", game.result,
        "driver", pygame.display.get_driver(),
        flush=True,
    )
    pygame.quit()


def main():
    global game_mod
    parser = argparse.ArgumentParser(description="Train or watch a Clash Royale PPO agent")
    parser.add_argument("--play", action="store_true", help="load clash_ppo2.zip and play one match")
    parser.add_argument("--smoke", action="store_true", help="reset and one step, then stop")
    parser.add_argument(
        "--self-play",
        action="store_true",
        help="one SELF_PLAY_ENT_COEF-noised child plays five matches against the unperturbed parent",
    )
    parser.add_argument(
        "--watch-top2",
        action="store_true",
        help="windowed match of clash_ppo2_a.zip vs mirrored clash_ppo2_b.zip",
    )
    parser.add_argument("--timesteps", type=int, default=TOTAL_TIMESTEPS)
    parser.add_argument("--minutes", type=float, default=WALL_MINUTES)
    args = parser.parse_args()
    configure_display(args.play or args.watch_top2)
    game_mod = load_game()
    env_cls = build_env_class()
    if args.watch_top2:
        watch_top2()
        return
    if args.self_play:
        train_self_play(env_cls, args.timesteps, args.minutes)
        return
    if args.play:
        play()
        return
    smoke(env_cls)
    if args.smoke:
        return
    train(env_cls, args.timesteps, args.minutes)


if __name__ == "__main__":
    main()
