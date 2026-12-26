# SPDX-License-Identifier: GPL-3.0-or-later
"""The material that travels inside a preset, for a style that paints the whole model with one.

It is an ``.igmat`` (IngeTrazo's own material file, with Render Studio's settings for it: see ``material_tools``) kept as
``assets/material.igmat``. A preset comes from anywhere, so what is inside is not taken as it is: :func:`clean` writes the
file anew with one material, only its pictures, and nothing that points to a file outside it. A path left there would be read
on opening it (over the network too, on Windows), and one of this computer would say its folders to whoever gets the preset.

A material edited in Blender carries a small ``.blend``. That stays in one's own presets and never travels: it is neither
written in an exported preset nor taken from an imported one, and the material is then as its settings say.

Pure Python: no Qt, nothing of IngeTrazo.
"""
from __future__ import annotations

import hashlib
import io
import json
import math
import zipfile

MEMBER = "assets/material.igmat"
MAX_FILE = 400 * 1024 * 1024
MAX_INSIDE = 600 * 1024 * 1024                  # everything it holds, unpacked
MAX_DOC = 8 * 1024 * 1024
MAX_MEMBERS = 64
FORMAT = 1
_DOC = "material.json"
_SETTINGS = "render_studio"
_PACKAGE = "rs-blender/material.blend"
_FOLDERS = ("textures/", "rs-maps/")
_PICTURES = (".png", ".jpg", ".jpeg", ".webp", ".bmp", ".tif", ".tiff", ".gif", ".tga", ".exr", ".hdr")
_REFERENCES = ("path", "base", "embed", "base_embed", "file", "filepath")      # the keys that name a file
_OWN = ("name", "color", "texture", "opacity", "finish", "render", "maps", _SETTINGS)
_EPOCH = (1980, 1, 1, 0, 0, 0)


def _no(word):
    raise ValueError(f"not a number: {word}")


def _open(data: bytes):
    """``(archive, its first material)``; ValueError when it is not a material file or it is too big."""
    if len(data) > MAX_FILE:
        raise ValueError("too big")
    z = zipfile.ZipFile(io.BytesIO(data))
    infos = z.infolist()
    if len(infos) > MAX_MEMBERS or sum(i.file_size for i in infos) > MAX_INSIDE:
        raise ValueError("too big")
    if z.getinfo(_DOC).file_size > MAX_DOC:
        raise ValueError("too big")
    doc = json.loads(z.read(_DOC).decode("utf-8"), parse_constant=_no)
    if not isinstance(doc, dict) or not isinstance(doc.get("format"), int) or doc["format"] > FORMAT:
        raise ValueError("another format")
    found = doc.get("materials")
    mat = found[0] if isinstance(found, list) and found else None
    if not isinstance(mat, dict) or not isinstance(mat.get("name"), str) or not mat["name"].strip():
        raise ValueError("no material")
    return z, mat


def _numbers(value, count: int) -> list | None:
    if not isinstance(value, list) or len(value) < count:
        return None
    if not all(isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v) for v in value[:count]):
        return None
    return [min(1.0, max(0.0, float(v))) for v in value[:count]]


def _is_picture(member, names) -> bool:
    return (isinstance(member, str) and member in names and member.startswith(_FOLDERS) and ".." not in member
            and "\\" not in member and member.lower().endswith(_PICTURES))


def _scrub(node, names, used: set):
    """``node`` without the references to files that are not pictures of this archive; ``used`` gets those that are."""
    if isinstance(node, dict):
        out = {}
        for key, value in node.items():
            if key in _REFERENCES:
                if _is_picture(value, names):
                    used.add(value)
                    out[key] = value
                continue
            out[key] = _scrub(value, names, used)
        return out
    if isinstance(node, list):
        return [_scrub(v, names, used) for v in node]
    return node


def _size(value) -> float:
    ok = isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value) and 1e-4 <= abs(value) <= 1e5
    return float(value) if ok else 1.0


def clean(data: bytes, keep_blender: bool = False) -> bytes | None:
    """The material file ``data`` written anew with its first material and nothing else, or None when it is not one (or
    nothing is left to paint with). ``keep_blender``: also what was made of it in Blender."""
    try:
        z, raw = _open(data)
        with z:
            names = set(z.namelist())
            used: set = set()
            raw = {k: raw[k] for k in _OWN if raw.get(k) is not None}
            spec = raw.pop(_SETTINGS, None)
            spec = dict(spec) if isinstance(spec, dict) else {}
            package = spec.pop("blender", None)
            mat = _scrub(raw, names, used)
            mat["name"] = " ".join(raw["name"].split())[:120]
            colour = _numbers(mat.pop("color", None), 3)
            if colour:
                mat["color"] = colour
            if "opacity" in mat:
                mat["opacity"] = (_numbers([mat["opacity"]], 1) or [1.0])[0]
            if not isinstance(mat.get("finish", ""), str):
                mat.pop("finish")
            for key in ("render", "maps"):
                if not isinstance(mat.get(key, {}), dict):
                    mat.pop(key)
            texture = mat.pop("texture", None)
            if isinstance(texture, dict) and texture.get("embed"):
                mat["texture"] = dict(texture, sw=_size(texture.get("sw", 1.0)), sh=_size(texture.get("sh", 1.0)))
            if not colour and "texture" not in mat:
                return None
            spec = _scrub(spec, names, used)
            extra = {}
            if keep_blender and isinstance(package, dict):
                spec["blender"] = package
                if package.get("file") == _PACKAGE and _PACKAGE in names:
                    extra[_PACKAGE] = z.read(_PACKAGE)
            if spec:
                mat[_SETTINGS] = spec
            entries = [(_DOC, json.dumps({"format": FORMAT, "materials": [mat]}, ensure_ascii=False, indent=1).encode("utf-8"),
                        zipfile.ZIP_DEFLATED)]
            entries += [(m, z.read(m), zipfile.ZIP_STORED) for m in sorted(used)]
            entries += [(m, d, zipfile.ZIP_STORED) for m, d in extra.items()]
    except (OSError, KeyError, ValueError, TypeError, AttributeError, RuntimeError, RecursionError, NotImplementedError, EOFError,
            zipfile.BadZipFile, zipfile.zlib.error):
        return None
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w") as made:
        for member, blob, how in entries:
            info = zipfile.ZipInfo(member, date_time=_EPOCH)
            info.compress_type = how
            made.writestr(info, blob)
    return out.getvalue()


def has_blender(data: bytes | None) -> bool:
    """Whether the material carries what was made of it in Blender."""
    try:
        z, mat = _open(data or b"")
        z.close()
        return bool((mat.get(_SETTINGS) or {}).get("blender"))
    except (OSError, KeyError, ValueError, AttributeError, RuntimeError, zipfile.BadZipFile):
        return False


def fingerprint(data: bytes | None) -> str:
    """The same for two materials that paint the same, whatever their names and those of their pictures; "" for none."""
    try:
        z, mat = _open(data or b"")
        with z:
            names = set(z.namelist())

            def by_content(node):
                if isinstance(node, dict):
                    return {k: by_content(v) for k, v in node.items()}
                if isinstance(node, list):
                    return [by_content(v) for v in node]
                if isinstance(node, str) and node in names:
                    return hashlib.sha1(z.read(node)).hexdigest()
                return node
            told = by_content({k: v for k, v in mat.items() if k != "name"})
    except (OSError, KeyError, ValueError, RuntimeError, zipfile.BadZipFile):
        return ""
    return hashlib.sha1(json.dumps(told, sort_keys=True).encode("utf-8")).hexdigest()
