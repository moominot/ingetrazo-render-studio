"""The sky's sun and the lamp's are the same one (studio_scene.set_world) in a REAL Blender: looking towards the sun that casts the
shadows, the glow of the sky is in the middle of the picture, whatever the compass bearing, with every look that has a sun.

Run:  python tests/test_sky_sun_bpy.py <IngeTrazo source> <out dir> [cycles|eevee]
(a Python with ``bpy``; EEVEE needs a display)
"""
import math, os, sys

import bpy
import numpy as np
from mathutils import Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sky_scene_helper import load_studio                                      # noqa: E402

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CORE, OUT = os.path.abspath(sys.argv[1]), os.path.abspath(sys.argv[2])
ENGINE = sys.argv[3] if len(sys.argv) > 3 else "cycles"
ns = load_studio(REPO, os.path.join(CORE, "resources", "blender", "render_scene.py"), OUT)
fails = []
W, H, FOV = 120, 60, 60.0


def ok(c, what):
    print(("PASS " if c else "FAIL ") + what, flush=True)
    if not c:
        fails.append(what)


def model():
    path = os.path.join(OUT, "box.glb")
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0.0, 0.0, 0.5))
    bpy.ops.export_scene.gltf(filepath=path, export_format="GLB")
    return path


def toward(bearing, height):
    """A unit vector to a compass ``bearing`` (from +Y, clockwise) and a ``height``, in degrees."""
    b, e = math.radians(bearing), math.radians(height)
    return [math.cos(e) * math.sin(b), math.cos(e) * math.cos(b), math.sin(e)]


def glow_off(bearing, height, **studio):
    """Degrees from the lamp to the brightest part of the sky, across, in a picture that looks to the lamp's bearing;
    and how much brighter the sky is there than behind the camera."""
    st = dict(auto_exposure=False, clouds=0.0, ground_color=[0.2, 0.2, 0.2], lights=[], style={}, **studio)
    levels = []
    for turn in (0.0, 180.0):
        x, y, _z = toward(bearing + turn, 0.0)
        job = dict(ambience="day", camera=dict(eye=[0.0, 0.0, 3.0], target=[10.0 * x, 10.0 * y, 3.0], up=[0, 0, 1], far=10000.0, near=0.1,
                                               fov_deg=FOV, half_height=7.0, perspective=True),
                   engine=ENGINE, exposure=0.0, glb=GLB, ground=dict(color=[0.2, 0.2, 0.2], size=4000.0, z=0.0), width=W, height=H, lights=[],
                   output=os.path.join(OUT, "sky.png"), panorama=None, samples=8 if ENGINE == "cycles" else 4,
                   sun=toward(bearing, height), sun_strength=4.0, studio=st)
        scene, _figures = ns["build"](job)
        r = scene.render
        r.resolution_x, r.resolution_y = W, H
        r.image_settings.file_format = "OPEN_EXR"
        r.filepath = os.path.join(OUT, f"sky{turn:.0f}.exr")
        bpy.ops.render.render(write_still=True)
        img = bpy.data.images.load(r.filepath)
        px = np.empty(W * H * 4, np.float32)
        img.pixels.foreach_get(px)
        bpy.data.images.remove(img)
        levels.append(px.reshape(H, W, 4)[H // 2 + 3:, :, :3].sum((0, 2)))      # above the horizon, column by column
    lamp = bpy.data.objects["IngeTrazo sun"].matrix_world.to_quaternion() @ Vector((0.0, 0.0, 1.0))
    lamp_bearing = math.degrees(math.atan2(lamp.x, lamp.y))
    ahead = levels[0]
    share = np.clip(ahead - np.percentile(ahead, 80), 0.0, None)               # the brightest fifth
    column = float((share * (np.arange(W) + 0.5)).sum() / share.sum())
    half = math.tan(math.radians(FOV) / 2.0) * W / H                          # (the field of view is the picture's height)
    seen = math.degrees(math.atan((column / W * 2.0 - 1.0) * half))
    off = (bearing + seen - lamp_bearing + 180.0) % 360.0 - 180.0
    return off, float(levels[0].mean() / levels[1].mean())


GLB = model()
CASES = [(b, 25.0, {}) for b in (0.0, 70.0, 135.0, 180.0, 250.0, 315.0)] + [(b, 40.0, dict(sun_elevation=7.0)) for b in (20.0, 110.0, 200.0, 290.0)]
for bearing, height, look in CASES[::1 if ENGINE == "cycles" else 3]:
    off, ratio = glow_off(bearing, height, **look)
    ok(abs(off) < 4.0 and ratio > 1.1, f"sun at {bearing:.0f}°{', golden hour' if look else ''}: glow {off:+.1f}° from the lamp, {ratio:.1f} times the sky behind")
print("FAILED " + str(len(fails)) if fails else "ALL PASS")
sys.exit(1 if fails else 0)
