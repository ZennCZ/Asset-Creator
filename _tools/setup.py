"""Check and set up everything the pipeline needs; Claude runs this first in a fresh copy of the vault.

    python3 _tools/setup.py           # check, create work/pipeline.config.json and work/assets/ledger.json, print the report
    python3 _tools/setup.py --smoke   # also build an archetype without renders and run the tests
    python3 _tools/setup.py --publish # account checklist for the platforms chosen in work/profile.json
    python3 _tools/setup.py --creator userId=<number>   # or groupId=<number>: who owns uploaded assets

Each line is OK (done), FIX (Claude runs the shown command after the user agrees), YOU (only the user can do it,
show it as printed), OPT (optional or needed only later) or FAIL (a check or the smoke test broke: show the output,
do not guess a fix). This script never installs anything and never reads or prints the Roblox API key.
"""
from __future__ import annotations

import argparse
import json
import os
import platform
import re
import shutil
import subprocess
import sys
import sysconfig
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools" / "common"))
import config as CFG  # noqa: E402

sys.path.insert(0, str(ROOT / "_tools"))
import packs as PK  # noqa: E402

WORK = CFG.WORK

MAC, WIN = platform.system() == "Darwin", platform.system() == "Windows"


def line(status: str, label: str, detail: str) -> str:
    return f"{status:<4} {label}: {detail}"


def _run(cmd: list[str], timeout: int = 15) -> tuple[int, str]:
    """Run a short probe. Returns (code, output); a timeout is code 124 with "timed out" in the output."""
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout, stdin=subprocess.DEVNULL)
        return r.returncode, (r.stdout + r.stderr).strip()
    except subprocess.TimeoutExpired:
        return 124, f"timed out after {timeout} s"
    except OSError as err:
        return 1, str(err)


def _install(mac: str, win: str, other: str) -> str:
    return mac if MAC else win if WIN else other


MIGRATE = "old layout: run python3 _tools/migrate.py (dry run first, ask the user)"


def _config_path() -> Path:
    return WORK / "pipeline.config.json"


def _legacy_config() -> Path | None:
    """The root pipeline.config.json of a vault from before part A, while work/ has no config yet (else None)."""
    old = ROOT / "pipeline.config.json"
    return old if old.exists() and not _config_path().exists() else None


def _config() -> dict:
    path = _legacy_config() or _config_path()  # an old root config is only read: migrate.py moves it
    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        example = ROOT / "pipeline.config.example.json"
        path.write_text(example.read_text(encoding="utf-8") if example.exists() else "{}\n", encoding="utf-8")
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except ValueError as err:
        raise SystemExit(f"{path} is not valid JSON: {err}")
    if not isinstance(data, dict):
        raise SystemExit(f"{path} must contain a JSON object")
    return data


def _save(cfg: dict) -> bool:
    """Write work/pipeline.config.json. False (nothing written) while the old root config is not migrated yet."""
    if _legacy_config():
        return False
    _config_path().write_text(json.dumps(cfg, indent=2) + "\n", encoding="utf-8")
    CFG.load.cache_clear()
    return True


def check_python():
    ok = sys.version_info >= (3, 10)
    return ("OK" if ok else "YOU", "Python", platform.python_version() if ok else
            f"{platform.python_version()} is too old: install Python 3.10+ from https://www.python.org/downloads/")


def _has_module(name: str) -> bool:
    try:
        __import__(name)
    except ImportError:
        return False
    return True


def _externally_managed() -> bool:
    """PEP 668: pip refuses to install into this interpreter without --break-system-packages."""
    return (Path(sysconfig.get_paths()["stdlib"]) / "EXTERNALLY-MANAGED").exists()


def check_packages():
    # Only Pillow: numpy is used by one script that runs inside Blender, which bundles its own numpy.
    if _has_module("PIL"):
        return "OK", "Python packages", "pillow"
    if _externally_managed():
        cmd = f"{sys.executable} -m pip install --user --break-system-packages Pillow"
        note = " (this Python is externally managed, PEP 668)"
    else:
        cmd, note = f"{sys.executable} -m pip install --user Pillow", ""
    return "FIX", "Python packages", f"missing pillow{note} -> {cmd}"


