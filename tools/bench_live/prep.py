"""blender -b --factory-startup --python prep.py -- <job.json> <src folder> <out.blend> [cycles]: builds the live scene and saves it"""
import sys, os, json, bpy
JOB, SRC, OUT = sys.argv[sys.argv.index("--") + 1:][:3]; ENG = "cycles" if "cycles" in sys.argv else "eevee"
script = os.path.join(SRC, "studio_scene.py"); code = open(script, encoding="utf-8").read().rstrip(); code = code[:code.rindex("main()")]
sys.argv = [script, "--", JOB]; g = {"__name__": "__main__", "__file__": script}; exec(compile(code, script, "exec"), g)
job = json.load(open(JOB, encoding="utf-8")); job.setdefault("studio", {})["live"] = True; job["engine"] = ENG
scene, fig = g["build"](job); g["set_view"](scene, job["camera"], 960, 540)
if ENG == "eevee": g["fine_eevee"](scene, False)
scene["rs_target"] = job["camera"]["target"]
for ob in scene.objects:
    if ob.hide_viewport != ob.hide_render: ob.hide_viewport = ob.hide_render
bpy.ops.wm.save_as_mainfile(filepath=OUT); print("SAVED", OUT, flush=True); os._exit(0)
