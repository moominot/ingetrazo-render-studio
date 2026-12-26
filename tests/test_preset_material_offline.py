"""The material inside a preset: saved with it, brought into another drawing, reused when it is the same, and a file made by
someone else that tries to reach outside itself (offscreen, no Blender). argv: <ingetrazo-src> <render-studio repo>"""
import base64, io, json, os, sys, tempfile, zipfile
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
HOME = tempfile.mkdtemp(); os.environ["RENDER_STUDIO_HOME"] = HOME; os.environ["XDG_CACHE_HOME"] = os.path.join(HOME, "cache")
SRC, REPO = [os.path.abspath(a) for a in sys.argv[1:3]]
sys.path[:0] = [SRC, REPO, os.path.join(REPO, "tests")]
from pathlib import Path
from PySide6.QtWidgets import QApplication
qa = QApplication.instance() or QApplication([])
from PySide6.QtGui import QColor, QImage
import reference_cases as R
from core.history import History
from core.materials import Material
from render_studio import material_tools as T, preset_files as F, preset_material as PM

if T._igmat() is None:
    print("SKIP this IngeTrazo has no material files"); sys.exit(0)
fails = []
def ok(c, w):
    print(("PASS " if c else "FAIL ") + w, flush=True)
    if not c: fails.append(w)

work = Path(tempfile.mkdtemp())
def picture(name, colour):
    im = QImage(8, 8, QImage.Format_RGB32); im.fill(QColor(colour)); im.save(str(work / name)); return str(work / name)

def drawing():
    p = R.panel()
    p.app.key = "render_studio"
    p.app.viewport.history = History(p.app.scene)
    p.app.document_data = lambda d=None: json.loads(json.dumps(p.app.scene.plugin_data.get("render_studio"))) or d
    p._save_timer.stop()
    return p

# -- saved with the preset
a = drawing()
scene = a.app.scene
scene.materials["Marès"] = Material("Marès", texture={"path": picture("mares.png", "#d8c090"), "sw": 0.8, "sh": 0.4}, opacity=None)
spec = {"type": "stone", "roughness": 0.7, "maps": {"normal": {"source": "file", "path": picture("mares-n.png", "#8080ff"), "strength": 0.6}}}
scene.plugin_data["render_studio"] = {"materials": {"Marès": spec}}
a.preview_picture = lambda: None
a.gallery.render_thumbnail = lambda path: None
paint = {"look": "clear", "style": R._style(mode="model", material="Marès")}
a.apply_settings(paint)
kept = a.gallery.keep("Pedra")
data = F.material_of(kept)
ok(data is not None and F.material_name(F.read(kept)[1]) == "Marès", "a style of one material keeps the material in the preset")
whole = b"".join(zipfile.ZipFile(io.BytesIO(data)).read(n) for n in ("material.json",)) + zipfile.ZipFile(kept).read("preset.json")
ok(str(work).encode() not in whole and HOME.encode() not in whole, "…and nothing in it says a folder of this computer")
a.apply_settings({"look": "clear", "style": R._style(mode="white")})
ok(F.material_of(a.gallery.keep("Blanc")) is None, "a style without a material carries none")
a.gallery.export_item(a.gallery.item("Pedra"), str(work / "Pedra.rspreset"))
ok(F.material_of(work / "Pedra.rspreset") is not None, "exported with it")

# -- the drawing it came from has it
a.gallery.apply_item(a.gallery.item("Pedra"))
ok(sorted(scene.materials) == ["Fusta", "Marès"] and a.style_settings()["material"] == "Marès", "in its own drawing: the same material, not a second one")

# -- another drawing
os.environ["RENDER_STUDIO_HOME"] = tempfile.mkdtemp()
b = drawing()
b.gallery.import_file(str(work / "Pedra.rspreset"))
it = b.gallery.item("Pedra")
b.gallery.apply_item(it)
got = b.app.scene.materials.get("Marès")
said = b.status.text()
stored = b.app.scene.plugin_data["render_studio"]
ok(got is not None and Path(got.texture["path"]).is_file() and (got.texture["sw"], got.texture["sh"]) == (0.8, 0.4), "another drawing gets it, picture and size")
m = stored["materials"]["Marès"]
ok(m["roughness"] == 0.7 and Path(m["maps"]["normal"]["path"]).read_bytes() == (work / "mares-n.png").read_bytes(), "…with its settings and their map")
ok(b.style_settings()["material"] == "Marès" and stored["settings"]["style"]["material"] == "Marès" and "Marès" in said, f"…the style wears it, and it says so ({said})")
b._save_timer.stop(); b._save_document_settings()
b.app.viewport.history.undo()
ok("Marès" not in b.app.scene.materials and "Marès" not in ((b.app.scene.plugin_data.get("render_studio") or {}).get("materials") or {}), "one undo takes all of it back")
b.app.viewport.history.redo()
b.gallery.apply_item(it)
ok(sorted(b.app.scene.materials) == ["Fusta", "Marès"], "put on again: still one")
job = b.style_settings()
from render_studio import panel as P
block = P.apply_style_block({}, b.app.scene, job)["style"]
ok(block["tile"] == [0.8, 0.4, 0.0] and Path(block["texture"]).is_file(), "the render gets its picture and how big it is")