def check_uv():
    if shutil.which("uv"):
        return "OK", "uv", "found"
    return "FIX", "uv", "missing -> " + _install("brew install uv", "winget install --id=astral-sh.uv -e",
                                                  "curl -LsSf https://astral.sh/uv/install.sh | sh")


def check_ffmpeg():
    if shutil.which("ffmpeg"):
        return "OK", "ffmpeg", "found"
    if MAC:
        return "FIX", "ffmpeg", "missing ffmpeg -> brew install ffmpeg"
    if WIN:
        return "FIX", "ffmpeg", "missing ffmpeg -> winget install Gyan.FFmpeg"
    return "YOU", "ffmpeg", "missing ffmpeg -> install it with your package manager, e.g. sudo apt install ffmpeg"


def check_zstd():
    if shutil.which("zstd"):
        return "OK", "zstd", "found"
    return "FIX", "zstd", "missing -> " + _install("brew install zstd", "winget install Meta.Zstandard -e",
                                                   "sudo apt install zstd") + " (needed by the export privacy scan, step 08)"


def check_blender():
    cfg = _config()
    env = os.environ.get("BLENDER", "").strip()
    if env:  # config.blender() prefers $BLENDER, so it decides
        exe = CFG.executable(env)
        if Path(exe).is_file():
            return "OK", "Blender", f"{exe} (from $BLENDER)"
        return "YOU", "Blender", f"$BLENDER points to {exe}, which does not exist: fix or unset it"
    if cfg.get("blender"):
        exe = CFG.executable(str(cfg["blender"]))
        if Path(exe).is_file():
            return "OK", "Blender", exe  # a valid user setting is never overwritten
    found = CFG.blender_candidates()
    if not found:
        return "YOU", "Blender", "not found -> install Blender 5.2 LTS from https://www.blender.org/download/lts/ and run setup again"
    version, exe = found[-1]
    cfg["blender"] = exe
    if not _save(cfg):
        return "FIX", "Blender", f"found {exe}, not saved: {MIGRATE}"
    ver = ".".join(map(str, version)) if version != (0,) else "unknown version"
    note = "" if version[:2] == (5, 2) else " (tested with 5.2.3; other versions may differ)"
    return "OK", "Blender", f"{ver} at {exe}, saved to pipeline.config.json{note}"


def check_codex():
    note = "optional: automates sheets (step 02); without it you make sheets in ChatGPT by hand"
    exe = shutil.which("codex")
    if not exe:
        return "OPT", "Codex CLI", f"missing; {note}"
    code, out = _run([exe, "login", "status"])
    if code == 124:
        return "OPT", "Codex CLI", f"`codex login status` {out}; {note}"
    if code != 0:
        return "OPT", "Codex CLI", f"not logged in (`codex login`); {note}"
    return "OK", "Codex CLI", "found and logged in"


def _pack_requires() -> set[str]:
    """Programs the enabled packs need (all packs when there is no readable profile)."""
    try:
        enabled = json.loads((WORK / "profile.json").read_text(encoding="utf-8")).get("packs")
    except (OSError, ValueError, AttributeError):
        enabled = None
    out = set()
    for pid, p in PK.load_packs(ROOT).items():
        if enabled is None or pid in enabled:
            out |= set(p.get("requires", []))
    return out


def check_node():
    exe = shutil.which("npx")
    if exe:
        return "OK", "Node (npx)", exe
    if "node" in _pack_requires():
        return "YOU", "Node (npx)", ("missing: the prop pack runs Sculta with npx for low-poly props -> install "
                                     "Node.js LTS from https://nodejs.org (without it the Blender-only route is used)")
    return "OPT", "Node (npx)", "not needed by the enabled packs"


def check_generated_images():
    folder = CFG.codex_images()
    if folder.exists():
        return "OK", "Codex image folder", str(folder)
    return "OPT", "Codex image folder", f"created by Codex on the first image run ({folder})"


def check_rojo():
    exe = shutil.which("rojo")
    if not exe:
        return "OPT", "Rojo", "Rojo 7.7 is needed for step 09 -> https://rojo.space/docs/v7/getting-started/installation/"
    code, out = _run([exe, "--version"])
    found = re.search(r"\d+\.\d+\.\d+", out) if code == 0 else None
    if found and found.group(0).startswith("7.7."):
        return "OK", "Rojo", out
    shown = found.group(0) if found else (out or f"exit code {code}")
    return "OPT", "Rojo", f"found {shown}, tested with 7.7 (needed for step 09) -> https://rojo.space/docs/v7/getting-started/installation/"


