"""The background that fades between two colours: what the document and a preset keep, the controls and the job. Offscreen, no Blender.
argv: <ingetrazo-src> <render-studio repo>"""
import os, sys, tempfile
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ["RENDER_STUDIO_HOME"] = tempfile.mkdtemp()
SRC, REPO = [os.path.abspath(a) for a in sys.argv[1:3]]
sys.path[:0] = [SRC, REPO, os.path.join(REPO, "tests")]
from PySide6.QtWidgets import QApplication, QLabel
qa = QApplication.instance() or QApplication([])
import reference_cases as R
from render_studio import look_model, panel as P, params, preset_files, settings_store as S

fails = []
def ok(c, w):
    print(("PASS " if c else "FAIL ") + w, flush=True)
    if not c: fails.append(w)

fade = {"color": [0.9, 0.8, 0.6], "gradient": {"top": [0.1, 0.2, 0.5], "height": 0.6}}
ok(S.clean({"look": "clear", "flat": fade})["flat"] == fade, "the document keeps it")
ok(S.flat({"color": [1, 1, 1], "gradient": {"top": [0, 0, 9], "height": 7}})["gradient"] == {"top": [0.0, 0.0, 1.0], "height": 1.0}, "…clamped")
ok("gradient" not in S.flat({"color": [1, 1, 1], "gradient": "junk"}) and "gradient" not in S.flat({"color": [1, 1, 1]}), "…and a plain colour has none")
model = look_model.from_v1(S.clean({"look": "clear", "flat": fade}))
if model:
    ok(model["background.kind"] == "gradient" and look_model.to_v1(model)["flat"] == fade, "to the new model and back")
look = preset_files.look_of(look_model.to_v1(dict(params.defaults(), **{"background.kind": "gradient", "gradient.top": [0.1, 0.2, 0.5],
                                                                      "gradient.bottom": [0.9, 0.8, 0.6], "gradient.height": 0.6})))

panel = R.panel()
panel.apply_settings({"look": "clear", "flat": {"color": [0.0, 0.5, 1.0]}})
ok("gradient" not in panel.flat_settings(), "a plain colour stays one")
panel.apply_preset(look)
ok(panel.bg_mode.currentData() == "gradient" and panel.flat_settings() == fade and panel.settings_dict()["flat"] == fade, f"a preset brings it ({panel.flat_settings()})")
ok(any(w.text() == "60%" for w in panel.gradient_height_row.findChildren(QLabel)), "…and its slider says its value")
ok(panel.ground_shadow.isEnabled(), "«Shadow on the floor» can be chosen, as over a plain colour")
panel.show(); qa.processEvents()
shown = lambda w: panel._form_bg.isRowVisible(w)
ok(shown(panel.gradient_top) and shown(panel.gradient_bottom) and shown(panel.gradient_height_row) and not shown(panel.flat_colour), "its three controls are in view")
panel.bg_mode.setCurrentIndex(panel.bg_mode.findData("flat")); qa.processEvents()
ok(not shown(panel.gradient_top) and shown(panel.flat_colour) and panel.flat_settings() == {"color": [0.0, 0.5, 1.0]}, "…and out of it with a plain colour, which is the one there was")
ok(P.apply_flat({}, fade)["flat"] == dict(fade, floor=True), "the job carries it")
print("FAILED" if fails else "ALL OK"); sys.exit(1 if fails else 0)
