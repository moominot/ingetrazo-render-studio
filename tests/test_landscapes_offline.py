"""The realistic landscapes and the 360° pictures with their sky cut out, from the panel to the job. No Blender. argv: ingetrazo source, render-studio repo"""
import json, os, sys, tempfile
from pathlib import Path
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path[:0] = [sys.argv[1], sys.argv[2]]
from PySide6.QtGui import QColor, QImage
from PySide6.QtWidgets import QApplication
qa = QApplication.instance() or QApplication([])
from render_studio import look_model, params, presets, see_through, settings_store as SS
from render_studio.panel import apply_hdri, HERE

fails = []
def ok(c, w):
    print(("PASS " if c else "FAIL ") + w, flush=True)
    if not c: fails.append(w)

tmp = Path(tempfile.mkdtemp())
def picture(name, sky, fmt=QImage.Format_ARGB32):
    img = QImage(400, 200, fmt)
    img.fill(QColor(90, 120, 60))
    if sky is not None:
        for y in range(80):
            for x in range(400): img.setPixelColor(x, y, sky)
    img.save(str(tmp / name)); return str(tmp / name)
cut, whole = picture("cut.png", QColor(0, 0, 0, 0)), picture("whole.png", QColor(90, 120, 200))
rgb, jpg = picture("rgb.png", None, QImage.Format_RGB888), picture("photo.jpg", None, QImage.Format_RGB888)
ok(see_through.clear_sky(cut), "a PNG with its sky cut out is known")
ok(not any(see_through.clear_sky(p) for p in (whole, rgb, jpg, "", None, str(tmp / "none.png"))), "…and one with a sky, or no file, is not")
b = apply_hdri({"white_balance": 6200}, {"path": cut, "light": True, "strength": 1.0})
ok(b["hdri_clear"] and not b["hdri_light"] and b["white_balance"] == 6200, "cut out: the look lights, with its own white balance")
b = apply_hdri({"white_balance": 6200}, {"path": whole, "light": True, "strength": 1.0})
ok("hdri_clear" not in b and b["hdri_light"] and b["white_balance"] == 6500, "with its sky: as always")

ok(list(presets.SKYLINE_TYPES)[:4] == ["mountains", "hills", "forest", "city"], "the drawn skylines are still there, first")
for kind in presets.SKYLINE_PICTURES:
    ok(all((HERE / "landscapes" / f"{kind}_{x}.webp").is_file() for x in ("colour", "shape")), f"{kind} has its pictures")
    img = QImage(str(HERE / "landscapes" / f"{kind}_colour.webp"))
    ok(img.pixelColor(img.width() // 2, 0).alpha() == 0 and img.pixelColor(img.width() // 2, img.height() - 1).alpha() == 255, f"{kind} has no sky of its own")
    s = SS.clean({"look": "clear", "skyline": {"type": kind, "height": 9, "turn": 135}})
    new = look_model.from_v1(s)
    ok(s["skyline"]["turn"] == 135 and new["skyline.turn"] == 135 and look_model.to_v1(new)["skyline"] == s["skyline"], f"{kind}: its turn is kept")
    ok(params.applies(params.BY_KEY["skyline.turn"], new) and not params.applies(params.BY_KEY["skyline.seed"], new), f"{kind}: rotation, and no shape")
old = look_model.from_v1({"look": "clear", "skyline": {"type": "hills"}})
ok(not params.applies(params.BY_KEY["skyline.turn"], old) and params.applies(params.BY_KEY["skyline.seed"], old), "a drawn one: shape, and no rotation")
for lang in ("ca", "es"):
    texts = json.loads((HERE / "locales" / f"{lang}.json").read_text(encoding="utf-8"))
    ok(all(presets.SKYLINE_TYPES[k] in texts for k in presets.SKYLINE_PICTURES), f"their names are in {lang}")
print("FAILED" if fails else "ALL PASS"); sys.exit(1 if fails else 0)
