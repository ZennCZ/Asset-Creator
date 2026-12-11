"""biome_notes.py: animal and biome notes from animals.json + sheet prompts, valid for _tools/index.py --check."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "_tools"))
import biome_notes as BN  # noqa: E402
import index  # noqa: E402
import vaultlib  # noqa: E402

HUB = """---
tags: [hub]
stage: 20 Animals
summary: Animals.
updated: 2026-12-01
---
# Start – Animals

> [!tldr]
> Animals.

<!-- biomes:start -->
<!-- biomes:end -->
"""
PROMPT = """JOB: draw.
PALETTE: #A0522D fur, #6B3A1E furDark, #C97B4A furLight, #FFFFFF eye
BONE TREE: Root > Body > Head; Body > LegFL, LegFR, LegBL, LegBR
POSES: Idle – breathes; Walk – trots; Eat – nibbles; Celebrate – hops
"""


def make_vault(tmp_path):
    animals = [
        {"id": "MyAnimal", "name": "My Animal", "rarity": "Common", "rarityIndex": 1, "sheet": 1, "rig": "quadruped",
         "size": 16, "trait": "shy", "story": "It hides in the reeds.", "signature": "A leaf on its head.",
         "bones": ["Body", "Head", "LegFL", "LegFR", "LegBL", "LegBR"], "neon": [], "glass": [],
         "fx": [{"name": "FxLeaf", "part": "Head", "kind": "sparkle", "color": "#9BE07A", "burst": 12}]},
        {"id": "OtherBug", "name": "Other Bug", "rarity": "Rare", "rarityIndex": 3, "sheet": 2, "rig": "flyer",
         "size": 26, "trait": "cheeky", "story": "It steals shiny things.", "signature": "Glowing wing tips.",
         "bones": ["Body", "Head", "WingL", "WingR"], "neon": ["WingL"], "glass": [], "fx": []},
    ]
    data = {"biome": "TestMarsh", "biomeName": "Test Marsh", "biomeIndex": 1, "world": "Test World",
            "worldId": "TestWorld", "worldIndex": 1, "animals": animals}
    (tmp_path / "biomes" / "TestMarsh").mkdir(parents=True)
    (tmp_path / "biomes" / "TestMarsh" / "animals.json").write_text(json.dumps(data), encoding="utf-8")
    (tmp_path / "biomes" / "TestMarsh" / "pack.json").write_text('{"slug": "test_marsh"}', encoding="utf-8")
    (tmp_path / "assets" / "sheets" / "test_marsh" / "prompts").mkdir(parents=True)
    (tmp_path / "assets" / "sheets" / "test_marsh" / "prompts" / "01_MyAnimal.md").write_text(PROMPT, encoding="utf-8")
    (tmp_path / BN.ANIMALS_DIR).mkdir(parents=True)
    (tmp_path / BN.ANIMALS_DIR / "Start – Animals.md").write_text(HUB, encoding="utf-8")
    return tmp_path


def test_create_writes_notes_that_pass_the_index_check(tmp_path):
    root = make_vault(tmp_path)
    BN.create("TestMarsh", root)
    note = (root / BN.ANIMALS_DIR / "Test Marsh" / "My Animal.md").read_text(encoding="utf-8")
    assert "prompt `work/assets/sheets/test_marsh/prompts/01_MyAnimal.md`" in note
    assert "| fur | `#A0522D` |" in note and "Root > Body > Head" in note and "Walk – trots" in note
    assert "`FxLeaf` (sparkle, Head)" in note and "[[Test Marsh]]" in note
    other = (root / BN.ANIMALS_DIR / "Test Marsh" / "Other Bug.md").read_text(encoding="utf-8")
    assert "Bone tree: —" in other and "(missing)" in other and "**Neon:** `WingL`" in other
    hub = (root / BN.ANIMALS_DIR / "Start – Animals.md").read_text(encoding="utf-8")
    assert "- [[Test Marsh]] (2 animals)" in hub
    assert index.check(vaultlib.iter_notes(root), root) == []


def test_create_never_overwrites_and_links_the_biome_once(tmp_path):
    root = make_vault(tmp_path)
    BN.create("TestMarsh", root)
    note = root / BN.ANIMALS_DIR / "Test Marsh" / "My Animal.md"
    note.write_text(note.read_text(encoding="utf-8") + "\nMY EDIT\n", encoding="utf-8")
    out = BN.create("TestMarsh", root)
    assert "MY EDIT" in note.read_text(encoding="utf-8")
    assert any(line.startswith("exists") for line in out)
    hub = (root / BN.ANIMALS_DIR / "Start – Animals.md").read_text(encoding="utf-8")
    assert hub.count("[[Test Marsh]]") == 1


def test_ids_fills_the_asset_table_and_frontmatter(tmp_path):
    root = make_vault(tmp_path)
    BN.create("TestMarsh", root)
    ledger = {"animals/MyAnimal/model": {"assetId": 111, "type": "Model"},
              "animals/MyAnimal/icon": {"assetId": 222, "imageId": 333, "type": "Decal"}}
    (root / "assets" / "ledger.json").write_text(json.dumps(ledger), encoding="utf-8")
    out = BN.ids("TestMarsh", root)
    note = (root / BN.ANIMALS_DIR / "Test Marsh" / "My Animal.md").read_text(encoding="utf-8")
    assert "| model | Model | 111 | — |" in note and "| icon | Decal | 222 | 333 |" in note
    assert "model_asset: 111" in note and "icon_asset: 333" in note and "state: uploaded" in note
    assert any("skipped OtherBug" in line for line in out)
    assert index.check(vaultlib.iter_notes(root), root) == []


def test_main_rejects_unknown_command(capsys):
    assert BN.main(["delete", "TestMarsh"]) == 2
    assert "biome_notes.py create" in capsys.readouterr().out


def test_multiline_story_is_collapsed_in_summary_and_tldr(tmp_path):
    root = make_vault(tmp_path)
    data = json.loads((root / "biomes" / "TestMarsh" / "animals.json").read_text(encoding="utf-8"))
    data["animals"][0]["story"] = "It hides\n  in the reeds.\n\nQuietly."
    data["animals"][0]["trait"] = "shy,\nquiet"
    (root / "biomes" / "TestMarsh" / "animals.json").write_text(json.dumps(data), encoding="utf-8")
    BN.create("TestMarsh", root)
    note = (root / BN.ANIMALS_DIR / "Test Marsh" / "My Animal.md").read_text(encoding="utf-8")
    assert "summary: Common quadruped of Test Marsh, shy, quiet." in note
    assert "Nature: shy, quiet. It hides in the reeds. Quietly." in note
    assert index.check(vaultlib.iter_notes(root), root) == []


def test_ids_without_a_ledger_is_a_clear_error(tmp_path, monkeypatch, capsys):
    root = make_vault(tmp_path)
    monkeypatch.setattr(BN, "ROOT", root)
    monkeypatch.setattr(BN, "WORK", root)
    assert BN.main(["ids", "TestMarsh"]) == 1
    assert "no ledger at work/assets/ledger.json" in capsys.readouterr().err
