"""
video_export.py - Exportación de video para Ball Battles
Convierte frames de Pygame a MP4 usando MoviePy.
Post-proceso: mix_audio_into_video() mezcla WAVs en el MP4 usando numpy + ffmpeg.
"""

import os
import wave
import random
import subprocess
import numpy as np
import pygame
from typing import List, Optional
from pathlib import Path

# ── Constantes de audio ────────────────────────────────────────────────
_SAMPLE_RATE = 44100

# Si no existe el WAV específico, usa estos fallbacks
_SOUND_FALLBACKS = {
    "wall_bounce":    ["wall_bounce", "bounce"],
    "ball_collision": ["ball_collision", "bounce"],
    "bounce":         ["bounce"],
}


# ── Funciones de audio privadas ───────────────────────────────────────

def _find_variant_paths(sounds_dir: str, name: str) -> List[str]:
    """Busca variantes _1, _2... o el archivo base. Con fallback."""
    candidates = _SOUND_FALLBACKS.get(name, [name])
    for candidate in candidates:
        paths = []
        for i in range(1, 7):
            p = os.path.join(sounds_dir, f"{candidate}_{i}.wav")
            if os.path.exists(p):
                paths.append(p)
        if not paths:
            p = os.path.join(sounds_dir, f"{candidate}.wav")
            if os.path.exists(p):
                paths.append(p)
        if paths:
            return paths
    return []


def _load_wav_stereo(path: str):
    """Carga WAV como array float32 estéreo (N, 2). Retorna (sample_rate, data)."""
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
        return rate, np.zeros((0, 2), dtype=np.float32)

    if n_ch == 1:
        data = np.column_stack([raw, raw])
    elif n_ch == 2:
        data = raw.reshape(-1, 2)
    else:
        data = raw.reshape(-1, n_ch)[:, :2]

    return rate, data.astype(np.float32)


def _resample(data: np.ndarray, from_rate: int, to_rate: int) -> np.ndarray:
    if from_rate == to_rate or len(data) == 0:
        return data
    n_out = max(1, int(len(data) * to_rate / from_rate))
    idx   = np.linspace(0, len(data) - 1, n_out)
    out   = np.empty((n_out, 2), dtype=np.float32)
    out[:, 0] = np.interp(idx, np.arange(len(data)), data[:, 0])
    out[:, 1] = np.interp(idx, np.arange(len(data)), data[:, 1])
    return out


def _apply_pitch(data: np.ndarray, pitch: float) -> np.ndarray:
    """Pitch shift via cambio de velocidad (tape-speed). pitch > 1 = más agudo."""
    if abs(pitch - 1.0) < 0.02 or len(data) == 0:
        return data
    n_out = max(1, int(len(data) / pitch))
    idx   = np.linspace(0, len(data) - 1, n_out)
    out   = np.empty((n_out, 2), dtype=np.float32)
    out[:, 0] = np.interp(idx, np.arange(len(data)), data[:, 0])
    out[:, 1] = np.interp(idx, np.arange(len(data)), data[:, 1])
    return out


# ── API pública ────────────────────────────────────────────────────────

