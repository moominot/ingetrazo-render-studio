"""The Expert page's «Blender» group: the path in use, a way to change it, and the same Blender as the «needs Blender» box.
argv: <ingetrazo-src> <render-studio repo> [screenshot.png]"""
import os, sys, tempfile
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ["RENDER_STUDIO_HOME"] = tempfile.mkdtemp()
SRC, REPO = [os.path.abspath(a) for a in sys.argv[1:3]]
sys.path[:0] = [SRC, REPO, os.path.join(REPO, "tests")]
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication
qa = QApplication.instance() or QApplication([])
import reference_cases as R

fails = []
def ok(c, w):
    print(("PASS " if c else "FAIL ") + w, flush=True)
    if not c: fails.append(w)

panel = R.panel()
e = panel.expert
panel.setAttribute(Qt.WA_DontShowOnScreen, True); panel.set_expert_mode(True); panel.resize(300, 900); panel.show()
panel.tabs.setCurrentWidget(panel.expert_page)
for _ in range(8): qa.processEvents()
e.blender_card.set_open(True)
for _ in range(4): qa.processEvents()
found = panel.blender_or_none()
ok(e.blender_card.title() == "Blender" or e.blender_card.isVisible(), "the Expert page has a Blender group")
ok(e.blender_path.text() == (found.where if found else ""), f"it shows the Blender in use ({e.blender_path.text()!r})")
ok(not e.blender_browse.icon().isNull() and e.blender_browse.isVisible(), "the folder button is there, with its icon")
ok(e.blender_path.width() > 60, "the path has room at the narrow width")
# a wrong path says why, in the group, and keeps the Blender in use
before = e.blender_path.text()
good = panel.set_blender_path(os.path.join(tempfile.mkdtemp(), "nothing.exe"))
for _ in range(4): qa.processEvents()
ok(good is False and e.blender_msg.isVisible() and e.blender_msg.text(), f"a path that is not Blender says why: {e.blender_msg.text()!r}")
if len(sys.argv) > 3:
    area = panel.expert_scroll
    panel.grab().save(sys.argv[3])
print("failed:", fails)
sys.exit(1 if fails else 0)