# -- a drawing with another material of that name keeps its own
c = drawing()
c.app.scene.materials["Marès"] = Material("Marès", color=(0.1, 0.2, 0.3))
c.gallery.refresh()
c.gallery.apply_item(c.gallery.item("Pedra"))
ok(c.app.scene.materials["Marès"].color == (0.1, 0.2, 0.3) and c.style_settings()["material"] == "Marès (2)", "another «Marès» stays as it was: the preset's is «Marès (2)»")
c.gallery.apply_item(c.gallery.item("Pedra"))
ok("Marès (3)" not in c.app.scene.materials, "…and only once")
path = c.gallery.folder.find("Pedra")
new = c.gallery.folder.rename(path, "Roca")
c.gallery.folder.set_thumbnail(new, b"t")
c.gallery.refresh(); c.gallery.duplicate_item(c.gallery.item("Roca"))
ok(F.material_of(new) == data and F.material_of(c.gallery.folder.find("Roca 2")) == data, "renamed, with a new thumbnail and duplicated, it keeps it")

# -- a preset of before: the name alone
F.write(work / "vell.rspreset", "Vell", {"look": "clear", "style": R._style(mode="model", material="Pissarra")})
c.gallery.import_file(str(work / "vell.rspreset")); c.gallery.apply_item(c.gallery.item("Vell"))
ok("Pissarra" in c.status.text() and "Pissarra" not in c.app.scene.materials, "without its material inside, it says the drawing does not have it")

# -- made by someone else
secret = work / "secret.png"; secret.write_bytes((work / "mares.png").read_bytes())
def igmat(material, files=(), **doc):
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w") as z:
        z.writestr("material.json", json.dumps(dict({"format": 1, "materials": [material]}, **doc)))
        for n, d in files: z.writestr(n, d)
    return out.getvalue()
png = (work / "mares.png").read_bytes()
evil = igmat({"name": "X", "color": [9, -1, 0.5], "opacity": 7, "other": 1, "texture": {"path": str(secret), "base": "\\\\host\\share\\a.png", "sw": 1, "sh": 1},
              "maps": {"normal": {"texture": {"path": "//host/a.png"}}},
              "render_studio": {"type": "stone", "maps": {"normal": {"source": "file", "path": "\\\\host\\share\\n.png"}, "roughness": {"source": "file", "path": "rs-maps/r.png"}},
                                "blender": {"blend": base64.b64encode(b"BLENDER").decode(), "material": "X"}}},
             [("rs-maps/r.png", png), ("rs-maps/run.py", b"x"), ("textures/../../out.png", png)])
safe = PM.clean(evil)
z = zipfile.ZipFile(io.BytesIO(safe)); text = z.read("material.json").decode(); mat = json.loads(text)["materials"][0]
ok("host" not in text and "secret" not in text and "blend" not in text.lower() and "other" not in mat, "no paths of outside, nothing of Blender, nothing unknown")
ok(sorted(z.namelist()) == ["material.json", "rs-maps/r.png"] and mat["render_studio"]["maps"]["roughness"]["path"] == "rs-maps/r.png", "only the pictures it uses")
ok(mat["color"] == [1.0, 0.0, 0.5] and mat["opacity"] == 1.0, "numbers within their limits")
ok(PM.has_blender(evil) and PM.has_blender(PM.clean(evil, keep_blender=True)) and not PM.has_blender(safe), "what was made in Blender stays only in one's own")
nan = igmat({"name": "X", "color": [0, 0, 0]}).replace(b"[0, 0, 0]", b"[NaN,0,0]")
bad = {"junk": b"junk", "empty": b"", "no paint": igmat({"name": "X"}), "no name": igmat({"color": [0, 0, 0]}), "a newer format": igmat({"name": "X", "color": [0, 0, 0]}, format=9),
       "a list": igmat(["x"]), "too many files": igmat({"name": "X", "color": [0, 0, 0]}, [(f"textures/{i}.png", b"") for i in range(80)]), "a damaged one": nan}
for what, blob in bad.items():
    ok(PM.clean(blob) is None, f"refused: {what}")
deep = b'{"format":1,"materials":[{"name":"X","color":[0,0,0],"render_studio":' + b'{"a":' * 60000 + b'1' + b'}' * 60000 + b'}]}'
out = io.BytesIO()
with zipfile.ZipFile(out, "w") as zz: zz.writestr("material.json", deep)
ok(PM.clean(out.getvalue()) is None, "refused: one nested without end")
F.write(work / "dolent.rspreset", "Dolent", paint, material=evil)
c.gallery.import_file(str(work / "dolent.rspreset"))
inside = F.material_of(c.gallery.folder.find("Dolent"))
ok(inside == safe, "importing it keeps the clean one")
ok("Blender" in c.status.text(), "…and says what was left out")
F.write(work / "trencat.rspreset", "Trencat", paint, material=b"junk")
c.gallery.import_file(str(work / "trencat.rspreset"))
ok(c.gallery.item("Trencat") is not None and F.material_of(c.gallery.folder.find("Trencat")) is None, "with a material that cannot be read, the rest of the preset is imported")
print("FAILED" if fails else "ALL OK"); sys.exit(1 if fails else 0)
