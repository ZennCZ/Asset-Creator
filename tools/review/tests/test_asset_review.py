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
