"""Prop install bundles (tools/roblox/prop_bundle.py): page map from the export .mtl, ledger keys, atomic writes.

    uv run --no-project --with pytest --with pillow python -m pytest "tools/roblox/tests/test_prop_bundle.py" -q
"""
import json
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import prop_bundle as PB  # noqa: E402

SLUG = "iron-lantern-vox"
NAME = "IronLantern"
OBJECTS = [NAME, f"{NAME}_Glass", f"{NAME}_Neon"]
FX = [{"name": "FxFlameFlicker", "part": f"{NAME}_Neon", "kind": "light", "color": "#FFB46B", "range": 5,
       "brightness": 0.6, "pulse": 3},
      {"name": "FxEmbers", "part": f"{NAME}_Neon", "kind": "glowspores", "color": "#FFB46B", "rate": 4, "dir": "Top"}]
MTL = "".join(f"newmtl {o}_Atlas\nNs 22.5\nd 1.0\nmap_Kd {f}\n\n"
              for o, f in zip(OBJECTS, ["atlas.png", "atlas_p2.png", "atlas_p3.png"]))


def ledger_full(slug: str = SLUG) -> dict:
    return {f"props/{slug}/model": {"assetId": 100, "type": "Model"},
            f"props/{slug}/atlas": {"assetId": 201, "type": "Decal", "imageId": 301, "imageFor": 201},
            f"props/{slug}/atlas_p2": {"assetId": 202, "type": "Decal"},
            f"props/{slug}/atlas_p3": {"assetId": 203, "type": "Decal", "imageId": 999, "imageFor": 1}}  # stale


def vault(root: Path, slug: str = SLUG, name: str = NAME, ledger: dict | None = None, mtl: str | None = None) -> None:
    a = root / "assets" / "prop" / slug
    e = root / "exports" / "prop" / slug
    a.mkdir(parents=True)
    e.mkdir(parents=True)
    objects = [o.replace(NAME, name) for o in OBJECTS]
    asset = {"pack": "prop", "style": "voxel", "slug": slug, "name": name, "sizeStuds": 2.0, "collision": "Hull",
             "glass": {"transparency": 0.4},
             "light": {"type": "PointLight", "color": "#FFB46B", "range": 8, "brightness": 1.5, "at": objects[2]},
             "fx": [dict(f, part=objects[2]) for f in FX]}
    (a / "asset.json").write_text(json.dumps(asset), encoding="utf-8")
    (a / "gate.json").write_text(json.dumps({"ok": True, "measured": {"dims": [1.0, 0.8, 2.0]}}), encoding="utf-8")
    (e / "export_report.json").write_text(json.dumps({"objects": objects}), encoding="utf-8")
    (e / f"{name}.mtl").write_text((mtl or MTL).replace(NAME, name), encoding="utf-8")
    for f in ("atlas.png", "atlas_p2.png", "atlas_p3.png"):
        (e / f).write_bytes(b"png")
    led = root / "assets" / "ledger.json"
    old = json.loads(led.read_text(encoding="utf-8")) if led.exists() else {}
    old.update(ledger_full(slug) if ledger is None else ledger)
    led.write_text(json.dumps(old), encoding="utf-8")


@pytest.fixture
def work(tmp_path, monkeypatch):
    monkeypatch.setattr(PB, "WORK", tmp_path)
    return tmp_path


def test_page_map_from_mtl(tmp_path):
    mtl = tmp_path / "x.mtl"
    mtl.write_text("# Blender\nnewmtl A_Atlas\nmap_Kd atlas.png\n\nnewmtl Other\nmap_Kd skip.png\n"
                   "newmtl A_P2_Atlas\nKd 1 1 1\nmap_Kd sub/atlas_p2.png\n", encoding="utf-8")
    assert PB.page_map(mtl) == {"A": "atlas.png", "A_P2": "atlas_p2.png"}


def test_bundle_parts_textures_and_carried_fields(work):
    vault(work)
    (b,) = PB.run([SLUG])
    assert b["parts"] == {
        NAME: {"page": 1, "key": f"props/{SLUG}/atlas", "decal": 201, "tex": "rbxassetid://301"},
        f"{NAME}_Glass": {"page": 2, "key": f"props/{SLUG}/atlas_p2", "decal": 202, "tex": ""},
        f"{NAME}_Neon": {"page": 3, "key": f"props/{SLUG}/atlas_p3", "decal": 203, "tex": ""},  # imageFor stale
    }
    assert b["decals"] == {f"props/{SLUG}/atlas_p2": 202, f"props/{SLUG}/atlas_p3": 203}
    assert b["fx"] == FX and b["light"]["at"] == f"{NAME}_Neon" and b["glass"] == {"transparency": 0.4}
    assert b["model"] == 100 and b["collision"] == "Hull"
    assert b["dims"] == [1.0, 2.0, 0.8] and b["heightStuds"] == 2.0  # Blender z-up -> Roblox Y
    written = json.loads((work / "roblox" / "props" / f"{NAME}.json").read_text(encoding="utf-8"))
    assert written == b