def check_superpowers():
    key = "superpowers@superpowers-marketplace"
    try:
        plugins = json.loads((Path.home() / ".claude" / "plugins" / "installed_plugins.json").read_text(encoding="utf-8"))
        installed = isinstance(plugins, dict) and isinstance(plugins.get("plugins"), dict) and key in plugins["plugins"]
    except (OSError, ValueError):
        installed = False
    if installed:
        return "OK", "superpowers plugin", "installed"
    return ("YOU", "superpowers plugin", "in Claude Code run `/plugin marketplace add obra/superpowers-marketplace`, "
            "then `/plugin install superpowers@superpowers-marketplace`, then start a new session")


def check_studio_mcp():
    return ("OPT", "Roblox Studio MCP", "needed for step 09: enable the Studio MCP server (see the Roblox Creator docs, "
            "search 'Studio MCP') and add it to Claude Code; one writer at a time")


def check_blender_mcp():
    return ("OPT", "Blender MCP", "needed only to inspect scenes interactively: enable the Blender MCP add-on in Blender "
            "and add its server to Claude Code")


def check_api_key():
    if os.environ.get("ROBLOX_API_KEY", "").strip() or CFG.api_key_file().exists():
        return "OK", "Roblox Open Cloud key", "present (never shown)"
    return ("OPT", "Roblox Open Cloud key", f"needed for uploads (step 09): create a key with Assets read+write on "
            f"create.roblox.com/dashboard/credentials and save it to {CFG.api_key_file()}")


def check_creator():
    c = {k: v for k, v in (_config().get("robloxCreator") or {}).items() if str(v).strip()}
    if c:
        return "OK", "Roblox creator", ", ".join(f"{k}={v}" for k, v in c.items())
    return "OPT", "Roblox creator", "needed for uploads: python3 _tools/setup.py --creator userId=<your user id> (or groupId=<group id>)"


def set_creator(spec: str) -> tuple[str, str, str]:
    """Write "robloxCreator": {"userId": n} or {"groupId": n} (exactly one, as config.creator() needs)."""
    kind, _, value = (part.strip() for part in spec.partition("="))
    if kind not in ("userId", "groupId") or not value.isdigit():
        return "FAIL", "Roblox creator", "use --creator userId=<number> or --creator groupId=<number>"
    cfg = _config()
    cfg["robloxCreator"] = {kind: value}
    if not _save(cfg):
        return "FIX", "Roblox creator", f"not saved: {MIGRATE}"
    return "OK", "Roblox creator", f"{kind}={value} saved to work/pipeline.config.json"


def check_rubrics():
    folder = CFG.rubrics()
    missing = [n for n in ("model.md", "animation.md", "vfx.md") if not (folder / n).is_file()]
    if not missing:
        return "OK", "Grading rubrics", "3 files"
    return "YOU", "Grading rubrics", f"missing {', '.join(missing)} in {folder}: download the vault again"


def check_ledger():
    ledger = WORK / "assets" / "ledger.json"
    if not ledger.exists() and ((ROOT / "assets" / "ledger.json").exists() or _legacy_config()):
        return "FIX", "Asset ledger", MIGRATE
    if not ledger.exists():
        ledger.parent.mkdir(parents=True, exist_ok=True)
        ledger.write_text("{}\n", encoding="utf-8")
    return "OK", "Asset ledger", "work/assets/ledger.json"


