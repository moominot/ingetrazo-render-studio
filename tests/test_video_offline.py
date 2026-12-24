"""The video of the scenes, without Blender (a stand-in speaks its protocol): the frames and their cameras, the panel's
Video mode, rendering each different frame once, the panel and the drawing left as they were, cancel and go on.
argv: <ingetrazo-src> <render-studio repo>"""
import json, os, sys, tempfile, time
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
SRC, REPO = [os.path.abspath(a) for a in sys.argv[1:3]]
sys.path[:0] = [SRC, REPO]
from pathlib import Path
from PySide6.QtCore import QSettings
from PySide6.QtWidgets import QApplication
qa = QApplication.instance() or QApplication([])
qa.setOrganizationName("RenderStudioTest"); qa.setApplicationName("video")
from PySide6.QtGui import QVector3D
from core import render_blender as rb
from core.camera import OrbitCamera
from core.history import History
from core.saved_views import SavedView
from core.scene import Scene
from render_studio import panel as P, video as V

fails = []
def ok(c, w):
    print(("PASS " if c else "FAIL ") + w, flush=True)
    if not c: fails.append(w)

class VP:
    def __init__(self, scene):
        self.scene = scene; self.history = History(scene); self.listeners = []
        self.camera = OrbitCamera()
    def notify_scene_changed(self):
        for fn in self.listeners: fn()
    def update(self): pass
    def width(self): return 1600
    def height(self): return 900
class Win:
    _current_path = None
    asked = 0
    def ask_animation(self): Win.asked += 1
class App:
    api_version = 2
    def __init__(self):
        self.scene = Scene(); self.viewport = VP(self.scene); self.key = "render_studio"; self.window = Win()
    def document_data(self, default=None):
        d = (self.scene.plugin_data or {}).get(self.key)
        return json.loads(json.dumps(d)) if d is not None else default
    def set_document_data(self, v):
        from core.history import SetPluginDataCommand
        self.viewport.history.execute(SetPluginDataCommand(self.key, v)); self.viewport.notify_scene_changed()
    def on_document_changed(self, fn): self.viewport.listeners.append(fn)

QSettings().setValue("render_studio/output_mode", "view")
QSettings().setValue("render_studio/video_fps", 24)
QSettings().setValue("render_studio/video_water", False)
QSettings().setValue("render_studio/video_clouds", False)
QSettings().setValue("render_studio/video_sun", False)
QSettings().setValue("render_studio/video_cloud_speed", "normal")
cache = Path(tempfile.mkdtemp())
rb.work_base = lambda: cache / "render"                      # never this computer's own render folder
app = App(); scene = app.scene
scene.animation.transition, scene.animation.pause = 0.5, 0.5
panel = P.StudioPanel(app)
looks = [panel.preset.itemData(i) for i in range(panel.preset.count())]
for n, d in enumerate((11.0, 22.0, 33.0)):
    panel.preset.setCurrentIndex(panel.preset.findData(looks[n + 1]))
    cam = OrbitCamera(); cam.distance = d
    scene.saved_views.append(SavedView.capture(f"Scene {n + 1}", scene, cam))
panel.preset.setCurrentIndex(panel.preset.findData(looks[0]))
panel._save_document_settings()

# -- the frames -------------------------------------------------------------------------------
path = V.path_of(scene.saved_views, scene, 24)
cams, order = V.cameras_of(app.viewport.camera, scene.saved_views, path)
ok(len(path) == 61 and len(order) == 61, f"2.5 s at 24 fps: 61 frames ({len(path)})")
ok(len(cams) == len(set(order)) and len(cams) < len(order) and order == sorted(order),
   f"a pause is one picture repeated ({len(cams)} different of {len(order)})")
ok(abs(cams[0].distance - 11.0) < 1e-6 and abs(cams[-1].distance - 33.0) < 1e-6, "from the first scene's camera to the last's")
ok(app.viewport.camera.distance not in (11.0, 33.0), "the 3D view's camera is not moved")

# -- the Output tab ---------------------------------------------------------------------------
tab = panel.output_tab
panel.show()
panel.expert.accordion.setChecked(False)
for card in panel._page_cards(): card.set_open(True)
panel.tabs.setCurrentWidget(next(panel.tabs.widget(i) for i in range(panel.tabs.count())
                                 if panel.tabs.widget(i) is tab or panel.tabs.widget(i).isAncestorOf(tab)))
