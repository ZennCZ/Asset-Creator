"""Face expressions in the uploader (2026-12-02): face_<Name>[_<Variant>].png rows and ledger keys.

    uv run --no-project --with pytest --with pillow python -m pytest "tools/upload/tests/test_face_upload.py" -q
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import biome_upload as BU  # noqa: E402


def write_rig(d: Path, expressions: dict | None):
    rig = {"parts": {"Face": {"atlas": 2}}, "atlases": [{"file": "atlas.png"}, {"file": "atlas_p2.png"}]}
    if expressions:
        rig["expressions"] = expressions
    (d / "rig.json").write_text(json.dumps(rig), encoding="utf-8")


def test_face_rows_follow_the_page_key_scheme(tmp_path):
    write_rig(tmp_path, {"part": "Face", "page": 2, "default": "Neutral", "names": ["Neutral", "Blink", "Ping"],
                         "files": {"Blink": "face_Blink.png", "Ping": "face_Ping.png"}})
    rows, problems = BU.face_rows(tmp_path, "Bat")
    assert problems == []
    assert [(p.name, kind, key) for p, kind, _, key in rows] == [
        ("face_Blink.png", "Decal", "animals/Bat/face_Blink_Base"),
        ("face_Blink_Golden.png", "Decal", "animals/Bat/face_Blink_Golden"),
        ("face_Blink_Crystal.png", "Decal", "animals/Bat/face_Blink_Crystal"),
        ("face_Blink_Spectral.png", "Decal", "animals/Bat/face_Blink_Spectral"),
        ("face_Ping.png", "Decal", "animals/Bat/face_Ping_Base"),
        ("face_Ping_Golden.png", "Decal", "animals/Bat/face_Ping_Golden"),
        ("face_Ping_Crystal.png", "Decal", "animals/Bat/face_Ping_Crystal"),
        ("face_Ping_Spectral.png", "Decal", "animals/Bat/face_Ping_Spectral"),
    ]


def test_no_expressions_no_rows(tmp_path):
    write_rig(tmp_path, None)
    assert BU.face_rows(tmp_path, "Bat") == ([], [])


def test_bad_expression_name_blocks(tmp_path):
    write_rig(tmp_path, {"part": "Face", "page": 2, "default": "Neutral", "names": ["Neutral", "../x"], "files": {}})
    rows, problems = BU.face_rows(tmp_path, "Bat")
    assert rows == [] and problems and "letters and digits" in problems[0]


def test_work_outside_the_vault_is_shown_as_work_path(tmp_path, monkeypatch):
    monkeypatch.setattr(BU, "ROOT", tmp_path / "vault")
    monkeypatch.setattr(BU, "WORK", tmp_path / "elsewhere")
    (tmp_path / "elsewhere" / "assets" / "animals" / "Bat").mkdir(parents=True)
    assert BU.rel(tmp_path / "elsewhere" / "assets" / "x.png") == "work/assets/x.png"
    assert BU.rel(tmp_path / "vault" / "tools" / "x.py") == "tools/x.py"
    _, _, problems = BU.items("Bat", None)
    assert problems == ["Bat: missing work/assets/animals/Bat/rig.json (page count unknown)"]
