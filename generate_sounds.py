"""
generate_sounds.py - Genera variantes de sonido para Ball Battles
Crea impact_1/2/3, shoot_1/2/3, wall_bounce, ball_collision, countdown.wav
Ejecutar: python generate_sounds.py
"""

import os
import wave
import numpy as np

SOUNDS_DIR = os.path.join(os.path.dirname(__file__), "assets", "sounds")
SAMPLE_RATE = 44100


# ── I/O de WAV ──────────────────────────────────────────────────────

def load_wav(path: str) -> np.ndarray:
    """Carga WAV como float32 estéreo (N, 2)."""
    with wave.open(path, "rb") as wf:
        n_ch   = wf.getnchannels()
        sw     = wf.getsampwidth()
        rate   = wf.getframerate()
        frames = wf.readframes(wf.getnframes())

    if sw == 2:
        raw = np.frombuffer(frames, dtype=np.int16).astype(np.float32) / 32768.0
    elif sw == 1:
        raw = (np.frombuffer(frames, dtype=np.uint8).astype(np.float32) - 128.0) / 128.0
    elif sw == 4:
        raw = np.frombuffer(frames, dtype=np.int32).astype(np.float32) / 2147483648.0
    else:
        raise ValueError(f"Sample width no soportado: {sw}")

    if n_ch == 1:
        data = np.column_stack([raw, raw])
    elif n_ch == 2:
        data = raw.reshape(-1, 2)
    else:
        data = raw.reshape(-1, n_ch)[:, :2]

    # Resample si es necesario
    if rate != SAMPLE_RATE:
        data = resample(data, rate, SAMPLE_RATE)

    return data.astype(np.float32)


