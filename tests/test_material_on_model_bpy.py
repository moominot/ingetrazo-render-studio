"""One material with a picture on the whole model, with the `bpy` module: the faces that were not made for the picture get the
coordinates IngeTrazo would give them, the ones that wear it keep theirs, and it has its settings without a generated ground.
Skipped without `bpy`. argv: <ingetrazo-src> [render-studio repo]"""
import math, os, shutil, sys, tempfile
try:
    import bpy
except ImportError:
    print("SKIP bpy is not installed"); sys.exit(0)
from mathutils import Euler, Matrix, Vector
SRC = os.path.abspath(sys.argv[1])
REPO = os.path.abspath(sys.argv[2]) if len(sys.argv) > 2 else os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, SRC)
from PySide6.QtGui import QColor, QImage, QVector3D
from core.texture import planar_uv
work = tempfile.mkdtemp()
shutil.copyfile(os.path.join(SRC, "resources", "blender", "render_scene.py"), os.path.join(work, "render_scene.py"))
script = os.path.join(work, "studio_scene.py")
shutil.copyfile(os.path.join(REPO, "render_studio", "blender", "studio_scene.py"), script)
ns = {"__name__": "studio_scene_lib", "__file__": script}
exec(compile(open(script, encoding="utf-8").read().rstrip().rsplit("\nmain()", 1)[0] + "\n", script, "exec"), ns)

fails = []
def ok(c, w):
    print(("PASS " if c else "FAIL ") + w, flush=True)
    if not c: fails.append(w)

picture = os.path.join(work, "p.png")
im = QImage(4, 4, QImage.Format_RGB32); im.fill(QColor("#c08040")); im.save(picture)
bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene

def obj(name, mats, uv=False, **k):
    bpy.ops.mesh.primitive_cylinder_add(vertices=7, radius=1.3, depth=2.0) if k.get("round") else bpy.ops.mesh.primitive_cube_add(size=2)
    ob = bpy.context.object; ob.name = name
    me = ob.data
    while me.uv_layers: me.uv_layers.remove(me.uv_layers[0])
    if uv:
        layer = me.uv_layers.new(name="UVMap")
        for i, d in enumerate(layer.data): d.uv = (i * 0.01, 7.0)
    for m in mats: me.materials.append(m)
    ob.matrix_world = Matrix.LocRotScale(Vector(k.get("at", (0, 0, 0))), Euler(k.get("turn", (0, 0, 0))), Vector(k.get("scale", (1, 1, 1))))
    return ob

def like_ingetrazo(ob, tile):
    me, w = ob.data, ob.matrix_world
    turn = w.to_3x3().inverted().transposed()
    worst = 0.0
    for p in me.polygons:
        n = (turn @ p.normal).normalized()
        want = planar_uv(QVector3D(*n), [QVector3D(*(w @ me.vertices[v].co)) for v in p.vertices], *tile)
        for i, uv in zip(p.loop_indices, want):
            got = me.uv_layers.active.data[i].uv
            worst = max(worst, abs(got[0] - uv[0]), abs(got[1] - uv[1]))
    return worst

plain = bpy.data.materials.new("Plain"); plain.use_nodes = True
glass = bpy.data.materials.new("Glass"); glass.use_nodes = True; glass["ingetrazo_finish"] = "glass"
bare = obj("bare", [plain])
turned = obj("turned", [plain], round=True, at=(4, -2, 1), turn=(0.3, 0.5, 0.9), scale=(1.5, 0.7, 2.0))
none = obj("none", [], at=(0, 5, 0))
mixed = obj("mixed", [plain, glass], uv=True)
mixed.data.polygons[2].material_index = 1
bpy.context.view_layer.update()
tile = [0.8, 0.4, 30.0]
style = {"mode": "model", "material": "Mares", "texture": picture, "tile": tile, "model_color": [1, 1, 1]}
st = {"materials": {"Mares": {"type": "generic", "roughness": 0.23}}}
n = ns["_one_material"](scene, style, st, keep_glass=True)
ok(n == 4, "every object wears it")
for ob in (bare, turned, none):
    ok(like_ingetrazo(ob, tile) < 1e-3, f"«{ob.name}»: the picture lies as IngeTrazo lays it")
me = mixed.data
ok(all(abs(me.uv_layers.active.data[i].uv[1] - 7.0) < 1e-6 for i in me.polygons[2].loop_indices) and me.materials[1] is glass, "the glass that stays keeps its own coordinates")
ok(all(abs(me.uv_layers.active.data[i].uv[1] - 7.0) > 1e-3 for i in me.polygons[0].loop_indices), "…and the rest of that object gets the picture's")
mat = bpy.data.materials["Mares"]
bsdf = next(x for x in mat.node_tree.nodes if x.type == "BSDF_PRINCIPLED")
ok(abs(bsdf.inputs["Roughness"].default_value - 0.23) < 1e-4, "with no generated ground it has its own settings too")

worn = obj("worn", [mat], uv=True)
bpy.context.view_layer.update()
ns["_one_material"](scene, style, st)
ok(all(abs(d.uv[1] - 7.0) < 1e-6 for d in worn.data.uv_layers.active.data), "faces already painted with it keep their place in the picture")
print("FAILED" if fails else "ALL OK"); sys.exit(1 if fails else 0)
