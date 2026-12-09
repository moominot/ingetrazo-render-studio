# SPDX-License-Identifier: GPL-3.0-or-later
"""The engine probe does not count an integrated AMD graphics through HIP
(Cycles there can hang the card), and still counts discrete cards.
Runs without Blender: python tests/test_engine_probe_igpu_offline.py <IngeTrazo source> <this repository>"""
import ast
import os
import sys
import types
from pathlib import Path

repo = Path(sys.argv[2] if len(sys.argv) > 2 else ".").resolve()
src = (repo / "render_studio" / "engine_probe.py").read_text(encoding="utf-8")
script = None
for node in ast.parse(src).body:
    if isinstance(node, ast.Assign) and getattr(node.targets[0], "id", "") == "SCRIPT":
        script = eval(compile(ast.Expression(node.value), "probe", "eval"), {"_MARK": "M"})
assert script, "SCRIPT not found"
ns = {}
exec(script.split("found = ")[0].replace("import bpy\n", ""), ns)
usable = ns["usable"]


def dev(name, type_="HIP"):
    return types.SimpleNamespace(name=name, type=type_)


os.environ.pop("INGETRAZO_BLENDER_IGPU", None)
for name in ("AMD Radeon 780M Graphics", "AMD Radeon 680M", "AMD Radeon 890M Graphics", "AMD Radeon 8060S Graphics",
             "AMD Radeon Graphics", "AMD Radeon(TM) Graphics", "AMD Radeon Vega 8 Graphics"):
    assert not usable(dev(name), "HIP"), name
for name in ("AMD Radeon RX 7900 XTX", "AMD Radeon RX 6800M", "AMD Radeon RX 7600S", "AMD Radeon PRO W7900",
             "AMD Radeon Pro W6800", "AMD Radeon VII"):
    assert usable(dev(name), "HIP"), name
assert usable(dev("AMD Radeon Graphics", "METAL"), "METAL")
assert not usable(dev("AMD Radeon RX 7900 XTX", "HIP"), "CUDA")
os.environ["INGETRAZO_BLENDER_IGPU"] = "1"
assert usable(dev("AMD Radeon 780M Graphics"), "HIP")
print("OK")