qa.processEvents()
ok(tab.isAncestorOf(tab.scene_list) and tab.isAncestorOf(tab.fps), "the scene list and the video's controls are inside the tab")
ok(not tab.video_box.isVisibleTo(tab), "no video controls in «Current view»")
tab.mode_video.setChecked(True); qa.processEvents()
ok(tab.scenes_box.isVisibleTo(tab) and tab.video_box.isVisibleTo(tab) and tab.scene_list.count() == 3,
   "«Video» lists the scenes and shows the video's controls")
ok(tab.video_fps() == 24 and "61" in tab.video_note.text(), f"frames per second and how long ({tab.video_note.text()})")
ok("0.5" in tab.times_btn.text(), f"the drawing's times on the button ({tab.times_btn.text()})")
tab.times_btn.click()
ok(Win.asked == 1, "…which opens the program's own animation settings")
tab.scene_list.item(2).setCheckState(__import__("PySide6").QtCore.Qt.Unchecked)
ok("37" in tab.video_note.text(), f"unticking a scene shortens it ({tab.video_note.text()})")
tab.mode_view.setChecked(True); qa.processEvents()
ok(not tab.video_box.isVisibleTo(tab) and not tab.scenes_box.isVisibleTo(tab), "back to «Current view»: both hidden")
tab.mode_video.setChecked(True); tab._tick_scenes(True)

# -- what it says before starting -------------------------------------------------------------
tab.folder.setText("")
ok(panel.render_main() is None and "folder" in panel.status.text().lower(), f"with no folder ({panel.status.text()})")
out = Path(tempfile.mkdtemp())
tab.folder.setText(str(out)); tab.pattern.setText("tour")
tab._tick_scenes(False); tab.scene_list.item(0).setCheckState(__import__("PySide6").QtCore.Qt.Checked)
ok(panel.render_main() is None and "two" in panel.status.text().lower(), f"with one scene ({panel.status.text()})")
tab._tick_scenes(True)

# -- a video, with a stand-in for Blender ------------------------------------------------------
log = cache / "blender.log"
os.environ["FAKE_BLENDER_LOG"] = str(log)
class Found:
    command = [sys.executable, os.path.join(REPO, "tests", "fake_blender.py")]
    version = "test"
panel.check_blender = lambda: Found
encodes = []
real_encode = V.VideoRun._encode
def fake_encode(run):
    encodes.append([str(run.frame_path(i)) for i in run.order])
    run.stage = "encode"
    run.part = run.root / "video-part.mp4"
    run.part.write_bytes(b"mp4")
    run.proc = run._process([sys.executable, "-c", "pass"])
V.VideoRun._encode = fake_encode

def wait(win, results, seconds=60):
    t = time.time()
    while not results and time.time() - t < seconds:
        qa.processEvents(); time.sleep(0.01)

def renders():
    return sum(1 for l in log.read_text().splitlines() if l.startswith("render ")) if log.is_file() else 0

before, stored = panel.settings_dict(), json.dumps(app.document_data({}), sort_keys=True)
view_distance = app.viewport.camera.distance
win = panel.render_main()
results = []
def watch():
    qa.processEvents()
    run = win.run
    run.finished.connect(lambda how, what: results.append((how, what)))
while win.run is None: qa.processEvents()
run = win.run
run.finished.connect(lambda how, what: results.append((how, what)))
wait(win, results)
ok(results and results[0][0] == "done", f"the video is made ({results} {win.status.text()[:300]})")
ok((out / "tour.mp4").is_file(), "…in the Output tab's folder, with its name")
ok(renders() == len(run.requests) and len(run.requests) < len(run.order), f"each different frame rendered once ({renders()} of {len(run.order)})")
ok(len(encodes[-1]) == 61 and len(set(encodes[-1])) == len(run.requests), "the video has every frame, the pauses repeated")
job = json.loads((run.job_dir / "job.json").read_text(encoding="utf-8"))
ok(job["serve"] and job["width"] % 2 == 0 and job["height"] % 2 == 0, "one Blender serves the frames, at an even size")
ok(run.requests[0]["persistent"] and run.requests[0]["samples"] == job["samples"], "with the render's samples")
ok(panel.settings_dict() == before, "the panel's settings are as they were")
ok(json.dumps(app.document_data({}), sort_keys=True) == stored, "nothing saved in the drawing")
ok(app.viewport.camera.distance == view_distance and not panel._batch, "the view is as it was")
ok(not run.frames_dir.exists(), "the frames are removed once the video is made")

