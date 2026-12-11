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


def test_unshipped_packs_become_wanted():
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
