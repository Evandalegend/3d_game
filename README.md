# 3d_game

A small 3D physics scene in Python: a cube, sphere and capsule drop onto a
floor, with real-time shadows and a free-flying camera. Rendering uses ModernGL
and physics uses PyBullet.

## Setup

You need Python 3 (developed on 3.14) and a graphics driver that supports
OpenGL 3.3.

```sh
git clone https://github.com/Evandalegend/3d_game.git
cd 3d_game
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

In fish, use `source .venv/bin/activate.fish`. On Windows, use
`.venv\Scripts\activate`.

If pip has no prebuilt PyBullet for your Python version, it compiles it, which
needs a C++ compiler and can take several minutes.

## Run

Run from the project folder, because shaders and textures load from there:

```sh
python main.py
```

## Controls

| Input | Action |
|---|---|
| W / S | Move forward / back |
| A / D | Move left / right |
| E / Q | Move up / down |
| Mouse | Look around |
| Esc | Release the mouse |
| Click | Capture the mouse again |
| Space | Start / stop rotating the sun |

`model_viewer.py` is a separate demo that displays the models in `models/`.
