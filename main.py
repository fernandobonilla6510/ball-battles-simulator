"""
main.py - Ball Battles Simulator v3
Rebotes físicos, colisión bola-bola, sonidos, intro 1s, NUM_BATTLES=10.
"""

import os, sys, json, time, random, math, pygame, itertools
from pathlib import Path
from typing import List, Tuple, Optional, Dict, Any

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from engine.battle import Ball, SUDDEN_DEATH_AFTER
from engine.effects import EffectsManager
from engine.projectile import Projectile
from engine.physics import (
    ARENA_WIDTH, ARENA_TOP, ARENA_BOTTOM,
    check_circle_collision, resolve_ball_collision
)
from engine.sound_manager import get_sound_manager
from renderer.renderer import Renderer, SCREEN_W, SCREEN_H
from renderer.video_export import FastExporter, mix_audio_into_video

# ── CONFIGURACIÓN PRINCIPAL ───────────────────────
NUM_BATTLES     = 10        # ← Cambiar aquí para más/menos videos
OUTPUT_DIR      = "output"
DATA_FILE       = "data/characters.json"
TARGET_FPS      = 60
EXPORT_FPS      = 30
INTRO_DURATION  = 1.0       # 1 segundo exacto
BATTLE_MAX      = 15.0      # Máximo absoluto (~37s video) (SD termina antes)
VICTORY_DURATION = 2.5      # Pantalla de victoria


def load_characters(path: str) -> Dict[str, Any]:
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def create_battle_pairs(characters: Dict[str, Any], count: int) -> List[Tuple[str, str]]:
    names = list(characters.keys())
    combos = list(itertools.combinations(names, 2))
    random.shuffle(combos)
    pairs = []
    while len(pairs) < count:
        pairs.extend(combos)
    random.shuffle(pairs)
    return pairs[:count]


def get_start_positions() -> Tuple[Tuple[float, float], Tuple[float, float]]:
    mid_y = (ARENA_TOP + ARENA_BOTTOM) / 2
    offset_y = random.uniform(-80, 80)
    return (
        (ARENA_WIDTH * 0.25, mid_y + offset_y),
        (ARENA_WIDTH * 0.75, mid_y - offset_y),
    )


def handle_ball_collision(
    ball1: Ball, ball2: Ball, effects: EffectsManager
) -> None:
    """
    Resuelve la colisión física entre las dos bolas.
    Aplica daño de contacto, efectos visuales y sonido.
    """
    if not ball1.alive or not ball2.alive:
        return
    if not check_circle_collision(
        (ball1.x, ball1.y), ball1.radius,
        (ball2.x, ball2.y), ball2.radius
    ):
        return

    pos1 = [ball1.x, ball1.y]
    pos2 = [ball2.x, ball2.y]
    vel1 = [ball1.vx, ball1.vy]
    vel2 = [ball2.vx, ball2.vy]

    new_vel1, new_vel2 = resolve_ball_collision(
        pos1, vel1, ball1.radius,
        pos2, vel2, ball2.radius,
        restitution=1.05
    )

    # Aplicar resultados
    ball1.x, ball1.y = pos1[0], pos1[1]
    ball2.x, ball2.y = pos2[0], pos2[1]
    ball1.vx, ball1.vy = new_vel1[0], new_vel1[1]
    ball2.vx, ball2.vy = new_vel2[0], new_vel2[1]

    # Daño de contacto (relativo a la velocidad de impacto)
    impact_speed = math.sqrt(
        (vel1[0]-vel2[0])**2 + (vel1[1]-vel2[1])**2
    )
    contact_damage = impact_speed * 0.10

    if contact_damage > 4.0:
        mid_x = (ball1.x + ball2.x) / 2
        mid_y = (ball1.y + ball2.y) / 2

        ball1.total_damage_dealt += contact_damage * 0.5
        ball2.total_damage_dealt += contact_damage * 0.5

        ball2.take_damage(contact_damage * 0.5, effects, is_crit=False)
        ball1.take_damage(contact_damage * 0.5, effects, is_crit=False)

        effects.spawn_explosion(mid_x, mid_y, (255, 220, 100), count=20, intensity=1.4)
        effects.trigger_shake(0.08, 4.0)

        sfx = get_sound_manager()
        sfx.play_pitched("ball_collision", pitch_factor=random.uniform(0.8, 1.3))