def test_stamp_stable_and_excludes_itself(work):
    vault(work)
    (a,) = PB.run([SLUG])
    (b,) = PB.run([SLUG])
    assert a["stamp"] == b["stamp"]
    body = {k: v for k, v in a.items() if k != "stamp"}
    import hashlib
    assert a["stamp"] == hashlib.sha1(json.dumps(body, separators=(",", ":")).encode("utf-8")).hexdigest()


def test_no_gate_height_from_size(work):
    vault(work)
    (work / "assets" / "prop" / SLUG / "gate.json").unlink()
    (b,) = PB.run([SLUG])
    assert "dims" not in b and b["heightStuds"] == 2.0


def test_missing_ledger_key_message_and_nothing_written(work):
    vault(work)
    vault(work, "tidewood-chest-vox", "TidewoodChest",
          ledger={"props/tidewood-chest-vox/model": {"assetId": 5}})  # atlases not uploaded
    with pytest.raises(PB.BundleError) as e:
        PB.run([SLUG, "tidewood-chest-vox"])
    msg = str(e.value)
    assert "upload first: python3 -I tools/upload/prop_upload.py tidewood-chest-vox --restricted-confirmed" in msg
    assert "props/tidewood-chest-vox/atlas" in msg
    assert not (work / "roblox" / "props").exists()  # the good slug was not written either


def test_missing_page_in_mtl(work):
    vault(work, mtl=MTL.replace(f"newmtl {NAME}_Neon_Atlas", "newmtl Something"))
    with pytest.raises(PB.BundleError, match=f"object {NAME}_Neon: no `newmtl {NAME}_Neon_Atlas`"):
        PB.run([SLUG])


def test_failure_keeps_existing_bundle_and_ledger(work):
    vault(work)
    PB.run([SLUG])
    out = work / "roblox" / "props" / f"{NAME}.json"
    before = out.read_text(encoding="utf-8")
    ledger_before = (work / "assets" / "ledger.json").read_text(encoding="utf-8")
    (work / "exports" / "prop" / SLUG / "atlas_p3.png").unlink()
    with pytest.raises(PB.BundleError, match="atlas_p3.png is not in the export"):
        PB.run([SLUG], json.dumps({f"props/{SLUG}/atlas_p2": 777}))
    assert out.read_text(encoding="utf-8") == before
    assert (work / "assets" / "ledger.json").read_text(encoding="utf-8") == ledger_before
    assert [p.name for p in out.parent.iterdir()] == [out.name]  # no temp files left behind


def test_images_by_key_or_decal_id(work):
    vault(work)
    (b,) = PB.run([SLUG], json.dumps({f"props/{SLUG}/atlas_p2": 402, "203": 403}))
    assert b["parts"][f"{NAME}_Glass"]["tex"] == "rbxassetid://402"
    assert b["parts"][f"{NAME}_Neon"]["tex"] == "rbxassetid://403"
    assert b["decals"] == {}
    led = json.loads((work / "assets" / "ledger.json").read_text(encoding="utf-8"))
    assert led[f"props/{SLUG}/atlas_p3"]["imageId"] == 403 and led[f"props/{SLUG}/atlas_p3"]["imageFor"] == 203


def test_texture_dropped_from_fx(work, capsys):
    vault(work)
    a = work / "assets" / "prop" / SLUG / "asset.json"
    asset = json.loads(a.read_text(encoding="utf-8"))
    asset["fx"].append({"name": "FxPetals", "part": f"{NAME}_Neon", "kind": "petals", "color": "#FFFFFF",
                        "burst": 10, "texture": "petal"})
    a.write_text(json.dumps(asset), encoding="utf-8")
    (b,) = PB.run([SLUG])
    assert "texture" not in b["fx"][-1]
    assert "built-in sparkle" in capsys.readouterr().err


def test_studio_call():
    assert PB.studio_call("install", NAME) == (
        'return require(game.ServerStorage.BiomePackTools.InstallProp:Clone())("install", "IronLantern")')
