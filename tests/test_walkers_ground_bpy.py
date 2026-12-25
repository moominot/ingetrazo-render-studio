"""Who walks in a video treads on the ground (studio_scene.place_walkers) in a REAL Blender: a cycle that runs above its own
floor is brought down to it, all along the video, and one that is right is not touched. Nor does it leave a patch of light where it started.

Run:  python tests/test_walkers_ground_bpy.py <IngeTrazo source> <out dir> [<walk folder of ingetrazo-persones>]
(a Python with ``bpy``)
"""
import json, math, os, sys

import bpy
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sky_scene_helper import load_studio                                      # noqa: E402

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CORE, OUT = os.path.abspath(sys.argv[1]), os.path.abspath(sys.argv[2])
ns = load_studio(REPO, os.path.join(CORE, "resources", "blender", "render_scene.py"), OUT)
fails = []
FRAMES, FPS = 24, 30


def ok(c, what):
    print(("PASS " if c else "FAIL ") + what, flush=True)
    if not c:
        fails.append(what)


def figure(name, lift):
    """A box on a one-bone skeleton that bobs 5 cm, twice a cycle, ``lift`` metres above its floor."""
    path = os.path.join(OUT, name + ".glb")
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.render.fps = FPS
    bpy.ops.object.armature_add()
    arm = bpy.context.object
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0.0, 0.0, 0.5))
    box = bpy.context.object
    box.vertex_groups.new(name=arm.data.bones[0].name).add(range(8), 1.0, "REPLACE")
    box.modifiers.new("Armature", "ARMATURE").object = arm
    box.parent = arm
    bone = arm.pose.bones[0]                                   # a bone that stands: its own Y is up
    for i in range(FRAMES + 1):
        bone.location = (0.0, lift + 0.05 * max(0.0, math.sin(4 * math.pi * i / FRAMES)), 0.0)
        bone.keyframe_insert("location", frame=1 + i)
    bpy.ops.export_scene.gltf(filepath=path, export_format="GLB")
    return path, {"frames": FRAMES, "fps": FPS, "speed": 1.0}


def lows(entries, floor):
    """The lowest point of each walker over the ground (cm), at 40 instants of the first two seconds."""
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scenes = len(bpy.data.scenes)
    ns["place_walkers"](bpy.context.scene, entries)
    ok(len(bpy.data.scenes) == scenes, "no scene is left behind")
    out = [[] for _ in entries]
    for t in np.linspace(0.0, 2.0, 40):
        ns["set_people_time"](float(t))
        dg = bpy.context.evaluated_depsgraph_get()
        for got, w in zip(out, ns["_STATE"]["walkers"]):
            z = []
            shapes = {b.custom_shape for a in w["arms"] for b in a.pose.bones}
            for o in w["holder"].children_recursive:
                if o.type == "MESH" and o not in shapes:
                    ev = o.evaluated_get(dg)
                    me = ev.to_mesh()
                    z += [(ev.matrix_world @ v.co).z for v in me.vertices]
                    ev.to_mesh_clear()
            got.append((min(z) - floor) * 100.0)
    return [np.array(g) for g in out]


def entry(path, cycle, x, floor):
    return {"name": os.path.basename(path), "glb": path, "cycle": cycle, "path": [[x, 0.0, floor], [x, -1000.0, floor]]}


files = [figure("high", 0.15), figure("right", 0.0), figure("sunk", -0.02)]
for floor in (0.0, 3.0):
    high, high2, right, sunk = lows([entry(*files[0], 0, floor), entry(*files[0], 1, floor), entry(*files[1], 2, floor),
                                     entry(*files[2], 3, floor)], floor)
    ok(abs(high.min()) < 0.2 and high.max() < 5.2, "at %g m, the high one treads on the ground (%.1f to %.1f cm)" % (floor, high.min(), high.max()))
    ok(np.allclose(high, high2, atol=0.01), "and so does a second one of the same file")
    ok(abs(right.min()) < 0.2, "the right one is left as it was (%.1f cm)" % right.min())
    ok(abs(sunk.min() + 2.0) < 0.2, "and so is one a little sunk (%.1f cm)" % sunk.min())

# EEVEE's bounced light: who walks makes no grid of its own round where it starts (a darker rectangle on the floor)
bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
scene.camera = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
scene.collection.objects.link(scene.camera)
ns["place_walkers"](scene, [entry(*files[0], 0, 0.0), entry(*files[1], 9, 0.0)])
bpy.context.view_layer.update()
ok(ns["_bounce_box"](scene) is None, "walkers alone: no grid of bounced light")
bpy.ops.mesh.primitive_cube_add(size=2.0, location=(30.0, 0.0, 1.0))
bpy.context.view_layer.update()
lo, hi = ns["_bounce_box"](scene)
ok(lo.x > 27.0 and hi.x < 33.0, "with a model, the grid is the model's (x %.1f to %.1f)" % (lo.x, hi.x))
ns["_STATE"]["walkers"] = []
ok(ns["_bounce_box"](scene)[0].x < 0.0, "people that do not walk are measured, as the rest of the model")

if len(sys.argv) > 3:
    folder = os.path.abspath(sys.argv[3])
    with open(os.path.join(os.path.dirname(folder), "index.json"), encoding="utf-8") as f:
        index = json.load(f)
    people = index if isinstance(index, list) else next(v for v in index.values() if isinstance(v, list))
    people = [p for p in people if p.get("walk")]
    got = lows([entry(os.path.join(folder, p["id"] + ".glb"), p["walk"]["cycle"], i, 0.0) for i, p in enumerate(people)], 0.0)
    for p, z in zip(people, got):
        ok(-4.0 < z.min() < 0.5 and np.percentile(z, 25) < 0.8, "%s: %.1f to %.1f cm" % (p["id"], z.min(), z.max()))

print("ALL PASS" if not fails else "%d FAILED" % len(fails))
sys.exit(1 if fails else 0)
