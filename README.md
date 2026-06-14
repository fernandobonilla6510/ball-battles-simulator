# 🎮 Ball Battles Simulator

Simulador automático de batallas entre bolas con habilidades únicas.
Diseñado para generar videos virales en formato TikTok (1080×1920).

---

## 📁 Estructura del Proyecto

```
ball_battles/
├── main.py                    # Punto de entrada principal
├── generate_battles.py        # Script de automatización (50 batallas)
├── requirements.txt           # Dependencias
│
├── engine/
│   ├── battle.py             # Clase Ball + lógica de combate + 10 ultimates
│   ├── physics.py            # Motor de física 2D
│   ├── ai.py                 # IA: movimiento, disparo, decisiones
│   ├── projectile.py         # Proyectiles y Laser Beam
│   └── effects.py            # Partículas, explosiones, daño flotante
│
├── data/
│   └── characters.json       # Stats de los 12 personajes
│
├── renderer/
│   ├── renderer.py           # Renderizado: intro, combate, victoria
│   └── video_export.py       # Exportación MP4 con MoviePy
│
└── output/                   # Videos generados aquí
    └── video_001.mp4
```

---

## 🚀 Instalación

### 1. Requisitos
- Python 3.10+
- ffmpeg instalado en el sistema

#### Ubuntu/Debian:
```bash
sudo apt update && sudo apt install ffmpeg python3-pygame
```

#### macOS:
```bash
brew install ffmpeg
```

#### Windows:
Descargar ffmpeg desde https://ffmpeg.org/download.html

### 2. Instalar dependencias Python
```bash
cd ball_battles
pip install -r requirements.txt
```

---

## ▶️ Uso

### Generar 50 batallas automáticamente
```bash
python generate_battles.py
```

### Generar N batallas
```bash
python generate_battles.py --count 10
```

### Una sola batalla específica
```bash
python main.py --single "Thunder Ball" "Fire Ball"
```

### Ver batalla en pantalla (preview)
```bash
python main.py --single "Dragon Ball" "Titan Ball" --preview
```

### Listar personajes disponibles
```bash
python generate_battles.py --list
```

### Ver calendario de batallas
```bash
python generate_battles.py --count 20 --schedule
```

### Reanudar desde la batalla N
```bash
python generate_battles.py --count 50 --start-from 15
```

---

## 🎮 Personajes

| Nombre | HP | Daño | Ultimate |
|--------|-----|------|----------|
| Thunder Ball | 1200 | 35 | Thunder Storm |
| Shadow Ball | 1000 | 45 | Shadow Clone |
| Fire Ball | 1100 | 50 | Fire Blast |
| Ice Ball | 1400 | 28 | Ice Prison |
| Dragon Ball | 1600 | 60 | Meteor Strike |
| Titan Ball | 2000 | 40 | Black Hole |
| Laser Ball | 900 | 55 | Laser Beam |
| Ghost Ball | 850 | 42 | Time Stop |
| Heal Ball | 1800 | 20 | Healing Aura |
| Rage Ball | 1050 | 65 | Berserk Mode |
| Void Ball | 1150 | 48 | Black Hole |
| Star Ball | 1300 | 38 | Meteor Strike |

---

## ⚡ Ultimates

1. **Thunder Storm** - 8 rayos en todas las direcciones
2. **Fire Blast** - 5 proyectiles de fuego en abanico
3. **Ice Prison** - Congela al enemigo por 3 segundos
4. **Shadow Clone** - Dispara desde 3 posiciones simultáneas
5. **Laser Beam** - Rayo láser continuo de 3 segundos
6. **Meteor Strike** - 3 meteoros gigantes caen del cielo
7. **Time Stop** - Paraliza al enemigo por 2.5 segundos
8. **Berserk Mode** - +80% velocidad y +50% daño por 4 segundos
9. **Healing Aura** - Recupera el 40% del HP máximo
10. **Black Hole** - Agujero negro que atrae y daña al enemigo

---

## 🎬 Formato de Video

- **Resolución**: 1080 × 1920 (TikTok portrait)
- **FPS de exportación**: 30 fps
- **Duración**: ~43 segundos por batalla
  - Intro: 3s
  - Combate: máx 35s
  - Victoria: 5s
- **Codec**: H.264 (libx264), yuv420p
- **Tamaño estimado**: 15-35 MB por video

---

## ➕ Agregar Nuevos Personajes

Edita `data/characters.json`:

```json
{
  "Mi Nueva Bola": {
    "color": [255, 100, 200],
    "secondary_color": [200, 50, 150],
    "hp": 1300,
    "damage": 42,
    "speed": 5.5,
    "fire_rate": 0.25,
    "projectile_speed": 11,
    "crit_chance": 0.15,
    "crit_multiplier": 2.0,
    "ultimate_name": "Fire Blast",
    "ultimate_cooldown": 12,
    "radius": 28,
    "emoji": "🌸"
  }
}
```

Ultimates disponibles para asignar:
`Thunder Storm`, `Fire Blast`, `Ice Prison`, `Shadow Clone`,
`Laser Beam`, `Meteor Strike`, `Time Stop`, `Berserk Mode`,
`Healing Aura`, `Black Hole`

---

## 🔧 Solución de Problemas

**Error: `pygame.error: No video mode has been set`**
> El modo headless requiere que SDL_VIDEODRIVER=dummy esté configurado. Está incluido automáticamente en el código.

**Error: `MoviePy ImportError`**
> El sistema usará imageio como alternativa. Instala: `pip install imageio imageio-ffmpeg`

**Video negro o sin renderizar**
> Verifica que pygame se inicializó correctamente: `python -c "import pygame; pygame.init(); print('OK')"`

**Lento en Windows**
> Usa `--preview` solo para probar. La generación headless es más rápida.
