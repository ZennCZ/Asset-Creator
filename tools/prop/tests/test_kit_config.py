import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import kit_config as K  # noqa: E402


def test_writes_config_without_owner(tmp_path):
    kit = tmp_path / "make-model"
    kit.mkdir()
    K.write(kit, prefix="Zen")
    data = json.loads((kit / "config.json").read_text())
    assert data == {"group_id": "", "user_id": "", "name_prefix": "Zen"}
