"""The sun that moves in a video, with the `bpy` module (Cycles): a whole job built, then its sun moved. What follows it (the
lamp, every copy of the sky, the clouds' colour, the exposure) is as if the scene had been built with that sun, whatever the
order of the frames, and after sunset it gets dark but not black.
Skipped without `bpy`. argv: [render-studio repo]; INGETRAZO_RENDER_SCENE: IngeTrazo's render_scene.py"""
import json, math, os, shutil, sys, tempfile
try:
    import bpy
except ImportError:
    print("SKIP bpy is not installed"); sys.exit(0)
import numpy as np
from mathutils import Vector
REPO = os.path.abspath(sys.argv[1]) if len(sys.argv) > 1 else os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, REPO)
RENDER_SCENE = os.environ.get("INGETRAZO_RENDER_SCENE", "/home/user/ingetrazo/resources/blender/render_scene.py")
work = tempfile.mkdtemp()
shutil.copyfile(RENDER_SCENE, os.path.join(work, "render_scene.py"))
script = os.path.join(work, "studio_scene.py")
shutil.copyfile(os.path.join(REPO, "render_studio", "blender", "studio_scene.py"), script)
ns = {"__name__": "studio_scene_lib", "__file__": script}
exec(compile(open(script, encoding="utf-8").read().rstrip().rsplit("\nmain()", 1)[0] + "\n", script, "exec"), ns)

fails = []
def ok(c, w):
    print(("PASS " if c else "FAIL ") + w, flush=True)
    if not c: fails.append(w)

bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.mesh.primitive_cube_add(size=3, location=(0, 0, 1.5))
bpy.context.object.data.materials.append(bpy.data.materials.new("Wall"))
bpy.ops.export_scene.gltf(filepath=os.path.join(work, "model.glb"))

W, H = 128, 72
def toward(el, az):
    e, a = math.radians(el), math.radians(az)
    return (math.cos(e) * math.sin(a), math.cos(e) * math.cos(a), math.sin(e))
def job(sun, look="clear", night_too=False):
    from render_studio import presets
    from render_studio.panel import NIGHT_KEYS
    block, ambience = presets.studio(look)
    block["clouds"] = 0.4
    block["skyline"], block["landscapes"] = {"type": "mountains_real", "height": 8.0}, os.path.join(REPO, "render_studio", "landscapes")
    if night_too:
        night = dict(presets.studio("night")[0], clouds=0.4)
        block["night_look"] = {k: night[k] for k in NIGHT_KEYS if k in night}
    return {"glb": os.path.join(work, "model.glb"), "output": os.path.join(work, "out.png"), "engine": "cycles", "samples": 8,
            "width": W, "height": H, "ambience": ambience, "sun": list(sun) if sun else None, "sun_strength": 4.0, "lights": [], "serve": True,
            "ground": {"z": 0.0, "size": 400.0, "color": [0.4, 0.4, 0.4]}, "studio": block,
            "camera": {"eye": [9, -12, 3], "target": [0, 0, 2.5], "up": [0, 0, 1], "fov_deg": 45.0, "perspective": True,
                       "near": 0.1, "far": 5000.0}}
def shot(scene, name):
    ns["set_view"](scene, job(NOON)["camera"], W, H)
    ns["core"]["set_samples"](scene, 8)
    scene.render.resolution_x, scene.render.resolution_y = W, H
    path = os.path.join(work, name + ".png")
    scene.render.filepath = path
    ns["render_styled"](scene, ns["_STATE"].get("style"), path, None)
    img = bpy.data.images.load(path); a = np.array(img.pixels[:]).reshape(H, W, 4)[..., :3]; bpy.data.images.remove(img)
    return a
def move(scene, d):
    return ns["move_sun"](scene, {"toward": list(d), "metered": [[1.0, list(d)]]})

