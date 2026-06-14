"""
battle.py - Motor de combate Ball Battles v3
Física de rebotes reales, modo agresivo tras inactividad,
sonidos integrados, colores 100% seguros.
"""

import math
import random
import pygame
from typing import List, Tuple, Optional, Dict, Any

from engine.physics import (
    distance, normalize, keep_in_arena,
    bounce_off_walls, resolve_ball_collision,
    check_circle_collision,
    ARENA_WIDTH, ARENA_TOP, ARENA_BOTTOM, MIN_BALL_SPEED
)
from engine.projectile import Projectile, LaserBeam
from engine.effects import EffectsManager, BallTrail, safe_color, safe_radius, safe_float
from engine.ai import BallAI
from engine.sound_manager import get_sound_manager

# ── Multiplicadores globales ─────────────────────
SPEED_MULTIPLIER      = 2.4
PROJ_SPEED_MULTIPLIER = 3.2
DAMAGE_MULTIPLIER     = 2.0   # Con proyectiles a velocidad real (~90% hit rate)
FIRE_RATE_MULTIPLIER  = 1.5
ULT_CD_MULTIPLIER     = 0.55
SUDDEN_DEATH_AFTER    = 12.0  # 12s simulado = 24s video, fuerza fin de batalla

# Agresión forzada si no hay impacto en N segundos
AGGRO_TIMEOUT         = 3.0
AGGRO_SPEED_MULT      = 2.0
AGGRO_FIRE_MULT       = 2.0


