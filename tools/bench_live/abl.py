"""blender -b scene.blend --python abl.py -- <out.json> [width]: what an EEVEE frame of a moving camera costs, taking one thing out at a time"""
import sys, os, json, time; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, gpu
from common import *
A = sys.argv[sys.argv.index("--") + 1:]; OUT = A[0]; W = int(A[1]) if len(A) > 1 else 960; H = W * 9 // 16; P = time.perf_counter
gpu.init(); res = {"w": W, "card": gpu.platform.renderer_get(), "backend": gpu.platform.backend_type_get()}
sp, rg = next((a.spaces.active, r) for sc in bpy.data.screens for a in sc.areas if a.type == "VIEW_3D" for r in a.regions if r.type == "WINDOW")
sp.shading.type = "RENDERED"; sp.shading.use_compositor = "ALWAYS"; sp.overlay.show_overlays = False
L = bpy.context.view_layer; E = S.eevee; E.taa_samples = 1
off = gpu.types.GPUOffScreen(W, H, format="RGBA8")
def frame(i, n=1):
    CAM.matrix_world = pose(i); L.update(); dg = bpy.context.evaluated_depsgraph_get(); t = P()
    off.draw_view3d(S, L, sp, rg, CAM.matrix_world.inverted(), CAM.calc_matrix_camera(dg, x=W, y=H), do_color_management=True, draw_background=True)
    t1 = P(); px = off.texture_color.read(); return px, t1 - t, P() - t1
def measure(name, shot=False):
    try:
        for i in range(4): frame(i)
        v = [frame(i) for i in range(4, 16)]
        res[name] = {"draw": med([a[1] for a in v]), "read": med([a[2] for a in v]), "total": med([a[1] + a[2] for a in v])}
        if shot:
            px = v[-1][0]; px.dimensions = W * H * 4; a = np.frombuffer(px, np.uint8).reshape(H, W, 4).astype(np.float32) / 255
            im = bpy.data.images.new("x", W, H); im.pixels.foreach_set(a.ravel()); im.filepath_raw = OUT + "." + name + ".png"; im.file_format = "PNG"; im.save()
    except Exception as e: res[name] = repr(e)
    print("ABL", name, res[name], flush=True)
dg = bpy.context.evaluated_depsgraph_get(); res["tris"] = {}
for ob in S.objects:
    if ob.type == "MESH" and not ob.hide_viewport:
        me = ob.evaluated_get(dg).data; me.calc_loop_triangles(); res["tris"][ob.name[:40]] = len(me.loop_triangles)
res["tris"] = dict(sorted(res["tris"].items(), key=lambda k: -k[1])[:8]); res["objects"] = len(S.objects); res["instances"] = sum(1 for i in dg.object_instances)
res["lights"] = [(o.name, o.data.type) for o in S.objects if o.type in ("LIGHT", "LIGHT_PROBE")][:12]
res["eevee"] = {k: str(getattr(E, k)) for k in dir(E) if k.startswith(("use_", "shadow_", "taa_", "fast_gi", "ray", "gtao", "volumetric_")) and not callable(getattr(E, k))}
measure("tot", True)
grass = [o for o in S.objects if any(m.type == "NODES" for m in o.modifiers) or "grass" in o.name.lower() or "lawn" in o.name.lower()]
res["grass"] = [o.name for o in grass]
def without(name, do, undo): do(); measure("sense_" + name, True); undo()
mods = [(m, m.show_viewport) for o in grass for m in o.modifiers]
without("gespa", lambda: [setattr(m, "show_viewport", False) for m, _ in mods], lambda: [setattr(m, "show_viewport", v) for m, v in mods])
def attr(o, k, v, name=None):
    if hasattr(o, k):
        old = getattr(o, k); without(name or k, lambda: setattr(o, k, v), lambda: setattr(o, k, old))
attr(E, "use_shadows", False); attr(E, "use_raytracing", False); attr(E, "shadow_resolution_scale", 0.25); attr(E, "shadow_pool_size", "512")
attr(sp.shading, "use_compositor", "DISABLED")
probes = [o for o in S.objects if o.type == "LIGHT_PROBE"]
if probes: without("sonda", lambda: [setattr(o, "hide_viewport", True) for o in probes], lambda: [setattr(o, "hide_viewport", False) for o in probes])
w = S.world; without("cel", lambda: setattr(S, "world", None), lambda: setattr(S, "world", w))
sun = [o for o in S.objects if o.type == "LIGHT"]
without("llums", lambda: [setattr(o, "hide_viewport", True) for o in sun], lambda: [setattr(o, "hide_viewport", False) for o in sun])
def bare():
    [setattr(m, "show_viewport", False) for m, _ in mods]; E.use_shadows = False; E.use_raytracing = False
bare(); measure("sense_gespa_ombres_raigs", True)
plain = bpy.data.materials.new("p"); L.material_override = plain; measure("i_un_sol_material"); L.material_override = None
sp.shading.type = "SOLID"; sp.shading.color_type = "TEXTURE"; measure("workbench", True)
json.dump(res, open(OUT, "w"), indent=1); print("ABL DONE", flush=True); os._exit(0)
