"""Getting Blender with one click, offline: the file for each system, the checksum, a safe unpacking, where the downloaded
Blender is found, and that the panel uses it only when there is no other.
argv: <ingetrazo-src> <render-studio repo>"""
import hashlib, io, os, sys, tempfile, zipfile
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ["RENDER_STUDIO_HOME"] = tempfile.mkdtemp()
SRC, REPO = [os.path.abspath(a) for a in sys.argv[1:3]]
sys.path[:0] = [SRC, REPO, os.path.join(REPO, "tests")]
from pathlib import Path
from PySide6.QtWidgets import QApplication
qa = QApplication.instance() or QApplication([])
from render_studio import blender_download as bd

fails = []
def ok(c, w):
    print(("PASS " if c else "FAIL ") + w, flush=True)
    if not c: fails.append(w)

v = bd.BLENDER_VERSION
ok(bd.asset_name(v, "win32", "AMD64") == f"blender-{v}-windows-x64.zip", "Windows x64: the zip")
ok(bd.asset_name(v, "win32", "ARM64") == f"blender-{v}-windows-arm64.zip", "Windows on ARM: its zip")
ok(bd.asset_name(v, "linux", "x86_64") == f"blender-{v}-linux-x64.tar.xz" and bd.asset_name(v, "linux", "aarch64") is None,
   "Linux x64: the tar.xz; Linux on ARM: none")
ok(bd.asset_name(v, "darwin", "arm64").endswith("macos-arm64.dmg") and bd.asset_name(v, "darwin", "x86_64").endswith("macos-x64.dmg"),
   "macOS: the dmg of its chip")
os.environ["SNAP"] = "/snap/x"
ok(not bd.supported(), "not offered in a Snap")
del os.environ["SNAP"]

listing = ("aa  blender-4.5.17-macos-arm64.dmg\nBB  blender-4.5.17-windows-x64.zip\n").encode()
real_open = bd._open
bd._open = lambda url, timeout=30.0: io.BytesIO(listing)
ok(bd.expected_sha256("blender-4.5.17-windows-x64.zip") == "bb", "the checksum is the one blender.org lists")
try:
    bd.expected_sha256("blender-4.5.17-linux-x64.tar.xz"); ok(False, "a file with no listed checksum is refused")
except bd.DownloadError:
    ok(True, "a file with no listed checksum is refused")
bd._open = real_open

tmp = Path(tempfile.mkdtemp())
z = tmp / "a.zip"
with zipfile.ZipFile(z, "w") as f:
    f.writestr("../evil.txt", "x")
dest = tmp / "out"; dest.mkdir()
try:
    bd._unpack_zip(z, dest); ok(False, "a zip with a path out of the folder is refused")
except bd.DownloadError:
    ok(not (tmp / "evil.txt").exists(), "a zip with a path out of the folder is refused, and nothing is written")

def fake(root, folder):
    d = root / folder; d.mkdir(parents=True, exist_ok=True)
    if sys.platform.startswith("win"): p = d / "blender.exe"
    elif sys.platform == "darwin": p = d / "Blender.app" / "Contents" / "MacOS" / "Blender"; p.parent.mkdir(parents=True)
    else: p = d / "blender"
    p.write_bytes(b""); return p
root = Path(tempfile.mkdtemp())
ok(bd.installed_executable(root) is None, "nothing downloaded: no Blender")
fake(root, "blender-4.2.1-x"); new = fake(root, "blender-4.5.17-x"); (root / ".download-abc").mkdir()
ok(bd.installed_executable(root) == str(new), "the newest downloaded Blender is found; half-made downloads are not")

# a damaged download is refused and leaves nothing behind
bd.install_root = lambda: tmp / "root"; bd.supported = lambda: True
bd.expected_sha256 = lambda n, version=bd.BLENDER_VERSION: "0" * 64
bd._fetch = lambda url, dest, p, c: (dest.write_bytes(b"x"), hashlib.sha256(b"x").hexdigest())[1]
try:
    bd.download_blender(); ok(False, "a damaged download is refused")
except bd.DownloadError as e:
    ok("damaged" in str(e) and not list((tmp / "root").iterdir()), "a damaged download is refused and leaves nothing behind")

# the panel: the downloaded Blender only when there is no other
import reference_cases as R
from core import render_blender as rb
panel = R.panel()
rb_find = rb.find_blender
rb.find_blender = lambda saved=None: None
bd.installed_executable = lambda root=None: str(new)
got = panel.blender()
ok(got is not None and got.command == [str(new)], "with no other Blender, the panel uses the downloaded one")
other = rb.BlenderFound(["x"], "x")
rb.find_blender = lambda saved=None: other
ok(panel.blender() is other, "with another Blender, that one wins")
rb.find_blender = rb_find

print("failed:", fails)
sys.exit(1 if fails else 0)
