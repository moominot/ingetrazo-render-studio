"""blender scene.blend --window-geometry x y w h --python gui.py -- <out.json> <eevee|cycles>: Blender's own window following a camera that moves"""
import sys, os, json, time, traceback; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, gpu
from common import *
OUT, ENG = sys.argv[sys.argv.index("--") + 1:][:2]; P = time.perf_counter
res = {"engine": ENG}; st = {"phase": 0, "t0": P(), "i": 0, "new": [], "draws": 0, "last": None}
def area3d():
    win = bpy.context.window_manager.windows[0]; return win, max(win.screen.areas, key=lambda a: a.width * a.height)
def setup():
    win, a = area3d(); a.type = "VIEW_3D"; reg = next(r for r in a.regions if r.type == "WINDOW")
    try:
        with bpy.context.temp_override(window=win, screen=win.screen, area=a, region=reg): bpy.ops.screen.screen_full_area(use_hide_panels=True)
    except Exception as e: res["full"] = repr(e)
def dress():
    win, a = area3d(); sp = a.spaces.active; sp.overlay.show_overlays = False; sp.show_gizmo = False; sp.lens = CAM.data.lens
    if ENG == "cycles":
        res["device"] = cycles_gpu(); S.render.engine = "CYCLES"; S.cycles.preview_samples = 32; S.cycles.use_preview_denoising = True
        for k, v in (("preview_denoiser", "OPTIX"), ("preview_denoising_start_sample", 1), ("preview_denoising_use_gpu", True)):
            try: setattr(S.cycles, k, v)
            except Exception: pass
    else: S.eevee.taa_samples = 16
    sp.shading.use_compositor = "ALWAYS"; sp.shading.type = "RENDERED"; reg = next(r for r in a.regions if r.type == "WINDOW"); res["window"] = [reg.width, reg.height]
def drawn():
    st["draws"] += 1; r = bpy.context.region
    try:
        px = gpu.state.active_framebuffer_get().read_color(r.width // 2 - 128, r.height // 2 - 32, 256, 64, 4, 0, "UBYTE"); px.dimensions = 256 * 64 * 4
        h = hash(np.frombuffer(px, np.uint8).tobytes())
    except Exception as e: res["read"] = repr(e); h = P()
    if h != st["last"]: st["last"] = h; st["new"].append(P())
def go(p): st.update(phase=p, t0=P(), new=[], draws=0)
def tick():
    try:
        now = P() - st["t0"]; ph = st["phase"]
        if ph == 0:
            if now > 2: setup(); go(1)
            return 0.1
        if ph == 1:
            if now > 1: dress(); bpy.types.SpaceView3D.draw_handler_add(drawn, (), "WINDOW", "POST_PIXEL"); go(2)
            return 0.1
        if ph == 2 and now > 12: go(3)            # shaders and scene loaded meanwhile
        if ph == 3 and now > 6:
            d = np.diff(st["new"]); res["moving"] = {"fps_new_pictures": round(1 / float(d.mean()), 1), "median_ms": med(list(d)), "p95_ms": round(float(np.percentile(d, 95)) * 1000, 1), "n": len(d), "redraws": st["draws"]} if len(d) else st["draws"]
            go(4); return 0.01
        if ph in (2, 3):
            st["i"] += 1; a = area3d()[1]; r3 = a.spaces.active.region_3d; r3.view_perspective = "PERSP"; r3.view_matrix = pose(0.25 * 100 * math.sin(1.2 * P())).inverted(); a.tag_redraw(); return 0.004
        if now > 5:
            res["settles_ms"] = round((st["new"][-1] - st["t0"]) * 1000) if st["new"] else None
            json.dump(res, open(OUT, "w"), indent=1); print("GUI", json.dumps(res), flush=True); os._exit(0)
        return 0.05
    except Exception as e:
        traceback.print_exc(); res["error"] = repr(e); json.dump(res, open(OUT, "w")); os._exit(1)
bpy.app.timers.register(tick, first_interval=0.5)
