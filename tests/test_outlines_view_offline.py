"""The outlines of a drawing with something the render leaves out (a light's symbol, an object hidden inside another) come from the 3D view's
own arrays, not from walking the model again: the same lines and faces as the walk, much sooner, and the view is left as it was.
Offscreen, with IngeTrazo's own window, no Blender. argv: <ingetrazo-src> <render-studio repo>"""
import os, sys, tempfile, time
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
SRC, REPO = [os.path.abspath(a) for a in sys.argv[1:3]]
sys.path[:0] = [SRC, REPO]
import numpy as np
from PySide6.QtGui import QMatrix4x4, QVector3D as V
from PySide6.QtWidgets import QApplication
qa = QApplication.instance() or QApplication([])
from core.group import Group
from core.mesh import Mesh
from views.main_window import MainWindow
from render_studio import lights, outlines, panel as P, proxies, visibility

fails = []
def ok(c, w):
    print(("PASS " if c else "FAIL ") + w, flush=True)
    if not c: fails.append(w)


def box(mesh, x, size=1.0):
    p = [V(x, 0, 0), V(x + size, 0, 0), V(x + size, size, 0), V(x, size, 0), V(x, 0, size), V(x + size, 0, size), V(x + size, size, size), V(x, size, size)]
    for f in ((0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7), (4, 5, 6, 7), (3, 2, 1, 0)):
        mesh.add_face([p[i] for i in f])
    return mesh


def placed(mesh, name, x=0.0, y=0.0, z=0.0, turn=0.0):
    g = Group(mesh, name=name); g.xform = QMatrix4x4(); g.xform.translate(x, y, z); g.xform.rotate(turn, 0, 0, 1)
    return g


def symbol(name, **at):
    g = placed(box(Mesh(), 0.0, 0.3), name, **at)
    g.ext = {lights.KEY: {"hide_in_render": True}}
    return g


win = MainWindow()
view, scene = win.viewport, win.viewport.scene
rows = box(Mesh(), 0.0)
for k in range(40):
    box(rows, 2.0 * k + 2.0)
house = placed(box(Mesh(), 0.0, 3.0), "house", y=-6.0, turn=20.0)
lamp, gone = symbol("nested lamp", x=1.0, z=2.0), placed(box(Mesh(), 0.0), "hidden", x=9.0)
gone.hidden = True
house.children = [lamp, gone, placed(rows, "row", y=4.0)]
top = symbol("lamp", x=30.0)
scene.groups.extend([house, top] + [placed(rows, f"row {k}", y=3.0 * k, turn=5.0 * k) for k in range(30)])
scene.loose_mesh.add_edge(V(0, -20, 0), V(4, -20, 0))
scene.version += 1


class App:
    api_version = 2
    window, viewport = win, view
    def __init__(self): self.scene = scene
    def document_data(self, d=None): return d
    def set_document_data(self, v): pass
    def on_document_changed(self, fn): pass


def same(a, b):
    """The same pieces, in any order: how many, and where (the view's numbers are 32-bit ones). Each is told by its middle and its size,
    looked at along several skew directions."""
    a, b = np.asarray(a, float), np.asarray(b, float)
    if a.shape != b.shape:
        return False
    look = np.random.default_rng(3).normal(size=(12, 3))
    return (np.allclose(np.sort(a.mean(1) @ look.T, axis=0), np.sort(b.mean(1) @ look.T, axis=0), atol=1e-3)
            and np.allclose(np.sort(a.std(1) @ np.abs(look.T), axis=0), np.sort(b.std(1) @ np.abs(look.T), axis=0), atol=1e-3))


ok(callable(getattr(view, "hlr_geometry_now", None)), "this IngeTrazo's view lends its arrays")
before = view.hlr_geometry_now()
version, out = scene.version, lights.symbols_out_of_render(scene)
ok(len(out) == 2 and visibility.hidden_placements(scene), "two symbols and a hidden object inside another")
t = time.perf_counter()
with proxies.left_out(out), visibility.hidden_left_out(scene):
    walked = outlines.scene_geometry(scene)
t_walk = time.perf_counter() - t
panel, notes = P.StudioPanel(App()), []
t = time.perf_counter()
fast = panel.line_geometry(notes)
t_fast = time.perf_counter() - t
ok("3D view's own geometry" in notes[-1], "the panel takes them from the view")
ok(same(fast[0], walked[0]) and same(fast[1], walked[1]) and len(fast[2]) == len(walked[2]) == len(fast[3]),
   f"the same faces and lines as walking the model ({len(fast[0])} triangles, {len(fast[1])} lines)")
ok(len(fast[0]) == len(before[0]) - 24, "...without the two symbols")
print(f"   walk {t_walk * 1000:.0f} ms, view {t_fast * 1000:.0f} ms")
ok(t_fast < t_walk, "...sooner")
after = view.hlr_geometry_now()
ok(not lamp.hidden and not top.hidden and gone.hidden and scene.version == version and len(house.children) == 3, "the drawing is as it was")
ok(all(np.array_equal(a, b, equal_nan=True) for a, b in zip(before, after)), "and so is the view, with its symbols")


# ---- kept between renders
panel.work = tempfile.mkdtemp()
panel.style_settings = lambda: {"mode": "none", "width": look["width"], "color": [0, 0, 0]}
look, cam = {"width": 1.0}, view.camera
cam.target, cam.distance = V(10, 10, 0), 90.0
finds, real = [], outlines.lineset
outlines.lineset = lambda *a, **k: (finds.append(1), real(*a, **k))[1]


def found(what, again, w=640, h=360):
    n = len(finds)
    got = panel.line_set(cam, w, h)
    ok(got is not None and len(got[0]) > 0 and got[1] == outlines.window_style(panel.style_settings()) and (len(finds) > n) == again, what)
    return got[0]


first = found("the lines are found for the first render", True)
ok(found("a second one of the same view takes them as they are", False) is first, "...the very same")
look["width"] = 3.0
found("...with another thickness too: it is put on them later", False)
cam.yaw += 0.1
found("another camera: found again", True)
found("another size: found again", True, 800, 450)
scene.groups[-1].hidden = True; scene.version += 1
found("something hidden: found again", True, 800, 450)
scene.shown_version = getattr(scene, "shown_version", 0) + 1; scene.version += 1      # (what a saved view shows or hides)
found("a saved view that shows other objects: found again", True, 800, 450)
top.ext = {}
found("a light's symbol that is rendered now: found again", True, 800, 450)
scene.groups.append(placed(box(Mesh(), 0.0), "new", x=12.0)); scene.version += 1
found("the model changed: found again", True, 800, 450)
found("...and kept from then on", False, 800, 450)
outlines.lineset = real


class Old:                                              # an IngeTrazo whose view has no such reading
    scene = view.scene
ok(outlines.view_geometry_without(Old(), out) is None, "an older IngeTrazo has its scene walked")

print("FAILED: %s" % fails if fails else "ALL PASS")
sys.stdout.flush()
os._exit(1 if fails else 0)