def publish_report() -> list[tuple[str, str, str]]:
    """Account steps for the platforms in work/profile.json; OK when marked done, else YOU (only the user can)."""
    prof_file = WORK / "profile.json"
    if not prof_file.is_file():
        return [("YOU", "Publishing", "no work/profile.json yet: run the interview (00 Start/Interview.md)")]
    try:
        prof = json.loads(prof_file.read_text(encoding="utf-8"))
    except ValueError as err:
        return [("FAIL", "Publishing", f"work/profile.json is not valid JSON: {err}")]
    prof = (prof.get("publish") if isinstance(prof, dict) else None) or {}
    table = json.loads((ROOT / "_tools" / "platforms.json").read_text(encoding="utf-8"))
    rows = []
    for pid in prof.get("platforms", []):
        info = table.get(pid)
        if not isinstance(info, dict):
            rows.append(("FAIL", f"Publishing: {pid}", "unknown platform in work/profile.json"))
            continue
        done = prof.get("accounts", {}).get(pid, {})
        for step_id, text in info["steps"]:
            status = "OK" if done.get(step_id) == "done" else "YOU"
            rows.append((status, f"{info['name']}: {step_id}", text))
    if not rows:
        rows.append(("OK", "Publishing", "no public platform chosen"))
    rows.append(("OK", "Publishing facts", f"checked {table['checked']}: re-check the official pages before launch"))
    return rows


CHECKS = (check_python, check_packages, check_uv, check_ffmpeg, check_zstd, check_blender, check_codex, check_node, check_generated_images,
          check_rojo, check_superpowers, check_studio_mcp, check_blender_mcp, check_api_key, check_creator, check_rubrics, check_ledger)


def exit_code(results) -> int:
    return 1 if any(status in ("FIX", "YOU", "FAIL") for status, _, _ in results) else 0


def smoke() -> tuple[str, str, str]:
    """Build the Meganeura archetype without renders in a temp folder, then run the vault's tests."""
    work = Path(tempfile.mkdtemp(prefix="vap_smoke_"))
    animal = work / "Meganeura"
    shutil.copytree(ROOT / "examples" / "archetypes" / "Meganeura", animal)
    uv = shutil.which("uv") or "uv"
    steps = [[sys.executable, str(animal / "spec_gen.py")],
             [sys.executable, str(ROOT / "tools" / "voxel" / "build.py"), str(animal / "spec.json"), "--no-renders"],
             [uv, "run", "--no-project", "--with", "pytest", "--with", "pillow", "--with", "numpy",
              "python", "-m", "pytest", str(ROOT / "tools"), str(ROOT / "_tools" / "tests"), "-q", "-p", "no:cacheprovider"]]
    try:
        for cmd in steps:
            code, out = _run_long(cmd)  # no timeout: the Blender build and the tests take minutes
            if code != 0:
                tail = "\n".join("    " + ln for ln in out.splitlines()[-5:]) or f"    exit code {code}"
                return "FAIL", "Smoke test", f"`{' '.join(cmd[:3])}` failed, last output:\n{tail}"
    finally:
        shutil.rmtree(work, ignore_errors=True)
    return "OK", "Smoke test", "archetype built, tests passed"


def _run_long(cmd: list[str]) -> tuple[int, str]:
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, cwd=ROOT, stdin=subprocess.DEVNULL)
    except OSError as err:
        return 1, str(err)
    return r.returncode, (r.stdout + r.stderr).strip()


def _safe(check) -> tuple[str, str, str]:
    try:
        return check()
    except Exception as err:  # one broken check must not hide the rest of the report
        return "FAIL", check.__name__.removeprefix("check_"), f"{type(err).__name__}: {err}"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Set up the Voxel Animal Pipeline vault.")
    ap.add_argument("--smoke", action="store_true", help="also build an archetype and run the tests")
    ap.add_argument("--publish", action="store_true", help="account checklist for the chosen platforms")
    ap.add_argument("--creator", metavar="userId=N|groupId=N", help="who owns uploaded assets (saved to the config)")
    args = ap.parse_args(argv)
    if args.creator:
        r = set_creator(args.creator)
        print(line(*r))
        return 0 if r[0] == "OK" else 1
    if args.publish:
        rows = publish_report()
        for r in rows:
            print(line(*r))
        print("Mark a step done: python3 _tools/vault_profile.py --set publish.accounts.<platform>.<step>=done")
        return exit_code(rows)
    results = [_safe(check) for check in CHECKS]
    if args.smoke and exit_code(results) == 0:
        results.append(smoke())
    for r in results:
        print(line(*r))
    code = exit_code(results)
    print("ALL OK" if code == 0 else "Not done yet: run the FIX commands (ask the user first) and show the YOU steps.")
    return code


if __name__ == "__main__":
    sys.exit(main())
