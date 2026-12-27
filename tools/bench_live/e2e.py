"""python e2e.py <ingetrazo src> <render-studio repo> <copy.igz> <view> <out.json> [secs] [blender | bpy]
The live view as the program runs it (its panel, its session, Blender), while the camera orbits 60 times a second. Off screen."""
import sys, os, json, time, tempfile, copy
SRC, REPO, IGZ, VIEW, OUT = sys.argv[1:6]
SECS = float(sys.argv[6]) if len(sys.argv) > 6 else 6
HOW = sys.argv[7] if len(sys.argv) > 7 else "blender"
tmp = tempfile.mkdtemp(prefix="rs-e2e-")
for k in ("APPDATA", "LOCALAPPDATA", "RENDER_STUDIO_HOME", "ASSET_MANAGER_HOME", "XDG_CACHE_HOME"):
    os.makedirs(os.path.join(tmp, k)); os.environ[k] = os.path.join(tmp, k)
os.environ["QT_QPA_PLATFORM"] = "offscreen"
sys.path[:0] = [SRC, REPO, os.path.join(REPO, "tests")]
from pathlib import Path
from PySide6.QtWidgets import QApplication
from PySide6.QtCore import QCoreApplication, QSettings, QTimer
QSettings.setDefaultFormat(QSettings.IniFormat); QSettings.setPath(QSettings.IniFormat, QSettings.UserScope, tmp)
QCoreApplication.setOrganizationName("rs_e2e"); QCoreApplication.setApplicationName("rs_e2e")
qa = QApplication([])
from core import render_blender as rb
rb.work_base = lambda: Path(tmp) / "cache" / "render"         # (never the program's own folder of the live view)
from core.scene import Scene
from core.camera import OrbitCamera
from formats.igz import load_into
import reference_cases as RC
sc = Scene(); load_into(sc, Path(IGZ))
class App(RC.App):
    def __init__(self):
        self.scene = sc; self.viewport = RC._Viewport(sc, OrbitCamera()); self.data = copy.deepcopy(sc.plugin_data.get("render_studio") or {})
A = App(); cam = A.viewport.camera
view = next((v for v in sc.saved_views if v.name == VIEW), None)
print("views", [v.name for v in sc.saved_views], flush=True)
if view is not None: view.apply(sc, cam)
from render_studio import panel as P, settings_store
from render_studio.live import LiveSession
panel = P.StudioPanel(A)
look = os.environ.get("LOOK", "clear")
panel.apply_settings(settings_store.clean({"version": 1, "look": look}))
fac = None
if os.environ.get("NOWIN"): LiveSession._wants_window = lambda self: False      # Blender without its hidden window
if HOW == "bpy":
    fac = lambda job, script: [sys.executable, str(script), "--", str(job)]
    panel.blender = lambda: object()
ENGINE = os.environ.get("ENGINE", "eevee"); panel.live_engine = lambda: ENGINE
live = panel._live = LiveSession(panel, argv_factory=fac)
live.image.connect(panel._live_image); live.state.connect(panel._set_status)
got, polls = [], []
live.image.connect(lambda p: got.append((time.perf_counter(), live._motion_key is not None, str(p)[:40])))
key = panel.live_key
def timed():
    t = time.perf_counter(); r = key(); polls.append(time.perf_counter() - t); return r
panel.live_key = timed
def wait(cond, secs):
    t = time.time()
    while not cond() and time.time() - t < secs: qa.processEvents(); time.sleep(0.002)
    return cond()
