# SPDX-License-Identifier: GPL-3.0-or-later
"""«Highlights»: the curve (same sum as the compositor nodes), the clamping and the saving of the slider.
Runs without Blender or Qt: python tests/test_highlights_offline.py <IngeTrazo source> <this repository>"""
import ast
import sys
from pathlib import Path

repo = Path(sys.argv[2] if len(sys.argv) > 2 else ".").resolve()
sys.path.insert(0, str(repo))
from render_studio import params as P, presets, settings_store as S

fails = []
def ok(c, w):
    print(("PASS " if c else "FAIL ") + w, flush=True)
    if not c: fails.append(w)

# studio_scene imports bpy: take the curve and its two constants out of the source, as the other offline tests do
tree = ast.parse((repo / "render_studio" / "blender" / "studio_scene.py").read_text(encoding="utf-8"))
body = [n for n in tree.body if (isinstance(n, ast.FunctionDef) and n.name == "highlight_curve")
        or (isinstance(n, ast.Assign) and getattr(n.targets[0], "id", "") in ("HIGHLIGHT_KNEE", "HIGHLIGHT_REACH"))]
ns = {}
exec(compile(ast.Module(body=body, type_ignores=[]), "studio_scene", "exec"), ns)
curve, KNEE = ns["highlight_curve"], ns["HIGHLIGHT_KNEE"]
close = lambda a, b: abs(a - b) < 1e-9

# -- the curve
ok(all(close(curve(x, 0.0), x) for x in (0.0, 0.18, 0.6, 1.0, 16.0)), "amount 0 changes nothing")
ok(all(close(curve(x, a), x) for x in (0.0, 0.18, KNEE) for a in (0.2, 1.0)), "up to the knee nothing changes (mid-grey stays)")
ok(all(curve(x, 0.5) < x for x in (1.0, 4.0, 16.0)), "above the knee the light is brought down")
ok(all(curve(x, 1.0) < curve(x, 0.5) for x in (1.0, 4.0, 16.0)), "more amount, more reduction")
xs = [0.0, 0.3, 0.6, 0.8, 1.0, 2.0, 4.0, 16.0, 100.0]
for a in (0.25, 1.0):
    ys = [curve(x, a) for x in xs]
    ok(all(b > c for b, c in zip(ys[1:], ys)), f"amount {a}: still rising (brighter in stays brighter out)")
ok(curve(1000.0, 1.0) < 2.5, "it is bounded: even a very bright sun does not go past a light grey")
ok(close(curve(0.3, 1.0, 1.0), 0.3) and curve(0.5, 1.0, 1.0) < 0.5 and close(curve(0.5, 1.0, -1.0), 0.5),
   "the knee follows the view's exposure: at +1 EV it is 0.3 in the scene's light, at -1 EV 1.2")
ok(close(curve(3.0, 0.5), 0.6 + 2.4 / (1 + 0.5 * 2.4)), "the sum itself: knee + excess / (1 + amount × excess / reach)")

# -- the slider in the register
ok("image.highlights" in P.BY_KEY and P.SLIDER_KEYS["image.highlights"] == "highlights", "it is a setting of the register and a slider of the old format")
ok("highlights" in presets.SLIDERS and "highlights" in presets.SIMPLE_SLIDERS, "it is a slider of the panel and of the simple view")
ok(P.defaults()["image.highlights"] is None and presets.SLIDERS["highlights"][3] == 0.0 and presets.apply_sliders({}, {}).get("highlights") is None,
   "untouched by default, like every slider (and 0 is off)")
ok(P.BY_KEY["image.highlights"].simple, "the simple view shows it")

# -- clamping and the render block
ok(presets.apply_sliders({}, {"highlights": 5})["highlights"] == 1.0 and presets.apply_sliders({}, {"highlights": -2})["highlights"] == 0.0,
   "a value outside 0..1 is clamped when it goes into the render block")
ok("highlights" not in presets.apply_sliders({}, {"highlights": None}), "none leaves the block as it was")

# -- saving: the document keeps it, clamped, and an old document without it stays off
for given, want in ((0.4, 0.4), (9, 1.0), (-3, 0.0), ("junk", None)):
    got = S.clean({"look": "clear", "sliders": {"highlights": given}})["sliders"].get("highlights")
    ok(got == want, f"saved {given!r} → {got!r}")
ok("highlights" not in S.clean({"look": "clear", "sliders": {"exposure_bias": 0.5}})["sliders"], "a document from before has no value (so it is off)")
ok(S.clean(S.clean({"look": "clear", "sliders": {"highlights": 0.7}}))["sliders"]["highlights"] == 0.7, "cleaning twice gives the same")

print("\n%d failed" % len(fails) if fails else "\nall passed")
sys.exit(1 if fails else 0)