class BattleSimulator:

    def __init__(self, headless: bool = True) -> None:
        self.headless = headless
        if headless:
            os.environ["SDL_VIDEODRIVER"] = "dummy"
            os.environ["SDL_AUDIODRIVER"] = "dummy"

        pygame.init()
        pygame.display.set_caption("Ball Battles v3")
        self.screen = pygame.display.set_mode(
            (SCREEN_W, SCREEN_H), pygame.NOFRAME if headless else 0
        )
        self.characters = load_characters(DATA_FILE)
        print(f"[BattleSimulator] {len(self.characters)} personajes | "
              f"Generando {NUM_BATTLES} videos")
        os.makedirs(OUTPUT_DIR, exist_ok=True)
        self.clock = pygame.time.Clock()
        self.sfx = get_sound_manager()

    def run_single_battle(
        self, name1: str, name2: str,
        battle_num: int, export: bool = True
    ) -> Optional[str]:
        output_path = os.path.join(OUTPUT_DIR, f"video_{battle_num:03d}.mp4")
        print(f"\n[{battle_num:02d}] {name1} ⚔ {name2}")

        pos1, pos2 = get_start_positions()
        ball1 = Ball(0, name1, self.characters[name1], pos1[0], pos1[1])
        ball2 = Ball(1, name2, self.characters[name2], pos2[0], pos2[1])

        effects  = EffectsManager(SCREEN_W, SCREEN_H)
        renderer = Renderer(self.screen)
        exporter = FastExporter(output_path, fps=EXPORT_FPS) if export else None

        self.sfx.reset_timeline()   # Limpiar timeline de la batalla anterior
        DT = 1.0 / TARGET_FPS

        # ── FASE 1: INTRO (1s) ───────────────────
        intro_t = 0.0
        _countdown_played = False
        while intro_t < INTRO_DURATION:
            self.sfx.set_time(intro_t)
            if not _countdown_played:
                self.sfx.play("countdown")
                _countdown_played = True
            self._handle_events()
            renderer.update(DT)
            renderer.draw_background()
            renderer.draw_intro(name1, name2, intro_t / INTRO_DURATION)
            if exporter: exporter.capture_frame(self.screen)
            pygame.display.flip()
            intro_t += DT
            if not self.headless: self.clock.tick(TARGET_FPS)

        # ── FASE 2: COMBATE ──────────────────────
        projectiles: List[Projectile] = []
        battle_t = 0.0
        winner: Optional[Ball] = None
        sudden_death_active = False
        ball_coll_cooldown = 0.0   # Cooldown para colisión bola-bola

        while battle_t < BATTLE_MAX:
            self.sfx.set_time(INTRO_DURATION + battle_t)
            self._handle_events()
            renderer.update(DT)
            effects.update(DT)

            # KO check
            if ball1.alive != ball2.alive:
                winner = ball1 if ball1.alive else ball2
                break
            if not ball1.alive and not ball2.alive:
                winner = ball1 if ball1.total_damage_dealt >= ball2.total_damage_dealt else ball2
                break

            # Sudden Death
            if not sudden_death_active and battle_t >= SUDDEN_DEATH_AFTER:
                sudden_death_active = True
                ball1.activate_sudden_death()
                ball2.activate_sudden_death()
                effects.activate_sudden_death()
                print(f"  ⚠  SUDDEN DEATH @ {battle_t:.1f}s")

            # Update bolas
            new1 = ball1.update(DT, ball2, projectiles, effects)
            new2 = ball2.update(DT, ball1, projectiles, effects)
            projectiles.extend(new1 + new2)

            # Colisión bola-bola (throttled)
            ball_coll_cooldown -= DT
            if ball_coll_cooldown <= 0:
                handle_ball_collision(ball1, ball2, effects)
                ball_coll_cooldown = 0.12   # Máx ~8 colisiones/seg

            # Proyectiles
            for proj in projectiles:
                proj.update(DT)
                if not proj.alive: continue
                target = ball2 if proj.owner_id == 0 else ball1
                shooter = ball1 if proj.owner_id == 0 else ball2
                if target.alive and proj.get_rect_check(target.x, target.y, target.radius):
                    shooter.total_damage_dealt += proj.damage
                    shooter.last_hit_timer = 0.0   # Resetear inactividad
                    target.take_damage(proj.damage, effects, is_crit=proj.is_crit)
                    proj.alive = False
            projectiles = [p for p in projectiles if p.alive]

            # ── RENDER ────────────────────────────
            renderer.draw_background()
            effects.draw_background_effects(self.screen)

            ball1.draw_black_hole(self.screen)
            ball2.draw_black_hole(self.screen)

            for proj in projectiles:
                proj.draw(self.screen)

            ball1.draw_laser(self.screen)
            ball2.draw_laser(self.screen)

            ball1.draw(self.screen)
            ball2.draw(self.screen)

            effects.draw_foreground_effects(self.screen)

            # Screen shake
            sx, sy = effects.get_shake_offset()
            if sx or sy:
                tmp = self.screen.copy()
                self.screen.fill((0,0,0))
                self.screen.blit(tmp, (int(sx), int(sy)))

            renderer.draw_battle_ui(ball1, ball2, battle_t, battle_num)
            effects.draw_overlay_effects(self.screen)

            if exporter: exporter.capture_frame(self.screen)
            pygame.display.flip()

            battle_t += DT
            if not self.headless: self.clock.tick(TARGET_FPS)

        # Ganador por HP si no hubo KO
        if winner is None:
            winner = ball1 if ball1.hp >= ball2.hp else ball2
        loser = ball2 if winner is ball1 else ball1

        final_battle_t = battle_t   # Guardar para cálculo de duración de video
        self.sfx.set_time(INTRO_DURATION + final_battle_t)
        self.sfx.play("victory")
        print(f"  → 🏆 {winner.name}  HP:{int(winner.hp)}  "
              f"DMG:{int(winner.total_damage_dealt):,}  CRITS:{winner.total_crits}")

        # ── FASE 3: VICTORIA (3.5s) ──────────────
        vic_t = 0.0
        while vic_t < VICTORY_DURATION:
            self.sfx.set_time(INTRO_DURATION + final_battle_t + vic_t)
            self._handle_events()
            renderer.update(DT)
            effects.update(DT)
            renderer.draw_background()
            effects.draw_background_effects(self.screen)
            ball1.draw(self.screen)
            ball2.draw(self.screen)
            renderer.draw_victory(winner, loser, vic_t / VICTORY_DURATION)
            effects.draw_overlay_effects(self.screen)
            if exporter: exporter.capture_frame(self.screen)
            pygame.display.flip()
            vic_t += DT
            if not self.headless: self.clock.tick(TARGET_FPS)

        # ── EXPORTAR ─────────────────────────────
        if exporter and exporter.frame_count > 0:
            dur = exporter.frame_count / EXPORT_FPS
            print(f"  → Exportando {exporter.frame_count} frames ({dur:.1f}s)...")
            ok = exporter.export()
            if ok:
                video_dur = INTRO_DURATION + final_battle_t + VICTORY_DURATION
                mix_audio_into_video(
                    output_path,
                    self.sfx.get_timeline(),
                    self.sfx.SOUNDS_DIR,
                    video_dur,
                )
            exporter.clear()
            return output_path if ok else None
        return "no_export" if not export else None

    def run_batch(self, count: int = NUM_BATTLES) -> None:
        print(f"\n{'='*58}")
        print(f"  🎮 BALL BATTLES v3  —  {count} videos")
        print(f"{'='*58}\n")
        pairs  = create_battle_pairs(self.characters, count)
        ok = 0
        t0 = time.time()

        for i, (n1, n2) in enumerate(pairs, 1):
            tb = time.time()
            try:
                res = self.run_single_battle(n1, n2, battle_num=i)
                if res:
                    ok += 1
                    print(f"  ✓ video_{i:03d}.mp4  ({time.time()-tb:.1f}s)")
                else:
                    print(f"  ✗ video_{i:03d}  export failed")
            except KeyboardInterrupt:
                print("\n⚠ Interrumpido"); break
            except Exception as e:
                print(f"  ✗ {i}: {e}")
                import traceback; traceback.print_exc()

        total = time.time() - t0
        print(f"\n{'='*58}")
        print(f"  ✅ {ok}/{count}  |  {total:.0f}s  |  {total/max(1,count):.1f}s/video")
        print(f"  📁 {os.path.abspath(OUTPUT_DIR)}/")
        print(f"{'='*58}\n")

    def _handle_events(self) -> None:
        for event in pygame.event.get():
            if event.type == pygame.QUIT:           self.quit()
            if event.type == pygame.KEYDOWN:
                if event.key == pygame.K_ESCAPE:    self.quit()

    def quit(self) -> None:
        pygame.quit(); sys.exit(0)


def main() -> None:
    import argparse
    p = argparse.ArgumentParser(description="Ball Battles v3")
    p.add_argument("--battles", "-n", type=int, default=NUM_BATTLES)
    p.add_argument("--single", nargs=2, metavar=("B1","B2"))
    p.add_argument("--preview", action="store_true")
    p.add_argument("--no-export", action="store_true")
    args = p.parse_args()

    sim = BattleSimulator(headless=not args.preview)
    if args.single:
        n1, n2 = args.single
        if n1 not in sim.characters or n2 not in sim.characters:
            print(f"Personajes válidos: {list(sim.characters.keys())}")
            return
        sim.run_single_battle(n1, n2, 1, export=not args.no_export)
    else:
        sim.run_batch(count=args.battles)
    sim.quit()


if __name__ == "__main__":
    main()
