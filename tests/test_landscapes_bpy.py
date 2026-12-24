"""Landscapes with a see-through sky (studio_scene.add_landscapes) in a REAL Blender: the extension's own, and a 360° PNG with its sky cut
out. What is asked: the look's sky shows where the picture is transparent, exactly as without it; the picture is seen where it is not;
it goes dark with the night; it turns; the light on the model does not come from it; and a picture that has its sky is used as before.

Run:  python tests/test_landscapes_bpy.py <IngeTrazo source> <out dir> [cycles|eevee] [photo|mountains_real|forest_real]
(a Python with ``bpy``; EEVEE needs a display and, on a machine with no graphics card, one part at a time: the software OpenGL
crashes after eight scenes in one process, with or without landscapes)
"""
import math, os, sys

import bpy
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sky_scene_helper import load_studio                                      # noqa: E402

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CORE, OUT = os.path.abspath(sys.argv[1]), os.path.abspath(sys.argv[2])
ENGINE = sys.argv[3] if len(sys.argv) > 3 else "cycles"
ns = load_studio(REPO, os.path.join(CORE, "resources", "blender", "render_scene.py"), OUT)
fails = []
W, H = 96, 64
ONLY = sys.argv[4] if len(sys.argv) > 4 else ""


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


def pano(name, sky_alpha):
    """Red east, green west, up to 10° above the horizon; the sky (black underneath) with ``sky_alpha``."""
    w, h = 720, 360
    px = np.zeros((h, w, 4), np.float32)                                       # row 0 is the bottom
    px[..., 3] = sky_alpha
    phi = (0.5 - (np.arange(w) + 0.5) / w) * 360.0
    px[:200, :, 0], px[:200, :, 1], px[:200, :, 3] = 0.5 * (abs(phi) < 90), 0.5 * (abs(phi) >= 90), 1.0
    img = bpy.data.images.new(name, w, h, alpha=True)
    img.pixels.foreach_set(px.ravel())
    img.filepath_raw, img.file_format = os.path.join(OUT, name + ".png"), "PNG"
    img.save()
    return img.filepath_raw


def shot(name, ambience="day", toward=(1.0, 0.0), **studio):
    """The linear picture, top row first, looking at the horizon."""
    st = dict(auto_exposure=False, clouds=0.0, ground_color=[0.2, 0.2, 0.2], lights=[], style={}, **studio)
    job = dict(ambience=ambience, camera=dict(eye=[0.0, 0.0, 3.0], target=[10.0 * toward[0], 10.0 * toward[1], 3.0], up=[0, 0, 1], far=10000.0,
                                              near=0.1, fov_deg=50.0, half_height=7.0, perspective=True),
               engine=ENGINE, exposure=0.0, glb=GLB, ground=dict(color=[0.2, 0.2, 0.2], size=4000.0, z=0.0), width=W, height=H, lights=[],
               output=os.path.join(OUT, name + ".png"), panorama=None, samples=16 if ENGINE == "cycles" else 4, sun=[-0.5, 0.1, 0.6], sun_strength=4.0, studio=st)
    scene, _figures = ns["build"](job)
    r = scene.render
    r.resolution_x, r.resolution_y = W, H
    r.image_settings.file_format = "OPEN_EXR"
    r.filepath = os.path.join(OUT, name + ".exr")
    bpy.ops.render.render(write_still=True)
    img = bpy.data.images.load(r.filepath)
    px = np.empty(W * H * 4, np.float32)
    img.pixels.foreach_get(px)
    return px.reshape(H, W, 4)[::-1, :, :3]


GLB = model()
CUT, WHOLE = pano("cut", 0.0), pano("whole", 1.0)
SKY, LAND = slice(0, 14), slice(H // 2 - 8, H // 2 - 2)                       # above 25°; from 2° to 9° above the horizon
plain = shot("plain")
if ONLY in ("", "photo"):
    cut = shot("cut_out", hdri=CUT, hdri_clear=True, hdri_light=False)
    ok(np.allclose(cut[SKY].mean((0, 1)), plain[SKY].mean((0, 1)), rtol=0.05), f"the look's sky shows where the picture is cut out {cut[SKY].mean((0, 1)).round(3)}")
    east = cut[LAND].mean((0, 1))
    ok(east[0] > 10 * east[1] and east[0] > 0.1, f"the picture is seen where it is not {east.round(3)}")
    turned = shot("turned", hdri=CUT, hdri_clear=True, hdri_light=False, hdri_rotation=180.0)[LAND].mean((0, 1))
    ok(turned[1] > 10 * turned[0], f"it turns {turned.round(3)}")
    seen = shot("behind", hdri=WHOLE, hdri_light=False)
    ok(seen[SKY].max() < 0.02 and seen[LAND][..., 0].mean() > 0.1, "a picture with its own sky is used as before")
    as_before = shot("before", hdri=WHOLE, hdri_light=False, hdri_rotation=180.0)[LAND].mean((0, 1))
    ok((as_before[1] > as_before[0]) == (turned[1] > turned[0]), "…and both turn the same way")
    half = shot("quarter", hdri=CUT, hdri_clear=True, hdri_light=False, hdri_rotation=90.0)[LAND]
    half0 = shot("quarter0", hdri=WHOLE, hdri_light=False, hdri_rotation=90.0)[LAND]
    ok((half[:, :40, 0].mean() > half[:, :40, 1].mean()) == (half0[:, :40, 0].mean() > half0[:, :40, 1].mean()), "…also a quarter")
    night = shot("night", "night", hdri=CUT, hdri_clear=True, hdri_light=False)[LAND].mean((0, 1))
    ok(0.0 < night[0] < 0.1 * east[0], f"it goes dark with the night {night.round(4)}")
for kind, high in [k for k in (("mountains_real", 12.0), ("forest_real", 7.0)) if not ONLY or k[0] == ONLY]:
    sk = dict(type=kind, height=high, distance=0.0, seed=1, turn=160.0)
    land = shot(kind, skyline=sk, landscapes=os.path.join(REPO, "render_studio", "landscapes"))
    ok(np.allclose(land[SKY].mean((0, 1)), plain[SKY].mean((0, 1)), rtol=0.05), f"{kind}: the look's sky above it")
    a, b = land[LAND].mean((0, 1)), plain[LAND].mean((0, 1))
    ok(a.sum() < 0.8 * b.sum(), f"{kind}: something stands before the sky {a.round(3)} {b.round(3)}")
    dark = shot(kind + "_night", "night", skyline=sk, landscapes=os.path.join(REPO, "render_studio", "landscapes"))[LAND].mean()
    ok(dark < 0.1 * a.mean(), f"{kind}: dark at night")
    down, down0 = land[-8:].mean((0, 1)), plain[-8:].mean((0, 1))
    ok(np.allclose(down, down0, rtol=0.08), f"{kind}: the ground at one's feet has the same light {down.round(3)} {down0.round(3)}")
if ONLY != "photo":
    old = shot("drawn", skyline=dict(type="mountains", height=9.0, distance=0.0, seed=1))
    ok(any(o.name.startswith("IngeTrazo skyline mountains") for o in bpy.data.objects), "the drawn mountains are still layers of the scene")
print("FAILED " + str(len(fails)) if fails else "ALL PASS")
sys.exit(1 if fails else 0)
