# SPDX-License-Identifier: GPL-3.0-or-later
"""How bright the camera sees the sky. IngeTrazo's day sky links the Background's
Strength, so the socket's own value (1.0) says nothing: read as it is, the clouds
came out dark and the ground's horizon too bright.
Runs without Blender: python tests/test_sky_strength_offline.py <IngeTrazo source> <this repository>"""
import ast
import sys
from pathlib import Path
from types import SimpleNamespace

repo = Path(sys.argv[2] if len(sys.argv) > 2 else ".").resolve()
tree = ast.parse((repo / "render_studio" / "blender" / "studio_scene.py").read_text(encoding="utf-8"))
node = next(n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "_seen_strength")
ns = {"core": {"SKY_SEEN": 0.12}}
exec(compile(ast.Module(body=[node], type_ignores=[]), "studio_scene", "exec"), ns)


def background(value, linked):
    return SimpleNamespace(inputs={"Strength": SimpleNamespace(default_value=value, is_linked=linked)})


assert ns["_seen_strength"](background(1.0, True)) == 0.12      # the day sky: read from the render script
assert ns["_seen_strength"](background(1.0, False)) == 1.0      # a plain world keeps its own
print("OK")
