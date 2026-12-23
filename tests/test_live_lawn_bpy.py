"""The live view's lawns, with the `bpy` module: grown as loose tufts, made one mesh (in either engine, the generated ground's
too) when it fits in the graphics card, with the same tufts in the same places; every lawn of the scene counts for the memory.
Skipped without `bpy`. argv: [render-studio repo]; INGETRAZO_RENDER_SCENE: IngeTrazo's render_scene.py"""
import os, shutil, sys, tempfile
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


GB = 1024 ** 3
SPECS = {"Lawn": {"type": "grass", "grass_height": 0.10, "grass_density": 200.0}}


def field(name, side):
    me = bpy.data.meshes.new(name)
    me.from_pydata([(0, 0, 0), (side, 0, 0), (side, side, 0), (0, side, 0)], [], [(0, 1, 2, 3)])
    me.uv_layers.new(name="UVMap")
    me.materials.append(bpy.data.materials.get("Lawn") or bpy.data.materials.new("Lawn"))
    if me.materials[0].node_tree is None:
        me.materials[0].use_nodes = True
    ob = bpy.data.objects.new(name, me); scene.collection.objects.link(ob)
    return ob


def fresh():
    global scene
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene


def shown(ob):
    """(the tufts as instances, the vertices of the mesh, its box) as the lawn is drawn now."""
    bpy.context.view_layer.update()
    dg = bpy.context.evaluated_depsgraph_get()
    loose = [i.matrix_world.translation.copy() for i in dg.object_instances if i.is_instance and i.parent and i.parent.original == ob]
    me = ob.evaluated_get(dg).data
    co = np.empty(len(me.vertices) * 3, np.float32); me.vertices.foreach_get("co", co)
    return loose, co.reshape(-1, 3)


free = [100 * GB]
ns["free_gpu_memory"] = lambda: free[0]
fresh()
ob = field("a", 5.0)
n = ns["build_grass"](SPECS, solid=True)
loose, co = shown(ob)
ok(len(loose) > 0.8 * n and len(co) == 4, f"grown as loose tufts ({len(loose)} of about {n})")
face = next(n for n in bpy.data.materials["Lawn"].node_tree.nodes if n.type == "BSDF_PRINCIPLED").inputs
blade = next(n for n in bpy.data.materials["studio lawn Lawn"].node_tree.nodes if n.type == "BSDF_PRINCIPLED").inputs
ok(face["Specular IOR Level"].default_value == 0 and face["Roughness"].default_value == 1, "the face under the blades does not shine")
ok(blade["Specular IOR Level"].default_value > 0.3, "...and the blades keep their shine")
ok(not ns["wears_solid_lawn"](scene), "...so the scene is measured without loading a mesh")
ns["lawn_as"](True)
left, co = shown(ob)
per = 9 * (2 * ns["SOLID_SEGS"] + 1)
ok(ns["wears_solid_lawn"](scene) and not left and len(co) == 4 + per * len(loose), f"one mesh with the same tufts ({(len(co) - 4) / per:.0f})")
middle = co[:-4].reshape(-1, per, 3).mean(1)[:, :2]
apart = np.linalg.norm(middle - np.array([p[:2] for p in loose]), axis=1)      # (instance by instance: the field's own corners come last)
reach = 1.15 * ns["grass_footprint"](200.0, 0.10)
ok(apart.max() < reach, f"...each where it stood ({apart.max() * 100:.1f} cm at most, a tuft reaches {reach * 100:.1f} cm)")
ok(0.08 < co[:, 2].max() < 0.13, f"...and as tall ({co[:, 2].max() * 100:.0f} cm)")
ns["lawn_as"](False)
ok(len(shown(ob)[0]) == len(loose), "and back to loose tufts for the final picture")

patch = field("b", 5.0)                                  # the ground's own patch, grown after the model's
one = n * 9 * (2 * ns["SOLID_SEGS"] - 1) * ns["SOLID_BYTES"]
free[0] = ns["SOLID_SPARE"] + int(1.5 * one)
ns["build_grass"](SPECS, only=[patch], solid=True)
ns["lawn_as"](True)
ok(len(shown(patch)[0]) > 0, "a second lawn that does not fit beside the first stays loose")
fresh()
free[0] = 100 * GB
ns["build_grass"](SPECS, only=[field("a", 5.0)], solid=True); second = field("b", 5.0)
ns["build_grass"](SPECS, only=[second], solid=True)
ns["lawn_as"](True)
ok(not shown(second)[0], "...and is one mesh when there is room for both")
fresh()
ob = field("a", 5.0)
ns["build_grass"](SPECS)
ns["lawn_as"](True)
ok(len(shown(ob)[0]) > 0, "a final render's lawn is always loose tufts")

print("FAILED:", len(fails)) if fails else print("ALL OK")
sys.exit(1 if fails else 0)
