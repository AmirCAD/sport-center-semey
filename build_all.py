"""Пересборка всех чертежей, записок и альбома из исходных скриптов.

    python build_all.py              чертежи, записки, альбом
    python build_all.py --blender    дополнительно 3D-модель и рендеры дома (долго, нужен Blender)

Путь к Blender берётся из переменной окружения BLENDER или из PATH.
"""
import os
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
STEPS = [("sport_center", "build_sport.py"), ("sport_center", "build_views.py"),
         ("sport_center", "build_struct.py"), ("sport_center", "build_nodes.py"),
         ("house", "build_house.py"), ("house", "render.py")]


def run(cmd, cwd):
    print(">", " ".join(str(c) for c in cmd[1:]), flush=True)
    env = dict(os.environ, PYTHONIOENCODING="utf-8")
    subprocess.run(cmd, cwd=cwd, env=env, check=True)


def main():
    for folder, script in STEPS:
        run([sys.executable, "-W", "ignore", script], ROOT / folder)
    if "--blender" in sys.argv:
        blender = os.environ.get("BLENDER") or shutil.which("blender")
        if not blender:
            sys.exit("Blender не найден: задайте переменную окружения BLENDER")
        run([blender, "--background", "--factory-startup", "--python", "build_3d.py", "--", "--render"],
            ROOT / "house")
    run([sys.executable, "-W", "ignore", "build_album.py"], ROOT)
    print("готово")


if __name__ == "__main__":
    main()
