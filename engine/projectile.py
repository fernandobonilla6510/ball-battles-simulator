"""
projectile.py - Sistema de proyectiles para Ball Battles
VERSIÓN 2: colores saneados, radios seguros, trail mejorado.
"""

import math
import pygame
import random
from typing import Tuple, List, Optional
from engine.effects import safe_color, safe_radius, safe_float


class Projectile:
    """Proyectil disparado por una bola, con trail visual."""

    def __init__(
        self,
        x: float, y: float,
        vx: float, vy: float,
        damage: float,
        owner_id: int,
        color,
        speed: float,
        is_crit: bool = False,
        proj_type: str = "normal"
    ) -> None:
        self.x = safe_float(x)
        self.y = safe_float(y)
        self.vx = safe_float(vx)
        self.vy = safe_float(vy)
        self.damage = max(0.0, safe_float(damage))
        self.owner_id = owner_id
        self.color = safe_color(color)
        self.speed = max(1.0, safe_float(speed))
        self.is_crit = is_crit
        self.proj_type = proj_type
        self.alive = True
        self.age = 0.0
        self.max_age = 2.5

        self.radius = float(self._get_radius())
        self.trail: List[Tuple[float, float]] = []
        self.max_trail = 12

        # Glow: siempre válido
        cr, cg, cb = self.color
        self.glow_color = (
            max(0, min(255, cr + 80)),
            max(0, min(255, cg + 80)),
            max(0, min(255, cb + 80)),
        )

    def _get_radius(self) -> float:
        radii = {
            "normal": 8, "fire": 12, "ice": 11, "laser": 6,
            "thunder": 10, "shadow": 10, "meteor": 18,
            "void": 13, "heal": 11, "rage": 12,
        }
        base = radii.get(self.proj_type, 8)
        return base * 1.5 if self.is_crit else float(base)

    def update(self, dt: float) -> None:
        if not self.alive:
            return
        dt = max(0.0, min(dt, 0.1))
        self.trail.append((self.x, self.y))
        if len(self.trail) > self.max_trail:
            self.trail.pop(0)
        self.x += self.vx * dt * 60
        self.y += self.vy * dt * 60
        self.age += dt
        if self.age > self.max_age:
            self.alive = False

    def draw(self, surface: pygame.Surface) -> None:
        if not self.alive:
            return
        try:
            n = len(self.trail)
            cr, cg, cb = self.color
            # Trail
            for i, (tx, ty) in enumerate(self.trail):
                af = (i + 1) / max(1, n)
                tr = max(1, int(self.radius * af * 0.65))
                tc = (
                    max(0, min(255, int(cr * af * 0.7))),
                    max(0, min(255, int(cg * af * 0.7))),
                    max(0, min(255, int(cb * af * 0.7))),
                )
                pygame.draw.circle(surface, tc, (int(tx), int(ty)), tr)

            # Glow halo
            gr = safe_radius(self.radius * 2.2, 4)
            gsize = gr * 2 + 4
            gsurf = pygame.Surface((gsize, gsize), pygame.SRCALPHA)
            gcr, gcg, gcb = self.glow_color
            pygame.draw.circle(gsurf, (gcr, gcg, gcb, 55), (gr + 2, gr + 2), gr)
            surface.blit(gsurf, (int(self.x) - gr - 2, int(self.y) - gr - 2))

            # Cuerpo
            r = safe_radius(self.radius, 1)
            pygame.draw.circle(surface, self.color, (int(self.x), int(self.y)), r)

            # Brillo central
            if r > 5:
                shine_r = safe_radius(self.radius * 0.3, 1)
                pygame.draw.circle(
                    surface, (255, 255, 255),
                    (int(self.x - self.radius * 0.22), int(self.y - self.radius * 0.22)),
                    shine_r
                )
        except Exception:
            self.alive = False

    def get_rect_check(self, target_x: float, target_y: float, target_r: float) -> bool:
        dx = self.x - target_x
        dy = self.y - target_y
        dist = math.sqrt(dx * dx + dy * dy)
        return dist < (self.radius + target_r)


class LaserBeam:
    """Rayo láser continuo con capas de brillo."""

    def __init__(
        self,
        start_x: float, start_y: float,
        angle: float, color,
        damage_per_sec: float,
        owner_id: int,
        duration: float = 3.0
    ) -> None:
        self.start_x = safe_float(start_x)
        self.start_y = safe_float(start_y)
        self.angle = safe_float(angle)
        self.color = safe_color(color)
        self.damage_per_sec = max(0.0, safe_float(damage_per_sec))
        self.owner_id = owner_id
        self.duration = max(0.1, duration)
        self.elapsed = 0.0
        self.alive = True
        self.length = 1400
        self._recalc_end()

    def _recalc_end(self) -> None:
        self.end_x = self.start_x + math.cos(self.angle) * self.length
        self.end_y = self.start_y + math.sin(self.angle) * self.length

    def update(self, dt: float, start_x: float, start_y: float, angle: float) -> None:
        self.start_x = safe_float(start_x)
        self.start_y = safe_float(start_y)
        self.angle = safe_float(angle)
        self._recalc_end()
        self.elapsed += dt
        if self.elapsed >= self.duration:
            self.alive = False

    def draw(self, surface: pygame.Surface) -> None:
        if not self.alive:
            return
        try:
            progress = self.elapsed / self.duration
            if progress > 0.8 and int(progress * 20) % 2 == 0:
                return
            cr, cg, cb = self.color
            s = (int(self.start_x), int(self.start_y))
            e = (int(self.end_x), int(self.end_y))
            for width, alpha in [(16, 25), (9, 70), (4, 255)]:
                ls = pygame.Surface(surface.get_size(), pygame.SRCALPHA)
                pygame.draw.line(ls, (cr, cg, cb, alpha), s, e, width)
                surface.blit(ls, (0, 0))
        except Exception:
            self.alive = False

    def check_hit(self, target_x: float, target_y: float, target_r: float) -> bool:
        dx = self.end_x - self.start_x
        dy = self.end_y - self.start_y
        length_sq = dx * dx + dy * dy
        if length_sq < 0.001:
            return False
        t = ((target_x - self.start_x) * dx + (target_y - self.start_y) * dy) / length_sq
        t = max(0.0, min(1.0, t))
        cx = self.start_x + t * dx
        cy = self.start_y + t * dy
        return math.sqrt((target_x - cx) ** 2 + (target_y - cy) ** 2) < target_r + 10
