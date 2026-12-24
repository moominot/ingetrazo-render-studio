"""Clouds moved by the wind in a video, with the `bpy` module: the first instant is the still picture's sky, later ones are
other skies, the pattern goes the way the wind blows, and a sky without clouds is left alone.
Skipped without `bpy`. argv: [render-studio repo]; INGETRAZO_RENDER_SCENE: IngeTrazo's render_scene.py"""
import math, os, shutil, sys, tempfile
try:
    import bpy
except ImportError:
    print("SKIP bpy is not installed"); sys.exit(0)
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

bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
scene.render.engine = "CYCLES"
scene.cycles.samples, scene.cycles.use_denoising, scene.cycles.device = 4, False, "CPU"
scene.render.resolution_x = scene.render.resolution_y = 96
scene.view_settings.view_transform = "Standard"
cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))         # looking straight up, its top to the north
scene.collection.objects.link(cam); scene.camera = cam
cam.rotation_euler = (math.pi, 0.0, 0.0)
cam.data.angle = math.radians(60)

def world():
    w = bpy.data.worlds.new("sky"); scene.world = w; w.use_nodes = True
    bg = next(n for n in w.node_tree.nodes if n.type == "BACKGROUND")
    bg.inputs["Color"].default_value = (0.05, 0.1, 0.4, 1.0); bg.inputs["Strength"].default_value = 1.0

def shot():
    path = os.path.join(work, "sky.png")
    scene.render.filepath = path; scene.render.image_settings.file_format = "PNG"
    bpy.ops.render.render(write_still=True)
    img = bpy.data.images.load(path); a = np.array(img.pixels[:]).reshape(96, 96, 4)[..., 0]; bpy.data.images.remove(img)
    return a

world()
ok(ns["move_clouds"](scene, (0.1, 0, 0)) is False, "a sky without clouds: nothing to move")
ns["add_clouds"](scene, 0.5)
still = shot()
ok(still.std() > 0.03, f"clouds in the sky ({still.std():.3f})")
ok(ns["move_clouds"](scene, (0, 0, 0)) and np.abs(shot() - still).max() < 0.02, "the first instant is the still picture")
n = len(scene.world.node_tree.nodes)
ns["move_clouds"](scene, (0.2, 0.0, 0.0)); moved = shot()
ok(len(scene.world.node_tree.nodes) == n, "a frame more adds no nodes")
ok(np.abs(moved - still).mean() > 0.01, "later: another sky")
# 0.2 ceilings, 96 px over 2·tan(30°) ceilings: 16.6 px. Upwards with north… whichever side is east, the pattern is the same one, moved.
px = round(0.2 / (2 * math.tan(math.radians(30))) * 96)
def alike(a, b): return float(np.corrcoef(a.ravel(), b.ravel())[0, 1])
right = np.array(cam.matrix_world.to_3x3() @ __import__("mathutils").Vector((1, 0, 0)))[0]      # +1: east is to the right
s = px if right > 0 else -px
fwd = alike(moved[:, max(0, s):96 + min(0, s)], still[:, max(0, -s):96 + min(0, -s)])
back = alike(moved[:, max(0, -s):96 + min(0, -s)], still[:, max(0, s):96 + min(0, s)])
ok(fwd > 0.95 > back, f"an east wind component carries them east ({fwd:.2f}, against {back:.2f})")
ns["move_clouds"](scene, (0, 0, 0.3))
ok(np.abs(shot() - still).mean() > 0.01, "and they change shape")
ns["move_clouds"](scene, (0, 0, 0))
ok(np.abs(shot() - still).max() < 0.02, "back to the first instant: the same sky")

print("FAILED" if fails else "ALL PASSED", len(fails))
sys.exit(1 if fails else 0)
