#!/usr/bin/env python3
"""KeyframeSequence authoring for voxel-animal rigs (Motor6D part rigs from tools/voxel).

The .rbxmx writer follows the fwjelaa make-anim exporter format (method by fwjelaa, FWJ STUDIOS; see
CREDITS.md at the vault root). Poses are authored as joint offsets (= Motor6D.Transform):
translation in studs, rotation in degrees (CFrame.Angles order: R = Rx * Ry * Rz).

Library use:
    from kfs import Clip
    clip = Clip("CubeDog_Celebrate", rig_json_path, loop=False, priority="Action")
    clip.key(0.0, {})                                   # all joints at rest
    clip.key(0.25, {"Body": dict(t=(0, 0.5, 0), r=(-10, 0, 0)), "Tail": dict(r=(0, 30, 0))}, style="Cubic", dir="Out")
    clip.write("work/assets/animals/CubeDog/anims/Celebrate.rbxmx")

CLI (writes every clip of an animal's anims.py):
    python3 tools/anim/kfs.py work/assets/animals/<Id>
"""
from __future__ import annotations

import importlib.util
import json
import math
import sys
from pathlib import Path

STYLE_TOKEN = {"Linear": 0, "Constant": 1, "Elastic": 2, "Cubic": 3, "Bounce": 4, "CubicV2": 5}
DIR_TOKEN = {"In": 0, "Out": 1, "InOut": 2}
PRIORITY_TOKEN = {"Idle": 0, "Movement": 1, "Action": 2, "Action2": 3, "Action3": 4, "Action4": 5, "Core": 1000}
IDENTITY = [0, 0, 0, 1, 0, 0, 0, 1, 0, 0, 0, 1]


def _rot(rx: float, ry: float, rz: float) -> list[list[float]]:
    rx, ry, rz = (math.radians(a) for a in (rx, ry, rz))
    cx, sx, cy, sy, cz, sz = math.cos(rx), math.sin(rx), math.cos(ry), math.sin(ry), math.cos(rz), math.sin(rz)
    Rx = [[1, 0, 0], [0, cx, -sx], [0, sx, cx]]
    Ry = [[cy, 0, sy], [0, 1, 0], [-sy, 0, cy]]
    Rz = [[cz, -sz, 0], [sz, cz, 0], [0, 0, 1]]

    def mul(a, b):
        return [[sum(a[i][k] * b[k][j] for k in range(3)) for j in range(3)] for i in range(3)]

    return mul(mul(Rx, Ry), Rz)


def cframe(t=(0.0, 0.0, 0.0), r=(0.0, 0.0, 0.0)) -> list[float]:
    m = _rot(*r)
    vals = [t[0], t[1], t[2], m[0][0], m[0][1], m[0][2], m[1][0], m[1][1], m[1][2], m[2][0], m[2][1], m[2][2]]
    return [round(v, 6) for v in vals]


def _esc(s: str) -> str:
    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace('"', "&quot;")


