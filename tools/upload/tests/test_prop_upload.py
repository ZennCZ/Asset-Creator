"""tools/upload/prop_upload.py: gate, file checks, sha1 skip, dry run without the key, ledger fields, back-fill.

    uv run --no-project --with pytest --with pillow python -m pytest "tools/upload/tests/test_prop_upload.py" -q
"""
import json
import os
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import prop_upload as PU  # noqa: E402
import upload_common as UC  # noqa: E402

SLUG = "oak-chest-vox"


def png(w: int = 64, h: int = 64, tag: bytes = b"") -> bytes:
    return b"\x89PNG\r\n\x1a\n" + b"\x00\x00\x00\x0dIHDR" + w.to_bytes(4, "big") + h.to_bytes(4, "big") + tag


@pytest.fixture
def vault(tmp_path, monkeypatch):
    """A work folder with one exported voxel prop (OakChest, two atlas pages + a mask) and an empty ledger.
    Reading the key or uploading fails the test unless a test allows it."""
    work = tmp_path / "work"
    d = work / "exports" / "prop" / SLUG
    d.mkdir(parents=True)
    objects = ["OakChest", "OakChest_P2"]
    (d / "OakChest.fbx").write_bytes(b"fbx-bytes")
    (d / "OakChest.glb").write_bytes(b"glb-bytes")
    (d / "OakChest.obj").write_text("".join(f"o {o}\n" for o in objects), encoding="utf-8")
    (d / "atlas.png").write_bytes(png(tag=b"one"))
    (d / "atlas_p2.png").write_bytes(png(tag=b"two"))
    (d / "atlas_keep.png").write_bytes(png(tag=b"mask"))
    (d / "export_report.json").write_text(json.dumps({
        "tris": 12, "glbTris": 12, "objects": objects, "glbObjects": objects,
        "textures": ["atlas.png", "atlas_p2.png"]}), encoding="utf-8")
    ledger = work / "assets" / "ledger.json"
    ledger.parent.mkdir(parents=True)
    ledger.write_text("{}\n", encoding="utf-8")
    monkeypatch.setattr(PU, "WORK", work)
    monkeypatch.setattr(PU, "EXPORTS", work / "exports" / "prop")
    monkeypatch.setattr(PU, "LEDGER", ledger)

    def no_key():
        raise AssertionError("the API key was read")
    monkeypatch.setattr(UC.opencloud, "load_key", no_key)
    monkeypatch.setattr(UC.opencloud.CFG, "load_api_key", no_key)
    monkeypatch.setattr(UC.opencloud, "upload", lambda *a, **k: pytest.fail("uploaded"))
    return d


def lines(capsys) -> list[dict]:
    return [json.loads(line) for line in capsys.readouterr().out.splitlines() if line.strip()]


def ledger_of(vault) -> dict:
    return json.loads(PU.LEDGER.read_text(encoding="utf-8"))


def test_gate_without_a_flag(vault, capsys):
    with pytest.raises(SystemExit) as e:
        PU.main([SLUG])
    assert e.value.code == UC.GATE
    assert capsys.readouterr().out == ""


def test_dry_run_lists_files_in_page_order_without_the_key(vault, capsys):
    PU.main([SLUG, "--dry-run"])
    out = lines(capsys)
    assert [(o["key"], o["type"]) for o in out] == [
        (f"props/{SLUG}/model", "Model"),
        (f"props/{SLUG}/atlas", "Decal"),
        (f"props/{SLUG}/atlas_p2", "Decal"),
    ]
    assert out[0]["would_upload"] == f"work/exports/prop/{SLUG}/OakChest.fbx"
    assert all("keep" not in o["would_upload"] for o in out)
    assert ledger_of(vault) == {}


def test_missing_file_blocks_every_upload(vault, capsys):
    (vault / "atlas_p2.png").unlink()
    with pytest.raises(SystemExit) as e:
        PU.main([SLUG, "--restricted-confirmed"])
    assert "nothing uploaded" in str(e.value.code)
    assert any("atlas_p2.png missing" in o.get("missing", "") for o in lines(capsys))


def test_missing_export_report_is_refused(vault, capsys):
    (vault / "export_report.json").unlink()
    with pytest.raises(SystemExit) as e:
        PU.main([SLUG, "--restricted-confirmed"])
    assert "nothing uploaded" in str(e.value.code)
    out = lines(capsys)
    assert len(out) == 1 and "EXPORT OK" in out[0]["missing"]


def test_too_large_atlas_and_stale_page_are_refused(vault, capsys):
    (vault / "atlas.png").write_bytes(png(2048, 2048))
    (vault / "atlas_p3.png").write_bytes(png())  # not in export_report.json: an older export
    PU.main([SLUG, "--dry-run"])
    missing = [o["missing"] for o in lines(capsys) if "missing" in o]
    assert any("atlas_p3.png is not in export_report.json" in m for m in missing)
    assert any("not a PNG of at most 1024 px" in m for m in missing)


def test_non_voxel_texture_is_refused(vault, capsys):
    report = json.loads((vault / "export_report.json").read_text(encoding="utf-8"))
    report["textures"].append("oak_color.png")
    (vault / "oak_color.png").write_bytes(png())
    (vault / "export_report.json").write_text(json.dumps(report), encoding="utf-8")
    PU.main([SLUG, "--dry-run"])
    assert any("not an atlas page" in o.get("missing", "") for o in lines(capsys))


