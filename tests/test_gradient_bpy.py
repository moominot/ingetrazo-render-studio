"""The background that fades between two colours, in a REAL Blender: exactly the top colour at the top and the bottom one from the height
chosen down, even across, with the model over it, with the plain render, the sketch and the watercolour.

Run:  python tests/test_gradient_bpy.py <IngeTrazo source> <out dir> [cycles|eevee]
(a Python with ``bpy`` and PySide6; EEVEE needs a display)
"""
import json, math, os, subprocess, sys
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC, OUT = os.path.abspath(sys.argv[1]), os.path.abspath(sys.argv[2])
ENGINE = sys.argv[3] if len(sys.argv) > 3 else "cycles"
sys.path[:0] = [SRC, REPO]
from pathlib import Path
from PySide6.QtWidgets import QApplication
qa = QApplication.instance() or QApplication([])
from PySide6.QtGui import QImage, QVector3D as V
from core.camera import OrbitCamera
from core.group import Group
from core.mesh import Mesh
from core.scene import Scene
from render_studio import panel as P

fails = []
def ok(c, w):
    print(("PASS " if c else "FAIL ") + w, flush=True)
    if not c: fails.append(w)

scene = Scene()
m = Mesh()
a, b, z = 0, 2, 3
for q in ([V(a,a,0),V(b,a,0),V(b,a,z),V(a,a,z)], [V(b,a,0),V(b,b,0),V(b,b,z),V(b,a,z)], [V(b,b,0),V(a,b,0),V(a,b,z),V(b,b,z)],
          [V(a,b,0),V(a,a,0),V(a,a,z),V(a,b,z)], [V(a,a,z),V(b,a,z),V(b,b,z),V(a,b,z)], [V(a,b,0),V(b,b,0),V(b,a,0),V(a,a,0)]):
    m.add_face(q).attrs["color"] = (0.7, 0.15, 0.1, 1.0)
scene.groups.append(Group(m, name="block"))
cam = OrbitCamera(); cam.target = V(1, 1, 1); cam.distance = 16; cam.yaw = math.radians(-60); cam.pitch = math.radians(20)
W, H = 240, 160
TOP, BOTTOM = (51, 102, 204), (255, 204, 102)
fade = {"color": [1.0, 0.8, 0.4], "gradient": {"top": [0.2, 0.4, 0.8], "height": 0.5}}


def render(name, flat, style=None, shadows=None):
    job, script = P.write_studio_job(scene, cam, Path(OUT) / name, "clear", {}, engine=ENGINE, quality=0, width=W, height=H, ground=False,
                                     flat=flat, style=style, shadows=shadows)
    data = json.loads(job.read_text(encoding="utf-8")); data["samples"] = 4
    job.write_text(json.dumps(data), encoding="utf-8")
    r = subprocess.run([sys.executable, str(script), "--", str(job)], capture_output=True, text=True, timeout=600)
    img = QImage(data["output"])
    if img.isNull():
        print((r.stdout + r.stderr)[-3000:])
    return img


at = lambda img, x, y: img.pixelColor(x, y).getRgb()[:3]
near = lambda p, q, d: all(abs(i - j) <= d for i, j in zip(p, q))
for name, style, shadows in (("render", None, None), ("sketch", {"mode": "sketch", "base": False, "width": 1.0}, {"draw": "lines"}),
                             ("shadows", None, {"draw": "colour", "color": [0.0, 0.0, 0.4]})):
    img = render(name, fade, style, shadows)
    ok(not img.isNull(), f"{name}: a picture")
    if img.isNull():
        continue
    left = [at(img, 2, y) for y in range(H)]
    ok(near(left[0], TOP, 1) and all(p == BOTTOM for p in left[H // 2:]), f"{name}: the two colours, exact ({left[0]}, {left[H // 2]}, {left[-1]})")
    ok(all(q[0] >= p[0] - 2 and q[2] <= p[2] + 2 for p, q in zip(left, left[1:])) and near(left[H // 4], (188, 164, 164), 4),
       f"{name}: it goes from one to the other without steps back ({left[H // 4]} half way)")
    ok(all(near(at(img, W - 3, y), left[y], 2) for y in range(H)), f"{name}: the same across the picture")
img = render("watercolour", fade, {"mode": "watercolour"})
ok(at(img, 2, 2)[2] > at(img, 2, 2)[0] and at(img, 2, H - 3)[0] > at(img, 2, H - 3)[2] + 40, f"watercolour: it is painted too ({at(img, 2, 2)}, {at(img, 2, H - 3)})")
red = at(render("model", fade), W // 2, H // 2)
ok(red[0] > red[1] + 30 and red[2] < 60, f"the model is over it ({red})")
print("FAILED" if fails else "ALL OK"); sys.exit(1 if fails else 0)