# -- cancel, and go on ------------------------------------------------------------------------
log.unlink()
results.clear()
win = panel.render_video()
while win.run is None: qa.processEvents()
run = win.run
run.finished.connect(lambda how, what: results.append((how, what)))
def cut(done, total, what):
    if run.rendered_now == 3:
        ok(panel.render() is False and panel.render_scenes() is None, "no other render while the video is made")
        run.cancel()
run.progress.connect(cut)
wait(win, results)
kept = len(list(run.frames_dir.glob("frame-*.png")))
ok(not win.folder_btn.isVisibleTo(win), "cancelled: no folder to open")
ok(results and results[0][0] == "cancelled" and kept == 3, f"cancelled, with the frames rendered kept ({results}, {kept})")
ok(not (out / "tour-2.mp4").exists(), "…and no video")
log.unlink()
results.clear()
win = panel.render_video()
while win.run is None: qa.processEvents()
run = win.run
run.finished.connect(lambda how, what: results.append((how, what)))
wait(win, results)
ok(results and results[0][0] == "done" and run.reused == 3 and renders() == len(run.requests) - 3,
   f"asked again it goes on where it was ({run.reused} kept, {renders()} rendered)")
ok((out / "tour-2.mp4").is_file(), "a video is never written over another")

# -- anything changed: from the start ----------------------------------------------------------
results.clear()
win = panel.render_video()
while win.run is None: qa.processEvents()
run = win.run
run.finished.connect(lambda how, what: results.append((how, what)))
run.progress.connect(lambda d, t, w: run.cancel() if run.rendered_now == 2 else None)
wait(win, results)
scene.saved_views[2].distance = 44.0
results.clear()
win = panel.render_video()
while win.run is None: qa.processEvents()
run = win.run
run.finished.connect(lambda how, what: results.append((how, what)))
wait(win, results)
ok(results and results[0][0] == "done" and run.reused == 0, f"a changed scene renders everything again ({run.reused})")

# -- moving water ------------------------------------------------------------------------------
def make():
    results.clear()
    win = panel.render_video()
    while win.run is None: qa.processEvents()
    run = win.run
    run.finished.connect(lambda how, what: results.append((how, what)))
    wait(win, results)
    return run

ok(not tab.water.isVisibleTo(tab) and not tab.water.isChecked(), "no water in the model: no «Water movement», and unticked")
ok(all("water_time" not in r for r in run.requests), "unticked: no frame carries a time")
tab.water.setChecked(True)
run = make()
ok(len(run.requests) < len(run.order) and all("water_time" not in r for r in run.requests),
   "ticked but no water in the model: the pauses are still rendered once")
data = app.document_data({}) or {}
data["materials"] = {"Pool": {"type": "water", "bump": 0.3, "waves": 0.5}}
app.set_document_data(data)
panel.document_changed(); qa.processEvents()
ok(tab.water.isVisibleTo(tab), "the model gets water: «Water movement» is offered")
log.unlink()
run = make()
times = [r.get("water_time") for r in run.requests]
ok(results and results[0][0] == "done" and len(run.requests) == len(run.order) == renders(),
   f"with water every frame is rendered, pauses too ({renders()} of {len(run.order)})")
ok(times == [i / 24 for i in range(len(times))], "each frame at its own instant")
ok(run.requests[0]["camera"] == run.requests[1]["camera"], "…with the pause's same camera")
tab.water.setChecked(False)
ok(str(QSettings().value("render_studio/video_water")).lower() == "false", "the choice is remembered")

# -- moving clouds -----------------------------------------------------------------------------
ok(tab.clouds.isVisibleTo(tab) and not tab.clouds.isChecked() and not tab.clouds_speed.isVisibleTo(tab),
   "«Cloud movement» is offered, unticked, without its speed")
