"""The video opened in Blender, with the `bpy` module: the saved .blend, read again with nothing of ours loaded, has at every frame the
camera, the sun, the sky, the clouds, the water, the people and the exposure that Render Studio's own video has, and Blender's Render Animation
makes the video.
Skipped without `bpy`. argv: [render-studio repo] [cycles|eevee] [night: the sun sets and it ends in the night]; INGETRAZO_RENDER_SCENE: IngeTrazo's render_scene.py"""
import json, math, os, shutil, sys, tempfile
try:
    import bpy
except ImportError:
    print("SKIP bpy is not installed"); sys.exit(0)
import numpy as np
REPO = os.path.abspath(sys.argv[1]) if len(sys.argv) > 1 else os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ENGINE = sys.argv[2] if len(sys.argv) > 2 else "cycles"
NIGHT = "night" in sys.argv[3:]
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

# -- a house, a pool, a face-me figure; and, apart, somebody who walks (a post that nods, with a skeleton) ----
def material(name):
    m = bpy.data.materials.new(name); m.use_nodes = True
    return m
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.mesh.primitive_cube_add(size=3, location=(0, 0, 1.5)); bpy.context.object.data.materials.append(material("Wall"))
bpy.ops.mesh.primitive_plane_add(size=6, location=(0, -6, 0.05)); bpy.context.object.data.materials.append(material("Pool"))
bpy.ops.mesh.primitive_plane_add(size=2, location=(4, -2, 1), rotation=(math.pi / 2, 0, 0))
bpy.context.object.data.materials.append(material("Figure")); bpy.context.object["ingetrazo_faceme"] = [4.0, -2.0, 0.0, -math.pi / 2]
bpy.ops.export_scene.gltf(filepath=os.path.join(work, "model.glb"), export_extras=True)

bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.context.scene.render.fps = 30
bpy.ops.object.armature_add(location=(0, 0, 0)); arm = bpy.context.object
bpy.ops.mesh.primitive_cube_add(size=0.6, location=(0, 0, 0.6)); body = bpy.context.object
body.data.materials.append(material("Coat"))
body.vertex_groups.new(name="Bone").add(range(8), 1.0, "REPLACE")
body.modifiers.new("arm", "ARMATURE").object = arm; body.parent = arm
bone = arm.pose.bones[0]; bone.rotation_mode = "QUATERNION"
for f, a in ((1, 0.0), (16, 0.8), (31, 0.0)):
    bone.rotation_quaternion = (math.cos(a / 2), math.sin(a / 2), 0, 0)
    bone.keyframe_insert("rotation_quaternion", frame=f)
bpy.context.scene.frame_start, bpy.context.scene.frame_end = 1, 31
bpy.ops.export_scene.gltf(filepath=os.path.join(work, "walker.glb"))

W, H, FPS, N = 96, 54, 24, 25
def toward(el, az):
    e, a = math.radians(el), math.radians(az)
    return [math.cos(e) * math.sin(a), math.cos(e) * math.cos(a), math.sin(e)]
def camera(u):                                              # round the house, past due south, closer and wider
    a = math.radians(-150 + 120 * u)
    return {"eye": [14 * math.cos(a), 14 * math.sin(a), 3 + u], "target": [0, 0, 1.5], "up": [0, 0, 1], "fov_deg": 45.0 + 10 * u,
            "perspective": True, "near": 0.1, "far": 5000.0, "frame_shift": [0.0, 0.1 * u]}
def frame(i):
    u = max(0.0, min(1.0, (i - 6) / 12))                    # still, a glide, still
    day = lambda v: toward(50 - (75 if NIGHT else 38) * v, 120 + 110 * v)      # (past due south)
    k = min(1, int(u * 2)); f = u * 2 - k
    return {"camera": camera(u), "sun": {"toward": day(u), "metered": [[s, day(j / 2)] for s, j in ((1 - f, k), (f, k + 1)) if s > 1e-6]},
            "people_time": i / FPS, "water_time": i / FPS, "cloud_drift": [0.05 * i / FPS, 0.01 * i / FPS, 0.02 * i / FPS]}
frames = [frame(i) for i in range(N)]

