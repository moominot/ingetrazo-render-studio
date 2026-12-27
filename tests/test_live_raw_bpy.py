"""A frame of the moving camera as raw pixels is the one a PNG has, and the samples follow what they cost, with the `bpy` module
and a graphics card (or Mesa's under xvfb-run). Skipped without them. argv: [render-studio repo]; INGETRAZO_RENDER_SCENE: IngeTrazo's render_scene.py"""
import os, shutil, sys, tempfile
try:
    import bpy, gpu
    gpu.init()
except (ImportError, SystemError) as exc:
    print("SKIP no bpy or no graphics:", exc); sys.exit(0)
import numpy as np
REPO = os.path.abspath(sys.argv[1]) if len(sys.argv) > 1 else os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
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


# How many samples: up while they fit, down when they do not, and not back and forth between the two
follow, limit = ns["moving_samples"], ns["DRAW_MS"]
def settle(ms, frames=60):
    n, costs, seen = 1, {}, []
    for _ in range(frames):
        costs[n] = ms(n); n = follow(costs, n); seen.append(n)
    return seen
ok(settle(lambda n: 1.0 * n)[-1] == ns["DRAW_SAMPLES"], "a light scene gets every sample")
ok(set(settle(lambda n: 3.0 * limit * n)) == {1}, "a heavy one, one")
seen = settle(lambda n: 0.4 * limit if n == 1 else 1.5 * limit)
ok(seen.count(2) <= 2, f"two samples that take far more than twice one are not insisted on ({seen.count(2)} of {len(seen)} frames)")

scene = bpy.context.scene
scene.render.engine = next(e for e in ("BLENDER_EEVEE_NEXT", "BLENDER_EEVEE") if e in bpy.types.RenderSettings.bl_rna.properties["engine"].enum_items)
W, H = 160, 90
png, raw = os.path.join(work, "a.png"), os.path.join(work, "a.raw")
ok(ns["draw_picture"](scene, png, W, H, 1) == png and os.path.getsize(png) > 0, "drawn to a PNG")
ok(ns["draw_picture"](scene, png, W, H, 1, raw=raw) == raw, "drawn to raw pixels")
got = np.fromfile(raw, np.uint8).reshape(H, W, 4)[..., :3].astype(int)
want = np.round(ns["_read_pixels"](png)[..., :3] * 255).astype(int)
ok(got.std() > 3, "there is something in it")
ok(np.abs(got - want).max() <= 1, f"...the same picture, the same way up (differs by {np.abs(got - want).max()} at most)")
ok(ns["draw_picture"](scene, png, W // 2, H // 2, 1, raw=raw) == raw and os.path.getsize(raw) == W * H, "another size: the file follows")
os.remove(png)
ok(ns["draw_picture"](scene, png, W, H, 1, raw=os.path.join(work, "none", "a.raw")) == png and os.path.exists(png), "a file that cannot be written: a PNG instead")
print("FAILED:", len(fails)) if fails else print("ALL OK")
sys.stdout.flush(); os._exit(1 if fails else 0)
