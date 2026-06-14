"""
effects.py - Sistema de efectos visuales para Ball Battles
Partículas, explosiones, números de daño flotantes, shockwaves.
VERSIÓN 2: safe_color() en todos los puntos de dibujo, validación completa.
"""

import math
import random
import pygame
from typing import List, Tuple, Optional


# ─────────────────────────────────────────────
#  UTILIDADES DE COLOR SEGURO
# ─────────────────────────────────────────────

def safe_color(color) -> Tuple[int, int, int]:
    """
    Convierte CUALQUIER valor de color en un (R, G, B) válido.
    Nunca lanza excepción. Nunca produce valores fuera de [0,255].
    """
    try:
        if color is None:
            return (255, 255, 255)
        if isinstance(color, (int, float)):
            v = int(max(0, min(255, color)))
            return (v, v, v)
        r, g, b = int(color[0]), int(color[1]), int(color[2])
        return (max(0, min(255, r)), max(0, min(255, g)), max(0, min(255, b)))
    except Exception:
        return (255, 255, 255)


def safe_color_alpha(color, alpha: float) -> Tuple[int, int, int, int]:
    """Retorna (R, G, B, A) con todos los valores saneados."""
    r, g, b = safe_color(color)
    a = int(max(0, min(255, alpha)))
    return (r, g, b, a)


def safe_float(v: float, default: float = 0.0) -> float:
    """Sanea un float: NaN e infinitos se reemplazan por default."""
    import math as _math
    if v is None or _math.isnan(v) or _math.isinf(v):
        return default
    return float(v)


def safe_radius(r: float, minimum: float = 1.0) -> int:
    """Convierte un radio a int seguro, mínimo 1."""
    return max(int(minimum), int(max(0, safe_float(r, minimum))))


# ─────────────────────────────────────────────
#  PARTICLE
# ─────────────────────────────────────────────

class Particle:
    """Partícula individual para efectos de explosión/trail."""

    __slots__ = ("x", "y", "vx", "vy", "color", "max_life", "life",
                 "size", "initial_size", "gravity", "fade", "shrink", "alive")

    def __init__(
        self,
        x: float, y: float,
        vx: float, vy: float,
        color,
        life: float,
        size: float = 4.0,
        gravity: float = 0.0,
        fade: bool = True,
        shrink: bool = True
    ) -> None:
        self.x = safe_float(x, 540.0)
        self.y = safe_float(y, 960.0)
        self.vx = safe_float(vx)
        self.vy = safe_float(vy)
        self.color = safe_color(color)
        self.max_life = max(0.05, safe_float(life, 0.5))
        self.life = self.max_life
        self.size = max(0.5, safe_float(size, 4.0))
        self.initial_size = self.size
        self.gravity = safe_float(gravity)
        self.fade = fade
        self.shrink = shrink
        self.alive = True

    def update(self, dt: float) -> None:
        dt = max(0.0, min(dt, 0.1))  # Clamp dt para evitar explosiones
        self.x += self.vx * dt * 60
        self.y += self.vy * dt * 60
        self.vy += self.gravity * dt * 60
        self.vx *= 0.97
        self.life -= dt

        if self.life <= 0:
            self.alive = False
            return

        if self.shrink:
            progress = max(0.0, self.life / self.max_life)
            self.size = self.initial_size * progress
        if self.size < 0.5:
            self.alive = False

    def draw(self, surface: pygame.Surface) -> None:
        if not self.alive or self.size < 0.5:
            return
        try:
            r = safe_radius(self.size, 1)
            pygame.draw.circle(surface, self.color, (int(self.x), int(self.y)), r)
        except Exception:
            self.alive = False


# ─────────────────────────────────────────────
#  BALL TRAIL
# ─────────────────────────────────────────────

class BallTrail:
    """Trail persistente detrás de cada bola para mayor espectáculo."""

    def __init__(self, color, radius: float) -> None:
        self.color = safe_color(color)
        self.radius = max(4.0, radius)
        self.points: list = []   # [(x, y, age)]
        self.max_points = 18
        self.max_age = 0.25

    def add_point(self, x: float, y: float) -> None:
        self.points.append([safe_float(x), safe_float(y), 0.0])
        if len(self.points) > self.max_points:
            self.points.pop(0)

    def update(self, dt: float) -> None:
        dt = max(0.0, min(dt, 0.1))
        for p in self.points:
            p[2] += dt
        self.points = [p for p in self.points if p[2] < self.max_age]

    def draw(self, surface: pygame.Surface) -> None:
        for i, (px, py, age) in enumerate(self.points):
            try:
                progress = 1.0 - (age / self.max_age)
                r = max(1, int(self.radius * progress * 0.7))
                alpha = int(160 * progress)
                cr, cg, cb = self.color
                faded = (
                    max(0, min(255, int(cr * progress))),
                    max(0, min(255, int(cg * progress))),
                    max(0, min(255, int(cb * progress))),
                )
                pygame.draw.circle(surface, faded, (int(px), int(py)), r)
            except Exception:
                pass