def job():
    from render_studio import presets
    block, ambience = presets.studio("clear")
    block["clouds"], block["dof"], block["bloom"], block["highlights"] = 0.4, 0.5, 0.2, 0.5
    if NIGHT:
        from render_studio.panel import NIGHT_KEYS
        block["night_look"] = {k: v for k, v in presets.studio("night")[0].items() if k in NIGHT_KEYS}
    block["materials"] = {"Pool": {"type": "water", "bump": 0.3, "waves": 0.5}}
    block["skyline"], block["landscapes"] = {"type": "mountains_real", "height": 8.0}, os.path.join(REPO, "render_studio", "landscapes")
    block["walkers"] = [{"glb": os.path.join(work, "walker.glb"), "name": "Post", "start": 0.0, "path": [[-6, -9, 0], [6, -9, 0]],
                         "cycle": {"frames": 30, "fps": 30, "speed": 1.2}}]
    return {"glb": os.path.join(work, "model.glb"), "output": os.path.join(work, "out.png"), "engine": ENGINE, "samples": 8,
            "width": W, "height": H, "ambience": ambience, "sun": frames[0]["sun"]["toward"], "sun_strength": 4.0, "lights": [],
            "ground": {"z": 0.0, "size": 400.0, "color": [0.4, 0.4, 0.4]}, "studio": block, "camera": camera(0.0),
            "expert": True, "blend": os.path.join(work, "scene.blend"),
            "video": {"fps": FPS, "output": os.path.join(work, "film.mp4"), "frames": frames, "markers": [[0, "One"], [18, "Two"]]}}

def picture(scene, name):
    r = scene.render
    if hasattr(r.image_settings, "media_type"): r.image_settings.media_type = "IMAGE"
    r.image_settings.file_format = "PNG"
    r.filepath = os.path.join(work, name + ".png")
    bpy.ops.render.render(write_still=True)
    from PIL import Image
    return np.asarray(Image.open(r.filepath).convert("RGB"), dtype=np.float64) / 255.0
def state(scene):
    """What Blender itself works out for this frame."""
    dg = bpy.context.evaluated_depsgraph_get()
    out = {}
    for ob in [*(o for o in dg.objects if o.type != "ARMATURE"), *(o.evaluated_get(dg) for o in bpy.data.objects if o.type == "ARMATURE")]:
        if ob.type in ("CAMERA", "LIGHT", "ARMATURE", "EMPTY") or ob.get("ingetrazo_faceme") is not None:
            out[ob.name] = np.array(ob.matrix_world).ravel()
        if ob.type == "ARMATURE":
            out["pose"] = np.array(ob.pose.bones[0].matrix).ravel()
    cam = scene.camera.data
    out["lens"] = np.array([cam.lens, cam.shift_y, cam.dof.focus_distance, cam.dof.aperture_fstop])
    out["sun"] = np.array([bpy.data.objects["IngeTrazo sun"].data.energy, *bpy.data.objects["IngeTrazo sun"].data.color])
    out["exposure"] = np.array([scene.view_settings.exposure])
    out["white balance"] = np.array([scene.view_settings.white_balance_temperature])
    moon = bpy.data.objects.get("IngeTrazo moon")
    if moon is not None:
        out["moon"] = np.array([moon.data.energy, moon.hide_render, bpy.data.objects["IngeTrazo sun"].hide_render])
    trees = {"world": scene.world.node_tree, "comp": ns["compositor_of"](scene), **{m.name: m.node_tree for m in bpy.data.materials if m.node_tree}}
    for name, tree in trees.items():
        for n in tree.nodes:
            if n.type == "TEX_SKY":
                out[name, n.name] = np.array([n.sun_elevation, math.sin(n.sun_rotation), math.cos(n.sun_rotation)])
            for i, s in enumerate(n.inputs):
                if not s.is_linked and s.type in ("VALUE", "RGBA", "VECTOR"):
                    out[name, n.name, i] = np.array(s.default_value).ravel()
    return out

