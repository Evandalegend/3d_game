# 3d_game

A small 3D physics scene in Python: a cube, sphere and capsule drop onto a
ground with boxes to climb and push around, with real-time shadows. Rendering uses ModernGL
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

```sh
python main.py
```

## Controls

| Input | Action |
|---|---|
| W / S | Walk forward / back |
| A / D | Walk left / right |
| Space | Jump |
| Mouse | Look around |
| Esc | Release the mouse |
| Click | Capture the mouse again |
| R | Start / stop rotating the sun |
| T | Fire the sphere at yourself |
| G | Fall over |
| N | Switch between day and night |

## Layout

- `main.py`: the game
- `scripts/`: camera, player, level, lights, shadows and shapes
- `shaders/`: the game's shaders
- `textures/`: the game's images
- `models/`: 3D models with their textures

`model_viewer.py` is a separate example that displays the models in `models/`.
Run it from the project folder. It uses its own `cat.png`, `model.vert` and
`model.frag` there.