# ─────────────────────────────────────────────
#  DAMAGE NUMBER
# ─────────────────────────────────────────────

class DamageNumber:
    """Número de daño flotante grande y legible."""

    def __init__(
        self, x: float, y: float,
        damage: float,
        is_crit: bool = False,
        is_heal: bool = False
    ) -> None:
        self.x = safe_float(x, 540.0)
        self.y = safe_float(y, 960.0)
        self.damage = max(0, int(safe_float(damage)))
        self.is_crit = is_crit
        self.is_heal = is_heal
        self.life = 2.0 if is_crit else 1.4
        self.max_life = self.life
        self.alive = True
        self.vy = -3.2 if is_crit else -2.2
        self.vx = random.uniform(-0.8, 0.8)
        self.font_size = 72 if is_crit else 46

        if is_heal:
            self.color = (80, 255, 120)
        elif is_crit:
            self.color = (255, 60, 0)
        else:
            self.color = (255, 230, 40)

        self._text_surface = None
        self._shadow_surface = None
        self._prepare_text()

    def _prepare_text(self) -> None:
        try:
            font = pygame.font.SysFont("Arial Black", self.font_size, bold=True)
        except Exception:
            font = pygame.font.Font(None, self.font_size)

        prefix = "+" if self.is_heal else ""
        suffix = "!!" if self.is_crit else ""
        text = f"{prefix}{self.damage}{suffix}"
        try:
            self._text_surface = font.render(text, True, self.color)
            self._shadow_surface = font.render(text, True, (0, 0, 0))
        except Exception:
            self._text_surface = None
            self._shadow_surface = None

    def update(self, dt: float) -> None:
        dt = max(0.0, min(dt, 0.1))
        self.x += self.vx * dt * 60
        self.y += self.vy * dt * 60
        self.vy *= 0.95
        self.life -= dt
        if self.life <= 0:
            self.alive = False

    def draw(self, surface: pygame.Surface) -> None:
        if not self.alive or self._text_surface is None:
            return
        try:
            progress = max(0.0, self.life / self.max_life)
            alpha = int(255 * min(1.0, progress * 4))
            w = self._text_surface.get_width()
            h = self._text_surface.get_height()

            # Escala de entrada (críticos arrancan grandes)
            if self.is_crit and progress > 0.75:
                scale = 0.4 + (1.0 - progress) * 2.4
                scale = max(0.1, min(2.5, scale))
                sw, sh = max(1, int(w * scale)), max(1, int(h * scale))
                ts = pygame.transform.scale(self._text_surface, (sw, sh))
                ss = pygame.transform.scale(self._shadow_surface, (sw, sh))
                ts.set_alpha(alpha); ss.set_alpha(alpha // 2)
                surface.blit(ss, (int(self.x) - sw // 2 + 3, int(self.y) - sh // 2 + 3))
                surface.blit(ts, (int(self.x) - sw // 2, int(self.y) - sh // 2))
            else:
                tc = self._text_surface.copy()
                sc = self._shadow_surface.copy()
                tc.set_alpha(alpha); sc.set_alpha(alpha // 2)
                surface.blit(sc, (int(self.x) - w // 2 + 2, int(self.y) - h // 2 + 2))
                surface.blit(tc, (int(self.x) - w // 2, int(self.y) - h // 2))
        except Exception:
            self.alive = False


# ─────────────────────────────────────────────
#  ULTIMATE TEXT
# ─────────────────────────────────────────────

class UltimateText:
    """Texto gigante con nombre de ultimate."""

    def __init__(self, name: str, color, screen_w: int) -> None:
        self.name = name.upper()
        self.color = safe_color(color)
        self.life = 2.2
        self.max_life = 2.2
        self.alive = True
        self.screen_w = screen_w

        try:
            self.font_big = pygame.font.SysFont("Impact", 80, bold=True)
            self.font_sub = pygame.font.SysFont("Arial Black", 36, bold=True)
        except Exception:
            self.font_big = pygame.font.Font(None, 80)
            self.font_sub = pygame.font.Font(None, 36)

    def update(self, dt: float) -> None:
        self.life -= dt
        if self.life <= 0:
            self.alive = False

    def draw(self, surface: pygame.Surface, center_y: int) -> None:
        if not self.alive:
            return
        try:
            progress = max(0.0, self.life / self.max_life)

            if progress > 0.8:
                alpha = int(255 * (1.0 - progress) * 5)
                scale = 0.5 + (1.0 - progress) * 2.5
            elif progress < 0.15:
                alpha = int(255 * progress / 0.15)
                scale = 1.0
            else:
                alpha = 255
                scale = 1.0

            alpha = max(0, min(255, alpha))

            # Label "ULTIMATE!"
            sub = self.font_sub.render("⚡ ULTIMATE! ⚡", True, (255, 220, 0))
            sub.set_alpha(alpha)
            surface.blit(sub, (self.screen_w // 2 - sub.get_width() // 2, center_y - 70))

            # Nombre
            ts = self.font_big.render(self.name, True, self.color)
            if scale != 1.0:
                w = max(1, int(ts.get_width() * scale))
                h = max(1, int(ts.get_height() * scale))
                ts = pygame.transform.scale(ts, (w, h))

            shadow = self.font_big.render(self.name, True, (0, 0, 0))
            if shadow.get_width() != ts.get_width():
                shadow = pygame.transform.scale(shadow, (ts.get_width(), ts.get_height()))

            ts.set_alpha(alpha)
            shadow.set_alpha(alpha // 2)

            x = self.screen_w // 2 - ts.get_width() // 2
            surface.blit(shadow, (x + 4, center_y + 4))
            surface.blit(ts, (x, center_y))
        except Exception:
            self.alive = False


# ─────────────────────────────────────────────
#  SHOCKWAVE
# ─────────────────────────────────────────────

class Shockwave:
    """Onda de choque expandiéndose."""

    def __init__(self, x: float, y: float, color, max_radius: float = 120.0, speed: float = 5.0) -> None:
        self.x = safe_float(x)
        self.y = safe_float(y)
        self.color = safe_color(color)
        self.radius = 5.0
        self.max_radius = max(10.0, max_radius)
        self.speed = max(1.0, speed)
        self.alive = True
        self.thickness = 6

    def update(self, dt: float) -> None:
        self.radius += self.speed * dt * 60
        self.thickness = max(1, int(6 * (1 - self.radius / self.max_radius)))
        if self.radius >= self.max_radius:
            self.alive = False

    def draw(self, surface: pygame.Surface) -> None:
        if not self.alive:
            return
        try:
            progress = max(0.0, 1.0 - self.radius / self.max_radius)
            alpha = int(220 * progress)
            r = max(2, int(self.radius))
            size = r * 2 + 10
            surf = pygame.Surface((size, size), pygame.SRCALPHA)
            cr, cg, cb = self.color
            pygame.draw.circle(surf, (cr, cg, cb, alpha), (r + 5, r + 5), r, self.thickness)
            surface.blit(surf, (int(self.x) - r - 5, int(self.y) - r - 5))
        except Exception:
            self.alive = False


# ─────────────────────────────────────────────
#  SCREEN FLASH
# ─────────────────────────────────────────────

class ScreenFlash:
    """Flash de pantalla al usar ultimate."""

    def __init__(self, color, duration: float = 0.18) -> None:
        self.color = safe_color(color)
        self.duration = max(0.05, duration)
        self.elapsed = 0.0
        self.alive = True

    def update(self, dt: float) -> None:
        self.elapsed += dt
        if self.elapsed >= self.duration:
            self.alive = False

    def draw(self, surface: pygame.Surface) -> None:
        if not self.alive:
            return
        try:
            progress = min(1.0, self.elapsed / self.duration)
            alpha = int(200 * (1.0 - progress))
            flash_surf = pygame.Surface(surface.get_size(), pygame.SRCALPHA)
            cr, cg, cb = self.color
            flash_surf.fill((cr, cg, cb, alpha))
            surface.blit(flash_surf, (0, 0))
        except Exception:
            self.alive = False


# ─────────────────────────────────────────────
#  SUDDEN DEATH OVERLAY
# ─────────────────────────────────────────────

class SuddenDeathOverlay:
    """Overlay rojo pulsante cuando entra modo Sudden Death."""

    def __init__(self, screen_w: int, screen_h: int) -> None:
        self.screen_w = screen_w
        self.screen_h = screen_h
        self.active = False
        self.pulse_timer = 0.0
        try:
            self.font = pygame.font.SysFont("Impact", 90, bold=True)
            self.font_sub = pygame.font.SysFont("Arial Black", 38, bold=True)
        except Exception:
            self.font = pygame.font.Font(None, 90)
            self.font_sub = pygame.font.Font(None, 38)
        self.show_banner_timer = 3.0   # Muestra banner 3s al activar
        self.banner_shown = False

    def activate(self) -> None:
        self.active = True
        self.show_banner_timer = 3.0
        self.banner_shown = False

    def update(self, dt: float) -> None:
        if not self.active:
            return
        self.pulse_timer += dt
        if self.show_banner_timer > 0:
            self.show_banner_timer -= dt

    def draw(self, surface: pygame.Surface) -> None:
        if not self.active:
            return
        try:
            # Borde rojo pulsante
            pulse = abs(math.sin(self.pulse_timer * 4)) * 0.6 + 0.4
            alpha = int(80 * pulse)
            overlay = pygame.Surface((self.screen_w, self.screen_h), pygame.SRCALPHA)
            overlay.fill((200, 0, 0, alpha))
            surface.blit(overlay, (0, 0))

            # Banner "SUDDEN DEATH" si está recién activado
            if self.show_banner_timer > 0:
                progress = self.show_banner_timer / 3.0
                if progress > 0.8:
                    a = int(255 * (1.0 - progress) * 5)
                elif progress < 0.2:
                    a = int(255 * progress * 5)
                else:
                    a = 255
                a = max(0, min(255, a))

                ts = self.font.render("SUDDEN DEATH!", True, (255, 50, 50))
                ss = self.font.render("SUDDEN DEATH!", True, (0, 0, 0))
                sub = self.font_sub.render("DAMAGE x10 · SPEED x2", True, (255, 200, 0))

                ts.set_alpha(a); ss.set_alpha(a // 2); sub.set_alpha(a)
                cy = self.screen_h // 2
                surface.blit(ss, (self.screen_w // 2 - ts.get_width() // 2 + 5, cy - 60 + 5))
                surface.blit(ts, (self.screen_w // 2 - ts.get_width() // 2, cy - 60))
                surface.blit(sub, (self.screen_w // 2 - sub.get_width() // 2, cy + 50))
        except Exception:
            pass


# ─────────────────────────────────────────────
#  EFFECTS MANAGER
# ─────────────────────────────────────────────

class EffectsManager:
    """Gestor central de todos los efectos visuales."""

    # Límite máximo de partículas (rendimiento)
    MAX_PARTICLES = 600

    def __init__(self, screen_w: int, screen_h: int) -> None:
        self.screen_w = screen_w
        self.screen_h = screen_h
        self.particles: List[Particle] = []
        self.damage_numbers: List[DamageNumber] = []
        self.ultimate_texts: List[UltimateText] = []
        self.shockwaves: List[Shockwave] = []
        self.flashes: List[ScreenFlash] = []

        self.shake_x = 0.0
        self.shake_y = 0.0
        self.shake_duration = 0.0
        self.shake_intensity = 0.0

        self.sudden_death = SuddenDeathOverlay(screen_w, screen_h)

    def spawn_explosion(
        self, x: float, y: float, color,
        count: int = 20, intensity: float = 1.0
    ) -> None:
        """Explosión de partículas con color saneado."""
        x = safe_float(x, self.screen_w / 2)
        y = safe_float(y, self.screen_h / 2)
        cr, cg, cb = safe_color(color)
        intensity = max(0.1, min(5.0, safe_float(intensity, 1.0)))

        # Respetar límite de partículas
        remaining = self.MAX_PARTICLES - len(self.particles)
        count = min(count, max(5, remaining))

        for _ in range(count):
            angle = random.uniform(0, math.pi * 2)
            speed = random.uniform(2, 9) * intensity
            vx = math.cos(angle) * speed
            vy = math.sin(angle) * speed
            # Variar color con clamp garantizado
            r = max(0, min(255, cr + random.randint(-30, 80)))
            g = max(0, min(255, cg + random.randint(-30, 80)))
            b = max(0, min(255, cb + random.randint(-30, 80)))
            self.particles.append(Particle(
                x, y, vx, vy,
                color=(r, g, b),
                life=random.uniform(0.35, 0.85),
                size=random.uniform(3, 9) * intensity,
                gravity=0.08, fade=True, shrink=True
            ))

        # Chispas blancas
        spark_count = min(count // 3, remaining - count)
        for _ in range(max(0, spark_count)):
            angle = random.uniform(0, math.pi * 2)
            speed = random.uniform(6, 14) * intensity
            self.particles.append(Particle(
                x, y,
                math.cos(angle) * speed, math.sin(angle) * speed,
                color=(255, 255, 200),
                life=random.uniform(0.15, 0.45),
                size=random.uniform(2, 5),
                gravity=0.05, shrink=True
            ))

    def spawn_ultimate_explosion(self, x: float, y: float, color) -> None:
        """Explosión masiva al activar ultimate."""
        self.spawn_explosion(x, y, color, count=80, intensity=2.5)
        sc = safe_color(color)
        self.shockwaves.append(Shockwave(x, y, sc, max_radius=260, speed=7))
        self.shockwaves.append(Shockwave(x, y, (255, 255, 255), max_radius=180, speed=11))
        self.shockwaves.append(Shockwave(x, y, sc, max_radius=120, speed=15))
        self.trigger_shake(0.4, 14.0)

    def spawn_hit_effect(self, x: float, y: float, color, is_crit: bool = False) -> None:
        """Impacto al recibir daño."""
        count = 22 if is_crit else 10
        intensity = 1.8 if is_crit else 0.9
        self.spawn_explosion(x, y, color, count=count, intensity=intensity)
        if is_crit:
            self.shockwaves.append(Shockwave(x, y, safe_color(color), max_radius=80, speed=5))
            self.trigger_shake(0.15, 6.0)

    def add_damage_number(
        self, x: float, y: float, damage: float,
        is_crit: bool = False, is_heal: bool = False
    ) -> None:
        if len(self.damage_numbers) < 30:  # Límite para rendimiento
            self.damage_numbers.append(DamageNumber(
                x + random.uniform(-25, 25), y - 40,
                damage, is_crit=is_crit, is_heal=is_heal
            ))

    def show_ultimate_text(self, name: str, color) -> None:
        self.ultimate_texts.append(UltimateText(name, safe_color(color), self.screen_w))
        self.flashes.append(ScreenFlash(safe_color(color), duration=0.22))

    def trigger_shake(self, duration: float, intensity: float) -> None:
        intensity = max(0.0, min(30.0, safe_float(intensity)))
        if intensity > self.shake_intensity:
            self.shake_duration = max(0.0, safe_float(duration))
            self.shake_intensity = intensity

    def activate_sudden_death(self) -> None:
        self.sudden_death.activate()
        self.trigger_shake(0.6, 20.0)
        self.flashes.append(ScreenFlash((200, 0, 0), duration=0.4))

    def get_shake_offset(self) -> Tuple[float, float]:
        return (self.shake_x, self.shake_y)

    def update(self, dt: float) -> None:
        dt = max(0.0, min(dt, 0.1))

        for p in self.particles:
            p.update(dt)
        self.particles = [p for p in self.particles if p.alive]

        for dn in self.damage_numbers:
            dn.update(dt)
        self.damage_numbers = [dn for dn in self.damage_numbers if dn.alive]

        for ut in self.ultimate_texts:
            ut.update(dt)
        self.ultimate_texts = [ut for ut in self.ultimate_texts if ut.alive]

        for sw in self.shockwaves:
            sw.update(dt)
        self.shockwaves = [sw for sw in self.shockwaves if sw.alive]

        for fl in self.flashes:
            fl.update(dt)
        self.flashes = [fl for fl in self.flashes if fl.alive]

        self.sudden_death.update(dt)

        # Shake
        if self.shake_duration > 0:
            self.shake_duration -= dt
            intensity = self.shake_intensity * max(0.0, self.shake_duration / max(0.01, self.shake_duration + dt))
            self.shake_x = random.uniform(-intensity, intensity)
            self.shake_y = random.uniform(-intensity, intensity)
            if self.shake_duration <= 0:
                self.shake_x = 0.0
                self.shake_y = 0.0
                self.shake_intensity = 0.0
        else:
            self.shake_x = 0.0
            self.shake_y = 0.0

    def draw_background_effects(self, surface: pygame.Surface) -> None:
        for sw in self.shockwaves:
            sw.draw(surface)

    def draw_foreground_effects(self, surface: pygame.Surface) -> None:
        for p in self.particles:
            p.draw(surface)
        for dn in self.damage_numbers:
            dn.draw(surface)

    def draw_overlay_effects(self, surface: pygame.Surface) -> None:
        for fl in self.flashes:
            fl.draw(surface)
        self.sudden_death.draw(surface)
        center_y = self.screen_h // 2 - 80
        for ut in self.ultimate_texts:
            ut.draw(surface, center_y)