class Clip:
    def __init__(self, name: str, rig_path: str | Path, loop: bool = False, priority: str = "Action"):
        rig = json.loads(Path(rig_path).read_text(encoding="utf-8"))
        self.name = name
        self.loop = loop
        self.priority = priority
        self.root = "Root"
        self.parents = {n: p["parent"] for n, p in rig["parts"].items()}
        self.joints = list(rig["order"])
        self.keyframes: list[dict] = []

    def key(self, time: float, poses: dict, style: str = "Cubic", dir: str = "InOut", markers=()):
        """poses: {joint: {"t": (x, y, z), "r": (rx, ry, rz), "style": ..., "dir": ...}}. Missing joints = rest."""
        out = {}
        for j in self.joints:
            p = poses.get(j, {})
            out[j] = {
                "cf": cframe(p.get("t", (0, 0, 0)), p.get("r", (0, 0, 0))),
                "style": p.get("style", style),
                "dir": p.get("dir", dir),
            }
        self.keyframes.append({"time": round(time, 4), "poses": out, "markers": list(markers)})
        return self

    @property
    def length(self) -> float:
        return max(k["time"] for k in self.keyframes) if self.keyframes else 0.0

    def check(self) -> list[str]:
        """Big rotation jumps between neighbouring keys interpolate badly: keep them under 60 deg."""
        issues = []
        ks = sorted(self.keyframes, key=lambda k: k["time"])
        if self.loop and ks and ks[0]["poses"] != ks[-1]["poses"]:
            issues.append("looping clip: first and last key differ")
        for a, b in zip(ks, ks[1:]):
            for j in self.joints:
                ra, rb = a["poses"][j]["cf"][3:], b["poses"][j]["cf"][3:]
                # angle between rotation matrices: trace(Ra^T Rb) = 1 + 2cos(theta)
                Ra = [ra[0:3], ra[3:6], ra[6:9]]
                Rb = [rb[0:3], rb[3:6], rb[6:9]]
                tr = sum(Ra[k][i] * Rb[k][i] for i in range(3) for k in range(3))
                ang = math.degrees(math.acos(max(-1.0, min(1.0, (tr - 1) / 2))))
                if ang > 60:
                    issues.append(f"{j}: {ang:.0f} deg between t={a['time']} and t={b['time']} (split the key)")
        return issues

    def write(self, path: str | Path):
        ref = [0]

        def item(cls: str, props: str, children: str) -> str:
            ref[0] += 1
            return f'<Item class="{cls}" referent="RBX{ref[0]}"><Properties>{props}</Properties>{children}</Item>'

        def cf_xml(name: str, c: list[float]) -> str:
            tags = ["X", "Y", "Z", "R00", "R01", "R02", "R10", "R11", "R12", "R20", "R21", "R22"]
            return f'<CoordinateFrame name="{name}">' + "".join(f"<{t}>{v}</{t}>" for t, v in zip(tags, c)) + "</CoordinateFrame>"

        children_of: dict[str, list[str]] = {}
        for child, parent in self.parents.items():
            children_of.setdefault(parent, []).append(child)

        def pose_xml(part: str, poses: dict) -> str:
            keyed = part in poses
            p = poses.get(part, {"cf": IDENTITY, "style": "Linear", "dir": "In"})
            kids = "".join(pose_xml(c, poses) for c in children_of.get(part, []))
            props = (f'<string name="Name">{_esc(part)}</string>' + cf_xml("CFrame", p["cf"])
                     + f'<token name="EasingDirection">{DIR_TOKEN[p["dir"]]}</token>'
                     + f'<token name="EasingStyle">{STYLE_TOKEN[p["style"]]}</token>'
                     + f'<float name="Weight">{1 if keyed else 0}</float>')
            return item("Pose", props, kids)

        kfs = []
        for k in sorted(self.keyframes, key=lambda k: k["time"]):
            inner = pose_xml(self.root, k["poses"])
            for name, value in k["markers"]:
                inner += item("KeyframeMarker", f'<string name="Name">{_esc(name)}</string>'
                              f'<string name="Value">{_esc(value)}</string>', "")
            kfs.append(item("Keyframe", f'<string name="Name">Keyframe</string><float name="Time">{k["time"]}</float>', inner))
        root = item("KeyframeSequence",
                    f'<string name="Name">{_esc(self.name)}</string>'
                    f'<bool name="Loop">{"true" if self.loop else "false"}</bool>'
                    f'<token name="Priority">{PRIORITY_TOKEN[self.priority]}</token>', "".join(kfs))
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text('<roblox xmlns:xmime="http://www.w3.org/2005/05/xmlmime" version="4">' + root + "</roblox>",
                        encoding="utf-8")
        return path


def main():
    animal_dir = Path(sys.argv[1])
    spec = importlib.util.spec_from_file_location("anims", animal_dir / "anims.py")
    mod = importlib.util.module_from_spec(spec)
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    spec.loader.exec_module(mod)
    for clip in mod.clips(animal_dir / "rig.json"):
        out = clip.write(animal_dir / "anims" / f"{clip.name}.rbxmx")
        issues = clip.check()
        print(json.dumps({"clip": clip.name, "length": clip.length, "keys": len(clip.keyframes),
                          "file": str(out), "issues": issues}))


if __name__ == "__main__":
    main()
