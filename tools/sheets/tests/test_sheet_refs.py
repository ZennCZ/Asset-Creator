"""generate_sheets.py attaches the blank sheet template first, once, unless --no-template."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import generate_sheets as GS  # noqa: E402


def test_template_goes_first_and_only_once(tmp_path, monkeypatch):
    tpl = tmp_path / "sheet-template.png"
    tpl.write_bytes(b"PNG")
    monkeypatch.setattr(GS, "TEMPLATE", tpl)
    assert GS.with_template(["/abs/style.png"]) == [str(tpl), "/abs/style.png"]
    assert GS.with_template([str(tpl), "/abs/style.png"]) == [str(tpl), "/abs/style.png"]
    assert GS.with_template(["/abs/style.png"], use_template=False) == ["/abs/style.png"]


def test_missing_template_stops_with_the_command_that_draws_it(tmp_path, monkeypatch):
    monkeypatch.setattr(GS, "TEMPLATE", tmp_path / "missing.png")
    with pytest.raises(SystemExit, match="make_sheet_template.py"):
        GS.with_template([])


def test_main_attaches_the_template_to_every_job(tmp_path, monkeypatch):
    sheets = tmp_path / "sheets"
    (sheets / "prompts").mkdir(parents=True)
    for name in ("A", "B"):
        (sheets / "prompts" / f"{name}.md").write_text(name, encoding="utf-8")
    tpl = tmp_path / "tpl.png"
    tpl.write_bytes(b"PNG")
    monkeypatch.setattr(GS, "TEMPLATE", tpl)
    seen = []
    monkeypatch.setattr(GS.CI, "run", lambda out, prompt, log, refs: seen.append((out.name, refs)) or 0)
    assert GS.main([str(sheets), "--refs", "/abs/style.png", "--jobs", "1"]) == 0
    assert sorted(seen) == [("A.png", [str(tpl), "/abs/style.png"]), ("B.png", [str(tpl), "/abs/style.png"])]