def save_wav(data: np.ndarray, path: str) -> None:
    """Guarda float32 estéreo como WAV 16-bit."""
    peak = np.max(np.abs(data))
    if peak > 0.95:
        data = data * (0.95 / peak)
    out = (data * 32767).astype(np.int16)
    with wave.open(path, "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(SAMPLE_RATE)
        wf.writeframes(out.tobytes())
    print(f"  ✓ {os.path.basename(path)}")


# ── Procesamiento ────────────────────────────────────────────────────

def resample(data: np.ndarray, from_rate: int, to_rate: int) -> np.ndarray:
    if from_rate == to_rate or len(data) == 0:
        return data
    n_out = max(1, int(len(data) * to_rate / from_rate))
    idx   = np.linspace(0, len(data) - 1, n_out)
    out   = np.empty((n_out, 2), dtype=np.float32)
    out[:, 0] = np.interp(idx, np.arange(len(data)), data[:, 0])
    out[:, 1] = np.interp(idx, np.arange(len(data)), data[:, 1])
    return out


def pitch_shift(data: np.ndarray, ratio: float) -> np.ndarray:
    """Cambia el pitch via velocidad (tape-speed). ratio > 1 = más agudo, más corto."""
    if abs(ratio - 1.0) < 0.01:
        return data
    n_out = max(1, int(len(data) / ratio))
    idx   = np.linspace(0, len(data) - 1, n_out)
    out   = np.empty((n_out, 2), dtype=np.float32)
    out[:, 0] = np.interp(idx, np.arange(len(data)), data[:, 0])
    out[:, 1] = np.interp(idx, np.arange(len(data)), data[:, 1])
    return out


def trim_silence(data: np.ndarray, threshold: float = 0.02) -> np.ndarray:
    """Recorta silencio al final."""
    envelope = np.max(np.abs(data), axis=1)
    last_sample = len(data)
    for i in range(len(data) - 1, -1, -1):
        if envelope[i] > threshold:
            last_sample = i + int(SAMPLE_RATE * 0.03)  # +30ms cola
            break
    return data[:min(last_sample, len(data))]


def apply_envelope(data: np.ndarray, attack: float = 0.005, release: float = 0.03) -> np.ndarray:
    """Aplica fade-in y fade-out suave para evitar clicks."""
    result = data.copy()
    atk = int(attack * SAMPLE_RATE)
    rel = int(release * SAMPLE_RATE)
    if atk > 0 and atk < len(result):
        result[:atk] *= np.linspace(0, 1, atk)[:, None]
    if rel > 0 and rel < len(result):
        result[-rel:] *= np.linspace(1, 0, rel)[:, None]
    return result


# ── Síntesis ─────────────────────────────────────────────────────────

def make_beep(freq: float, duration: float, volume: float = 0.55) -> np.ndarray:
    """Beep sinusoidal limpio con envelope de percusión."""
    n = int(duration * SAMPLE_RATE)
    t = np.linspace(0, duration, n, dtype=np.float32)
    tone = np.sin(2 * np.pi * freq * t) * volume

    # Envelope: ataque instantáneo, decay exponencial
    env = np.exp(-t * (8.0 / duration))
    tone = (tone * env).astype(np.float32)

    # Fade out final para evitar click
    fade = int(0.01 * SAMPLE_RATE)
    if fade < n:
        tone[-fade:] *= np.linspace(1, 0, fade)

    return np.column_stack([tone, tone])


def make_countdown() -> np.ndarray:
    """Dos beeps tipo Clash Royale: bajo → alto."""
    b1 = make_beep(660, 0.12, 0.55)    # primer tono
    gap = np.zeros((int(0.06 * SAMPLE_RATE), 2), dtype=np.float32)
    b2 = make_beep(880, 0.10, 0.60)    # segundo tono, más agudo y corto
    return np.concatenate([b1, gap, b2])


# ── Main ──────────────────────────────────────────────────────────────

def main():
    print(f"\nGenerando sonidos en: {SOUNDS_DIR}\n")

    # Cargar sonidos base
    base = {}
    for name in ("impact", "shoot", "bounce", "critical", "death", "ultimate", "victory"):
        path = os.path.join(SOUNDS_DIR, f"{name}.wav")
        if os.path.exists(path):
            base[name] = load_wav(path)
            print(f"  Cargado: {name}.wav  ({len(base[name])/SAMPLE_RATE*1000:.0f}ms)")
        else:
            print(f"  ✗ No encontrado: {name}.wav")

    print()

    # ── Variantes de impact ───────────────────────────────────────
    if "impact" in base:
        src = trim_silence(base["impact"])
        save_wav(apply_envelope(pitch_shift(src, 0.92)), os.path.join(SOUNDS_DIR, "impact_1.wav"))
        save_wav(apply_envelope(src.copy()),             os.path.join(SOUNDS_DIR, "impact_2.wav"))
        save_wav(apply_envelope(pitch_shift(src, 1.10)), os.path.join(SOUNDS_DIR, "impact_3.wav"))

    # ── Variantes de shoot ────────────────────────────────────────
    if "shoot" in base:
        src = trim_silence(base["shoot"])
        save_wav(apply_envelope(pitch_shift(src, 0.94)), os.path.join(SOUNDS_DIR, "shoot_1.wav"))
        save_wav(apply_envelope(src.copy()),             os.path.join(SOUNDS_DIR, "shoot_2.wav"))
        save_wav(apply_envelope(pitch_shift(src, 1.12)), os.path.join(SOUNDS_DIR, "shoot_3.wav"))

    # ── wall_bounce: bounce más agudo y corto ─────────────────────
    if "bounce" in base:
        src = trim_silence(base["bounce"])
        wb = apply_envelope(pitch_shift(src, 1.35), attack=0.002, release=0.015)
        save_wav(wb, os.path.join(SOUNDS_DIR, "wall_bounce.wav"))

    # ── ball_collision: bounce más grave y lleno ──────────────────
    if "bounce" in base:
        src = trim_silence(base["bounce"])
        bc = apply_envelope(pitch_shift(src, 0.78), attack=0.003, release=0.04)
        save_wav(bc, os.path.join(SOUNDS_DIR, "ball_collision.wav"))

    # ── countdown: beeps sintéticos ───────────────────────────────
    cd = apply_envelope(make_countdown(), attack=0.005, release=0.02)
    save_wav(cd, os.path.join(SOUNDS_DIR, "countdown.wav"))

    print(f"\n✅ Sonidos generados. Ahora assets/sounds/ tiene variantes completas.")
    print("   Los videos futuros usarán impact_1/2/3 y shoot_1/2/3 aleatoriamente.\n")


if __name__ == "__main__":
    main()