LOOK = (0, 9, 11, 12, 14, 24)
# -- as Render Studio's own video has each frame --------------------------------------------------
def serve_frames():
    j = job()
    scene, figures = ns["build"](j)
    want, shots = {}, {}
    for i, f in enumerate(frames):
        ns["move_sun"](scene, f["sun"])
        ns["set_view"](scene, f["camera"], W, H)
        ns["set_dof"](scene, f["camera"], ns["_DOF"]["amount"], ns["_DOF"]["focus"], ns["_DOF"]["fstop"])
        ns["core"]["face_figures"](figures, f["camera"])
        ns["set_people_time"](f["people_time"]); ns["set_water_time"](f["water_time"]); ns["move_clouds"](scene, f["cloud_drift"])
        if i in LOOK:
            ns["fit_vignette"](scene)
            bpy.context.view_layer.update()
            want[i] = state(scene)
            ns["core"]["set_samples"](scene, 8)
            shots[i] = picture(scene, f"serve{i}")
    return want, shots
want, shots = serve_frames()

# -- the .blend --------------------------------------------------------------------------------------
# (as in a Blender that translates the names of what is new; the `bpy` module has no translations to see it with)
view = bpy.context.preferences.view
view.use_translate_new_dataname = True
with ns["english_names"]():
    ok(not view.use_translate_new_dataname, "while it is made, the names are the English ones")
    scene, _figures = ns["build"](job())
    ns["expert_open"](scene, job())
ok(view.use_translate_new_dataname, "the preference is left as it was")
bpy.ops.wm.open_mainfile(filepath=os.path.join(work, "scene.blend"))
scene = bpy.context.scene
ok((scene.frame_start, scene.frame_end, scene.render.fps) == (1, N, FPS), f"the timeline is the video's ({scene.frame_start}–{scene.frame_end}, {scene.render.fps})")
ok([(m.frame, m.name) for m in sorted(scene.timeline_markers, key=lambda m: m.frame)] == [(1, "One"), (19, "Two")], "with a mark at each scene")
ok(scene.render.filepath.endswith("film.mp4") and scene.render.image_settings.file_format == "FFMPEG", "ready to make an MP4 in its place")
ok(not bpy.data.texts and not bpy.app.handlers.frame_change_pre, "no script of ours in it: only keyframes")
for i in LOOK:
    scene.frame_set(i + 1)
    got = state(scene)
    off = {k: float(np.abs(got[k] - v).max()) if k in got else 9e9 for k, v in want[i].items()}
    bad = {k: round(d, 5) for k, d in off.items() if d > 2e-3 * max(1.0, float(np.abs(want[i][k]).max()))}
    ok(not bad, f"frame {i + 1}: {len(off)} things as in the video ({dict(list(bad.items())[:6])})")
path = scene.render.filepath
for i in LOOK:
    scene.frame_set(i + 1)
    a = picture(scene, f"blend{i}")
    ok(np.abs(a - shots[i]).mean() < 0.012, f"frame {i + 1}: the same picture ({np.abs(a - shots[i]).mean():.4f}; the first and the last differ {np.abs(shots[0] - shots[24]).mean():.3f})")
arms = [o for o in bpy.data.objects if o.type == "ARMATURE"]
def body(i):
    scene.frame_set(i)
    dg = bpy.context.evaluated_depsgraph_get()
    ob = next(o for o in bpy.data.objects if any(m.type == "ARMATURE" for m in o.modifiers))
    return np.array([v.co[:] for v in ob.evaluated_get(dg).data.vertices])
ok(arms and all(a.hide_get() for a in arms) and not any(a.hide_viewport for a in arms), "the skeletons are out of sight")
ok(np.abs(body(1) - body(8)).max() > 0.05, f"and the people still move ({np.abs(body(1) - body(8)).max():.2f} m)")
curves = sum(len(ns["_curves_of"](b)) for col in (bpy.data.objects, bpy.data.cameras, bpy.data.lights) for b in col if b.animation_data and b.animation_data.action)
cam = scene.camera
ends = [k.co[0] for k in ns["_curves_of"](cam)[0].keyframe_points]
ok(len(ends) < N and ends[0] == 1 and ends[-1] == N, f"a pause has only its ends as keyframes ({len(ends)} of {N})")

scene.frame_end = 4
if hasattr(scene.render.image_settings, "media_type"): scene.render.image_settings.media_type = "VIDEO"
scene.render.image_settings.file_format = "FFMPEG"; scene.render.filepath = path
bpy.ops.render.render(animation=True)
ok(os.path.isfile(os.path.join(work, "film.mp4")), "Render Animation writes the video with its name")
print("work", work)
print("FAILED" if fails else "ALL PASSED", len(fails))
sys.exit(1 if fails else 0)