def mix_audio_into_video(
    video_path: str,
    timeline: list,          # List[AudioEvent]
    sounds_dir: str,
    video_duration: float,
) -> bool:
    """
    Mezcla el timeline de AudioEvents en el video MP4 exportado.
    1. Carga WAVs (con variantes y fallbacks).
    2. Mezcla en buffer numpy estéreo 44100 Hz.
    3. Guarda WAV temporal.
    4. ffmpeg combina video + audio → reemplaza el MP4 original.
    Returns True si exitoso.
    """
    if not timeline:
        return False

    # ── 1. Pre-cargar variantes por nombre ────────────────────
    variant_cache = {}      # name → [ndarray, ...]
    for event in timeline:
        n = event.sound_name
        if n in variant_cache:
            continue
        paths = _find_variant_paths(sounds_dir, n)
        loaded = []
        for p in paths:
            try:
                rate, data = _load_wav_stereo(p)
                if rate != _SAMPLE_RATE:
                    data = _resample(data, rate, _SAMPLE_RATE)
                loaded.append(data)
            except Exception as err:
                print(f"[AudioMix] No se pudo cargar {p}: {err}")
        if loaded:
            variant_cache[n] = loaded

    if not variant_cache:
        print("[AudioMix] Sin sonidos disponibles, omitiendo audio.")
        return False

    # ── 2. Mezclar en buffer ──────────────────────────────────
    # La simulación corre a 60fps y se exporta a 30fps → el video dura 2× el tiempo simulado.
    # Los tiempos de los eventos (event.time) están en segundos de simulación,
    # por lo que hay que multiplicar por 2 para sincronizarlos con el video real.
    VIDEO_SCALE = 2.0
    total_samples = int((video_duration * VIDEO_SCALE + 1.5) * _SAMPLE_RATE)
    output = np.zeros((total_samples, 2), dtype=np.float32)
    mixed  = 0

    for event in timeline:
        variants = variant_cache.get(event.sound_name)
        if not variants:
            continue
        data = _apply_pitch(random.choice(variants).copy(), event.pitch_factor)
        data = data * event.volume

        start  = int(event.time * VIDEO_SCALE * _SAMPLE_RATE)
        end    = min(start + len(data), total_samples)
        length = end - start
        if length > 0 and start < total_samples:
            output[start:end] += data[:length]
            mixed += 1

    print(f"[AudioMix] {mixed}/{len(timeline)} eventos mezclados.")

    # Normalizar para evitar clipping
    peak = float(np.max(np.abs(output)))
    if peak > 0.95:
        output *= 0.95 / peak

    # ── 3. Guardar WAV temporal ───────────────────────────────
    wav_path = video_path.replace(".mp4", "_audio_tmp.wav")
    try:
        out_i16 = (output * 32767.0).astype(np.int16)
        with wave.open(wav_path, "wb") as wf:
            wf.setnchannels(2)
            wf.setsampwidth(2)
            wf.setframerate(_SAMPLE_RATE)
            wf.writeframes(out_i16.tobytes())
    except Exception as e:
        print(f"[AudioMix] Error guardando WAV temp: {e}")
        return False

    # ── 4. Combinar con ffmpeg ────────────────────────────────
    out_tmp = video_path.replace(".mp4", "_final_tmp.mp4")
    try:
        try:
            import imageio_ffmpeg
            ffmpeg_exe = imageio_ffmpeg.get_ffmpeg_exe()
        except Exception:
            ffmpeg_exe = "ffmpeg"

        cmd = [
            ffmpeg_exe, "-y",
            "-i", video_path,
            "-i", wav_path,
            "-c:v", "copy",
            "-c:a", "aac",
            "-b:a", "192k",
            "-shortest",
            "-movflags", "+faststart",
            out_tmp,
        ]
        result = subprocess.run(cmd, capture_output=True, timeout=180)
        if result.returncode != 0:
            err_msg = result.stderr.decode(errors="replace")[:400]
            print(f"[AudioMix] ffmpeg error:\n{err_msg}")
            return False

        os.replace(out_tmp, video_path)
        print(f"[AudioMix] ✓ Audio integrado en {os.path.basename(video_path)}")
        return True

    except Exception as e:
        print(f"[AudioMix] Error combinando: {e}")
        return False
    finally:
        for f in (wav_path, out_tmp):
            if os.path.exists(f):
                try:
                    os.remove(f)
                except Exception:
                    pass


