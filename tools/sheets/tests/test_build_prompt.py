import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import build_prompt as BP  # noqa: E402

PACK = {"id": "prop", "styles": ["lowpoly"], "sheetPrompt": "packs/prop/_templates/sheet.md",
        "glossary": "Glossary – Props"}
STYLE = {"id": "lowpoly", "look": "LOOK: faceted.", "keywords": ["low-poly", "bevelled edges"]}


def vault(tmp_path):
    (tmp_path / "packs/prop/_templates").mkdir(parents=True)
    (tmp_path / "packs/prop/_templates/sheet.md").write_text(
        "<!-- comment -->\nJOB: one sheet.\n<<LOOK>>\nTERMS: <<KEYWORDS>>\nBRIEF:\n<<BRIEF>>\nNAME <<Name>>\n",
        encoding="utf-8")
    (tmp_path / "packs/prop/02 Build").mkdir(parents=True)
    (tmp_path / "packs/prop/02 Build/Glossary – Props.md").write_text(
        "# G\n### Pivot\nx\n### Bevelled edges\ny\n", encoding="utf-8")
    asset = tmp_path / "work/assets/prop/oak-chest"
    asset.mkdir(parents=True)
    (asset / "brief.md").write_text("An oak chest, 4 studs wide.", encoding="utf-8")
    return tmp_path, asset / "brief.md"


def test_assemble_fills_look_keywords_brief(tmp_path):
    root, brief = vault(tmp_path)
    text, left = BP.assemble(root, PACK, STYLE, brief.read_text(encoding="utf-8"), ["Pivot", "Bevelled edges"])
    assert "LOOK: faceted." in text and "An oak chest" in text and "<!--" not in text
    assert "TERMS: low-poly, bevelled edges, Pivot" in text   # case-insensitive de-duplication, style first
    assert left == ["<<Name>>"]


def test_main_writes_prompt_and_asset_json(tmp_path, monkeypatch, capsys):
    root, brief = vault(tmp_path)
    monkeypatch.setattr(BP, "_pack", lambda r, t: PACK)
    monkeypatch.setattr(BP, "_style", lambda r, s: STYLE)
    assert BP.main(["prop", "lowpoly", str(brief)], root=root) == 0
    out = brief.parent / "prompts" / "01_oak-chest.md"
    assert out.is_file()
    meta = json.loads((brief.parent / "asset.json").read_text(encoding="utf-8"))
    assert meta == {"pack": "prop", "style": "lowpoly", "slug": "oak-chest"}
    assert "still to fill: <<Name>>" in capsys.readouterr().out


def test_style_not_offered(tmp_path, monkeypatch):
    root, brief = vault(tmp_path)
    monkeypatch.setattr(BP, "_pack", lambda r, t: PACK)
    monkeypatch.setattr(BP, "_style", lambda r, s: dict(STYLE, id="pbr"))
    with pytest.raises(SystemExit, match="prop does not offer style pbr; offered: lowpoly"):
        BP.main(["prop", "pbr", str(brief)], root=root)


def test_asset_json_keeps_builder_keys(tmp_path, monkeypatch):
    root, brief = vault(tmp_path)
    (brief.parent / "asset.json").write_text(json.dumps({"sizeStuds": 4}), encoding="utf-8")
    monkeypatch.setattr(BP, "_pack", lambda r, t: PACK)
    monkeypatch.setattr(BP, "_style", lambda r, s: STYLE)
    BP.main(["prop", "lowpoly", str(brief)], root=root)
    assert json.loads((brief.parent / "asset.json").read_text())["sizeStuds"] == 4


def test_comments_do_not_join_lines(tmp_path):
    root, brief = vault(tmp_path)
    (root / PACK["sheetPrompt"]).write_text("text <!-- c -->\nNext\n<!-- full\nline -->\nLast\n", encoding="utf-8")
    text, _ = BP.assemble(root, PACK, STYLE, "", [])
    assert text == "text\nNext\nLast\n"


def fake(monkeypatch):
    monkeypatch.setattr(BP, "_pack", lambda r, t: PACK)
    monkeypatch.setattr(BP, "_style", lambda r, s: STYLE)


@pytest.mark.parametrize("where", ["elsewhere/oak-chest", "work/assets/map/oak-chest", "work/assets/prop"])
def test_brief_must_sit_in_its_asset_folder(tmp_path, monkeypatch, where):
    root, _ = vault(tmp_path)
    fake(monkeypatch)
    brief = root / where / "brief.md"
    brief.parent.mkdir(parents=True, exist_ok=True)
    brief.write_text("x", encoding="utf-8")
    with pytest.raises(SystemExit, match="work/assets/prop/<slug>"):
        BP.main(["prop", "lowpoly", str(brief)], root=root)
    assert not (brief.parent / "asset.json").exists()


def test_out_must_stay_in_the_asset_folder(tmp_path, monkeypatch):
    root, brief = vault(tmp_path)
    fake(monkeypatch)
    with pytest.raises(SystemExit, match="--out"):
        BP.main(["prop", "lowpoly", str(brief), "--out", str(root / "elsewhere.md")], root=root)
    with pytest.raises(SystemExit, match="--out"):
        BP.main(["prop", "lowpoly", str(brief), "--out", str(brief.parent / ".." / "x.md")], root=root)
    assert BP.main(["prop", "lowpoly", str(brief), "--out", str(brief.parent / "p" / "x.md")], root=root) == 0
    assert (brief.parent / "p" / "x.md").is_file()


def test_invalid_asset_json_is_a_clear_error(tmp_path, monkeypatch):
    root, brief = vault(tmp_path)
    fake(monkeypatch)
    for bad in ("{not json", "[1, 2]"):
        (brief.parent / "asset.json").write_text(bad, encoding="utf-8")
        with pytest.raises(SystemExit, match="asset.json"):
            BP.main(["prop", "lowpoly", str(brief)], root=root)


def test_style_without_runner_refuses_in_one_line(tmp_path, monkeypatch, capsys):
    root, brief = vault(tmp_path)
    monkeypatch.setattr(BP, "_pack", lambda r, t: PACK)
    monkeypatch.setattr(BP, "_style", lambda r, s: dict(STYLE, build={"prop": "ai-3d-tool"}))
    assert BP.main(["prop", "lowpoly", str(brief)], root=root) == 2
    captured = capsys.readouterr()
    assert captured.err.strip().splitlines() == [
        "style lowpoly builds props with an AI 3D tool (Tripo / Meshy), not connected yet; use style voxel"]
    assert captured.out == ""
    assert not (brief.parent / "asset.json").exists() and not (brief.parent / "prompts").exists()


def test_style_with_runner_still_builds(tmp_path, monkeypatch):
    root, brief = vault(tmp_path)
    monkeypatch.setattr(BP, "_pack", lambda r, t: PACK)
    monkeypatch.setattr(BP, "_style", lambda r, s: dict(STYLE, build={"prop": "voxel-builder"}))
    assert BP.main(["prop", "lowpoly", str(brief)], root=root) == 0
