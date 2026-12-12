import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import make_asset_review as AR  # noqa: E402


def asset(tmp_path, gate=True):
    a = tmp_path / "oak-chest"
    (a / "renders").mkdir(parents=True)
    for v in ("front", "threequarter", "top", "silhouette"):
        (a / "renders" / f"{v}.png").write_bytes(b"png")
    (a / "asset.json").write_text(json.dumps({"pack": "prop", "style": "lowpoly", "slug": "oak-chest"}))
    if gate:
        (a / "gate.json").write_text(json.dumps({"ok": True, "failures": []}))
    return a


def test_writes_prompt_and_pack(tmp_path, monkeypatch):
    monkeypatch.setattr(AR, "addendum", lambda style: "core/styles/lowpoly/Rubric addendum – Low-poly.md")
    a = asset(tmp_path)
    out = AR.write_pack(a, "1", ["model"])
    meta = json.loads((out / "pack.json").read_text())
    assert meta["kinds"] == ["model"]
    text = (out / "prompt.md").read_text()
    assert "Rubric addendum – Low-poly" in text and "renders/front.png" in text and "r<k>.json" in text
    assert "You did not make this asset" in text


def test_refuses_without_passed_gate(tmp_path):
    a = asset(tmp_path, gate=False)
    with pytest.raises(SystemExit, match="gate.json"):
        AR.write_pack(a, "1", ["model"])


def test_prompt_is_blind_and_absolute(tmp_path, monkeypatch):
    monkeypatch.setattr(AR, "addendum", lambda style: "core/styles/lowpoly/Rubric addendum – Low-poly.md")
    out = AR.write_pack(asset(tmp_path), "1", ["model"])
    text = (out / "prompt.md").read_text()
    assert "You are blind reviewer r<k>" in text
    assert f"Project root: `{AR.ROOT}/`" in text
    assert f"`{out}/r<k>.json` (only that file)" in text
    assert "Score ONLY from this evidence" in text
    assert "brief.md" in text and "prompts/" in text and "asset.json" in text   # named as files not to open
    assert "do not read them" in text


def test_refuses_without_evidence_images(tmp_path):
    a = asset(tmp_path)
    for p in (a / "renders").glob("*.png"):
        p.unlink()
    with pytest.raises(SystemExit, match="no evidence images"):
        AR.write_pack(a, "1", ["model"])


@pytest.mark.parametrize("meta", [None, "{bad", {"pack": "prop", "style": "lowpoly"}, ["x"]])
def test_refuses_bad_asset_json(tmp_path, meta):
    a = asset(tmp_path)
    f = a / "asset.json"
    if meta is None:
        f.unlink()
    else:
        f.write_text(meta if isinstance(meta, str) else json.dumps(meta))
    with pytest.raises(SystemExit, match="asset.json"):
        AR.write_pack(a, "1", ["model"])


def test_unknown_style_is_a_clear_error(tmp_path):
    a = asset(tmp_path)
    (a / "asset.json").write_text(json.dumps({"pack": "prop", "style": "nope", "slug": "oak-chest"}))
    with pytest.raises(SystemExit, match="unknown style nope"):
        AR.write_pack(a, "1", ["model"])


def test_prompt_points_budget_criteria_at_measured_values(tmp_path, monkeypatch):
    monkeypatch.setattr(AR, "addendum", lambda style: "core/styles/lowpoly/Rubric addendum – Low-poly.md")
    text = (AR.write_pack(asset(tmp_path), "1", ["model"]) / "prompt.md").read_text()
    assert '"measured"' in text
    for word in ("classTarget", "classCeiling", "styleTrisBudget", "sizeStuds", "collision", "materials",
                 "textures"):
        assert word in text, word


def test_prompt_defines_kit_as_style_addendum_and_budgets(tmp_path, monkeypatch):
    monkeypatch.setattr(AR, "addendum", lambda style: "core/styles/lowpoly/Rubric addendum – Low-poly.md")
    text = (AR.write_pack(asset(tmp_path), "1", ["model"]) / "prompt.md").read_text()
    assert "no separate kit file" in text
    assert "texel, bevel and palette" in text


def test_prompt_names_no_blind_breaking_paths(tmp_path, monkeypatch):
    monkeypatch.setattr(AR, "addendum", lambda style: "core/styles/lowpoly/Rubric addendum – Low-poly.md")
    a = asset(tmp_path)
    text = (AR.write_pack(a, "1", ["model"]) / "prompt.md").read_text()
    for f in ("brief.md", "asset.json", "prompts", "sheet"):
        assert str(a / f) not in text, f


def test_prompt_names_the_64px_strip_only_when_rendered(tmp_path, monkeypatch):
    monkeypatch.setattr(AR, "addendum", lambda style: "core/styles/lowpoly/Rubric addendum – Low-poly.md")
    a = asset(tmp_path)
    assert "at 64 px tall" not in (AR.write_pack(a, "1", ["model"]) / "prompt.md").read_text()
    (a / "renders" / "Oak_silhouettes_64.png").write_bytes(b"png")
    assert "at 64 px tall" in (AR.write_pack(a, "2", ["model"]) / "prompt.md").read_text()


def test_prompt_names_the_voxel_measured_fields(tmp_path, monkeypatch):
    monkeypatch.setattr(AR, "addendum", lambda style: "core/styles/voxel/Rubric addendum – Voxel.md")
    text = (AR.write_pack(asset(tmp_path), "1", ["model"]) / "prompt.md").read_text()
    for word in ("objects", "pages", "glass", "transparency", "lightness", "neon", "light"):
        assert word in text, word


def test_voxel_prompt_says_class_targets_are_the_voxel_styles(tmp_path, monkeypatch):
    monkeypatch.setattr(AR, "addendum", lambda style: "core/styles/voxel/Rubric addendum – Voxel.md")
    a = asset(tmp_path)
    assert "greedy-meshed" not in (AR.write_pack(a, "1", ["model"]) / "prompt.md").read_text()
    (a / "asset.json").write_text(json.dumps({"pack": "prop", "style": "voxel", "slug": "oak-chest"}))
    text = (AR.write_pack(a, "2", ["model"]) / "prompt.md").read_text()
    assert ("class targets in gate.json are the voxel style's (greedy-meshed cubes; painted detail costs no tris): "
            "judge V7 against them") in text