ok(all("cloud_drift" not in r for r in run.requests), "unticked: no frame moves them")
first = scene.saved_views[0].extras["render_studio"]
first["look"], first["hdri"], first["backdrop"] = "clear", None, None
first["sliders"]["clouds"] = 0.0
tab.clouds.setChecked(True)
ok(tab.clouds_note.isVisibleTo(tab) and not tab.clouds_speed.isVisibleTo(tab), "the first scene's sky has none: it says so")
run = make()
ok(len(run.requests) < len(run.order), "…and the pauses are still rendered once")
first["sliders"]["clouds"] = 0.4
tab._video_summary()
ok(not tab.clouds_note.isVisibleTo(tab) and tab.clouds_speed.isVisibleTo(tab), "with clouds: their speed")
log.unlink()
run = make()
drift = [r["cloud_drift"] for r in run.requests]
ok(results and results[0][0] == "done" and len(run.requests) == len(run.order) == renders(), "every frame is rendered, pauses too")
ok(drift[0] == [0.0, 0.0, 0.0] and all(a != b for a, b in zip(drift, drift[1:])), "from the still picture's sky, each frame further")
far = lambda d: (d[0] ** 2 + d[1] ** 2) ** 0.5
ok(abs(far(drift[24]) - V.CLOUD_SPEEDS["normal"]) < 1e-4, f"at the speed chosen ({far(drift[24]):.4f} in a second)")
tab.clouds_speed.setCurrentIndex(tab.clouds_speed.findData("fast"))
run = make()
ok(abs(far(run.requests[24]["cloud_drift"]) - V.CLOUD_SPEEDS["fast"]) < 1e-4, "faster")
wx, wy = V.wind_of({"eye": [0, -10, 5], "target": [0, 0, 0]})
ok(wx > 0.8 and wy < 0 and abs(wx * wx + wy * wy - 1) < 1e-9, "looking north, from left to right and towards the viewer")
base = {"look": "clear", "sliders": {"clouds": 0.3}}
ok(V.has_clouds(base) and not V.has_clouds({**base, "hdri": {"path": "a.hdr"}}) and not V.has_clouds({**base, "backdrop": {"path": "a.png"}})
   and V.has_clouds({"look": "overcast", "sliders": {"clouds": 0.0}}), "a sky of its own (360°, picture) has none of ours; an overcast one always")
tab.clouds.setChecked(False)
ok(str(QSettings().value("render_studio/video_clouds")).lower() == "false" and QSettings().value("render_studio/video_cloud_speed") == "fast",
   "the choices are remembered")

# -- the sun from one scene's hour to the next one's ---------------------------------------------
views = scene.saved_views
for v, hour in zip(views, (10, 10, 10)):
    v.shadows = {"enabled": True, "month": 6, "day": 21, "hour": hour, "minute": 0}
ok(not tab.sun_moves.isChecked() and not tab.sun_note.isVisibleTo(tab), "«Sun movement» is offered, unticked")
tab.sun_moves.setChecked(True)
ok(tab.sun_note.isVisibleTo(tab) and "same" in tab.sun_note.text(), f"all at the same hour: it says so ({tab.sun_note.text()})")
run = make()
ok(all("sun" not in r for r in run.requests), "…and nothing moves")
for v, hour in zip(views, (9, 12, 11)):
    v.shadows["hour"] = hour
tab._video_summary()
ok(not tab.sun_note.isVisibleTo(tab), "different hours: nothing to say")
log.unlink()
run = make()
up = [run.requests[i]["sun"]["toward"][2] for i in run.order]
ok(results and results[0][0] == "done" and len(run.requests) == renders() < len(run.order) == 61, f"a pause is still one picture ({renders()} of 61)")
job = json.loads((run.job_dir / "job.json").read_text(encoding="utf-8"))
def angle(a, b): return __import__("math").degrees(__import__("math").acos(min(1.0, sum(x * y for x, y in zip(a, b)))))
from core import sun as core_sun
def real(v):
    keep, scene.shadows = scene.shadows, core_sun.ShadowSettings.from_dict(v.shadows)
    try: return rb.sun_toward(scene)
    finally: scene.shadows = keep
