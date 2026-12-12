import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import codex_image as CI  # noqa: E402
import generate_sheets as GS  # noqa: E402


def test_prompt_goes_before_images():
    cmd = CI.codex_command("PROMPT", ["/abs/a.png", "/abs/b.png"])
    assert cmd[:7] == ["codex", "exec", "--skip-git-repo-check", "-s", "workspace-write", "-C", "."]
    assert cmd[7] == "PROMPT" and cmd[8:] == ["-i", "/abs/a.png", "-i", "/abs/b.png"]


def test_own_image_uses_session_from_log(tmp_path):
    (tmp_path / "S1").mkdir()
    old, new = tmp_path / "S1" / "old.png", tmp_path / "S1" / "new.png"
    old.write_bytes(b"1")
    new.write_bytes(b"2")
    os.utime(old, (1, 1))
    img, session = CI.own_image("... session id: S1\n...", tmp_path)
    assert img == new and session == "S1"
    assert CI.own_image("no session here", tmp_path) == (None, None)


def test_prompt_lookup_accepts_numbered_and_plain_names(tmp_path):
    p = tmp_path / "prompts"
    p.mkdir()
    (p / "84_Owl.md").write_text("x", encoding="utf-8")
    (p / "Fox.md").write_text("y", encoding="utf-8")
    assert GS.find_prompt(tmp_path, "Owl") == p / "84_Owl.md"
    assert GS.find_prompt(tmp_path, "Fox") == p / "Fox.md"
    assert GS.all_ids(tmp_path) == ["Fox", "Owl"]


def test_jobs_run_each_id_once(tmp_path, monkeypatch):
    p = tmp_path / "prompts"
    p.mkdir()
    for name in ("A", "B"):
        (p / f"{name}.md").write_text(name, encoding="utf-8")
    seen = []
    monkeypatch.setattr(GS.CI, "run", lambda out, prompt, log, refs: seen.append((out.name, refs)) or 0)
    assert GS.main([str(tmp_path), "--refs", "/abs/t.png", "--jobs", "2", "--no-template"]) == 0
    assert sorted(seen) == [("A.png", ["/abs/t.png"]), ("B.png", ["/abs/t.png"])]


# ---- review fixes ----
import subprocess  # noqa: E402
import time  # noqa: E402


def _setup_run(tmp_path, monkeypatch, behaviour):
    images = tmp_path / "images"
    (images / "S9").mkdir(parents=True)
    png = images / "S9" / "gen.png"
    png.write_bytes(b"PNG")
    monkeypatch.setattr(CI.CFG, "codex_images", lambda: images)
    prompt = tmp_path / "p.md"
    prompt.write_text("draw", encoding="utf-8")
    calls = []

    def fake_run(cmd, **kw):
        calls.append((cmd, kw))
        return behaviour(cmd, kw)

    monkeypatch.setattr(CI.subprocess, "run", fake_run)
    return prompt, calls


def test_run_success_copies_and_uses_devnull_and_timeout(tmp_path, monkeypatch):
    def ok(cmd, kw):
        kw["stdout"].write("session id: S9\n")
        return None

    prompt, calls = _setup_run(tmp_path, monkeypatch, ok)
    out = tmp_path / "out" / "A.png"
    assert CI.run(out, prompt, tmp_path / "log" / "A.log", []) == 0
    kw = calls[0][1]
    assert kw["stdin"] == subprocess.DEVNULL
    assert Path(kw["cwd"]) == out.parent.resolve()
    assert kw["timeout"] == CI.TIMEOUT_S == 900
    assert out.read_bytes() == b"PNG"


def test_run_timeout_is_failure(tmp_path, monkeypatch):
    def boom(cmd, kw):
        raise subprocess.TimeoutExpired(cmd, 1)

    prompt, _ = _setup_run(tmp_path, monkeypatch, boom)
    out = tmp_path / "out" / "A.png"
    assert CI.run(out, prompt, tmp_path / "A.log", []) == 1
    assert not out.exists()


def test_run_missing_codex_is_failure_with_hint(tmp_path, monkeypatch, capsys):
    def boom(cmd, kw):
        raise FileNotFoundError("codex")

    prompt, _ = _setup_run(tmp_path, monkeypatch, boom)
    assert CI.run(tmp_path / "o" / "A.png", prompt, tmp_path / "A.log", []) == 1
    text = capsys.readouterr().out
    assert "Codex CLI" in text and "FAILED" in text


def test_own_image_ignores_stale_png(tmp_path):
    (tmp_path / "S1").mkdir()
    stale = tmp_path / "S1" / "stale.png"
    stale.write_bytes(b"1")
    os.utime(stale, (1, 1))
    assert CI.own_image("session id: S1", tmp_path, since=time.time() - 5) == (None, "S1")
    fresh = tmp_path / "S1" / "fresh.png"
    fresh.write_bytes(b"2")
    assert CI.own_image("session id: S1", tmp_path, since=time.time() - 5)[0] == fresh


def test_one_failing_job_does_not_abort_batch(tmp_path, monkeypatch, capsys):
    p = tmp_path / "prompts"
    p.mkdir()
    for name in ("A", "B", "C"):
        (p / f"{name}.md").write_text(name, encoding="utf-8")
    seen = []

    def fake(out, prompt, log, refs):
        if out.name == "B.png":
            raise RuntimeError("boom")
        seen.append(out.name)
        return 0

    monkeypatch.setattr(GS.CI, "run", fake)
    assert GS.main([str(tmp_path), "--jobs", "1", "--no-template"]) == 1
    assert sorted(seen) == ["A.png", "C.png"]
    assert "B: FAILED (RuntimeError: boom)" in capsys.readouterr().out


def test_no_prompts_returns_nonzero(tmp_path, capsys):
    (tmp_path / "prompts").mkdir()
    assert GS.main([str(tmp_path)]) == 1
    assert "no prompts" in capsys.readouterr().out.lower()


def test_missing_prompt_id_errors(tmp_path):
    (tmp_path / "prompts").mkdir()
    try:
        GS.main([str(tmp_path), "Nope"])
    except SystemExit as e:
        assert "Nope" in str(e.code)
    else:
        raise AssertionError("expected SystemExit")


def test_template_option_replaces_default(tmp_path):
    t = tmp_path / "prop.png"
    t.write_bytes(b"x")
    assert GS.with_template(["ref.png"], True, t) == [str(t), "ref.png"]