class VideoExporter:
    """
    Exporta una secuencia de frames como video MP4.
    Optimizado para formato TikTok (1080x1920, vertical).
    """

    def __init__(
        self,
        output_path: str,
        fps: int = 60,
        width: int = 1080,
        height: int = 1920
    ) -> None:
        self.output_path = output_path
        self.fps = fps
        self.width = width
        self.height = height
        self.frames: List[np.ndarray] = []

        # Crear directorio de salida si no existe
        Path(output_path).parent.mkdir(parents=True, exist_ok=True)

    def capture_frame(self, surface: pygame.Surface) -> None:
        """Captura un frame de Pygame y lo convierte a numpy array."""
        # pygame surface → numpy array (H, W, 3) en formato RGB
        frame = pygame.surfarray.array3d(surface)
        # pygame usa (W, H, 3), necesitamos (H, W, 3) y transponer canales
        frame = np.transpose(frame, (1, 0, 2))
        self.frames.append(frame.copy())

    def export(self) -> bool:
        """
        Exporta todos los frames capturados como video MP4.
        Retorna True si la exportación fue exitosa.
        """
        if not self.frames:
            print("[VideoExporter] No hay frames para exportar.")
            return False

        try:
            from moviepy.video.io.ImageSequenceClip import ImageSequenceClip
            import moviepy.editor as mpy

            print(f"[VideoExporter] Exportando {len(self.frames)} frames a {self.output_path}...")

            # Crear clip desde frames
            clip = ImageSequenceClip(self.frames, fps=self.fps)

            # Exportar con codec H.264 optimizado para TikTok
            clip.write_videofile(
                self.output_path,
                codec="libx264",
                audio=False,
                preset="fast",
                ffmpeg_params=[
                    "-pix_fmt", "yuv420p",       # Compatibilidad máxima
                    "-crf", "23",                  # Calidad buena/tamaño razonable
                    "-movflags", "+faststart"      # Streaming optimizado
                ],
                logger=None,  # Silenciar logs de moviepy
                verbose=False
            )

            print(f"[VideoExporter] ✓ Video guardado: {self.output_path}")
            return True

        except ImportError:
            print("[VideoExporter] MoviePy no disponible. Intentando con imageio...")
            return self._export_imageio()
        except Exception as e:
            print(f"[VideoExporter] Error exportando: {e}")
            return self._export_imageio()

    def _export_imageio(self) -> bool:
        """Método alternativo usando imageio."""
        try:
            import imageio

            writer = imageio.get_writer(
                self.output_path,
                fps=self.fps,
                codec="libx264",
                quality=7
            )
            for frame in self.frames:
                writer.append_data(frame)
            writer.close()
            print(f"[VideoExporter] ✓ Video guardado (imageio): {self.output_path}")
            return True
        except Exception as e:
            print(f"[VideoExporter] Error con imageio: {e}")
            return self._save_frames_fallback()

    def _save_frames_fallback(self) -> bool:
        """Último recurso: guardar frames como imágenes."""
        try:
            frames_dir = self.output_path.replace(".mp4", "_frames")
            os.makedirs(frames_dir, exist_ok=True)

            for i, frame in enumerate(self.frames):
                img_path = os.path.join(frames_dir, f"frame_{i:06d}.png")
                # Convertir numpy array a imagen pygame y guardar
                surf = pygame.surfarray.make_surface(
                    np.transpose(frame, (1, 0, 2))
                )
                pygame.image.save(surf, img_path)

            print(f"[VideoExporter] Frames guardados en {frames_dir}")
            print(f"[VideoExporter] Para convertir a video:")
            print(f"  ffmpeg -r {self.fps} -i {frames_dir}/frame_%06d.png -c:v libx264 {self.output_path}")
            return False
        except Exception as e:
            print(f"[VideoExporter] Error guardando frames: {e}")
            return False

    def clear(self) -> None:
        """Limpia los frames capturados para liberar memoria."""
        self.frames.clear()

    @property
    def frame_count(self) -> int:
        """Número de frames capturados."""
        return len(self.frames)

    @property
    def duration_seconds(self) -> float:
        """Duración estimada del video en segundos."""
        return len(self.frames) / self.fps


class FastExporter:
    """
    Exportador rápido que guarda frames en memoria
    y exporta al final de la batalla.
    Optimizado para bajo uso de CPU durante la grabación.
    """

    def __init__(
        self,
        output_path: str,
        fps: int = 30,   # 30fps para archivos más pequeños
        scale: float = 1.0
    ) -> None:
        self.output_path = output_path
        self.fps = fps
        self.scale = scale
        self.frame_interval = 1  # Capturar 1 de cada N frames
        self._frame_counter = 0
        self.exporter = VideoExporter(output_path, fps=fps)

    def capture_frame(self, surface: pygame.Surface) -> None:
        """Captura un frame con muestreo opcional."""
        self._frame_counter += 1
        if self._frame_counter % self.frame_interval == 0:
            if self.scale != 1.0:
                scaled = pygame.transform.scale(
                    surface,
                    (int(surface.get_width() * self.scale),
                     int(surface.get_height() * self.scale))
                )
                self.exporter.capture_frame(scaled)
            else:
                self.exporter.capture_frame(surface)

    def export(self) -> bool:
        """Exporta el video."""
        return self.exporter.export()

    def clear(self) -> None:
        """Limpia frames."""
        self.exporter.clear()
        self._frame_counter = 0

    @property
    def frame_count(self) -> int:
        return self.exporter.frame_count
