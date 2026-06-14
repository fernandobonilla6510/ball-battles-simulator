"""
physics.py - Motor de física 2D para Ball Battles v3
Rebotes reales contra paredes y entre bolas, velocidad constante garantizada.
"""

import math
from typing import Tuple, List

# ── Arena dimensions ────────────────────────────────
ARENA_WIDTH  = 1080
ARENA_HEIGHT = 1500
ARENA_TOP    = 250
ARENA_BOTTOM = ARENA_TOP + ARENA_HEIGHT - 420   # ~1330

# Velocidad mínima garantizada para que las bolas nunca se queden quietas
MIN_BALL_SPEED = 3.5


def clamp(value: float, min_val: float, max_val: float) -> float:
    return max(min_val, min(max_val, value))


def safe_sqrt(v: float) -> float:
    return math.sqrt(max(0.0, v))


def distance(pos1: Tuple[float, float], pos2: Tuple[float, float]) -> float:
    dx = pos2[0] - pos1[0]
    dy = pos2[1] - pos1[1]
    return safe_sqrt(dx * dx + dy * dy)


def normalize(dx: float, dy: float) -> Tuple[float, float]:
    mag = safe_sqrt(dx * dx + dy * dy)
    if mag < 0.001:
        # Vector cero → dirección aleatoria para evitar bolas estáticas
        import random
        angle = random.uniform(0, math.pi * 2)
        return (math.cos(angle), math.sin(angle))
    return (dx / mag, dy / mag)


def angle_between(pos1: Tuple[float, float], pos2: Tuple[float, float]) -> float:
    return math.atan2(pos2[1] - pos1[1], pos2[0] - pos1[0])


def check_circle_collision(
    pos1: Tuple[float, float], r1: float,
    pos2: Tuple[float, float], r2: float
) -> bool:
    return distance(pos1, pos2) < (r1 + r2)


def resolve_ball_collision(
    pos1: List[float], vel1: List[float], r1: float,
    pos2: List[float], vel2: List[float], r2: float,
    restitution: float = 1.15      # >1.0 = rebote elástico-plus (más energético)
) -> Tuple[List[float], List[float]]:
    """
    Colisión elástica entre dos bolas con restitución configurable.
    restitution > 1.0 añade energía al choque (efecto bouncy arena).
    Garantiza que ninguna bola quede con velocidad cero tras el impacto.
    """
    dx = pos2[0] - pos1[0]
    dy = pos2[1] - pos1[1]
    dist = safe_sqrt(dx * dx + dy * dy)

    if dist < 0.001:
        # Bolas superpuestas: empujar en direcciones opuestas aleatorias
        import random
        angle = random.uniform(0, math.pi * 2)
        speed = 5.0
        return (
            [math.cos(angle + math.pi) * speed, math.sin(angle + math.pi) * speed],
            [math.cos(angle) * speed, math.sin(angle) * speed],
        )

    nx = dx / dist
    ny = dy / dist

    # Separar bolas solapadas
    overlap = (r1 + r2) - dist
    if overlap > 0:
        pos1[0] -= nx * overlap * 0.52
        pos1[1] -= ny * overlap * 0.52
        pos2[0] += nx * overlap * 0.52
        pos2[1] += ny * overlap * 0.52

    dvx = vel1[0] - vel2[0]
    dvy = vel1[1] - vel2[1]
    dot = dvx * nx + dvy * ny

    if dot < 0:
        return vel1, vel2  # Ya se separan

    impulse = restitution * dot

    new_vel1 = [vel1[0] - impulse * nx, vel1[1] - impulse * ny]
    new_vel2 = [vel2[0] + impulse * nx, vel2[1] + impulse * ny]

    # Garantizar velocidad mínima tras colisión
    for v in (new_vel1, new_vel2):
        mag = safe_sqrt(v[0]**2 + v[1]**2)
        if mag < MIN_BALL_SPEED:
            import random
            angle = math.atan2(v[1], v[0]) if mag > 0.001 else random.uniform(0, math.pi*2)
            v[0] = math.cos(angle) * MIN_BALL_SPEED
            v[1] = math.sin(angle) * MIN_BALL_SPEED

    return new_vel1, new_vel2


def bounce_off_walls(
    x: float, y: float,
    vx: float, vy: float,
    radius: float,
    restitution: float = 0.92
) -> Tuple[float, float, float, float, bool, bool]:
    """
    Rebota vx/vy contra los bordes del arena.
    Retorna (x, y, vx, vy, bounced_x, bounced_y).
    Garantiza velocidad mínima después del rebote.
    """
    margin = radius + 4
    bx = False
    by = False

    if x < margin:
        x = margin
        vx = abs(vx) * restitution
        bx = True
    elif x > ARENA_WIDTH - margin:
        x = ARENA_WIDTH - margin
        vx = -abs(vx) * restitution
        bx = True

    if y < ARENA_TOP + margin:
        y = ARENA_TOP + margin
        vy = abs(vy) * restitution
        by = True
    elif y > ARENA_BOTTOM - margin:
        y = ARENA_BOTTOM - margin
        vy = -abs(vy) * restitution
        by = True

    # Velocidad mínima garantizada
    speed = safe_sqrt(vx*vx + vy*vy)
    if speed < MIN_BALL_SPEED:
        if speed < 0.001:
            import random
            angle = random.uniform(0, math.pi * 2)
            vx = math.cos(angle) * MIN_BALL_SPEED
            vy = math.sin(angle) * MIN_BALL_SPEED
        else:
            factor = MIN_BALL_SPEED / speed
            vx *= factor
            vy *= factor

    return x, y, vx, vy, bx, by


def keep_in_arena(
    x: float, y: float, radius: float
) -> Tuple[float, float, bool, bool]:
    """Versión simple (sin velocidad) para compatibilidad."""
    margin = radius + 4
    bx = x < margin or x > ARENA_WIDTH - margin
    by = y < ARENA_TOP + margin or y > ARENA_BOTTOM - margin
    x = clamp(x, margin, ARENA_WIDTH - margin)
    y = clamp(y, ARENA_TOP + margin, ARENA_BOTTOM - margin)
    return x, y, bx, by


def predict_intercept(
    shooter_pos: Tuple[float, float],
    target_pos:  Tuple[float, float],
    target_vel:  Tuple[float, float],
    projectile_speed: float
) -> Tuple[float, float]:
    rx = target_pos[0] - shooter_pos[0]
    ry = target_pos[1] - shooter_pos[1]

    a = target_vel[0]**2 + target_vel[1]**2 - projectile_speed**2
    b = 2 * (rx * target_vel[0] + ry * target_vel[1])
    c = rx**2 + ry**2

    discriminant = b**2 - 4 * a * c
    if abs(a) < 0.001 or discriminant < 0:
        return normalize(rx, ry)

    sq = safe_sqrt(discriminant)
    t1 = (-b + sq) / (2 * a)
    t2 = (-b - sq) / (2 * a)

    t = None
    if t1 > 0 and t2 > 0:
        t = min(t1, t2)
    elif t1 > 0:
        t = t1
    elif t2 > 0:
        t = t2

    if t is None:
        return normalize(rx, ry)

    return normalize(
        target_pos[0] + target_vel[0] * t - shooter_pos[0],
        target_pos[1] + target_vel[1] * t - shooter_pos[1],
    )