ok(angle(job["sun"], run.requests[0]["sun"]["toward"]) < 0.1, "it starts at the first scene's sun")
ok(angle(real(views[1]), run.requests[run.order[30]]["sun"]["toward"]) < 0.1 and angle(real(views[2]), run.requests[-1]["sun"]["toward"]) < 0.1,
   "in each scene's pause, its own; at the end, the last one's")
steps = [angle(run.requests[a]["sun"]["toward"], run.requests[b]["sun"]["toward"]) for a, b in zip(run.order, run.order[1:])]
ok(max(steps) < 8 and max(steps[:11]) < 0.1, f"it moves only while the camera glides, without jumps ({max(steps):.1f}° at most)")
ok(all(abs(sum(s for s, _d in r["sun"]["metered"]) - 1) < 1e-5 for r in run.requests), "each exposure is a mix of measured ones")
views[1].shadows.update(month=12)
far_dates = V.suns_of(views, scene, 24)
ok(max(angle(a["toward"], b["toward"]) for a, b in zip(far_dates, far_dates[1:])) < 12, "from June to December: straight, no days and nights")
views[1].shadows.update(month=6, hour=23)
night = V.suns_of(views, scene, 24)
ok(night[30]["toward"][2] < 0 and night[0]["toward"][2] > 0, "a scene at night: the sun goes under the horizon")
run = make()
job = json.loads((run.job_dir / "job.json").read_text(encoding="utf-8"))
ok(run.sun and job["ambience"] == "day" and "stars" in job["studio"].get("night_look", {}), "…and the job brings the night it goes into")
views[1].shadows.update(hour=12); views[0].shadows.update(hour=4)
kept = scene.shadows.to_dict()
run = make()
job = json.loads((run.job_dir / "job.json").read_text(encoding="utf-8"))
ok(run.sun and job["ambience"] == "day" and job["sun"][2] > 0.2 and run.requests[0]["sun"]["toward"][2] < 0,
   "a video that starts in the dark: a day is built, and its first frame is the night")
ok(scene.shadows.to_dict() == kept, "the drawing's hour is as it was")
first["look"] = "overcast"
run = make()
job = json.loads((run.job_dir / "job.json").read_text(encoding="utf-8"))
ok(run.sun and job["ambience"] == "overcast" and job["sun"][2] > 0.2, "an overcast day too")
first["look"] = "clear"
for v, hour in zip(views, (1, 2, 3)): v.shadows.update(month=6, hour=hour)
run = make()
job = json.loads((run.job_dir / "job.json").read_text(encoding="utf-8"))
ok(not run.sun and job["ambience"] == "night", "all of it in the dark: the still night of always")
views[0].shadows.update(hour=9)
first["look"] = "night"; tab._video_summary()
ok(tab.sun_note.isVisibleTo(tab) and "night" in tab.sun_note.text(), "the Night look has no sun to move: it says so")
first["look"] = "clear"
tab.sun_moves.setChecked(False)

# -- the engine and the quality: the panel's, not the ones the first scene was saved with ---------
kept = first["engine"], first["quality"], panel.engine.currentIndex(), panel.quality.currentIndex()
first["engine"], first["quality"] = "eevee", 2
panel.engine.setCurrentIndex(panel.engine.findData("cycles")); panel.quality.setCurrentIndex(0)
run = make()
job = json.loads((run.job_dir / "job.json").read_text(encoding="utf-8"))
ok(run.engine == job["engine"] == "cycles" and run.samples == rb.SAMPLES["cycles"][0] == run.requests[0]["samples"],
   f"Cycles in draft, as the panel says ({run.engine}, {run.samples})")
ok(V.video_settings(panel.settings_dict(), views[0])["look"] == first["look"], "the look is still the first scene's")
ok(panel.engine.currentData() == "cycles" and panel.quality.currentIndex() == 0 and (first["engine"], first["quality"]) == ("eevee", 2),
   "the panel and the scene keep theirs")
first["engine"], first["quality"] = kept[:2]
panel.engine.setCurrentIndex(kept[2]); panel.quality.setCurrentIndex(kept[3])
panel._save_document_settings()                              # (the change just made was still waiting to be stored)

