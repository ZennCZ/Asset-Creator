"""make_review_pack.py names the rubrics from the configured folder (pipeline.config.json "rubrics")."""
import shutil
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
sys.path.insert(0, str(HERE))
import make_review_pack as pack  # noqa: E402
import review_median as rm  # noqa: E402
from test_review import make_animal  # noqa: E402


def test_rubric_path_inside_the_vault_is_relative(monkeypatch):
    monkeypatch.setattr(rm, "RUBRICS", pack.ROOT / "third_party" / "quality-score" / "rubrics")
    assert pack.rubric_path("model") == "third_party/quality-score/rubrics/model.md"


def test_rubric_path_outside_the_vault_is_absolute(tmp_path, monkeypatch):
    monkeypatch.setattr(rm, "RUBRICS", tmp_path / "my-rubrics")
    assert pack.rubric_path("vfx") == str(tmp_path / "my-rubrics" / "vfx.md")


def test_pack_prompt_names_the_configured_rubrics(tmp_path, monkeypatch):
    rubrics = tmp_path / "my-rubrics"
    shutil.copytree(rm.RUBRICS, rubrics)
    monkeypatch.setattr(rm, "RUBRICS", rubrics)
    animal = make_animal(tmp_path)
    text = pack.write_pack(animal, 1, tone="t", vfx=None).read_text(encoding="utf-8")
    assert f"- `{rubrics / 'model.md'}`" in text and f"- `{rubrics / 'animation.md'}`" in text
    assert "third_party/quality-score/rubrics" not in text
