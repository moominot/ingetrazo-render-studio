"""blender --enable-event-simulate --no-window-focus --no-window-frame --window-geometry x y w h scene.blend --python cap.py -- <out.json> [seconds]
Blender's own window following a moving camera, and every picture copied to a file another program reads: with the window in
sight, off the screen and hidden (the last two on Windows)."""
import sys, os, json, time, traceback, ctypes; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, gpu
from common import *
A = sys.argv[sys.argv.index("--") + 1:]; OUT = A[0]; SECS = float(A[1]) if len(A) > 1 else 6; P = time.perf_counter
WIN = sys.platform == "win32"
STAGES = ["vista", "fora", "amagada"] if WIN else ["vista"]
res = {"version": bpy.app.version_string}; st = {"phase": "wait", "t0": P(), "i": 0, "stage": -1, "want": 0, "got": 0, "asked": 0.0, "cap": [], "lat": [], "read": [], "last": None, "hashes": 0, "map": None}
def area3d():
    win = bpy.context.window_manager.windows[0]; return win, max(win.screen.areas, key=lambda a: a.width * a.height)
def handle():
    u = ctypes.windll.user32; me = os.getpid(); found = []
    proto = ctypes.WINFUNCTYPE(ctypes.c_bool, ctypes.c_void_p, ctypes.c_void_p)
    def each(h, _l):
        pid = ctypes.c_ulong(); u.GetWindowThreadProcessId(ctypes.c_void_p(h), ctypes.byref(pid)); name = ctypes.create_unicode_buffer(64); u.GetClassNameW(ctypes.c_void_p(h), name, 64)
        if pid.value == me and name.value.startswith("GHOST"): found.append(h)
        return True
    u.EnumWindows(proto(each), None); return found[0] if found else None
def put(stage):
    if not WIN or stage == "vista": return
    u = ctypes.windll.user32; h = ctypes.c_void_p(handle())
    if stage == "fora": u.SetWindowPos(h, None, -20000, -20000, 0, 0, 0x0001 | 0x0004 | 0x0010)      # not resized, not raised, not activated
    if stage == "amagada": u.ShowWindow(h, 0)
def setup():
    win, a = area3d(); a.type = "VIEW_3D"; reg = next(r for r in a.regions if r.type == "WINDOW")
    try:
        with bpy.context.temp_override(window=win, screen=win.screen, area=a, region=reg): bpy.ops.screen.screen_full_area(use_hide_panels=True)
    except Exception as e: res["full"] = repr(e)
def dress():
    win, a = area3d(); sp = a.spaces.active; sp.overlay.show_overlays = False; sp.show_gizmo = False
    for k in ("show_region_header", "show_region_toolbar", "show_region_ui", "show_region_tool_header", "show_region_hud", "show_region_asset_shelf"):
        try: setattr(sp, k, False)
        except Exception: pass
    try: S.eevee.taa_samples = 16
    except Exception: pass
    if hasattr(sp.shading, "use_compositor"): sp.shading.use_compositor = "ALWAYS"
    sp.shading.type = "RENDERED"; r3 = sp.region_3d; r3.view_perspective = "CAMERA"; r3.view_camera_zoom = 29.2893; r3.view_camera_offset = (0, 0)
    reg = next(r for r in a.regions if r.type == "WINDOW"); res["region"] = [reg.width, reg.height]; res["window"] = [win.width, win.height]
    S.render.resolution_x, S.render.resolution_y = reg.width, reg.height
    bpy.types.WindowManager.draw_cursor_add(captured, (), "VIEW_3D", "WINDOW")
def nudge():
    """The region the pointer is on is the one whose cursor is drawn: a pointer of our own, not the user's."""
    win, a = area3d(); st["i"] += 1; win.event_simulate(type="MOUSEMOVE", value="NOTHING", x=a.x + a.width // 2 + st["i"] % 2, y=a.y + a.height // 2)
def captured(*_a):
    try:
        t = P(); reg = bpy.context.region; w, h = reg.width, reg.height
        px = gpu.state.active_framebuffer_get().read_color(reg.x, reg.y, w, h, 4, 0, "UBYTE"); px.dimensions = w * h * 4
        a = np.frombuffer(px, np.uint8).reshape(h, w, 4)
        if st["map"] is None: st["map"] = np.memmap(OUT + ".raw", np.uint8, "w+", shape=(h, w, 4))
        st["map"][:] = a[::-1]; st["read"].append(P() - t); st["shot"] = a
        if st["want"] != st["got"]:
            st["got"] = st["want"]; st["cap"].append(P()); st["lat"].append(P() - st["asked"])
            k = hash(a[h // 2 - 20:h // 2 + 20].tobytes()); st["hashes"] += k != st["last"]; st["last"] = k
    except Exception as e: res["capture_error"] = repr(e); st["got"] = st["want"]
def ask(i):
    st["want"] += 1; st["asked"] = P(); CAM.matrix_world = pose(i); area3d()[1].tag_redraw()
def shot(name):
    a = st.get("shot")
    if a is None: return
    h, w = a.shape[:2]; im = bpy.data.images.new("x", w, h); im.pixels.foreach_set((a.astype(np.float32) / 255).ravel()); im.filepath_raw = OUT + "." + name + ".png"; im.file_format = "PNG"; im.save()
def go(p): st.update(phase=p, t0=P(), cap=[], lat=[], read=[], hashes=0)
def finish(): json.dump(res, open(OUT, "w"), indent=1); print("CAP", json.dumps(res), flush=True); os._exit(0)
def tick():
    try:
        now, ph = P() - st["t0"], st["phase"]
        if ph == "wait":
            if now > 2: setup(); go("dress")
            return 0.1
        if ph == "dress":
            if now > 1: dress(); nudge(); go("warm")
            return 0.1
        if ph == "warm":
            if now > 10: go("next")
            elif st["want"] == st["got"] or P() - st["asked"] > 1: nudge(); ask(st["i"] % 20)
            return 0.01
        if ph == "next":
            st["stage"] += 1
            if st["stage"] >= len(STAGES): finish()
            put(STAGES[st["stage"]]); go("settle"); return 0.3
        if ph == "settle": go("move")
        if ph == "move":
            if now > SECS:
                d = np.diff(st["cap"]); name = STAGES[st["stage"]]
                res[name] = {"fps": round(1 / float(d.mean()), 1), "median_ms": med(list(d)), "p95_ms": round(float(np.percentile(d, 95)) * 1000, 1), "asked_to_file_ms": med(st["lat"]), "read_write_ms": med(st["read"]), "different": st["hashes"], "n": len(d)} if len(d) > 2 else {"captures": len(st["cap"])}
                shot(name + "-movent"); go("rest"); ask(0); return 0.01
            if st["want"] == st["got"] or P() - st["asked"] > 0.5: ask(25 * math.sin(1.2 * P()))
            return 0.0
        if ph == "rest":
            if now > 2: shot(STAGES[st["stage"]] + "-quieta"); go("next")
            return 0.02
    except Exception as e:
        traceback.print_exc(); res["error"] = repr(e); json.dump(res, open(OUT, "w")); os._exit(1)
bpy.app.timers.register(tick, first_interval=0.5, persistent=True)
