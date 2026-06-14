#!/usr/bin/env python3
"""
generate_battles.py - Script de automatización para Ball Battles
Genera automáticamente N batallas y las exporta como videos TikTok.

Uso:
    python generate_battles.py              # Genera 50 batallas
    python generate_battles.py --count 10  # Genera 10 batallas
    python generate_battles.py --list       # Muestra personajes disponibles
"""

import os
import sys
import json
import argparse
import random
from pathlib import Path
from typing import List, Tuple

# Asegurarse de estar en el directorio del proyecto
script_dir = Path(__file__).parent
os.chdir(script_dir)
sys.path.insert(0, str(script_dir))


MATCHUPS_PREVIEW = [
    ("Thunder Ball", "Shadow Ball"),
    ("Fire Ball", "Ice Ball"),
    ("Dragon Ball", "Titan Ball"),
    ("Laser Ball", "Ghost Ball"),
    ("Rage Ball", "Heal Ball"),
    ("Void Ball", "Star Ball"),
    ("Thunder Ball", "Fire Ball"),
    ("Ice Ball", "Dragon Ball"),
    ("Titan Ball", "Laser Ball"),
    ("Shadow Ball", "Ghost Ball"),
]


def list_characters() -> None:
    """Muestra todos los personajes disponibles."""
    with open("data/characters.json") as f:
        chars = json.load(f)

    print("\n" + "="*60)
    print("  PERSONAJES DISPONIBLES")
    print("="*60)

    for name, stats in chars.items():
        print(f"\n  🎮 {name}")
        print(f"     HP: {stats['hp']:,}  |  DMG: {stats['damage']}  |  SPD: {stats['speed']}")
        print(f"     Ultimate: {stats['ultimate_name']} (CD: {stats['ultimate_cooldown']}s)")
        print(f"     Crit: {stats['crit_chance']*100:.0f}% x{stats['crit_multiplier']}")
    print()


def print_battle_schedule(pairs: List[Tuple[str, str]]) -> None:
    """Muestra el calendario de batallas programadas."""
    print("\n" + "="*60)
    print(f"  CALENDARIO DE BATALLAS ({len(pairs)} combates)")
    print("="*60)
    for i, (a, b) in enumerate(pairs, 1):
        print(f"  {i:03d}. {a:<20} VS  {b}")
    print()


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Ball Battles - Generador automático de videos TikTok"
    )
    parser.add_argument(
        "--count", "-n",
        type=int,
        default=50,
        help="Número de batallas a generar (default: 50)"
    )
    parser.add_argument(
        "--list", "-l",
        action="store_true",
        help="Listar personajes disponibles"
    )
    parser.add_argument(
        "--schedule",
        action="store_true",
        help="Mostrar calendario de batallas sin ejecutar"
    )
    parser.add_argument(
        "--preview",
        action="store_true",
        help="Mostrar ventana de preview (más lento)"
    )
    parser.add_argument(
        "--start-from",
        type=int,
        default=1,
        help="Empezar desde la batalla N (útil para reanudar)"
    )
    args = parser.parse_args()

    if args.list:
        list_characters()
        return

    # Importar y configurar el simulador
    try:
        from main import BattleSimulator, create_battle_pairs, load_characters
    except ImportError as e:
        print(f"Error importando módulos: {e}")
        print("Asegúrate de estar en el directorio ball_battles/")
        sys.exit(1)

    chars = load_characters("data/characters.json")
    pairs = create_battle_pairs(chars, args.count)

    if args.schedule:
        print_battle_schedule(pairs)
        return

    print(f"\n{'='*60}")
    print(f"  🎮 BALL BATTLES SIMULATOR")
    print(f"  Generando {args.count} videos para TikTok...")
    print(f"{'='*60}")

    print_battle_schedule(pairs)
    print("Iniciando generación en 3 segundos...")
    import time
    time.sleep(3)

    simulator = BattleSimulator(headless=not args.preview)

    successful = 0
    failed = 0

    for i, (name1, name2) in enumerate(pairs, start=1):
        if i < args.start_from:
            print(f"  ⏭ Saltando batalla {i:03d}: {name1} vs {name2}")
            continue

        print(f"\n{'─'*50}")
        print(f"  [{i:03d}/{args.count}] {name1}  ⚔  {name2}")
        print(f"{'─'*50}")

        try:
            result = simulator.run_single_battle(name1, name2, battle_num=i)
            if result:
                successful += 1
                print(f"  ✅ Video guardado: output/video_{i:03d}.mp4")
            else:
                failed += 1
                print(f"  ❌ Exportación fallida (batalla {i:03d})")
        except KeyboardInterrupt:
            print("\n\n⚠️  Generación interrumpida por el usuario.")
            print(f"  Completados: {successful} videos")
            break
        except Exception as e:
            failed += 1
            print(f"  ❌ Error: {e}")
            import traceback
            traceback.print_exc()

    print(f"\n{'='*60}")
    print(f"  RESUMEN FINAL")
    print(f"{'='*60}")
    print(f"  ✅ Exitosos: {successful}")
    print(f"  ❌ Fallidos: {failed}")
    print(f"  📁 Videos en: {os.path.abspath('output/')}")
    print(f"{'='*60}\n")

    simulator.quit()


if __name__ == "__main__":
    main()