class Ball:
    """Bola con física real de rebotes + IA agresiva."""

    def __init__(
        self,
        ball_id: int,
        name: str,
        stats: Dict[str, Any],
        start_x: float,
        start_y: float,
        sudden_death: bool = False,
    ) -> None:
        self.ball_id = ball_id
        self.name = name
        self.sfx = get_sound_manager()

        # ── Stats ────────────────────────────────
        self.max_hp: float         = float(stats["hp"])
        self.hp: float             = self.max_hp
        self.base_damage: float    = float(stats["damage"]) * DAMAGE_MULTIPLIER
        self.damage: float         = self.base_damage
        self.base_speed: float     = float(stats["speed"]) * SPEED_MULTIPLIER
        self.speed: float          = self.base_speed
        self.fire_rate: float      = float(stats["fire_rate"]) * FIRE_RATE_MULTIPLIER
        self.projectile_speed: float = float(stats["projectile_speed"]) * PROJ_SPEED_MULTIPLIER
        self.crit_chance: float    = min(0.45, float(stats["crit_chance"]) * 1.5)
        self.crit_multiplier: float = float(stats["crit_multiplier"])
        self.ultimate_name: str    = stats["ultimate_name"]
        self.ultimate_cooldown: float = float(stats["ultimate_cooldown"]) * ULT_CD_MULTIPLIER
        self.radius: float         = float(stats.get("radius", 28))
        self.color: Tuple[int,int,int]           = safe_color(stats["color"])
        self.secondary_color: Tuple[int,int,int] = safe_color(stats["secondary_color"])

        # ── Física de rebotes ────────────────────
        # Velocidad física real (píxeles por frame a 60fps)
        initial_angle = math.pi if ball_id == 0 else 0.0
        initial_angle += random.uniform(-0.4, 0.4)
        self.vx: float = math.cos(initial_angle) * self.speed
        self.vy: float = math.sin(initial_angle) * self.speed * random.uniform(0.3, 0.7)

        self.x: float = safe_float(start_x)
        self.y: float = safe_float(start_y)
        # vel como tupla para compatibilidad con predict_intercept
        self.vel: Tuple[float, float] = (self.vx, self.vy)

        # ── Timers ───────────────────────────────
        self.fire_timer: float      = random.uniform(0.1, 0.5)
        self.ultimate_timer: float  = random.uniform(0, self.ultimate_cooldown * 0.4)
        self.invincible_timer: float = 0.0
        self.hit_flash_timer: float = 0.0

        # ── Modo agresivo ────────────────────────
        self.last_hit_timer: float  = 0.0   # Tiempo desde el último impacto dado
        self.is_aggro: bool         = False
        self.aggro_timer: float     = 0.0

        # ── Estados especiales ───────────────────
        self.is_frozen: bool        = False
        self.frozen_timer: float    = 0.0
        self.is_berserked: bool     = False
        self.berserk_timer: float   = 0.0
        self.is_stopped: bool       = False
        self.stopped_timer: float   = 0.0
        self.sudden_death: bool     = sudden_death

        # ── Objetos activos ──────────────────────
        self.active_laser: Optional[LaserBeam]        = None
        self.black_hole_pos: Optional[Tuple[float,float]] = None
        self.black_hole_timer: float                  = 0.0

        # ── IA ───────────────────────────────────
        self.ai = BallAI(ball_id, aggression=random.uniform(0.78, 0.98))

        # ── Visual ───────────────────────────────
        self.rotation: float       = random.uniform(0, 360)
        self.rotation_speed: float = random.uniform(3.0, 5.5)
        self.trail = BallTrail(self.color, self.radius)
        self._proj_type = self._get_proj_type()

        # ── Stats ────────────────────────────────
        self.total_damage_dealt: float = 0.0
        self.total_crits: int          = 0
        self.alive: bool               = True

    # ──────────────────────────────────────────────
    def _get_proj_type(self) -> str:
        return {
            "Thunder Storm": "thunder", "Fire Blast": "fire",
            "Ice Prison":    "ice",     "Shadow Clone": "shadow",
            "Laser Beam":    "laser",   "Meteor Strike": "meteor",
            "Time Stop":     "void",    "Berserk Mode": "rage",
            "Healing Aura":  "heal",    "Black Hole": "void",
        }.get(self.ultimate_name, "normal")

    def activate_sudden_death(self) -> None:
        self.sudden_death = True
        self.damage = self.base_damage * 10.0
        # Boost de velocidad física
        speed_factor = 2.0
        self.vx *= speed_factor
        self.vy *= speed_factor
        self.speed = self.base_speed * 2.0
        self.ultimate_timer = 0.0

    # ──────────────────────────────────────────────
    #  DAÑO / CURACIÓN
    # ──────────────────────────────────────────────

    def take_damage(self, damage: float, effects: EffectsManager, is_crit: bool = False) -> None:
        if self.invincible_timer > 0 or not self.alive:
            return
        damage = max(0.0, safe_float(damage))
        self.hp -= damage
        self.hit_flash_timer = 0.10

        effects.spawn_hit_effect(self.x, self.y, self.color, is_crit=is_crit)
        effects.add_damage_number(self.x, self.y, damage, is_crit=is_crit)

        if is_crit:
            self.sfx.play_pitched("critical")
        else:
            self.sfx.play_pitched("impact")

        if self.hp <= 0:
            self.hp = 0.0
            self.alive = False
            effects.spawn_explosion(self.x, self.y, self.color, count=100, intensity=3.2)
            effects.spawn_explosion(self.x, self.y, (255, 255, 200), count=45, intensity=2.2)
            effects.trigger_shake(0.7, 22.0)
            self.sfx.play("death")

    def heal(self, amount: float, effects: EffectsManager) -> None:
        amount = max(0.0, safe_float(amount))
        self.hp = min(self.max_hp, self.hp + amount)
        effects.add_damage_number(self.x, self.y, amount, is_heal=True)

    # ──────────────────────────────────────────────
    #  UPDATE
    # ──────────────────────────────────────────────

    def update(
        self,
        dt: float,
        enemy: "Ball",
        projectiles: List[Projectile],
        effects: EffectsManager,
    ) -> List[Projectile]:
        if not self.alive:
            return []
        dt = max(0.0, min(dt, 0.05))   # Hard cap 50ms para estabilidad
        new_projectiles: List[Projectile] = []

        self._update_timers(dt)

        if self.is_frozen or self.is_stopped:
            self.trail.update(dt)
            return new_projectiles

        # ── Modo agresivo por inactividad ────────
        self.last_hit_timer += dt
        if self.last_hit_timer > AGGRO_TIMEOUT and not self.is_aggro:
            self.is_aggro = True
            self.aggro_timer = 4.0

        if self.is_aggro:
            self.aggro_timer -= dt
            if self.aggro_timer <= 0:
                self.is_aggro = False
                self.last_hit_timer = 0.0

        # ── Dirección IA (steering hacia enemigo) ─
        ai_dx, ai_dy = self.ai.decide(self, enemy, dt)

        # Mezcla: física (rebotes) + steering IA
        steer_strength = 0.18 if not self.is_aggro else 0.30
        self.vx += ai_dx * steer_strength
        self.vy += ai_dy * steer_strength

        # Aplicar berserk / aggro a la magnitud
        speed_mult = 1.0
        if self.is_berserked:
            speed_mult *= 1.8
        if self.is_aggro:
            speed_mult *= AGGRO_SPEED_MULT

        # Normalizar a velocidad deseada (conservar dirección, ajustar magnitud)
        target_speed = self.speed * speed_mult
        current_mag = math.sqrt(self.vx**2 + self.vy**2)
        if current_mag > 0.001:
            # Acercar suavemente la magnitud al target
            blend = 0.12
            self.vx = self.vx / current_mag * (current_mag * (1-blend) + target_speed * blend)
            self.vy = self.vy / current_mag * (current_mag * (1-blend) + target_speed * blend)
        else:
            angle = random.uniform(0, math.pi * 2)
            self.vx = math.cos(angle) * target_speed
            self.vy = math.sin(angle) * target_speed

        # ── Mover ────────────────────────────────
        new_x = self.x + self.vx * dt * 60
        new_y = self.y + self.vy * dt * 60

        # ── Rebote contra paredes ─────────────────
        new_x, new_y, self.vx, self.vy, bx, by = bounce_off_walls(
            new_x, new_y, self.vx, self.vy, self.radius, restitution=0.95
        )
        if bx or by:
            self.sfx.play_pitched("wall_bounce", pitch_factor=random.uniform(0.85, 1.25))
            effects.spawn_explosion(new_x, new_y, self.color, count=4, intensity=0.4)

        self.x, self.y = new_x, new_y

        # Cap de velocidad global para evitar explosión de velocidad
        _max_v = self.speed * 3.0
        _vmag = math.sqrt(self.vx ** 2 + self.vy ** 2)
        if _vmag > _max_v:
            _sc = _max_v / _vmag
            self.vx *= _sc
            self.vy *= _sc

        self.vel = (self.vx, self.vy)

        # Trail & rotación
        self.trail.add_point(self.x, self.y)
        self.trail.update(dt)
        speed_vis = math.sqrt(self.vx**2 + self.vy**2)
        self.rotation = (self.rotation + self.rotation_speed * (speed_vis / 10.0) * dt * 60) % 360

        # ── Disparo ───────────────────────────────
        if self.fire_timer > 0:
            self.fire_timer -= dt
        fire_rate_actual = self.fire_rate * (AGGRO_FIRE_MULT if self.is_aggro else 1.0)
        if self._should_fire_now(enemy, fire_rate_actual):
            new_projectiles.extend(self._shoot(enemy, effects))
            self.last_hit_timer = 0.0   # Resetear inactividad al disparar

        # ── Ultimate ──────────────────────────────
        if self.ultimate_timer > 0:
            self.ultimate_timer -= dt
        elif self.ai.should_use_ultimate(self, sudden_death=self.sudden_death):
            new_projectiles.extend(self._use_ultimate(enemy, effects))

        # ── Laser activo ─────────────────────────
        if self.active_laser:
            if self.active_laser.alive:
                aim = self.ai.get_aim_direction(self, enemy)
                self.active_laser.update(dt, self.x, self.y, math.atan2(aim[1], aim[0]))
                if self.active_laser.check_hit(enemy.x, enemy.y, enemy.radius):
                    enemy.take_damage(self.damage * 1.5 * dt, effects)
                    self.total_damage_dealt += self.damage * 1.5 * dt
            else:
                self.active_laser = None

        # ── Black Hole ───────────────────────────
        if self.black_hole_pos and self.black_hole_timer > 0:
            self._update_black_hole(dt, enemy, effects)

        return new_projectiles

    def _should_fire_now(self, enemy: "Ball", fire_rate: float) -> bool:
        if self.fire_timer > 0:
            return False
        return self.ai.should_fire(self, enemy, self.fire_timer)

    def _update_timers(self, dt: float) -> None:
        for attr, flag in [
            ("frozen_timer","is_frozen"),
            ("berserk_timer","is_berserked"),
            ("stopped_timer","is_stopped"),
        ]:
            val = getattr(self, attr)
            if val > 0:
                new_val = val - dt
                setattr(self, attr, new_val)
                if new_val <= 0:
                    setattr(self, flag, False)
        if self.invincible_timer > 0: self.invincible_timer -= dt
        if self.hit_flash_timer > 0:  self.hit_flash_timer -= dt

    def _update_black_hole(self, dt: float, enemy: "Ball", effects: EffectsManager) -> None:
        self.black_hole_timer -= dt
        bh_x, bh_y = self.black_hole_pos
        pull_dx, pull_dy = normalize(bh_x - enemy.x, bh_y - enemy.y)
        strength = 5.0 if self.sudden_death else 3.0
        enemy.x += pull_dx * strength
        enemy.y += pull_dy * strength
        # También afecta la velocidad del enemigo (capped para evitar explosión de velocidad)
        enemy.vx += pull_dx * 0.8
        enemy.vy += pull_dy * 0.8
        _max_bh_speed = enemy.speed * 2.5
        _mag = math.sqrt(enemy.vx ** 2 + enemy.vy ** 2)
        if _mag > _max_bh_speed:
            _s = _max_bh_speed / _mag
            enemy.vx *= _s
            enemy.vy *= _s
        if distance((enemy.x, enemy.y), self.black_hole_pos) < 100:
            dmg = self.damage * 0.06 * dt * 60
            enemy.take_damage(dmg, effects)
            self.total_damage_dealt += dmg
        if self.black_hole_timer <= 0:
            effects.spawn_explosion(bh_x, bh_y, (80,0,120), count=70, intensity=2.8)
            effects.trigger_shake(0.45, 14.0)
            self.black_hole_pos = None

    # ──────────────────────────────────────────────
    #  DISPARO
    # ──────────────────────────────────────────────

    def _shoot(self, enemy: "Ball", effects: EffectsManager) -> List[Projectile]:
        self.fire_timer = 1.0 / self.fire_rate
        aim_x, aim_y = self.ai.get_aim_direction(self, enemy)
        is_crit = random.random() < self.crit_chance
        dmg = self.damage * (self.crit_multiplier if is_crit else 1.0)
        if is_crit:
            self.total_crits += 1
        if self.is_berserked:
            dmg *= 1.6
        if self.is_aggro:
            dmg *= 1.3

        self.sfx.play_pitched("shoot")

        return [Projectile(
            x=self.x + aim_x * (self.radius + 6),
            y=self.y + aim_y * (self.radius + 6),
            vx=aim_x * self.projectile_speed,
            vy=aim_y * self.projectile_speed,
            damage=dmg,
            owner_id=self.ball_id,
            color=self.color,
            speed=self.projectile_speed,
            is_crit=is_crit,
            proj_type=self._proj_type,
        )]

    # ──────────────────────────────────────────────
    #  ULTIMATES
    # ──────────────────────────────────────────────

    def _use_ultimate(self, enemy: "Ball", effects: EffectsManager) -> List[Projectile]:
        self.ultimate_timer = self.ultimate_cooldown
        effects.spawn_ultimate_explosion(self.x, self.y, self.secondary_color)
        effects.show_ultimate_text(self.ultimate_name, self.secondary_color)
        self.sfx.play("ultimate")

        dispatch = {
            "Thunder Storm": self._ult_thunder_storm,
            "Fire Blast":    self._ult_fire_blast,
            "Ice Prison":    self._ult_ice_prison,
            "Shadow Clone":  self._ult_shadow_clone,
            "Laser Beam":    self._ult_laser_beam,
            "Meteor Strike": self._ult_meteor_strike,
            "Time Stop":     self._ult_time_stop,
            "Berserk Mode":  self._ult_berserk_mode,
            "Healing Aura":  self._ult_healing_aura,
            "Black Hole":    self._ult_black_hole,
        }
        fn = dispatch.get(self.ultimate_name)
        return fn(enemy, effects) if fn else []

    def _make_proj(self, angle, speed_mult, dmg_mult, color, ptype, is_crit=True, ox=0, oy=0):
        spd = self.projectile_speed * speed_mult
        return Projectile(
            x=self.x+ox, y=self.y+oy,
            vx=math.cos(angle)*spd, vy=math.sin(angle)*spd,
            damage=self.damage*dmg_mult, owner_id=self.ball_id,
            color=safe_color(color), speed=spd,
            is_crit=is_crit, proj_type=ptype,
        )

    def _ult_thunder_storm(self, enemy, effects) -> List[Projectile]:
        effects.trigger_shake(0.5, 13.0)
        return [self._make_proj(i/12*math.pi*2, 1.7, 2.2, (255,240,60), "thunder")
                for i in range(12)]

    def _ult_fire_blast(self, enemy, effects) -> List[Projectile]:
        effects.trigger_shake(0.4, 11.0)
        base = math.atan2(enemy.y-self.y, enemy.x-self.x)
        return [self._make_proj(base+(i-3)*0.22, 1.5, 2.6, (255,110,0), "fire")
                for i in range(7)]

    def _ult_ice_prison(self, enemy, effects) -> List[Projectile]:
        enemy.is_frozen = True; enemy.frozen_timer = 2.0
        effects.spawn_explosion(enemy.x, enemy.y, (150,220,255), count=55, intensity=2.0)
        # Detener al enemigo físicamente
        enemy.vx *= 0.0; enemy.vy *= 0.0
        base = math.atan2(enemy.y-self.y, enemy.x-self.x)
        return [self._make_proj(base+(i-1.5)*0.28, 1.4, 1.9, (150,220,255), "ice", is_crit=False)
                for i in range(4)]

    def _ult_shadow_clone(self, enemy, effects) -> List[Projectile]:
        projs = []
        for ox, oy in [(-130,-90),(130,-90),(-130,90),(130,90)]:
            angle = math.atan2(enemy.y-(self.y+oy), enemy.x-(self.x+ox))
            projs.append(self._make_proj(angle, 1.4, 1.9, (160,50,255), "shadow",
                                         ox=ox, oy=oy))
        return projs

    def _ult_laser_beam(self, enemy, effects) -> List[Projectile]:
        angle = math.atan2(enemy.y-self.y, enemy.x-self.x)
        self.active_laser = LaserBeam(self.x, self.y, angle, self.color,
                                      self.damage*4, self.ball_id, duration=3.5)
        return []

    def _ult_meteor_strike(self, enemy, effects) -> List[Projectile]:
        effects.trigger_shake(0.6, 17.0)
        projs = []
        for _ in range(5):
            sx = enemy.x + random.uniform(-110,110)
            tx = enemy.x + random.uniform(-70,70)
            ty = enemy.y + random.uniform(-40,40)
            angle = math.atan2(ty-(ARENA_TOP-60), tx-sx)
            projs.append(self._make_proj(angle, 1.4, 1.8, (220,110,0), "meteor",
                                         ox=sx-self.x, oy=(ARENA_TOP-60)-self.y))
        return projs

    def _ult_time_stop(self, enemy, effects) -> List[Projectile]:
        enemy.is_stopped = True; enemy.stopped_timer = 2.8
        enemy.vx = 0.0; enemy.vy = 0.0
        effects.spawn_explosion(ARENA_WIDTH/2,(ARENA_TOP+ARENA_BOTTOM)/2,
                                (200,200,255),count=65,intensity=2.2)
        effects.trigger_shake(0.3, 9.0)
        base = math.atan2(enemy.y-self.y, enemy.x-self.x)
        return [self._make_proj(base+(i-2.5)*0.14, 1.5, 2.2, (180,180,255), "void")
                for i in range(6)]

    def _ult_berserk_mode(self, enemy, effects) -> List[Projectile]:
        self.is_berserked = True; self.berserk_timer = 5.5
        # Impulso de velocidad física
        self.vx *= 1.8; self.vy *= 1.8
        effects.spawn_explosion(self.x, self.y, (255,30,30), count=65, intensity=2.5)
        base = math.atan2(enemy.y-self.y, enemy.x-self.x)
        return [self._make_proj(base+(i-1.5)*0.25, 1.6, 1.8, (255,60,60), "rage", is_crit=True)
                for i in range(4)]

    def _ult_healing_aura(self, enemy, effects) -> List[Projectile]:
        self.heal(self.max_hp * 0.15, effects)
        self.invincible_timer = 1.4
        effects.spawn_explosion(self.x, self.y, (50,255,100), count=55, intensity=2.0)
        return []

    def _ult_black_hole(self, enemy, effects) -> List[Projectile]:
        mx = (self.x+enemy.x)/2; my = (self.y+enemy.y)/2
        self.black_hole_pos = (mx, my)
        self.black_hole_timer = 5.0
        effects.spawn_explosion(mx, my, (80,0,120), count=75, intensity=2.8)
        effects.trigger_shake(0.8, 22.0)
        return []

    # ──────────────────────────────────────────────
    #  DRAW
    # ──────────────────────────────────────────────

    def draw(self, surface: pygame.Surface) -> None:
        if not self.alive:
            return
        try:
            x, y = int(self.x), int(self.y)
            r = safe_radius(self.radius, 10)

            self.trail.draw(surface)

            if self.hit_flash_timer > 0:
                draw_color = (255, 255, 255)
            elif self.is_frozen:
                draw_color = (120, 200, 255)
            elif self.is_berserked:
                draw_color = (255, 60, 60)
            elif self.is_stopped:
                draw_color = (200, 200, 255)
            elif self.is_aggro:
                # Pulso naranja para modo agresivo
                pulse = abs(math.sin(pygame.time.get_ticks() * 0.01))
                cr, cg, cb = self.color
                draw_color = (
                    min(255, cr + int(pulse * 80)),
                    max(0,   cg - int(pulse * 40)),
                    max(0,   cb - int(pulse * 40)),
                )
            else:
                draw_color = self.color

            # Sombra
            sh = pygame.Surface((r*2+14, r*2+14), pygame.SRCALPHA)
            pygame.draw.circle(sh, (0,0,0,65), (r+7,r+7), r)
            surface.blit(sh, (x-r, y-r+11))

            # Glow exterior
            gsize = r*3+8
            gsurf = pygame.Surface((gsize,gsize), pygame.SRCALPHA)
            sr2, sg2, sb2 = self.secondary_color
            pygame.draw.circle(gsurf, (sr2,sg2,sb2,50), (gsize//2,gsize//2), r+14)
            surface.blit(gsurf, (x-gsize//2, y-gsize//2))

            # Cuerpo
            pygame.draw.circle(surface, draw_color, (x,y), r)

            # Patrón interno rotado
            ar = math.radians(self.rotation)
            for i in range(3):
                a = ar + i*(math.pi*2/3)
                ix = int(x + math.cos(a)*r*0.48)
                iy = int(y + math.sin(a)*r*0.48)
                pygame.draw.circle(surface, self.secondary_color,
                                   (ix,iy), safe_radius(r//5, 2))

            # Borde
            bc = tuple(max(0, min(255, c+70)) for c in draw_color)
            pygame.draw.circle(surface, bc, (x,y), r, 3)

            # Brillo
            pygame.draw.circle(surface, (255,255,255),
                               (x-r//3, y-r//3), safe_radius(r//4, 2))

            # Anillos de estado
            if self.is_berserked:
                pygame.draw.circle(surface, (255,200,0), (x,y), r+7, 3)
            if self.is_frozen:
                pygame.draw.circle(surface, (180,240,255), (x,y), r+7, 4)
            if self.is_aggro:
                pygame.draw.circle(surface, (255,120,0), (x,y), r+5, 2)

        except Exception:
            pass

    def draw_ui(self, surface, is_left, font_small, font_medium) -> None:
        try:
            W = surface.get_width()
            BAR_W, BAR_H = 430, 32
            MARGIN = 32
            bar_x = MARGIN if is_left else W - BAR_W - MARGIN
            bar_y = 72

            # Fondo barra
            pygame.draw.rect(surface, (15,15,15), (bar_x-3, bar_y-3, BAR_W+6, BAR_H+6))
            pygame.draw.rect(surface, (65,12,12), (bar_x, bar_y, BAR_W, BAR_H))

            # HP fill
            hp_r = max(0.0, min(1.0, self.hp / self.max_hp))
            hp_w = int(BAR_W * hp_r)
            hp_col = ((50,215,80) if hp_r>0.6 else (235,190,0) if hp_r>0.3 else (235,50,50))
            if hp_w > 0:
                pygame.draw.rect(surface, hp_col, (bar_x, bar_y, hp_w, BAR_H))
                hl = pygame.Surface((hp_w, BAR_H//2), pygame.SRCALPHA)
                hl.fill((255,255,255,32)); surface.blit(hl, (bar_x, bar_y))

            pygame.draw.rect(surface, (180,180,180), (bar_x-3,bar_y-3,BAR_W+6,BAR_H+6), 2)

            # HP text centrado en la barra
            hp_txt = font_small.render(f"{int(self.hp):,} / {int(self.max_hp):,}", True, (255,255,255))
            surface.blit(hp_txt, (bar_x + BAR_W//2 - hp_txt.get_width()//2, bar_y + 6))

            # Nombre
            n_sh = font_medium.render(self.name, True, (0,0,0))
            n_tx = font_medium.render(self.name, True, self.color)
            surface.blit(n_sh, (bar_x+2, bar_y-42))
            surface.blit(n_tx, (bar_x,   bar_y-44))

            # Sudden Death badge
            if self.sudden_death:
                sd = font_small.render("💀 SUDDEN DEATH", True, (255,55,55))
                surface.blit(sd, (bar_x, bar_y+BAR_H+5))
                return

            # Aggro badge
            if self.is_aggro:
                ag = font_small.render("🔥 AGGRO MODE", True, (255,140,0))
                surface.blit(ag, (bar_x, bar_y+BAR_H+5))
                return

            # Ultimate cooldown bar
            ult_y = bar_y + BAR_H + 6
            ULT_H = 18
            if self.ultimate_timer <= 0:
                us = pygame.Surface((BAR_W, ULT_H), pygame.SRCALPHA)
                sr,sg,sb = self.secondary_color
                us.fill((sr,sg,sb,215)); surface.blit(us, (bar_x, ult_y))
                ut = font_small.render(f"⚡ {self.ultimate_name}  READY!", True, (0,0,0))
            else:
                prog = max(0.0, min(1.0, 1.0-(self.ultimate_timer/self.ultimate_cooldown)))
                cd_w = int(BAR_W * prog)
                pygame.draw.rect(surface, (22,22,52), (bar_x,ult_y,BAR_W,ULT_H))
                if cd_w>0:
                    pygame.draw.rect(surface, self.secondary_color, (bar_x,ult_y,cd_w,ULT_H))
                ut = font_small.render(
                    f"⚡ {self.ultimate_name}  {self.ultimate_timer:.1f}s", True, (175,175,175))
            pygame.draw.rect(surface, (120,120,120), (bar_x,ult_y,BAR_W,ULT_H), 1)
            surface.blit(ut, (bar_x+5, ult_y+1))
        except Exception:
            pass

    def draw_laser(self, surface) -> None:
        if self.active_laser and self.active_laser.alive:
            self.active_laser.draw(surface)

    def draw_black_hole(self, surface) -> None:
        if not self.black_hole_pos or self.black_hole_timer <= 0:
            return
        try:
            bx, by = int(self.black_hole_pos[0]), int(self.black_hole_pos[1])
            pulse = abs(math.sin(self.black_hole_timer * 3.5))
            r_out = int(60 + pulse * 22)
            for ri in range(r_out, 0, -10):
                alpha = int(185 * (1 - ri/r_out))
                bs = pygame.Surface((ri*2+4,ri*2+4), pygame.SRCALPHA)
                pygame.draw.circle(bs, (60,0,100,alpha), (ri+2,ri+2), ri)
                surface.blit(bs, (bx-ri-2, by-ri-2))
            pygame.draw.circle(surface, (12,0,25), (bx,by), 24)
            pygame.draw.circle(surface, (170,0,230), (bx,by), 24, 3)
        except Exception:
            pass