# -- the same video, opened in Blender's window -------------------------------------------------
tab.mode_view.setChecked(True); qa.processEvents()
plain = panel.expert_btn.text()
tab.mode_video.setChecked(True); qa.processEvents()
ok("video" in panel.expert_btn.text() and "video" not in plain and "Video" not in plain, f"the button says what it opens ({plain} / {panel.expert_btn.text()})")
class Stand:
    command = [sys.executable, "-c", "pass"]
found, panel.check_blender = panel.check_blender, lambda: Stand
held, stored = panel.settings_dict(), json.dumps(app.document_data({}), sort_keys=True)
tab._tick_scenes(False)
ok(panel.open_in_blender(video=True) is None and "two" in panel.status.text().lower(), f"with no scenes it says so ({panel.status.text()})")
tab._tick_scenes(True)
for v, hour in zip(views, (9, 12, 11)):
    v.shadows = {"enabled": True, "month": 6, "day": 21, "hour": hour, "minute": 0}
tab.sun_moves.setChecked(True); tab.clouds.setChecked(True)
panel.expert_btn.setEnabled(True); panel.expert_btn.trigger()
blends = sorted((cache / "render-studio").glob("expert-*"))
job = json.loads((blends[-1] / "job.json").read_text(encoding="utf-8")) if blends else {}
film = job.get("video") or {}
ok(job.get("expert") and not job.get("serve") and str(job.get("blend", "")).endswith("scene.blend"), "the button writes a scene to open, not to render" + f" ({panel.status.text()[:200]})")
ok(len(film.get("frames") or ()) == 61 and film["fps"] == 24, f"with every frame of the video ({len(film.get('frames') or ())})")
ok(set(film["frames"][0]) == {"camera", "sun", "cloud_drift"}, f"and only what was ticked and is there ({sorted(film['frames'][0])})")
ok([m[0] for m in film["markers"]] == [0, 24, 48] and film["frames"][24]["camera"] == film["frames"][30]["camera"]
   and film["frames"][23]["camera"] != film["frames"][24]["camera"], f"a mark where each scene is reached ({film['markers']})")
ok(Path(film["output"]).parent == out and film["output"].endswith(".mp4") and not Path(film["output"]).exists(), "its video would go to the folder, over no other")
ok("Render Animation" in panel.status.text(), f"how to go on is said ({panel.status.text()[:90]})")
ok(panel.settings_dict() == held and json.dumps(app.document_data({}), sort_keys=True) == stored and app.viewport.camera.distance == view_distance
   and not panel._batch and not panel._preparing, "panel, drawing and view as they were")
tab.sun_moves.setChecked(False); tab.clouds.setChecked(False)
panel.check_blender = found

# -- when it is ready ------------------------------------------------------------------------
opened = []
V.open_folder = lambda path: opened.append(path) or True
results.clear()
win = panel.render_video()
while win.run is None: qa.processEvents()
win.run.finished.connect(lambda how, what: results.append((how, what)))
ok(not win.folder_btn.isVisibleTo(win), "nothing to open while it is being made")
win.hide()
wait(win, results)
ok(win.isVisible() and win.folder_btn.isVisibleTo(win) and "ready" in win.paused.text() and not win.bar.isVisibleTo(win) and not win.go_btn.isVisibleTo(win),
   "ready: the window comes back if it was hidden, says so and offers the folder")
win.folder_btn.click()
ok(results[0][0] == "done" and opened == [results[0][1]] and Path(opened[0]).is_file(), f"«Open the folder» shows the video ({opened})")

# -- how long it will take --------------------------------------------------------------------
ok(not win.go_btn.isVisibleTo(win), "a short video asks nothing")
ok(V.duration(9061) == "2 h 31 min" and V.duration(20) == "1 min", f"long times in words ({V.duration(9061)}, {V.duration(20)})")
V.ASK_OVER = -1                                               # any video is long

seen = []
def start():
    results.clear()
    asked = []
    win = panel.render_video()
    while win.run is None: qa.processEvents()
    run = win.run
    run.finished.connect(lambda how, what: results.append((how, what)))
    run.ask.connect(lambda *texts: asked.append(texts))
    seen.clear()
    run.progress.connect(lambda d, t, w: seen.append((t, win.spinner.isVisibleTo(win), win.bar.isVisibleTo(win))))
    t = time.time()
    while not asked and not results and time.time() - t < 60:
        qa.processEvents(); time.sleep(0.01)
    for _ in range(20): qa.processEvents(); time.sleep(0.01)
    return win, run, asked

