import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import sculta as S  # noqa: E402


class Run:
    def __init__(self, code, out=""):
        self.returncode, self.stdout, self.stderr = code, out, ""


def test_command_and_ok(monkeypatch, tmp_path):
    seen = {}
    monkeypatch.setattr(S.shutil, "which", lambda n: "/usr/bin/npx")
    monkeypatch.setattr(S.subprocess, "run", lambda cmd, **kw: seen.setdefault("cmd", cmd) and Run(0))
    src = tmp_path / "chest.sculta"
    src.write_text("box")
    assert S.build(src, tmp_path / "out") == 0
    cmd = seen["cmd"]
    assert cmd[:4] == ["/usr/bin/npx", "-y", "sculta-3d", "eval"] and "--critique" in cmd and "--scene" in cmd
    assert "--strict" in cmd
    assert cmd[cmd.index("--out") + 1] == str(tmp_path / "out" / "blockout.glb")
    assert cmd[cmd.index("--render") + 1] == str(tmp_path / "out" / "blockout.png")
    assert "--" not in cmd  # sculta-3d 0.4.6 rejects "--" [Measured, Tidewood Chest]
    assert cmd[-1] == str(src.resolve())  # absolute, so a name starting with "-" is never read as a flag


def test_not_watertight_exit_3(monkeypatch, tmp_path, capsys):
    monkeypatch.setattr(S.shutil, "which", lambda n: "/usr/bin/npx")
    monkeypatch.setattr(S.subprocess, "run", lambda cmd, **kw: Run(3, "open edge"))
    src = tmp_path / "c.sculta"
    src.write_text("box")
    assert S.build(src, tmp_path) == 3
    assert "not watertight" in capsys.readouterr().out


def test_no_node(monkeypatch, tmp_path, capsys):
    monkeypatch.setattr(S.shutil, "which", lambda n: None)
    assert S.build(tmp_path / "c.sculta", tmp_path) == S.NO_NODE == 4
    assert "Blender-only route" in capsys.readouterr().out
