"""The light of a room with EEVEE (studio_scene.bounced_light) in a REAL Blender: with the camera inside, a finer grid measures the
room, the window's pane does not stop the sky's light and everything the measure moved is put back; outdoors there is no such grid.
With «cycles», apart (Blender without a graphics card can crash when it measures the light in many scenes one after another): the sun
goes through the pane.

Run:  python tests/test_room_light_bpy.py <IngeTrazo source> <out dir> [cycles]
(a Python with ``bpy``; EEVEE needs a display)
"""
import os, sys

import bpy
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sky_scene_helper import load_studio                                      # noqa: E402

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CORE, OUT = os.path.abspath(sys.argv[1]), os.path.abspath(sys.argv[2])
ns = load_studio(REPO, os.path.join(CORE, "resources", "blender", "render_scene.py"), OUT)
ns["ROOM_LOOKS"] = 256                                                         # (enough here; more run out of memory without a graphics card)
fails = []
#: x0, y0, z0, x1, y1, z1: a room of 4 x 4 x 2.6 m with a window of 2 x 1.4 m to the south.
WALLS = [(-.2, -.2, -.2, 4.2, 4.2, 0), (-.2, -.2, 2.6, 4.2, 4.2, 2.8), (-.2, 4, 0, 4.2, 4.2, 2.6), (-.2, 0, 0, 0, 4, 2.6), (4, 0, 0, 4.2, 4, 2.6),
         (-.2, -.2, 0, 1, 0, 2.6), (3, -.2, 0, 4.2, 0, 2.6), (1, -.2, 0, 3, 0, .8), (1, -.2, 2.2, 3, 0, 2.6)]
PANE = [(1, -.11, .8, 3, -.1, 2.2)]


def ok(c, what):
    print(("PASS " if c else "FAIL ") + what, flush=True)
    if not c:
        fails.append(what)


def model(pane):
    """The room as one object of two materials, as a group of the drawing arrives."""
    path = os.path.join(OUT, f"room{pane:d}.glb")
    bpy.ops.wm.read_factory_settings(use_empty=True)
    points, faces, which = [], [], []
    for n, boxes in enumerate((WALLS, PANE if pane else [])):
        for b in boxes:
            k = len(points)
            points += [(b[3 * (i & 1)], b[1 + 3 * (i >> 1 & 1)], b[2 + 3 * (i >> 2)]) for i in range(8)]
            faces += [[k + i for i in f] for f in ((0, 2, 3, 1), (4, 5, 7, 6), (0, 1, 5, 4), (2, 6, 7, 3), (0, 4, 6, 2), (1, 3, 7, 5))]
            which += [n] * 6
    mesh = bpy.data.meshes.new("Room")
    mesh.from_pydata(points, [], faces)
    for name, finish in (("Plaster", "matte"), ("Pane", "glass")):
        mat = bpy.data.materials.new(name)
        mat["ingetrazo_finish"] = finish
        mesh.materials.append(mat)
    mesh.polygons.foreach_set("material_index", which)
    bpy.context.scene.collection.objects.link(bpy.data.objects.new("Room", mesh))
    bpy.ops.export_scene.gltf(filepath=path, export_format="GLB", export_extras=True)
    return path


def scene_of(eye, target, pane=True, engine="eevee", sun=(0.2, 0.8, 0.5)):
    job = dict(ambience="day", camera=dict(eye=eye, target=target, up=[0, 0, 1], far=1000.0, near=0.05, fov_deg=60.0, half_height=2.0, perspective=True),
               engine=engine, exposure=0.0, glb=model(pane), ground=dict(color=[.4, .4, .4], size=4000.0, z=-0.2), width=96, height=60, lights=[],
               output=os.path.join(OUT, "room.png"), panorama=None, samples=8, sun=list(sun), sun_strength=4.0,
               studio=dict(auto_exposure=False, clouds=0.0, lights=[], style={}, materials={"Pane": {"type": "glass"}}))
    return ns["build"](job)[0]


def level(scene):
    """How light the picture is (linear), away from the window."""
    r = scene.render
    r.image_settings.file_format, r.filepath = "OPEN_EXR", os.path.join(OUT, "room.exr")
    bpy.ops.render.render(write_still=True)
    img = bpy.data.images.load(r.filepath)
    a = np.array(img.pixels[:], np.float32).reshape(img.size[1], img.size[0], 4)[..., :3]
    bpy.data.images.remove(img)
    return float(np.median(a))


INSIDE = ([0.6, 0.6, 1.5], [3.5, 3.8, 1.2])
if len(sys.argv) > 3:
    # Cycles: the sun that comes in by the window (from the south) lights the floor with the pane as without it.
    SUNNY = dict(engine="cycles", sun=(0.0, -0.6, 0.8))
    through, clear = level(scene_of([2.0, 1.0, 2.4], [2.0, 1.01, 0.0], **SUNNY)), level(scene_of([2.0, 1.0, 2.4], [2.0, 1.01, 0.0], pane=False, **SUNNY))
    ok(0.6 < through / clear < 1.2, f"Cycles: the sun goes through the pane ({through:.4f}, {clear:.4f})")
    os._exit(1 if fails else 0)
scene = scene_of([9.0, -9.0, 2.0], [2.0, 2.0, 1.2])
ok(ns["ROOM_NAME"] not in [o.name for o in scene.objects] and scene.eevee.fast_gi_distance == 0.0, "outdoors: the model's grid alone")

scene = scene_of(*INSIDE)
names = [o.name for o in scene.objects if o.type == "LIGHT_PROBE"]
ok(ns["ROOM_NAME"] in names and ns["BOUNCE_NAME"] in names, f"inside: a grid for the room in the model's ({names})")
probe = scene.objects[ns["ROOM_NAME"]]
lo, hi = probe.location - probe.scale, probe.location + probe.scale
ok(all(-1.0 < v <= 0.0 for v in lo) and all(m <= v < m + 1.0 for v, m in zip(hi, (4, 4, 2.6))), f"...of the room's size ({lo[:]}, {hi[:]})")
room = next(o for o in scene.objects if o.type == "MESH" and any(s.material and s.material.name == "Pane" for s in o.material_slots))
ok(not any(m.name.startswith("Render Studio open") for m in room.modifiers) and "Render Studio open window" not in bpy.data.materials,
   "the pane is back in the window")
ok(scene.eevee.fast_gi_distance == ns["ROOM_RAYS"], "the picture's own rays look near only")
with_pane = level(scene)
probe.data.intensity = 0.0
unlit = level(scene)
ok(with_pane > 3 * max(unlit, 1e-6), f"the grid lights the room ({unlit:.4f} without it, {with_pane:.4f})")
open_window = level(scene_of(*INSIDE, pane=False))
ok(0.8 < with_pane / open_window < 1.25, f"as light with the pane as without ({with_pane:.4f}, {open_window:.4f})")

print(f"{len(fails)} failure(s)", flush=True)
os._exit(1 if fails else 0)
