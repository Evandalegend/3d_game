from pathlib import Path

WIN_SIZE = (480*3,270*3)
DISPLAY_SIZE = (480*3,270*3)

# Size of each drawn pixel in window pixels. 1 turns pixelation off.
PIXEL_SCALE = 2

# Change this for a different world.
WORLD_SEED = 1

ROOT = Path(__file__).resolve().parent.parent
SHADER_DIR = ROOT / 'shaders'
TEXTURE_DIR = ROOT / 'textures'
