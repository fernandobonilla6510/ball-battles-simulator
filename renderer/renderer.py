"""
renderer.py - Ball Battles v3
Intro 1s WHO WINS, tipografía gaming, animaciones de texto, UI perfectamente alineada.
"""

import math, random
import pygame
from typing import Tuple, List, Optional, TYPE_CHECKING
from engine.physics import ARENA_WIDTH, ARENA_TOP, ARENA_BOTTOM
from engine.effects import safe_color

if TYPE_CHECKING:
    from engine.battle import Ball

SCREEN_W = 1080
SCREEN_H = 1920

# ── Paleta de colores UI ─────────────────────────
UI_BG        = (8,  6, 18)
UI_PANEL     = (18, 14, 35, 200)
UI_BORDER    = (80, 60, 140)
UI_TEXT      = (220, 215, 255)
UI_GOLD      = (255, 215, 0)
UI_RED       = (255, 55,  55)
UI_CYAN      = (80, 220, 255)


class AnimatedText:
    """Texto con animaciones: scale-pop, bounce, fade."""

    def __init__(
        self, text: str, font, color,
        x: int, y: int,
        anim: str = "scale_pop",   # scale_pop | bounce | fade_up
        duration: float = 1.0,
    ) -> None:
        self.text    = text
        self.font    = font
        self.color   = safe_color(color)
        self.cx      = x
        self.cy      = y
        self.anim    = anim
        self.life    = duration
        self.max_life = duration
        self.alive   = True
        self._surf = font.render(text, True, self.color)
        self._shad = font.render(text, True, (0,0,0))

    def update(self, dt: float) -> None:
        self.life -= dt
        if self.life <= 0:
            self.alive = False

    def draw(self, surface: pygame.Surface) -> None:
        if not self.alive: return
        try:
            p = max(0.0, self.life / self.max_life)   # 1→0

            if self.anim == "scale_pop":
                # Entra grande, encoge a normal, luego fade out
                if p > 0.7:
                    scale = 1.0 + (p - 0.7) * 2.5
                else:
                    scale = 1.0
                alpha = int(255 * min(1.0, p * 5)) if p < 0.2 else 255

            elif self.anim == "bounce":
                scale = 1.0 + abs(math.sin(p * math.pi * 3)) * 0.12
                alpha = int(255 * min(1.0, p * 4)) if p < 0.25 else 255

            elif self.anim == "fade_up":
                scale = 1.0
                alpha = int(255 * min(1.0, p * 3)) if p < 0.33 else int(255 * p)
                self.cy -= 0.4
            else:
                scale, alpha = 1.0, 255

            alpha = max(0, min(255, alpha))
            w = self._surf.get_width()
            h = self._surf.get_height()
            sw = max(1, int(w * scale))
            sh = max(1, int(h * scale))

            ts = pygame.transform.scale(self._surf, (sw, sh))
            ss = pygame.transform.scale(self._shad, (sw, sh))
            ts.set_alpha(alpha); ss.set_alpha(alpha // 2)
            surface.blit(ss, (self.cx - sw//2 + 3, int(self.cy) - sh//2 + 3))
            surface.blit(ts, (self.cx - sw//2,     int(self.cy) - sh//2))
        except Exception:
            self.alive = False


class CriticalHitBanner:
    """Banner espectacular de CRITICAL HIT."""

    def __init__(self, screen_w: int, screen_h: int) -> None:
        self.screen_w = screen_w
        self.screen_h = screen_h
        self.life     = 0.0
        self.max_life = 1.2
        self.active   = False
        try:
            self.font_big = pygame.font.SysFont("Impact", 88, bold=True)
            self.font_sub = pygame.font.SysFont("Arial Black", 36, bold=True)
        except Exception:
            self.font_big = pygame.font.Font(None, 88)
            self.font_sub = pygame.font.Font(None, 36)

    def trigger(self) -> None:
        self.life   = self.max_life
        self.active = True

    def update(self, dt: float) -> None:
        if self.active:
            self.life -= dt
            if self.life <= 0:
                self.active = False

    def draw(self, surface: pygame.Surface) -> None:
        if not self.active: return
        try:
            p = self.life / self.max_life  # 1→0
            # Fase entrada: escala grande → normal
            if p > 0.75:
                scale = 0.3 + (1.0 - p) * 2.8
                alpha = int(255 * (1.0 - p) * 4)
            elif p < 0.15:
                scale = 1.0
                alpha = int(255 * p / 0.15)
            else:
                scale = 1.0
                alpha = 255

            alpha = max(0, min(255, alpha))
            cy = self.screen_h // 2 - 120

            # "CRITICAL" en rojo-naranja
            crit_s = self.font_big.render("CRITICAL", True, (255, 80, 0))
            hit_s  = self.font_big.render("HIT!!", True, (255, 220, 0))
            sub_s  = self.font_sub.render("× MEGA DAMAGE ×", True, (255, 160, 0))

            for surf, y_off in [(crit_s, -55), (hit_s, 55), (sub_s, 140)]:
                sw = max(1, int(surf.get_width() * scale))
                sh = max(1, int(surf.get_height() * scale))
                scaled = pygame.transform.scale(surf, (sw, sh))
                shad = pygame.transform.scale(surf, (sw, sh))
                shad.fill((0,0,0,0), special_flags=0)
                # shadow manual
                s2 = self.font_big.render(surf.get_width() and "x" or "y", True, (0,0,0))

                scaled.set_alpha(alpha)
                surface.blit(scaled, (self.screen_w//2 - sw//2, cy + y_off - sh//2))
        except Exception:
            pass


class Renderer:

    def __init__(self, surface: pygame.Surface) -> None:
        self.surface  = surface
        self.screen_w = surface.get_width()
        self.screen_h = surface.get_height()
        self._load_fonts()
        self.bg_surface   = self._create_background()
        self.bg_particles = self._create_bg_particles()
        self.time = 0.0
        self.crit_banner  = CriticalHitBanner(self.screen_w, self.screen_h)
        self._anim_texts: List[AnimatedText] = []
        # Track crits to trigger banner
        self._last_crit_count = 0

    # ── Font loading ─────────────────────────────────

    def _load_fonts(self) -> None:
        def F(names, size, bold=False):
            for name in names:
                try:
                    f = pygame.font.SysFont(name, size, bold=bold)
                    if f: return f
                except Exception:
                    pass
            return pygame.font.Font(None, size)

        # Hierarchy: Impact (gaming feel) → Arial Black → fallback
        self.font_huge   = F(["Impact","Arial Black","Anton"], 108, bold=True)
        self.font_big    = F(["Impact","Arial Black","Anton"],  70, bold=True)
        self.font_medium = F(["Arial Black","Impact","Arial"],  40, bold=True)
        self.font_small  = F(["Arial Black","Arial"],           27, bold=True)
        self.font_tiny   = F(["Arial","Arial Black"],           21)
        self.font_damage = F(["Impact","Arial Black"],          68, bold=True)  # Daño flotante

    # ── Background ───────────────────────────────────

    def _create_background(self) -> pygame.Surface:
        bg = pygame.Surface((self.screen_w, self.screen_h))
        for y in range(self.screen_h):
            t = y / self.screen_h
            r = int(6  + t*10)
            g = int(4  + t*6)
            b = int(16 + t*24)
            pygame.draw.line(bg, (r,g,b), (0,y), (self.screen_w,y))
        # Grid
        gc = (26,22,44)
        for x in range(0, self.screen_w, 90):
            pygame.draw.line(bg, gc, (x,0), (x,self.screen_h), 1)
        for y in range(0, self.screen_h, 90):
            pygame.draw.line(bg, gc, (0,y), (self.screen_w,y), 1)
        # Arena border glow
        ar = pygame.Rect(8, ARENA_TOP-10, ARENA_WIDTH-16, ARENA_BOTTOM-ARENA_TOP+20)
        pygame.draw.rect(bg, (55,45,100), ar, 2)
        for cx,cy in [(ar.left,ar.top),(ar.right,ar.top),(ar.left,ar.bottom),(ar.right,ar.bottom)]:
            pygame.draw.circle(bg, (90,70,160), (cx,cy), 26, 3)
        # Center line
        mid_y = (ARENA_TOP + ARENA_BOTTOM)//2
        for x in range(0, ARENA_WIDTH, 30):
            pygame.draw.line(bg, (40,35,70), (x, mid_y), (x+16, mid_y), 2)
        return bg

    def _create_bg_particles(self) -> List[dict]:
        return [{
            "x": random.uniform(0, ARENA_WIDTH),
            "y": random.uniform(ARENA_TOP, ARENA_BOTTOM),
            "vy": random.uniform(-0.5, -1.2),
            "size": random.uniform(1.0, 2.8),
            "alpha": random.randint(20, 65),
            "color": random.choice([(100,90,255),(255,90,100),(90,255,200),(200,190,255)])
        } for _ in range(50)]

    # ── Update ───────────────────────────────────────

    def update(self, dt: float) -> None:
        self.time += dt
        for p in self.bg_particles:
            p["y"] += p["vy"]
            if p["y"] < ARENA_TOP:
                p["y"] = float(ARENA_BOTTOM)
                p["x"] = random.uniform(0, ARENA_WIDTH)
        for at in self._anim_texts:
            at.update(dt)
        self._anim_texts = [at for at in self._anim_texts if at.alive]
        self.crit_banner.update(dt)

    # ── Draw background ──────────────────────────────

    def draw_background(self) -> None:
        self.surface.blit(self.bg_surface, (0,0))
        for p in self.bg_particles:
            try:
                s = max(1, int(p["size"]))
                surf = pygame.Surface((s*2,s*2), pygame.SRCALPHA)
                cr,cg,cb = p["color"]
                pygame.draw.circle(surf, (cr,cg,cb,p["alpha"]), (s,s), s)
                self.surface.blit(surf, (int(p["x"])-s, int(p["y"])-s))
            except Exception:
                pass

    # ── Battle UI ────────────────────────────────────

    def draw_battle_ui(
        self,
        ball1: "Ball", ball2: "Ball",
        timer: float, battle_num: int
    ) -> None:
        try:
            # Fondo superior semi-transparente
            top_panel = pygame.Surface((self.screen_w, ARENA_TOP - 4), pygame.SRCALPHA)
            top_panel.fill((8, 6, 18, 215))
            self.surface.blit(top_panel, (0, 0))

            # Barras de vida
            ball1.draw_ui(self.surface, is_left=True,
                          font_small=self.font_small, font_medium=self.font_medium)
            ball2.draw_ui(self.surface, is_left=False,
                          font_small=self.font_small, font_medium=self.font_medium)

            # VS centrado
            vs = self.font_medium.render("⚔", True, UI_GOLD)
            self.surface.blit(vs, (self.screen_w//2 - vs.get_width()//2, 76))

            # Timer centrado
            mins = int(timer // 60)
            secs = int(timer % 60)
            t_str = f"{mins:02d}:{secs:02d}"
            tc = self.font_medium.render(t_str, True, UI_TEXT)
            self.surface.blit(tc, (self.screen_w//2 - tc.get_width()//2, 120))

            # Battle number
            bn = self.font_tiny.render(f"BATTLE #{battle_num:03d}", True, (90,85,120))
            self.surface.blit(bn, (self.screen_w//2 - bn.get_width()//2, 170))

            # Fondo inferior
            bot_h = self.screen_h - ARENA_BOTTOM - 8
            if bot_h > 0:
                bot_panel = pygame.Surface((self.screen_w, bot_h), pygame.SRCALPHA)
                bot_panel.fill((8,6,18,215))
                self.surface.blit(bot_panel, (0, ARENA_BOTTOM+8))

            self._draw_stats_bar(ball1, ball2)

            # Crit banner y anim texts
            self.crit_banner.draw(self.surface)
            for at in self._anim_texts:
                at.draw(self.surface)

            # Detectar nuevo crit para banner
            total_crits = ball1.total_crits + ball2.total_crits
            if total_crits > self._last_crit_count:
                self._last_crit_count = total_crits
                self.crit_banner.trigger()
        except Exception:
            pass

    def _draw_stats_bar(self, ball1: "Ball", ball2: "Ball") -> None:
        try:
            sy = ARENA_BOTTOM + 16
            W  = self.screen_w
            MG = 36

            # DMG labels
            d1 = self.font_small.render(f"⚔ {int(ball1.total_damage_dealt):,}", True, ball1.color)
            d2 = self.font_small.render(f"{int(ball2.total_damage_dealt):,} ⚔", True, ball2.color)
            self.surface.blit(d1, (MG, sy+12))
            self.surface.blit(d2, (W - d2.get_width() - MG, sy+12))

            # Crits
            c1 = self.font_tiny.render(f"💥 {ball1.total_crits} CRITS", True, (255,180,0))
            c2 = self.font_tiny.render(f"{ball2.total_crits} CRITS 💥", True, (255,180,0))
            self.surface.blit(c1, (MG, sy+48))
            self.surface.blit(c2, (W - c2.get_width() - MG, sy+48))

            # Barra comparativa
            total = max(1, ball1.total_damage_dealt + ball2.total_damage_dealt)
            r1 = ball1.total_damage_dealt / total
            BW = W - MG*2
            BH = 28
            by2 = sy + 86
            pygame.draw.rect(self.surface, (28,24,48), (MG, by2, BW, BH))
            w1 = int(BW * r1)
            if w1 > 0:
                pygame.draw.rect(self.surface, ball1.color, (MG, by2, w1, BH))
            if BW - w1 > 0:
                pygame.draw.rect(self.surface, ball2.color, (MG+w1, by2, BW-w1, BH))
            # Línea central
            pygame.draw.line(self.surface, (255,255,255), (MG+BW//2, by2), (MG+BW//2, by2+BH), 2)
            pygame.draw.rect(self.surface, UI_BORDER, (MG, by2, BW, BH), 2)

            lbl = self.font_tiny.render("DAMAGE DEALT", True, (80,75,110))
            self.surface.blit(lbl, (self.screen_w//2 - lbl.get_width()//2, by2+BH+6))
        except Exception:
            pass

    # ── Intro ────────────────────────────────────────

    def draw_intro(self, name1: str, name2: str, progress: float) -> None:
        """
        Intro 1 segundo:
        0.0-0.25  → "WHO WINS?" cae desde arriba
        0.15-0.55 → nombre 1 entra desde izquierda
        0.35-0.65 → VS aparece con scale-pop
        0.50-0.85 → nombre 2 entra desde derecha
        0.82-1.00 → FIGHT! explota
        """
        try:
            ov = pygame.Surface((self.screen_w, self.screen_h), pygame.SRCALPHA)
            ov.fill((0,0,14,238))
            self.surface.blit(ov, (0,0))

            cy = self.screen_h // 2

            def blit_centered(surf, shad, x, y, alpha):
                s2 = surf.copy(); s3 = shad.copy()
                s2.set_alpha(alpha); s3.set_alpha(alpha//2)
                self.surface.blit(s3, (x - surf.get_width()//2 + 4, y - surf.get_height()//2 + 4))
                self.surface.blit(s2, (x - surf.get_width()//2,     y - surf.get_height()//2))

            # WHO WINS? ──────────────────────────────
            p_who = min(1.0, progress / 0.28)
            a_who = int(255 * p_who)
            y_who = cy - 320 - int(90 * (1.0 - p_who))
            ws = self.font_big.render("WHO WINS?", True, UI_GOLD)
            wh = self.font_big.render("WHO WINS?", True, (0,0,0))
            blit_centered(ws, wh, self.screen_w//2, y_who, a_who)

            # Nombre 1 ───────────────────────────────
            if progress > 0.15:
                p1 = min(1.0, (progress - 0.15) / 0.32)
                slide = int(-self.screen_w * (1.0-p1)**2)
                n1s = self.font_big.render(name1.upper(), True, (255,220,50))
                n1h = self.font_big.render(name1.upper(), True, (0,0,0))
                blit_centered(n1s, n1h, self.screen_w//2 + slide, cy - 100, int(255*p1))

            # VS ─────────────────────────────────────
            if progress > 0.35:
                p_vs = min(1.0, (progress - 0.35) / 0.22)
                scale_vs = 1.0 + math.sin(self.time * 6) * 0.07
                vs_a = int(255 * p_vs)
                vs = self.font_huge.render("VS", True, UI_RED)
                vh = self.font_huge.render("VS", True, (0,0,0))
                sw = max(1, int(vs.get_width() * scale_vs))
                sh = max(1, int(vs.get_height() * scale_vs))
                vs_s = pygame.transform.scale(vs, (sw,sh))
                vh_s = pygame.transform.scale(vh, (sw,sh))
                vs_s.set_alpha(vs_a); vh_s.set_alpha(vs_a//2)
                self.surface.blit(vh_s, (self.screen_w//2-sw//2+5, cy-sh//2+5))
                self.surface.blit(vs_s, (self.screen_w//2-sw//2,   cy-sh//2))

            # Nombre 2 ───────────────────────────────
            if progress > 0.50:
                p2 = min(1.0, (progress - 0.50) / 0.28)
                slide2 = int(self.screen_w * (1.0-p2)**2)
                n2s = self.font_big.render(name2.upper(), True, UI_CYAN)
                n2h = self.font_big.render(name2.upper(), True, (0,0,0))
                blit_centered(n2s, n2h, self.screen_w//2 + slide2, cy + 100, int(255*p2))

            # FIGHT! ─────────────────────────────────
            if progress > 0.82:
                pf = (progress - 0.82) / 0.18
                scale_f = 0.2 + pf * 0.8
                a_f = int(255 * min(1.0, pf * 2))
                fs = self.font_huge.render("FIGHT!", True, (255,255,80))
                fh = self.font_huge.render("FIGHT!", True, (0,0,0))
                fw = max(1, int(fs.get_width() * scale_f))
                fh2 = max(1, int(fs.get_height() * scale_f))
                fs_s = pygame.transform.scale(fs, (fw,fh2))
                fh_s = pygame.transform.scale(fh, (fw,fh2))
                fs_s.set_alpha(a_f); fh_s.set_alpha(a_f//2)
                self.surface.blit(fh_s, (self.screen_w//2-fw//2+5, cy+220-fh2//2+5))
                self.surface.blit(fs_s, (self.screen_w//2-fw//2,   cy+220-fh2//2))
        except Exception:
            pass

    # ── Victory ──────────────────────────────────────

    def draw_victory(self, winner: "Ball", loser: "Ball", progress: float) -> None:
        """
        Victoria (2.5s):
        0.00-0.25  → "{NAME} WINS!" zoom-pop (2x→1x), inmediato desde frame 1
        0.00-fin   → confetti + glow
        0.28-fin   → stats
        0.50-fin   → loser "DEFEATED"
        0.85-fin   → fade out global
        """
        try:
            cy = self.screen_h // 2

            # Overlay oscuro rápido
            a_ov = int(215 * min(1.0, progress * 5))
            ov = pygame.Surface((self.screen_w, self.screen_h), pygame.SRCALPHA)
            ov.fill((0, 0, 0, a_ov))
            self.surface.blit(ov, (0, 0))

            # Alpha global: fade out en los últimos 15%
            g_alpha = 255 if progress < 0.85 else max(0, int(255 * (1.0 - (progress - 0.85) / 0.15)))

            # Confetti desde el primer frame
            self._draw_confetti(winner.color, progress)

            # Glow del ganador (crece en los primeros 0.3s)
            glow_r = int(320 * min(1.0, progress * 4))
            if glow_r > 0:
                gs = pygame.Surface((glow_r * 2, glow_r * 2), pygame.SRCALPHA)
                wr, wg, wb = winner.color
                pygame.draw.circle(gs, (wr, wg, wb, 55), (glow_r, glow_r), glow_r)
                self.surface.blit(gs, (self.screen_w // 2 - glow_r, cy - glow_r))

            # ── "{NAME} WINS!" — visible desde el FRAME 1 ───────────
            wins_text = f"{winner.name.upper()} WINS!"
            if progress < 0.25:
                scale = 2.0 - (1.0 * (progress / 0.25))   # 2.0x → 1.0x zoom-pop
            else:
                scale = 1.0 + math.sin(self.time * 5) * 0.03  # leve pulso

            wt  = self.font_big.render(wins_text, True, winner.color)
            wth = self.font_big.render(wins_text, True, (0, 0, 0))
            sw  = max(1, int(wt.get_width()  * scale))
            sh  = max(1, int(wt.get_height() * scale))
            wts  = pygame.transform.scale(wt,  (sw, sh))
            wths = pygame.transform.scale(wth, (sw, sh))
            wts.set_alpha(g_alpha)
            wths.set_alpha(g_alpha // 2)
            tx = self.screen_w // 2 - sw // 2
            ty = cy - sh // 2 - 60
            self.surface.blit(wths, (tx + 5, ty + 5))
            self.surface.blit(wts,  (tx, ty))

            if progress < 0.28:
                return

            a2 = min(1.0, (progress - 0.28) / 0.22) * (g_alpha / 255)

            # Stats bajo el nombre
            hp_pct = int(winner.hp / winner.max_hp * 100)
            rows = [
                (f"❤  {int(winner.hp):,} HP  ({hp_pct}%)", UI_TEXT),
                (f"⚔  {int(winner.total_damage_dealt):,} DMG",  (255, 180, 80)),
                (f"💥  {winner.total_crits} CRITS",              (255, 120, 0)),
            ]
            stats_y = ty + sh + 20
            for i, (text, col) in enumerate(rows):
                st = self.font_small.render(text, True, col)
                st.set_alpha(int(255 * a2))
                self.surface.blit(st, (self.screen_w // 2 - st.get_width() // 2, stats_y + i * 50))

            # Loser "DEFEATED"
            if progress > 0.50:
                a3 = min(1.0, (progress - 0.50) / 0.25) * (g_alpha / 255)
                ls = self.font_medium.render(f"{loser.name.upper()}  ✗  DEFEATED", True, (150, 60, 60))
                ls.set_alpha(int(190 * a3))
                self.surface.blit(ls, (self.screen_w // 2 - ls.get_width() // 2, stats_y + 180))

        except Exception:
            pass

    def _draw_confetti(self, base_color: Tuple[int,int,int], progress: float) -> None:
        try:
            random.seed(int(self.time * 12))
            colors = [
                safe_color(base_color),
                UI_GOLD, (255,255,255), UI_RED,
                (100,255,200), UI_CYAN,
            ]
            for _ in range(35):
                x = random.randint(0, self.screen_w)
                y = int((self.time*200 + random.randint(0,self.screen_h)) % self.screen_h)
                w = random.randint(8,22)
                h = random.randint(5,12)
                angle = random.uniform(0, 360)
                col = random.choice(colors)
                rs = pygame.Surface((w,h), pygame.SRCALPHA)
                rs.fill((*col, 210))
                rot = pygame.transform.rotate(rs, angle)
                self.surface.blit(rot, (x, y))
        except Exception:
            pass
