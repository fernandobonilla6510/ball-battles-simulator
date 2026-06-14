"""
ai.py - IA agresiva para Ball Battles v2
Estados: CHASE (70%), CIRCLE (20%), DODGE (7%), RETREAT (3%)
Disparo casi instantáneo. Ultimates usadas agresivamente.
"""

import math
import random
from typing import Tuple, TYPE_CHECKING
from engine.physics import (
    distance, normalize, predict_intercept,
    ARENA_WIDTH, ARENA_TOP, ARENA_BOTTOM
)

if TYPE_CHECKING:
    from engine.battle import Ball


class BallAI:
    STATE_CHASE   = "chase"
    STATE_DODGE   = "dodge"
    STATE_CIRCLE  = "circle"
    STATE_RETREAT = "retreat"

    def __init__(self, ball_id: int, aggression: float = 0.85) -> None:
        self.ball_id = ball_id
        # Agresión alta por defecto para combates dinámicos
        self.aggression = max(0.5, min(1.0, aggression))

        self.state = self.STATE_CHASE
        self.state_timer = 0.0
        self.state_duration = random.uniform(0.8, 1.8)  # Cambios más rápidos

        self.circle_direction = random.choice([-1, 1])
        self.behavior_change_timer = 0.0
        self.behavior_change_interval = random.uniform(0.8, 2.0)  # Más frecuente

        # Distancia preferida de combate: más cercana para pelear
        self.preferred_distance = random.uniform(120, 260)

        self.last_hp = None
        self.dodge_timer = 0.0

        # Suavizado de movimiento (más reactivo = menos suavizado)
        self.smooth_vx = 0.0
        self.smooth_vy = 0.0
        self.smoothing = 0.22  # Más alto = más reactivo

    def decide(self, ball: "Ball", enemy: "Ball", dt: float) -> Tuple[float, float]:
        """Devuelve (vx, vy) normalizado."""
        dt = max(0.0, min(dt, 0.1))
        self.state_timer += dt
        self.behavior_change_timer += dt

        # Reacción a daño: esquivar brevemente
        if self.last_hp is not None and ball.hp < self.last_hp:
            hp_lost = (self.last_hp - ball.hp) / ball.max_hp
            if hp_lost > 0.03:
                self.dodge_timer = random.uniform(0.3, 0.6)
        self.last_hp = ball.hp

        if self.dodge_timer > 0:
            self.dodge_timer -= dt
            self.state = self.STATE_DODGE
            self.state_timer = 0.0
            self.state_duration = 0.5

        if self.behavior_change_timer >= self.behavior_change_interval:
            self.behavior_change_timer = 0.0
            self.behavior_change_interval = random.uniform(0.6, 2.0)
            self._choose_new_state(ball, enemy)

        if self.state_timer >= self.state_duration:
            self.state_timer = 0.0
            self._choose_new_state(ball, enemy)

        target_vx, target_vy = self._calculate_direction(ball, enemy)

        # Suavizado
        lerp = min(1.0, self.smoothing * 60 * dt)
        self.smooth_vx += (target_vx - self.smooth_vx) * lerp
        self.smooth_vy += (target_vy - self.smooth_vy) * lerp

        # Repulsión de bordes
        ex, ey = self._avoid_edges(ball)
        self.smooth_vx += ex * 0.4
        self.smooth_vy += ey * 0.4

        return normalize(self.smooth_vx, self.smooth_vy)

    def _choose_new_state(self, ball: "Ball", enemy: "Ball") -> None:
        hp_ratio = ball.hp / ball.max_hp

        if hp_ratio < 0.15:
            # HP crítico: huir brevemente luego volver
            self.state = random.choices(
                [self.STATE_RETREAT, self.STATE_DODGE, self.STATE_CHASE],
                weights=[40, 40, 20]
            )[0]
            self.state_duration = random.uniform(0.5, 1.2)
        elif hp_ratio < 0.35:
            self.state = random.choices(
                [self.STATE_CHASE, self.STATE_CIRCLE, self.STATE_DODGE, self.STATE_RETREAT],
                weights=[40, 30, 20, 10]
            )[0]
            self.state_duration = random.uniform(0.6, 1.5)
        else:
            # HP bueno: muy agresivo
            self.state = random.choices(
                [self.STATE_CHASE, self.STATE_CIRCLE, self.STATE_DODGE],
                weights=[65, 25, 10]
            )[0]
            self.state_duration = random.uniform(0.7, 1.8)

    def _calculate_direction(self, ball: "Ball", enemy: "Ball") -> Tuple[float, float]:
        ex, ey = enemy.x, enemy.y
        bx, by = ball.x, ball.y
        dist = distance((bx, by), (ex, ey))

        if self.state == self.STATE_CHASE:
            if dist > self.preferred_distance + 40:
                # Perseguir directamente — sin suavizado extra, puro chase
                return normalize(ex - bx, ey - by)
            elif dist < self.preferred_distance - 30:
                return normalize(bx - ex, by - ey)
            else:
                return self._circle_direction(bx, by, ex, ey)

        elif self.state == self.STATE_CIRCLE:
            return self._circle_direction(bx, by, ex, ey)

        elif self.state == self.STATE_DODGE:
            nx, ny = normalize(ex - bx, ey - by)
            px = -ny * self.circle_direction
            py = nx * self.circle_direction
            return normalize(px - nx * 0.3, py - ny * 0.3)

        elif self.state == self.STATE_RETREAT:
            # Huir hacia el extremo opuesto del arena
            cx = ARENA_WIDTH / 2
            cy = (ARENA_TOP + ARENA_BOTTOM) / 2
            ox = cx + (cx - ex) * 0.8
            oy = cy + (cy - ey) * 0.8
            return normalize(ox - bx, oy - by)

        return normalize(ex - bx, ey - by)  # fallback: siempre perseguir

    def _circle_direction(self, bx: float, by: float, ex: float, ey: float) -> Tuple[float, float]:
        dx, dy = normalize(ex - bx, ey - by)
        px = -dy * self.circle_direction
        py = dx * self.circle_direction
        dist = distance((bx, by), (ex, ey))
        approach = 0.5 if dist > self.preferred_distance else -0.15
        return normalize(px + dx * approach, py + dy * approach)

    def _avoid_edges(self, ball: "Ball") -> Tuple[float, float]:
        margin = 80
        vx, vy = 0.0, 0.0
        if ball.x < margin:
            vx += (margin - ball.x) / margin
        elif ball.x > ARENA_WIDTH - margin:
            vx -= (ball.x - (ARENA_WIDTH - margin)) / margin
        if ball.y < ARENA_TOP + margin:
            vy += (margin - (ball.y - ARENA_TOP)) / margin
        elif ball.y > ARENA_BOTTOM - margin:
            vy -= (ball.y - (ARENA_BOTTOM - margin)) / margin
        return (vx, vy)

    def should_fire(self, ball: "Ball", enemy: "Ball", fire_cooldown: float) -> bool:
        """Dispara tan pronto como el cooldown permite, casi siempre."""
        if fire_cooldown > 0:
            return False
        dist = distance((ball.x, ball.y), (enemy.x, enemy.y))
        # Probabilidad muy alta de disparar → combate activo
        chance = 0.92 + self.aggression * 0.08
        if dist > 600:
            chance *= 0.7
        return random.random() < chance

    def get_aim_direction(self, ball: "Ball", enemy: "Ball") -> Tuple[float, float]:
        """Apuntado predictivo con pequeño error."""
        accuracy = 0.88 + self.aggression * 0.12
        if random.random() > accuracy:
            angle = math.atan2(enemy.y - ball.y, enemy.x - ball.x)
            angle += random.uniform(-0.3, 0.3)
            return (math.cos(angle), math.sin(angle))
        enemy_vel = getattr(enemy, 'vel', (0.0, 0.0))
        return predict_intercept(
            (ball.x, ball.y), (enemy.x, enemy.y),
            enemy_vel, ball.projectile_speed
        )

    def should_use_ultimate(self, ball: "Ball", sudden_death: bool = False) -> bool:
        """Usa la ultimate agresivamente en cuanto está lista."""
        if ball.ultimate_timer > 0:
            return False

        hp_ratio = ball.hp / ball.max_hp

        # En Sudden Death: SIEMPRE usar
        if sudden_death:
            return True

        # Probabilidad alta por frame
        base = 0.12 + self.aggression * 0.08   # ~12-20% chance por frame cuando ready

        if hp_ratio < 0.25:
            base += 0.25   # Con poca vida: urgente
        if hp_ratio > 0.85 and ball.ultimate_name in ("Healing Aura",):
            base *= 0.08   # No curar con HP lleno

        return random.random() < base
