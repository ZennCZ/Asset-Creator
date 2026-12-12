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
# Effects as data (asset.json "fx", 2026-12-12): the fields of packs/animal/06 VFX/Effect kinds.md with "part" = an
# object of the prop. A prop has no motions, so flowertrail (it needs one) and "motion" are out.
FX_KINDS = ("light", "sparkle", "puff", "dirt", "glowspores", "dew", "petals", "bloom", "sunburst", "glint")
FX_TEXTURE_KINDS = ("petals", "bloom")
FX_DIRS = ("Top", "Front", "Back", "Left", "Right", "Bottom")
FX_BURST = (6, 40)           # particles per :Emit, fired by game code (e.g. a chest opening) [Measured: animals 6-40]
FX_RATE = (0, 16)            # particles per second, always on (> 0) [Rule of thumb, Start – VFX phone budget]
FX_LIGHT_RANGE = LIGHT_RANGE  # studs (not x height as for animals)
FX_LIGHT_BRIGHTNESS = LIGHT_BRIGHTNESS
# phone budget for the whole prop [Rule of thumb]: lights count asset.json "light" too
FX_MAX_LIGHTS = 2
FX_MAX_STREAMS = 3           # always-on ("rate") emitters
FX_MAX_RATE_SUM = 24         # particles per second over all always-on emitters
FX_COMMON = ("name", "part", "kind", "color")
# classTarget / classCeiling of a voxel prop come from the voxel style's budgets.prop.classTris (greedy-meshed cubes,
# painted detail costs no tris), not from the low-poly lf.BUDGETS [Rule of thumb]
FX_PARTICLE_FIELDS = FX_COMMON + ("burst", "rate", "dir", "scale", "surface", "texture")
FX_LIGHT_FIELDS = FX_COMMON + ("range", "brightness", "pulse", "flash")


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


def _num(v) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def _fx_entry(e: dict, objects: list[str]) -> list[str]:
    who = f"fx {e.get('name')}"
    fails = []
    if not isinstance(e.get("name"), str) or not e["name"].startswith("Fx"):
        fails.append(f"{who}: name must start with Fx")
    if e.get("part") not in objects:
        fails.append(f"{who}: part {e.get('part')} is not an object of the prop (have {', '.join(objects)})")
    kind = e.get("kind")
    if kind not in FX_KINDS:
        fails.append(f"{who}: kind {kind} is not a prop kind ({', '.join(FX_KINDS)}; flowertrail needs a motion)")
    if not isinstance(e.get("color"), str) or not HEX.match(e["color"]):
        fails.append(f"{who}: color {e.get('color')!r} must be #RRGGBB")
    if "motion" in e:
        fails.append(f'{who}: props have no motions: remove "motion" ("rate" is always on, "burst" is fired by '
                     'game code)')
    if kind not in FX_KINDS:
        return fails
    allowed = FX_LIGHT_FIELDS if kind == "light" else FX_PARTICLE_FIELDS
    fails += [f"{who}: {k} is not a field of kind {kind}" for k in e if k not in allowed and k != "motion"]
    if kind == "light":
        if not _in(e.get("range"), FX_LIGHT_RANGE):
            fails.append(f"{who}: range {e.get('range')} outside {FX_LIGHT_RANGE[0]}–{FX_LIGHT_RANGE[1]} studs (> 0)")
        if not _in(e.get("brightness"), FX_LIGHT_BRIGHTNESS):
            fails.append(f"{who}: brightness {e.get('brightness')} outside "
                         f"{FX_LIGHT_BRIGHTNESS[0]}–{FX_LIGHT_BRIGHTNESS[1]} (> 0)")
        modes = [k for k in ("pulse", "flash") if k in e]
        if len(modes) != 1:
            fails.append(f'{who}: needs exactly one of "pulse" (seconds, always on) or "flash" (seconds, fired by '
                         'game code)')
        elif not (_num(e[modes[0]]) and e[modes[0]] > 0):
            fails.append(f"{who}: {modes[0]} {e[modes[0]]} must be seconds > 0")
        return fails
    modes = [k for k in ("burst", "rate") if k in e]
    if len(modes) != 1:
        fails.append(f'{who}: needs exactly one of "burst" ({FX_BURST[0]}–{FX_BURST[1]}, fired by game code with '
                     f':Emit) or "rate" (> 0 and ≤ {FX_RATE[1]} per second, always on)')
    elif modes == ["burst"]:
        b = e["burst"]
        if not (isinstance(b, int) and not isinstance(b, bool) and FX_BURST[0] <= b <= FX_BURST[1]):
            fails.append(f"{who}: burst {b} outside {FX_BURST[0]}–{FX_BURST[1]}")
    elif not _in(e["rate"], FX_RATE):
        fails.append(f"{who}: rate {e['rate']} outside {FX_RATE[0]}–{FX_RATE[1]} (> 0)")
    if "dir" in e and e["dir"] not in FX_DIRS:
        fails.append(f"{who}: dir {e['dir']} must be one of {', '.join(FX_DIRS)}")
    if "scale" in e and not (_num(e["scale"]) and e["scale"] > 0):
        fails.append(f"{who}: scale {e['scale']} must be a number > 0")
    if "surface" in e and not isinstance(e["surface"], bool):
        fails.append(f"{who}: surface must be true or false")
    if "texture" in e and kind not in FX_TEXTURE_KINDS:
        fails.append(f"{who}: texture is only for {', '.join(FX_TEXTURE_KINDS)}")
    return fails


def fx_problems(fx, objects: list[str], light=None) -> list[str]:
    """One actionable line per problem in asset.json "fx" (objects = the prop's objects; light = asset.json "light",
    counted in the phone budget)."""
    if not isinstance(fx, list):
        return [f"fx must be a list of effect objects, got {type(fx).__name__}"]
    fails, seen = [], set()
    for i, e in enumerate(fx, start=1):
        if not isinstance(e, dict):
            fails.append(f"fx entry {i} must be an object {{name, part, kind, color, ...}}")
            continue
        fails += _fx_entry(e, objects)
        n = e.get("name")
        if isinstance(n, str):  # a non-string name is reported by _fx_entry; it must not crash the set
            if n in seen:
                fails.append(f"fx {n}: name used twice")
            seen.add(n)
    entries = [e for e in fx if isinstance(e, dict)]
    lights = sum(1 for e in entries if e.get("kind") == "light")
    total = lights + (1 if light else 0)
    if total > FX_MAX_LIGHTS:
        where = f"{lights} in fx" + (' + asset.json "light"' if light else "")
        fails.append(f"phone budget: {total} lights ({where}), at most {FX_MAX_LIGHTS}")
    rates = [e["rate"] for e in entries if e.get("kind") != "light" and _num(e.get("rate"))]
    if len(rates) > FX_MAX_STREAMS:
        fails.append(f"phone budget: {len(rates)} always-on emitters (rate), at most {FX_MAX_STREAMS}: "
                     "make some a burst")
    if sum(rates) > FX_MAX_RATE_SUM:
        fails.append(f"phone budget: rates add up to {sum(rates):g} per second, at most {FX_MAX_RATE_SUM}")
    return fails


def class_tris(budget: dict, cls: str) -> tuple[int, int]:
    """(classTarget, classCeiling) of a voxel prop: the style's budgets.prop.classTris for its class; an unknown
    class (or a budget without the table) gets the style's tris ceiling for both."""
    hi = budget["tris"][1]
    target, ceiling = (budget.get("classTris") or {}).get(cls, (hi, hi))
    return target, ceiling
