"""Voxel prop rules, bpy-free (check.py, blender_check.py and blender_export.py use them).

Objects of a voxel prop <Name> (tools/voxel/blender_prop.py): <Name>, <Name>_P2.._P4 (extra opaque atlas pages),
<Name>_Glass (see-through, asset.json "glass": {"transparency": 0.2-0.7}), <Name>_Neon (glowing cells). Glass cells
must be pale: mean lightness >= 0.6 and mean saturation <= 0.35 (dark or saturated cells look muddy behind glass,
Catching Animals). Lightness = (max + min) / 2, saturation = (max - min) / max (HSV), over the drawn texels
(alpha > 0.5) of the glass atlas, 0-1 floats.
"""
from __future__ import annotations

import re

GLASS_TRANSPARENCY = (0.2, 0.7)
PALE_LIGHTNESS = 0.6
PALE_SATURATION = 0.35
MAX_PAGES = 4
LIGHT_TYPES = ("PointLight",)
LIGHT_RANGE = (0, 60)        # Roblox PointLight.Range is at most 60 [Docs]
LIGHT_BRIGHTNESS = (0, 10)   # [Rule of thumb] 1-3 reads as a lamp; higher washes the prop out
HEX = re.compile(r"^#[0-9A-Fa-f]{6}$")


def object_role(name: str, obj: str) -> str | None:
    """"opaque" | "glass" | "neon" for an allowed object name of prop `name`, else None."""
    if obj == name:
        return "opaque"
    if obj == f"{name}_Glass":
        return "glass"
    if obj == f"{name}_Neon":
        return "neon"
    m = re.fullmatch(re.escape(name) + r"_P(\d+)", obj)
    return "opaque" if m and 2 <= int(m.group(1)) <= MAX_PAGES else None


def glass_stats(pixels) -> dict:
    """Mean lightness / saturation of the drawn texels of an RGBA float array (any shape ending in 4)."""
    import numpy as np
    px = np.asarray(pixels, dtype=float).reshape(-1, 4)
    px = px[px[:, 3] > 0.5][:, :3]
    if not len(px):
        return {"lightness": 0.0, "saturation": 0.0, "texels": 0}
    hi, lo = px.max(axis=1), px.min(axis=1)
    sat = np.where(hi > 0, (hi - lo) / np.where(hi > 0, hi, 1), 0.0)
    return {"lightness": round(float(((hi + lo) / 2).mean()), 3), "saturation": round(float(sat.mean()), 3),
            "texels": int(len(px))}


def glass_problems(name: str, objects: list[str], glass: dict | None, stats: dict | None) -> list[str]:
    obj = f"{name}_Glass"
    has = obj in objects
    if has and not glass:
        return [f'object {obj} but asset.json has no "glass": {{"transparency": 0.4}}']
    if glass and not has:
        return [f'asset.json "glass" but no object {obj}']
    if not has:
        return []
    fails = []
    t = glass.get("transparency") if isinstance(glass, dict) else None
    lo, hi = GLASS_TRANSPARENCY
    if not isinstance(t, (int, float)) or isinstance(t, bool) or not lo <= t <= hi:
        fails.append(f"glass transparency {t!r} outside {lo}–{hi}")
    if not stats or not stats.get("texels"):
        return fails + [f"object {obj}: its texture has no drawn texels"]
    if stats["lightness"] < PALE_LIGHTNESS:
        fails.append(f"glass cells too dark: mean lightness {stats['lightness']:.2f} < {PALE_LIGHTNESS} "
                     "(dark cells look muddy behind glass)")
    if stats["saturation"] > PALE_SATURATION:
        fails.append(f"glass cells too saturated: mean saturation {stats['saturation']:.2f} > {PALE_SATURATION} "
                     "(pale tints only)")
    return fails


def _in(v, lo_hi) -> bool:
    lo, hi = lo_hi
    return isinstance(v, (int, float)) and not isinstance(v, bool) and lo < v <= hi


def light_problems(light, objects: list[str]) -> list[str]:
    if light is None:
        return []
    if not isinstance(light, dict):
        return ["light must be an object {type, color, range, brightness, at}"]
    fails = []
    if light.get("type") not in LIGHT_TYPES:
        fails.append(f"light type {light.get('type')}: only {', '.join(LIGHT_TYPES)}")
    if not isinstance(light.get("color"), str) or not HEX.match(light["color"]):
        fails.append(f"light color {light.get('color')!r} must be #RRGGBB")
    if not _in(light.get("range"), LIGHT_RANGE):
        fails.append(f"light range {light.get('range')} outside {LIGHT_RANGE[0]}–{LIGHT_RANGE[1]} (> 0)")
    if not _in(light.get("brightness"), LIGHT_BRIGHTNESS):
        fails.append(f"light brightness {light.get('brightness')} outside "
                     f"{LIGHT_BRIGHTNESS[0]}–{LIGHT_BRIGHTNESS[1]} (> 0)")
    if light.get("at") not in objects:
        fails.append(f"light at {light.get('at')}: not an object of the prop (have {', '.join(objects)})")
    return fails
