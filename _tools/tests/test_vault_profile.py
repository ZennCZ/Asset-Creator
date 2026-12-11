import json

import pytest

import vault_profile as P


def test_init_writes_defaults(tmp_path):
    assert P.main(["--init"], root=tmp_path) == 0
    data = json.loads((tmp_path / "work" / "profile.json").read_text(encoding="utf-8"))
    assert data["packs"] == ["animal"] and data["autonomy"] == "standard" and data["version"] == 1


def test_init_keeps_existing(tmp_path):
    P.main(["--init"], root=tmp_path)
    P.main(["--set", "goal=dragons"], root=tmp_path)
    P.main(["--init"], root=tmp_path)
    assert P.load(tmp_path)["goal"] == "dragons"


STARTERS = ("Decisions.md", "Open Questions.md", "My Lessons.md", "My Symptoms.md",
            "notes/animals/Start – Animals.md")


def test_init_copies_starter_notes(tmp_path):
    P.main(["--init"], root=tmp_path)
    for rel in STARTERS:
        assert (tmp_path / "work" / rel).is_file(), rel
    assert (tmp_path / "work" / "journal").is_dir()
    assert not (tmp_path / "work" / "journal" / ".gitkeep").exists()


def test_init_never_overwrites_starter_notes(tmp_path):
    (tmp_path / "work").mkdir()
    (tmp_path / "work" / "Decisions.md").write_text("mine", encoding="utf-8")
    P.main(["--init"], root=tmp_path)
    assert (tmp_path / "work" / "Decisions.md").read_text(encoding="utf-8") == "mine"
    assert (tmp_path / "work" / "My Lessons.md").is_file()


def test_init_with_existing_profile_still_adds_missing_starters(tmp_path):
    P.main(["--init"], root=tmp_path)
    (tmp_path / "work" / "Open Questions.md").unlink()
    P.main(["--init"], root=tmp_path)
    assert (tmp_path / "work" / "Open Questions.md").is_file()


def test_starter_notes_are_valid_notes():
    import vaultlib as V
    for rel in STARTERS:
        text = (P.STARTER_DIR / rel).read_text(encoding="utf-8")
        meta, _ = V.parse_frontmatter(text)
        assert all(meta.get(k) for k in ("tags", "stage", "summary", "updated")), rel
        assert "> [!tldr]" in text, rel


def test_defaults_have_no_creator_id():
    assert "creator" not in P.defaults()["roblox"]


def test_empty_platforms_means_not_yet():
    d = P.defaults()
    P.set_value(d, "publish.platforms", "")
    assert d["publish"]["platforms"] == [] and P.check(d) == []


def test_plan_sets_agents():
    d = P.defaults()
    P.set_value(d, "plan", "max")
    assert d["agents"]["parallelBuilders"] == 3
    P.set_value(d, "plan", "pro")
    assert d["agents"]["parallelBuilders"] == 1 and d["agents"]["builderEffort"] == "medium"


def test_experience_sets_guidance():
    d = P.defaults()
    P.set_value(d, "experience", "experienced")
    assert d["guidance"] == "short"
    P.set_value(d, "experience", "beginner")
    assert d["guidance"] == "steps"


def test_unshipped_packs_become_wanted(monkeypatch):
    monkeypatch.setattr(P, "shipped_packs", lambda: ("animal",))
    d = P.defaults()
    notes = P.set_value(d, "packs", "animal,prop,vfx")
    assert d["packs"] == ["animal"] and d["wantedPacks"] == ["prop", "vfx"] and "prop" in notes[0]


def test_bad_choice_is_refused():
    with pytest.raises(ValueError):
        P.set_value(P.defaults(), "autonomy", "yolo")
    with pytest.raises(ValueError):
        P.set_value(P.defaults(), "packs", "dinosaur")
    with pytest.raises(ValueError):
        P.set_value(P.defaults(), "publish.platforms", "steam")


def test_nested_set_and_bool():
    d = P.defaults()
    P.set_value(d, "publish.accounts.itch.email", "done")
    P.set_value(d, "roblox.openCloud", "true")
    assert d["publish"]["accounts"]["itch"]["email"] == "done" and d["roblox"]["openCloud"] is True


def test_check_finds_problems():
    d = P.defaults()
    d["plan"] = "free"
    d["packs"] = []
    problems = P.check(d)
    assert any("plan" in p for p in problems) and any("packs" in p for p in problems)


def test_never_stores_a_key():
    with pytest.raises(ValueError):
        P.set_value(P.defaults(), "roblox.apiKey", "abc")


def test_non_object_profile_is_refused(tmp_path):
    p = tmp_path / "work" / "profile.json"
    p.parent.mkdir()
    p.write_text("[1, 2]", encoding="utf-8")
    with pytest.raises(SystemExit):
        P.load(tmp_path)
    with pytest.raises(SystemExit):
        P.main(["--init"], root=tmp_path)
    assert p.read_text(encoding="utf-8") == "[1, 2]"


def test_shipped_packs_come_from_pack_json():
    assert "animal" in P.shipped_packs()


def test_ugc_is_known_but_wanted(monkeypatch):
    monkeypatch.setattr(P, "shipped_packs", lambda: ("animal",))
    d = P.defaults()
    P.set_value(d, "packs", "animal,ugc")
    assert d["packs"] == ["animal"] and d["wantedPacks"] == ["ugc"]


def test_upgrade_moves_shipped_wanted_packs(monkeypatch):
    monkeypatch.setattr(P, "shipped_packs", lambda: ("animal", "prop"))
    d = P.defaults()
    d["wantedPacks"] = ["prop", "vfx"]
    assert P.upgrade(d) == ["now enabled: prop (was wanted)"]
    assert d["packs"] == ["animal", "prop"] and d["wantedPacks"] == ["vfx"]


def test_upgrade_cli(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(P, "shipped_packs", lambda: ("animal", "prop"))
    P.main(["--init"], root=tmp_path)
    data = P.load(tmp_path)
    data["wantedPacks"] = ["prop"]
    P.save(data, tmp_path)
    assert P.main(["--upgrade"], root=tmp_path) == 0
    assert P.load(tmp_path)["packs"] == ["animal", "prop"]
    assert "now enabled: prop (was wanted)" in capsys.readouterr().out
    assert P.main(["--upgrade"], root=tmp_path) == 0
    assert "packs up to date" in capsys.readouterr().out


def test_upgrade_without_profile(tmp_path, capsys):
    assert P.main(["--upgrade"], root=tmp_path) == 0
    assert "No profile yet" in capsys.readouterr().out
