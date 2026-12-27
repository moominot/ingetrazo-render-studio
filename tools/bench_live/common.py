import bpy, math
from mathutils import Matrix, Vector
S = bpy.context.scene; T = Vector(S["rs_target"]); CAM = S.camera; M0 = CAM.matrix_world.copy()
def pose(i, step=0.01): return Matrix.Translation(T) @ Matrix.Rotation(i * step, 4, "Z") @ Matrix.Translation(-T) @ M0
def med(v): v = sorted(v); return round(v[len(v) // 2] * 1000, 1)
def cycles_gpu():
    p = bpy.context.preferences.addons["cycles"].preferences
    for kind in ("OPTIX", "CUDA"):
        try:
            p.compute_device_type = kind; p.get_devices()
            on = [d for d in p.devices if d.type == kind]
            for d in p.devices: d.use = d in on
            if on: S.cycles.device = "GPU"; return kind
        except Exception: pass
    return "CPU"