tab.water.setChecked(True)
before_outlines = panel.settings_dict()
log.unlink()
win, run, asked = start()
total = len(run.requests)
ok(len(asked) == 1 and not results and win.go_btn.isVisibleTo(win), f"it asks and waits ({len(asked)}, {results})")
ok(len(seen) >= V.SAMPLE_FRAMES and all(x == (0, True, False) for x in seen), f"until then a spinner and no bar ({seen})")
ok(win.paused.isVisibleTo(win) and "will take about" in win.paused.text() and "Paused" in win.windowTitle(), f"how long, in big ({win.paused.text()!r})")
ok(not win.bar.isVisibleTo(win) and not win.spinner.isVisibleTo(win), "and nothing that looks like work going on")
ok("paused" in panel.status.text(), f"the panel says it too ({panel.status.text()!r})")
panel.status.setText(""); panel.render()
ok("paused" in panel.status.text(), "asking for a render meanwhile: it says the video waits for an answer")
ok(renders() == V.SAMPLE_FRAMES, f"after {V.SAMPLE_FRAMES} frames, nothing more meanwhile ({renders()})")
ok(f"{total - V.SAMPLE_FRAMES} frames" in asked[0][1] and f"{run.width} × {run.height}" in win.status.text() and "no water movement" in win.status.toolTip()
   and len(win.status.text()) < 110, f"frames and size, briefly; what is quicker, on hovering ({win.status.text()!r})")
ok(run.frame_path(0).is_file() and run.frame_path(total // 2).is_file() and run.frame_path(total - 1).is_file(),
   "the samples are frames of the video: first, middle, last")
win.close_btn.click()
wait(win, results)
ok(results and results[0][0] == "cancelled" and not win.go_btn.isVisibleTo(win), f"Cancel stops it ({results})")
log.unlink()
win, run, asked = start()
ok(run.reused == V.SAMPLE_FRAMES and len(asked) == 1, f"asked again, the samples are reused ({run.reused})")
win.go_btn.click()
ok(not win.paused.isVisibleTo(win) and win.bar.isVisibleTo(win) and not win.spinner.isVisibleTo(win) and "Paused" not in win.windowTitle() and "paused" not in panel.status.text(),
   "answered: the bar is back and nothing says paused")
wait(win, results)
ok(results and results[0][0] == "done" and renders() + V.SAMPLE_FRAMES == total,
   f"«Continue» makes the video, nothing rendered twice ({results}, {renders()} of {total})")

log.unlink()
tab.pattern.setText("closed")
scene.saved_views[2].distance = 55.0
win, run, asked = start()
win.reject()
wait(win, results)
ok(results and results[0][0] == "cancelled" and not win.isVisible(), f"closing the question's window cancels ({results})")

# -- with outlines: only the samples' are drawn before asking ------------------------------------
from render_studio import outlines
drawn = []
def fake_layer(camera, width, height, path, quiet=False):
    drawn.append(Path(path)); Path(path).write_bytes(b"png"); return str(path)
outlines.wanted = lambda style: True
panel.line_layer = fake_layer
win, run, asked = start()
ok(len(asked) == 1 and len(drawn) == V.SAMPLE_FRAMES, f"only the samples' outlines before asking ({len(drawn)})")
ok(win.windowModality() == __import__("PySide6").QtCore.Qt.ApplicationModal, "the drawing is not to be changed yet")
win.go_btn.click()
wait(win, results)
ok(results and results[0][0] == "done" and len(drawn) == len(set(drawn)) == len(set(run.camera_of)) < total, f"then the rest, once per camera ({len(drawn)} for {total} frames)")
ok(win.windowModality() == __import__("PySide6").QtCore.Qt.NonModal, "and the drawing is free")
ok(panel.settings_dict() == before_outlines and app.viewport.camera.distance == view_distance, "panel and view as they were")

print("FAILED" if fails else "ALL PASSED", len(fails))
sys.exit(1 if fails else 0)