def test_upload_skips_sha1_match_and_records_ledger_fields(vault, capsys, monkeypatch):
    PU.LEDGER.write_text(json.dumps({f"props/{SLUG}/model": {
        "assetId": 5, "type": "Model", "sha1": UC.sha1(vault / "OakChest.fbx")}}), encoding="utf-8")
    uploaded = []

    def fake_upload(path, kind, display, desc):
        uploaded.append((Path(path).name, kind, display, desc))
        return {"file": Path(path).name, "assetId": 100 + len(uploaded), "moderation": "Approved"}
    monkeypatch.setattr(UC.opencloud, "upload", fake_upload)
    PU.main([SLUG, "--restricted-confirmed"])
    out = lines(capsys)
    assert out[0] == {"key": f"props/{SLUG}/model", "skip": 5}
    assert [u[0] for u in uploaded] == ["atlas.png", "atlas_p2.png"]
    assert uploaded[0][2:] == ("OakChest atlas", "OakChest atlas - voxel prop")
    entry = ledger_of(vault)[f"props/{SLUG}/atlas_p2"]
    assert entry["assetId"] == 102 and entry["type"] == "Decal"
    assert entry["sha1"] == UC.sha1(vault / "atlas_p2.png")
    assert entry["pack"] == "prop" and entry["privacy"] == UC.PRIVACY and entry["source"] == PU.SOURCE
    assert entry["file"] == f"work/exports/prop/{SLUG}/atlas_p2.png" and entry["moderation"] == "Approved"
    assert not list(PU.LEDGER.parent.glob("*.tmp"))


def hand_made_entries(vault, uploaded: str) -> dict:
    files = {"model": ("OakChest.fbx", "Model"), "atlas": ("atlas.png", "Decal"), "atlas_p2": ("atlas_p2.png", "Decal")}
    return {f"props/{SLUG}/{k}": {"assetId": 7 + i, "type": kind, "file": f"work/exports/prop/{SLUG}/{name}",
                                  "source": PU.SOURCE, "uploaded": uploaded}
            for i, (k, (name, kind)) in enumerate(files.items())}


def test_backfill_then_a_real_run_skips_everything(vault, capsys):
    PU.LEDGER.write_text(json.dumps(hand_made_entries(vault, "2999-01-01")), encoding="utf-8")
    PU.main([SLUG, "--backfill", "--dry-run"])
    assert [list(o)[1] for o in lines(capsys)] == ["would_backfill"] * 3
    assert "sha1" not in ledger_of(vault)[f"props/{SLUG}/model"]

    PU.main([SLUG, "--backfill"])
    assert [list(o)[1] for o in lines(capsys)] == ["backfill"] * 3
    entry = ledger_of(vault)[f"props/{SLUG}/atlas"]
    assert entry["sha1"] == UC.sha1(vault / "atlas.png") and entry["pack"] == "prop"
    assert entry["privacy"] == UC.PRIVACY and entry["assetId"] == 8

    PU.main([SLUG, "--restricted-confirmed"])  # the fixture fails the test on any upload
    assert [o.get("skip") for o in lines(capsys)] == [7, 8, 9]


def test_backfill_refuses_a_file_written_after_the_upload(vault, capsys):
    PU.LEDGER.write_text(json.dumps(hand_made_entries(vault, "2001-01-01")), encoding="utf-8")
    before = PU.LEDGER.read_bytes()
    PU.main([SLUG, "--backfill"])
    out = lines(capsys)
    assert all("after the upload" in o["backfill_refused"] for o in out) and len(out) == 3
    assert PU.LEDGER.read_bytes() == before


def test_backfill_refuses_an_entry_for_another_file(vault, capsys):
    entries = hand_made_entries(vault, "2999-01-01")
    entries[f"props/{SLUG}/model"]["file"] = "work/exports/prop/other/OakChest.fbx"
    PU.LEDGER.write_text(json.dumps(entries), encoding="utf-8")
    PU.main([SLUG, "--backfill"])
    out = lines(capsys)
    assert "backfill_refused" in out[0] and [list(o)[1] for o in out[1:]] == ["backfill"] * 2


def test_backfill_cannot_be_combined_with_an_upload(vault):
    with pytest.raises(SystemExit):
        PU.main([SLUG, "--backfill", "--restricted-confirmed"])


def test_unknown_slug(vault):
    with pytest.raises(SystemExit) as e:
        PU.main(["../etc", "--dry-run"])
    assert "unknown prop slug" in str(e.value.code)


def test_ledger_write_failure_keeps_the_asset_id(vault, capsys, monkeypatch):
    monkeypatch.setattr(UC.opencloud, "upload", lambda *a, **k: {"assetId": 42})
    monkeypatch.setattr(UC.os, "replace", lambda a, b: (_ for _ in ()).throw(OSError("disk full")))
    with pytest.raises(SystemExit) as e:
        PU.main([SLUG, "--restricted-confirmed"])
    assert e.value.code == 2
    captured = capsys.readouterr()
    assert '"assetId": 42' in captured.out and "ledger not updated: assetId 42" in captured.err
    assert ledger_of(vault) == {} and not [p for p in PU.LEDGER.parent.iterdir() if p.name != "ledger.json"]
    assert os.access(PU.LEDGER, os.R_OK)