t0 = time.perf_counter(); panel.open_preview()
ok = wait(lambda: live._done_key is not None and not live._busy and len(got) >= 2, 170)
res = {"ready": ok, "first_s": round(got[0][0] - t0, 1) if got else None, "drafts_s": round(time.perf_counter() - t0, 1), "status": panel.status.text(), "engine": panel.live_engine(), "tail": live.tail[-3:] if not ok else []}
def stats(v):
    v = sorted(v); return {"n": len(v), "median": round(v[len(v) // 2] * 1000, 1), "p95": round(v[int(len(v) * .95)] * 1000, 1)} if v else {}
if ok:
    yaw = cam.yaw
    def run(secs):
        got.clear(); polls.clear(); t = time.perf_counter(); asks = []
        while time.perf_counter() - t < secs:
            cam.yaw = yaw + 0.25 * __import__("math").sin(1.2 * (time.perf_counter() - t)); qa.processEvents(); time.sleep(0.001)
        d = [b[0] - a[0] for a, b in zip(got, got[1:])]
        return {"fps": round(len(d) / (got[-1][0] - got[0][0]), 1) if len(got) > 1 else 0, "frame_ms": stats(d), "live_key_ms": stats(polls), "last": got[-1][2] if got else ""}
    run(3); res["moving"] = run(SECS)
    # stops: how long to the quick image and to the draft
    got.clear(); t = time.perf_counter(); wait(lambda: live._done_key is not None and not live._busy, 30)
    res["after_stop_ms"] = [round((g[0] - t) * 1000) for g in got][-3:]
    # moves again while the draft is made
    lat = []
    for i in range(3):
        cam.yaw = yaw + 0.05 * (i + 1); wait(lambda: live._done_key is not None and live._busy, 20)
        got.clear(); t = time.perf_counter(); n = 0
        while len(got) < 2 and time.perf_counter() - t < 20: cam.yaw += 0.0005; qa.processEvents(); time.sleep(0.002)
        lat.append(round((got[-1][0] - t) * 1000))
        wait(lambda: live._done_key is not None and not live._busy, 20)
    res["move_during_draft_ms"] = lat
    rest = lambda: live._done_key is not None and not live._busy and live._ready
    def snap(name): qa.processEvents(); panel.window.picture().save(OUT + "." + name + ".png")
    def after(name, change):
        got.clear(); n = live.starts; t = time.perf_counter(); change(); wait(lambda: live._scene_key != seen[0] or not live._ready, 20); good = wait(rest, 170)
        res[name] = {"ok": good, "first_ms": round((got[0][0] - t) * 1000) if got else None, "all_ms": round((time.perf_counter() - t) * 1000), "restarted": live.starts - n, "status": panel.status.text()}
        seen[0] = live._scene_key; snap(name); print("STEP", name, res[name], flush=True)
    seen = [live._scene_key]; cam.yaw = yaw; time.sleep(0.05); qa.processEvents(); wait(lambda: False, 0.6); wait(rest, 60); snap("quieta")
    res["window"] = [getattr(live, "_windowed", None), live.starts]
    if not os.environ.get("QUICK"):
        after("look", lambda: panel.apply_settings(settings_store.clean({"version": 1, "look": "golden_hour"})))
        res["moving_after_look"] = run(3); wait(rest, 60)
        def edit():
            sc.groups.pop() if sc.groups else None
            sc.content_version = getattr(sc, "content_version", 0) + 1
        after("model", edit); res["moving_after_model"] = run(3); wait(rest, 60)
        ended = []; t = time.perf_counter(); f = os.path.abspath(OUT + ".final.png")
        started = live.render_final(cam, f, 1920, 1080, 32, "eevee", lambda p: ended.append(str(p)), lambda: ended.append("refused"))
        wait(lambda: ended, 170); res["final"] = [started, ended, round(time.perf_counter() - t, 1)]; print("STEP final", res["final"], flush=True)
        res["moving_after_final"] = run(3); wait(rest, 60)
        i = panel.preview_quality.findData("high"); panel.preview_quality.setCurrentIndex(i); live.quality_changed(); wait(lambda: False, 0.5); wait(rest, 60); res["high"] = run(3); wait(rest, 60); snap("alta"); res["high_size"] = [panel.window.picture().width(), panel.window.picture().height()]
    res["starts"], res["ended"] = live.starts, getattr(live, "ended_tail", [])[-12:]
    res["said"] = [l for l in live.tail if "INGETRAZO done" not in l][-12:]
    res["job"] = str(live._work / "job.json")
json.dump(res, open(OUT, "w"), indent=1); print("E2E", json.dumps(res), flush=True)
pic = panel.window.picture(); pic.save(OUT + ".png")
if os.environ.get("KEEP"): import shutil; shutil.copytree(live._work, os.environ["KEEP"], dirs_exist_ok=True)
live.stop(); os._exit(0)
