"""Face expressions in the install bundle (2026-12-02): "face" from rig.json "expressions" and the ledger; a bundle
without expressions has no "face" key.

    uv run --no-project --with pytest --with pillow python -m pytest "tools/roblox/tests/test_bundle_face.py" -q
"""
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
sys.path.insert(0, str(HERE.parents[1] / "anim"))
import biome_bundle as BB  # noqa: E402
from kfs import Clip  # noqa: E402

DATA = {"biome": "B", "biomeName": "B", "biomeIndex": 1, "world": "W", "worldId": "W", "worldIndex": 1}
ANIMAL = {"id": "Bat", "name": "Bat", "rarity": "Rare", "rarityIndex": 3, "rig": "flyer", "trait": "t", "story": "s",
          "size": 10, "neon": [], "fx": []}


def animal(root: Path, expressions: bool) -> None:
    d = root / "assets" / "animals" / "Bat"
    (d / "anims").mkdir(parents=True)
    rig = {"id": "Bat", "order": ["Body", "Face"],
           "parts": {"Body": {"parent": "Root", "pivot": [0, 0, 0], "atlas": 1},
                     "Face": {"parent": "Body", "pivot": [0, 1, 0], "atlas": 2}},
           "atlases": [{"file": "atlas.png", "parts": ["Body"]}, {"file": "atlas_p2.png", "parts": ["Face"]}]}
    if expressions:
        rig["expressions"] = {"part": "Face", "page": 2, "default": "Neutral", "names": ["Neutral", "Blink"],
                              "files": {"Blink": "face_Blink.png"}}
    (d / "rig.json").write_text(json.dumps(rig), encoding="utf-8")
    (d / "anims.py").write_text('NOMINAL = {"Walk": 1.0, "Run": 2.0}\n', encoding="utf-8")
    for c in BB.CLIPS:
        clip = Clip(f"Bat_{c}", d / "rig.json", loop=c in ("Idle", "Walk", "Run"))
        clip.key(0.0, {}, markers=[("Face", "Blink")] if expressions else [])
        clip.key(1.0, {})
        clip.write(d / "anims" / f"Bat_{c}.rbxmx")


def test_bundle_without_expressions_has_no_face(tmp_path, monkeypatch):
    monkeypatch.setattr(BB, "ROOT", tmp_path)
    monkeypatch.setattr(BB, "WORK", tmp_path)
    animal(tmp_path, False)
    b = BB.bundle(DATA, ANIMAL, {})
    assert "face" not in b and "expressions" not in b["rigData"]


def test_bundle_face_textures_and_decals(tmp_path, monkeypatch):
    monkeypatch.setattr(BB, "ROOT", tmp_path)
    monkeypatch.setattr(BB, "WORK", tmp_path)
    animal(tmp_path, True)
    ledger = {"animals/Bat/face_Blink_Base": {"assetId": 11, "imageId": 21, "imageFor": 11},
              "animals/Bat/face_Blink_Golden": {"assetId": 12}}  # uploaded, image id not resolved yet
    b = BB.bundle(DATA, ANIMAL, ledger)
    assert b["face"] == {"part": "Face", "default": "Neutral", "names": ["Neutral", "Blink"],
                         "tex": {"Blink": {"Base": "rbxassetid://21", "Golden": "", "Crystal": "", "Spectral": ""}}}
    assert b["decals"] == {"animals/Bat/face_Blink_Golden": 12}
    assert b["clips"]["Eat"]["keyframes"][0]["markers"] == [["Face", "Blink"]]


def test_missing_files_with_work_outside_the_vault(tmp_path, monkeypatch):
    import pytest
    monkeypatch.setattr(BB, "ROOT", tmp_path / "vault")
    monkeypatch.setattr(BB, "WORK", tmp_path / "elsewhere")
    (tmp_path / "elsewhere" / "assets" / "animals" / "Bat").mkdir(parents=True)
    with pytest.raises(SystemExit) as e:
        BB.bundle(DATA, ANIMAL, {})
    assert "missing work/assets/animals/Bat/rig.json" in str(e.value)
