"""Face expressions on the clip side (2026-12-02): Face markers survive kfs / smooth into the .rbxmx, and the
clipcheck face gate (unknown names, one marker per time, loop continuity, face files, own page, static Face).

    uv run --no-project --with pytest --with pillow python -m pytest "tools/anim/tests/test_face_gate.py" -q
"""
import json
import sys
from pathlib import Path

from PIL import Image

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
sys.path.insert(0, str(HERE.parents[1] / "voxel"))
import anim_port as AP  # noqa: E402
import clipcheck  # noqa: E402
import smooth  # noqa: E402
from kfs import Clip  # noqa: E402

NAMES = ["Neutral", "Blink", "Focus"]


def rig(tmp: Path, expressions=True, face_page_parts=("Face",)) -> Path:
    r = {"id": "T", "grid": 0.1, "order": ["Body", "Head", "Face"],
         "parts": {"Body": {"parent": "Root", "pivot": [0, 0.3, 0], "atlas": 1},
                   "Head": {"parent": "Body", "pivot": [0, 0.6, -0.2], "atlas": 1},
                   "Face": {"parent": "Head", "pivot": [0, 0.8, -0.6], "atlas": 2}},
         "atlases": [{"file": "atlas.png", "width": 128, "height": 64, "parts": ["Body", "Head"]},
                     {"file": "atlas_p2.png", "width": 64, "height": 64, "parts": list(face_page_parts)}]}
    if expressions:
        r["expressions"] = {"part": "Face", "page": 2, "default": "Neutral", "names": NAMES,
                            "files": {"Blink": "face_Blink.png", "Focus": "face_Focus.png"}}
        for n in ("Blink", "Focus"):
            for suffix, mode in (("", "RGBA"), ("_keep", "L")):
                Image.new(mode, (64, 64)).save(tmp / f"face_{n}{suffix}.png")
    (tmp / "rig.json").write_text(json.dumps(r), encoding="utf-8")
    return tmp / "rig.json"


def clip_file(tmp: Path, name: str, rig_path: Path, beats, loop=False) -> dict:
    c = Clip(f"T_{name}", rig_path, loop=loop)
    for t, poses, markers in beats:
        c.key(t, poses, markers=markers)
    return AP.load_clip(str(c.write(tmp / "anims" / f"T_{name}.rbxmx")))


def test_face_markers_pass_through_kfs_and_smooth(tmp_path):
    rp = rig(tmp_path)
    one = clip_file(tmp_path, "Eat", rp, [(0.0, {}, [("Face", "Focus")]), (0.4, {}, [("Face", "Blink"), ("Fx", "FxA")]),
                                          (1.0, {}, [])])
    assert one["markers"] == [{"time": 0.0, "name": "Face", "value": "Focus"},
                              {"time": 0.4, "name": "Face", "value": "Blink"},
                              {"time": 0.4, "name": "Fx", "value": "FxA"}]
    loop = smooth.loop("T", rp, "Idle", 2.0, lambda t: {}, "Idle",
                       markers=[(0.5, "Face", "Blink"), (0.65, "Face", "Neutral"), (2.0, "Face", "Neutral")])
    loaded = AP.load_clip(str(loop.write(tmp_path / "anims" / "T_Idle.rbxmx")))
    got = [(round(m["time"], 3), m["name"], m["value"]) for m in loaded["markers"]]
    assert got == [(0.0, "Face", "Neutral"), (0.5, "Face", "Blink"), (0.656, "Face", "Neutral")]  # nearest key
    one_shot = smooth.oneshot("T", rp, "Celebrate", [(0.0, {}, [("Face", "Focus")]), (0.5, {}, [("Face", "Blink")]),
                                                     (1.0, {})])
    loaded = AP.load_clip(str(one_shot.write(tmp_path / "anims" / "T_Celebrate.rbxmx")))
    assert [(m["time"], m["value"]) for m in loaded["markers"]] == [(0.0, "Focus"), (0.5, "Blink")]


def test_no_expressions_no_checks(tmp_path):
    rp = rig(tmp_path, expressions=False)
    clips = {"Eat": clip_file(tmp_path, "Eat", rp, [(0.0, {}, [("Face", "Anything")]), (1.0, {}, [])])}
    assert clipcheck.face_check(tmp_path, clips) == (None, [])


def test_clean_face_clips(tmp_path):
    rp = rig(tmp_path)
    clips = {
        "Idle": clip_file(tmp_path, "Idle", rp, [(0.0, {}, []), (0.5, {}, [("Face", "Blink")]),
                                                 (0.65, {}, [("Face", "Neutral")]), (2.0, {}, [])], loop=True),
        "Run": clip_file(tmp_path, "Run", rp, [(0.0, {}, [("Face", "Focus")]), (0.6, {}, [])], loop=True),
        "Eat": clip_file(tmp_path, "Eat", rp, [(0.0, {}, [("Face", "Focus")]), (0.5, {"Head": {"r": (10, 0, 0)}},
                                                                                  [("Face", "Blink")]), (1.0, {}, [])]),
    }
    line, issues = clipcheck.face_check(tmp_path, clips)
    assert issues == []
    assert line == "face: 3 expressions (Neutral, Blink, Focus), 5 Face markers in 3 clip(s)"


def test_face_gate_findings(tmp_path):
    rp = rig(tmp_path)
    clips = {
        "Idle": clip_file(tmp_path, "Idle", rp, [(0.0, {}, []), (1.0, {}, [("Face", "Focus")]), (2.0, {}, [])],
                          loop=True),
        "Eat": clip_file(tmp_path, "Eat", rp, [(0.0, {}, [("Face", "Grin")]),
                                               (0.5, {}, [("Face", "Blink"), ("Face", "Focus")]), (1.0, {}, [])]),
        "Spawn": clip_file(tmp_path, "Spawn", rp, [(0.0, {}, []), (0.5, {"Face": {"r": (0, 5, 0)}}, []),
                                                   (1.0, {}, [])]),
    }
    (tmp_path / "face_Focus_keep.png").unlink()
    Image.new("RGBA", (32, 32)).save(tmp_path / "face_Blink.png")
    _, issues = clipcheck.face_check(tmp_path, clips)
    text = "\n".join(issues)
    assert "Idle loops from Focus (last marker, 1 s) back to Neutral at 0 s" in text
    assert "Eat: Face marker 'Grin' at 0 s is not an expression (Neutral, Blink, Focus)" in text
    assert "Eat: 2 Face markers at 0.5 s" in text
    assert "Spawn moves the static Face at 0.5 s" in text
    assert "face_Focus_keep.png is missing" in text
    assert "face_Blink.png is (32, 32), the Face page is (64, 64)" in text
    assert len(issues) == 6


def test_face_must_be_alone_on_its_page(tmp_path):
    rig(tmp_path, face_page_parts=("Face", "Head"))
    _, issues = clipcheck.face_check(tmp_path, {})
    assert issues == ['face: Face is not alone on its atlas page 2 (spec "ownPage": true, then rebuild)']
