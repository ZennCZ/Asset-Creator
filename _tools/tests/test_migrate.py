import json
from pathlib import Path

import pytest

import migrate as M


def old_vault(make_vault):
    return make_vault({
        "assets/animals/X/spec.json": "{}", "assets/ledger.json": "{}", "biomes/B/animals.json": "{}",
        "exports/B/a.zip": b"zip", "Decisions.md": "d", "Open Questions.md": "q", "Lessons.md": "l",
        "Symptoms.md": "s", "90 Journal/2026-12-01 – a.md": "j", "20 Animals/Start – Animals.md": "h",
        "01 Character and Story/Start – Character and Story.md": "c", "07 Grading/Start – Grading.md": "g",
        "000 Start Here.md": "start",
        "pipeline.config.json": json.dumps({"scoreLog": "assets/scores.jsonl", "blender": "/b"}),
    })


def test_dry_run_moves_nothing(make_vault):
    root = old_vault(make_vault)
    plan = M.plan(root)
    assert ("move", "assets", "work/assets") in plan
    assert (root / "assets" / "ledger.json").exists() and not (root / "work").exists()


def test_apply_moves_and_keeps_every_byte(make_vault):
    root = old_vault(make_vault)
    before = M.tally(root)
    M.apply(root)
    assert M.tally(root)[0] == before[0] + 1  # + work/migration-log.json
    assert (root / "work/assets/animals/X/spec.json").exists()
    assert (root / "packs/animal/01 Character and Story/Start – Character and Story.md").exists()
    assert (root / "core/07 Grading/Start – Grading.md").exists()
    assert (root / "work/journal/2026-12-01 – a.md").exists()
    assert (root / "00 Start/000 Start Here.md").exists()
    cfg = json.loads((root / "work/pipeline.config.json").read_text(encoding="utf-8"))
    assert cfg["scoreLog"] == "work/assets/scores.jsonl" and cfg["blender"] == "/b"


def test_blocked_target_stops_everything(make_vault):
    root = old_vault(make_vault)
    (root / "work/assets").mkdir(parents=True)
    with pytest.raises(SystemExit):
        M.apply(root)
    assert (root / "biomes").exists()  # nothing moved


def test_second_run_is_a_no_op(make_vault):
    root = old_vault(make_vault)
    M.apply(root)
    assert all(status == "skip" for status, _, _ in M.plan(root))


def test_existing_work_dir_without_the_target_is_allowed(make_vault):
    root = old_vault(make_vault)
    (root / "work" / "notes").mkdir(parents=True)
    (root / "work" / "profile.json").write_text("{}", encoding="utf-8")
    assert all(status != "BLOCKED" for status, _, _ in M.plan(root))
    M.apply(root)
    assert (root / "work/assets/ledger.json").exists() and (root / "work/notes/animals").is_dir()
    assert (root / "work/profile.json").read_text(encoding="utf-8") == "{}"


def test_config_without_score_log_stays_unchanged(make_vault):
    root = make_vault({"pipeline.config.json": '{"blender": "/b"}'})
    M.apply(root)
    assert json.loads((root / "work/pipeline.config.json").read_text(encoding="utf-8")) == {"blender": "/b"}


def test_main_dry_run_prints_plan(make_vault, capsys):
    root = old_vault(make_vault)
    assert M.main([], root=root) == 0
    out = capsys.readouterr().out
    assert "move     assets -> work/assets" in out and "dry run" in out
    assert not (root / "work").exists()


def test_earlier_log_is_never_overwritten(make_vault):
    root = old_vault(make_vault)
    M.apply(root)
    first = (root / "work/migration-log.json").read_text(encoding="utf-8")
    M.apply(root)  # nothing to move: no new log
    (root / "Lessons.md").write_text("again", encoding="utf-8")
    (root / "core/Lessons.md").rename(root / "core/Old Lessons.md")
    M.apply(root)
    assert (root / "work/migration-log.json").read_text(encoding="utf-8") == first
    assert (root / "work/migration-log-2.json").exists() and not (root / "work/migration-log-3.json").exists()


def test_failed_move_still_logs_what_finished(make_vault, monkeypatch):
    root = old_vault(make_vault)
    real, calls = M.os.rename, []

    def flaky(src, dst):
        calls.append(src)
        if len(calls) == 2:
            raise OSError(18, "Invalid cross-device link")
        real(src, dst)

    monkeypatch.setattr(M.os, "rename", flaky)
    with pytest.raises(OSError):
        M.apply(root)
    assert (root / "work/assets/ledger.json").exists()  # 1st done
    assert (root / "biomes/B/animals.json").exists() and not (root / "work/biomes").exists()  # 2nd untouched
    log = json.loads((root / "work/migration-log.json").read_text(encoding="utf-8"))
    assert log["moves"] == [["move", "assets", "work/assets"]]
    assert "cross-device" in log["error"]


def test_config_is_written_atomically(make_vault, monkeypatch):
    root = old_vault(make_vault)
    real, seen = M.os.replace, []

    def spy(src, dst):
        seen.append((Path(src), Path(dst)))
        real(src, dst)

    monkeypatch.setattr(M.os, "replace", spy)
    M.apply(root)
    cfg = root / "work/pipeline.config.json"
    assert [d for _, d in seen] == [cfg] and seen[0][0].parent == cfg.parent
    assert json.loads(cfg.read_text(encoding="utf-8"))["scoreLog"] == "work/assets/scores.jsonl"
    assert sorted(p.name for p in cfg.parent.glob("pipeline.config*")) == ["pipeline.config.json"]
