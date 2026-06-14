"""
sound_manager.py - Sistema de sonido + timeline para Ball Battles v3
Modo headless: graba eventos en timeline para mezcla post-proceso.
Modo preview:  reproduce en tiempo real via pygame.mixer.
"""

import os
import random
from typing import Dict, List, Optional


MASTER_VOLUME = 0.80

# vol=volumen relativo, pitch=rango, priority=prioridad (5=máxima), cd=cooldown en segundos
SOUND_CONFIG: Dict[str, dict] = {
    "shoot":          {"vol": 0.35, "pitch": (0.90, 1.15), "priority": 1, "cd": 0.05},
    "impact":         {"vol": 0.55, "pitch": (0.88, 1.12), "priority": 2, "cd": 0.04},
    "critical":       {"vol": 0.85, "pitch": (0.95, 1.05), "priority": 3, "cd": 0.10},
    "ultimate":       {"vol": 1.00, "pitch": (0.97, 1.03), "priority": 5, "cd": 0.00},
    "death":          {"vol": 1.00, "pitch": (0.95, 1.00), "priority": 4, "cd": 0.00},
    "victory":        {"vol": 0.90, "pitch": (1.00, 1.00), "priority": 5, "cd": 0.00},
    "wall_bounce":    {"vol": 0.35, "pitch": (0.85, 1.25), "priority": 1, "cd": 0.08},
    "ball_collision": {"vol": 0.55, "pitch": (0.85, 1.20), "priority": 2, "cd": 0.06},
    "countdown":      {"vol": 0.75, "pitch": (1.00, 1.00), "priority": 3, "cd": 0.00},
    "bounce":         {"vol": 0.40, "pitch": (0.85, 1.20), "priority": 1, "cd": 0.06},  # legacy
}


class AudioEvent:
    """Evento de audio grabado en el timeline para exportación."""
    __slots__ = ("time", "sound_name", "volume", "pitch_factor")

    def __init__(self, time: float, sound_name: str, volume: float, pitch_factor: float) -> None:
        self.time        = time
        self.sound_name  = sound_name
        self.volume      = volume
        self.pitch_factor = pitch_factor


class SoundManager:
    """
    Gestor de audio con doble modo:
    - Preview: reproduce en tiempo real via pygame.mixer.
    - Headless: graba eventos en timeline; mix_audio_into_video() los mezcla al MP4.
    """

    SOUNDS_DIR = os.path.join(os.path.dirname(os.path.dirname(__file__)), "assets", "sounds")

    def __init__(self) -> None:
        self._available   = False
        self._sounds: Dict[str, list] = {}     # name → [Sound, ...]
        self._master      = MASTER_VOLUME
        self._current_time = 0.0
        self._timeline: List[AudioEvent] = []
        self._cooldowns: Dict[str, float] = {} # name → next_allowed_t
        self._init_mixer()

    def _init_mixer(self) -> None:
        try:
            import pygame
            if not pygame.mixer.get_init():
                pygame.mixer.init(frequency=44100, size=-16, channels=2, buffer=512)
            self._pygame    = pygame
            self._available = True
            self._load_sounds()
            n = sum(len(v) for v in self._sounds.values())
            print(f"[SoundManager] ✓ Mixer listo. {n} sonidos cargados.")
        except Exception as e:
            print(f"[SoundManager] Sin audio en tiempo real: {e}")
            self._available = False

    def _load_sounds(self) -> None:
        """Carga base + variantes (_1, _2, ...) para reproducción en tiempo real."""
        for name in SOUND_CONFIG:
            variants = []
            for i in range(1, 6):
                p = os.path.join(self.SOUNDS_DIR, f"{name}_{i}.wav")
                if os.path.exists(p):
                    try:
                        variants.append(self._pygame.mixer.Sound(p))
                    except Exception:
                        pass
            if not variants:
                p = os.path.join(self.SOUNDS_DIR, f"{name}.wav")
                if os.path.exists(p):
                    try:
                        variants.append(self._pygame.mixer.Sound(p))
                    except Exception:
                        pass
            if variants:
                self._sounds[name] = variants

    # ── API pública ────────────────────────────────────────────

    def set_time(self, t: float) -> None:
        """Llamar al inicio de cada frame con el tiempo absoluto del video (segundos)."""
        self._current_time = t

    def play(self, name: str, volume_override: Optional[float] = None) -> None:
        """Reproduce (y graba en timeline) sin variación de pitch."""
        cfg = SOUND_CONFIG.get(name, {"vol": 0.5, "pitch": (1.0, 1.0), "cd": 0.0})
        if not self._check_cooldown(name, cfg["cd"]):
            return
        vol   = self._calc_volume(cfg["vol"], volume_override)
        pitch = random.uniform(*cfg["pitch"])
        self._record(name, vol, pitch)
        self._play_rt(name, vol)

    def play_pitched(self, name: str, pitch_factor: Optional[float] = None) -> None:
        """Reproduce (y graba en timeline) con pitch aleatorio o especificado."""
        cfg = SOUND_CONFIG.get(name, {"vol": 0.5, "pitch": (1.0, 1.0), "cd": 0.0})
        if not self._check_cooldown(name, cfg["cd"]):
            return
        vol   = self._calc_volume(cfg["vol"])
        pitch = pitch_factor if pitch_factor is not None else random.uniform(*cfg["pitch"])
        self._record(name, vol, pitch)
        self._play_rt(name, vol)

    def get_timeline(self) -> List[AudioEvent]:
        """Devuelve una copia del timeline grabado."""
        return self._timeline[:]

    def reset_timeline(self) -> None:
        """Llama al inicio de cada batalla para limpiar el timeline anterior."""
        self._timeline.clear()
        self._cooldowns.clear()
        self._current_time = 0.0

    def set_master_volume(self, volume: float) -> None:
        self._master = max(0.0, min(1.0, volume))

    @property
    def available(self) -> bool:
        return self._available

    # ── Internos ───────────────────────────────────────────────

    def _check_cooldown(self, name: str, cd: float) -> bool:
        if cd <= 0.0:
            return True
        next_t = self._cooldowns.get(name, 0.0)
        if self._current_time < next_t:
            return False
        self._cooldowns[name] = self._current_time + cd
        return True

    def _calc_volume(self, base: float, override: Optional[float] = None) -> float:
        v = (override if override is not None else base) * self._master
        v *= random.uniform(0.90, 1.10)  # variación leve
        return max(0.02, min(1.0, v))

    def _record(self, name: str, vol: float, pitch: float) -> None:
        self._timeline.append(AudioEvent(self._current_time, name, vol, pitch))

    def _play_rt(self, name: str, vol: float) -> None:
        if not self._available:
            return
        sounds = self._sounds.get(name)
        # fallback a "bounce" para wall_bounce / ball_collision si no existe su WAV
        if not sounds:
            sounds = self._sounds.get("bounce")
        if not sounds:
            return
        try:
            ch = random.choice(sounds).play()
            if ch:
                ch.set_volume(vol)
        except Exception:
            pass


# ── Singleton ──────────────────────────────────────────────────

_instance: Optional[SoundManager] = None


def get_sound_manager() -> SoundManager:
    global _instance
    if _instance is None:
        _instance = SoundManager()
    return _instance