NOON, EVENING, NIGHT = toward(60, 170), toward(12, 280), toward(-20, 300)
scene, _f = ns["build"](job(EVENING)); built = shot(scene, "built")
built_ev = scene.view_settings.exposure
scene, _f = ns["build"](job(NOON)); noon = shot(scene, "noon"); noon_ev = scene.view_settings.exposure
ok(move(scene, NOON) and abs(scene.view_settings.exposure - noon_ev) < 0.02 and np.abs(shot(scene, "same") - noon).mean() < 0.01,
   "the first frame is the still picture")
move(scene, EVENING); moved = shot(scene, "moved")
ok(np.abs(moved - built).mean() < 0.02 < np.abs(moved - noon).mean(),
   f"moved to the evening it is as built in the evening ({np.abs(moved - built).mean():.3f}; from noon {np.abs(moved - noon).mean():.3f})")
ok(abs(scene.view_settings.exposure - built_ev) < 0.15, f"with its exposure ({scene.view_settings.exposure:.2f}, {built_ev:.2f})")
skies = [n for t in [scene.world.node_tree] + [m.node_tree for m in bpy.data.materials if m.node_tree] for n in t.nodes if n.type == "TEX_SKY"]
ok(len(skies) > 1 and max(abs(math.degrees(n.sun_elevation) - 12) for n in skies) < 0.1, f"every copy of the sky follows ({len(skies)})")
worlds = len(bpy.data.worlds)
move(scene, NIGHT); dark = shot(scene, "dark")
ok(len(bpy.data.worlds) == worlds, "nothing left behind")
ok(bpy.data.objects["IngeTrazo sun"].data.energy == 0.0, "under the horizon the lamp gives nothing")
ok(0.01 < dark.mean() < 0.5 * noon.mean(), f"after sunset it is dark, not black ({dark.mean():.3f} against {noon.mean():.3f})")
move(scene, EVENING)
ok(np.abs(shot(scene, "again") - moved).mean() < 0.01, "the order of the frames does not matter")

# --- into the night
scene, _f = ns["build"](job(None, "night")); still = shot(scene, "still"); still_ev = scene.view_settings.exposure
scene, _f = ns["build"](job(NOON, night_too=True))
ok(move(scene, NOON) and np.abs(shot(scene, "noon2") - noon).mean() < 0.01, "a video that will go into the night starts as the day it is")
means, floor, evs = [], [], []
for el in (0, -1.5, -3, -5, -20):
    move(scene, toward(el, 300)); a = shot(scene, "step"); means.append(float(a.mean())); floor.append(float(a[4:20].mean()))      # (rows go up)
    evs.append(round(scene.view_settings.exposure, 2))
night = shot(scene, "night")
print("means", [round(m, 3) for m in means], "exposures", evs)
ok(np.abs(night - still).mean() < 0.02, f"at night it is the Night look's picture ({np.abs(night - still).mean():.3f}; means {night.mean():.3f}, {still.mean():.3f})")
ok(abs(scene.view_settings.exposure - still_ev) < 0.15, f"with its exposure ({scene.view_settings.exposure:.2f}, {still_ev:.2f})")
ok(all(b < 1.05 * a for a, b in zip(means, means[1:])), "it does not light up again on the way")
ok(min(floor) > 0.8 * floor[-1], f"nor is the ground darker at dusk than at night ({[round(f, 3) for f in floor]})")
for look in ("overcast", "golden_hour"):
    scene, _f = ns["build"](job(NOON, look, night_too=True)); means = []
    for el in (0, -1.5, -3, -20):
        move(scene, toward(el, 300)); means.append(float(shot(scene, "step").mean()))
    ok(all(b < 1.1 * a for a, b in zip(means, means[1:])), f"nor with {look} ({[round(m, 3) for m in means]})")
scene, _f = ns["build"](job(NOON, night_too=True))
move(scene, NOON)
ok(np.abs(shot(scene, "noon3") - noon).mean() < 0.01, "and the day comes back")

print("FAILED" if fails else "ALL PASSED", len(fails))
sys.exit(1 if fails else 0)
