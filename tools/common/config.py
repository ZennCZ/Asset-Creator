"""Machine settings for the pipeline tools: pipeline.config.json in work/ (the old root file is still read) (environment variables win).

`python3 _tools/setup.py` creates the file from pipeline.config.example.json. Tools import this module instead of
hard-coding paths:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "common")); import config as CFG
"""
from __future__ import annotations

import glob
import json
import os
import platform
import plistlib
import re
import shutil
import sys
import tempfile
from functools import lru_cache
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
WORK = Path(os.environ.get("VAP_WORK") or ROOT / "work")  # the user's own work; vault updates never touch it
CONFIG = WORK / "pipeline.config.json"
LEGACY_CONFIG = ROOT / "pipeline.config.json"  # before part A; read with a warning until migrate.py ran
FONTS = ("/System/Library/Fonts/Supplemental/Arial Bold.ttf", "/System/Library/Fonts/Helvetica.ttc",
         r"C:\Windows\Fonts\arialbd.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
         "/usr/share/fonts/dejavu-sans-fonts/DejaVuSans-Bold.ttf", "/usr/share/fonts/dejavu-sans-fonts/DejaVuSans.ttf",
         "/usr/share/fonts/TTF/DejaVuSans-Bold.ttf", "/usr/share/fonts/TTF/DejaVuSans.ttf",
         "/usr/share/fonts/liberation-sans/LiberationSans-Bold.ttf", "/usr/share/fonts/liberation-sans/LiberationSans-Regular.ttf")


def work(*parts: str) -> Path:
    """A path inside the user's work folder, e.g. work("assets", "animals", ident)."""
    return WORK.joinpath(*parts)


def config_file() -> Path:
    if CONFIG.exists() or not LEGACY_CONFIG.exists():
        return CONFIG
    print(f"warning: {LEGACY_CONFIG.name} is still at the vault root; run python3 _tools/migrate.py",
          file=sys.stderr)
    return LEGACY_CONFIG


@lru_cache(maxsize=1)
def load() -> dict:
    cfg = config_file()
    if not cfg.exists():
        return {}
    try:
        data = json.loads(cfg.read_text(encoding="utf-8"))
    except ValueError as e:
        raise SystemExit(f"{cfg} is not valid JSON: {e}")
    return data if isinstance(data, dict) else {}


def path(value: str) -> Path:
    """A config path: ~ expanded, relative paths start at the vault root."""
    p = Path(os.path.expanduser(value))
    return p if p.is_absolute() else ROOT / p


def executable(value: str) -> str:
    """A program setting: a bare name ("blender") is looked up on PATH, anything with a separator is a path."""
    value = os.path.expanduser(value)
    if os.sep in value or "/" in value or "\\" in value:
        return str(path(value))
    return shutil.which(value) or value


def _version(text: str) -> tuple[int, ...]:
    return tuple(int(x) for x in re.findall(r"\d+", text)[:3])


def blender_candidates() -> list[tuple[tuple[int, ...], str]]:
    """Installed Blenders as (version, executable), sorted so the newest is last."""
    found = []
    system = platform.system()
    if system == "Darwin":
        for app in glob.glob("/Applications/Blender*.app"):
            exe = Path(app) / "Contents" / "MacOS" / "Blender"
            try:
                with open(Path(app) / "Contents" / "Info.plist", "rb") as f:
                    ver = str(plistlib.load(f).get("CFBundleShortVersionString", "0"))
            except (OSError, plistlib.InvalidFileException):
                ver = "0"
            if exe.exists():
                found.append((_version(ver), str(exe)))
    elif system == "Windows":
        for exe in glob.glob(r"C:\Program Files\Blender Foundation\Blender*\blender.exe"):
            found.append((_version(Path(exe).parent.name), exe))
    which = shutil.which("blender")
    if which:
        found.append(((0,), which))
    return sorted(found)


def blender() -> str:
    """Blender executable: $BLENDER, then "blender" in the config, then the newest installed one, else "blender"."""
    for value in (os.environ.get("BLENDER", ""), load().get("blender", "")):
        if value:
            return executable(value)
    found = blender_candidates()
    return found[-1][1] if found else "blender"


def font_path() -> str | None:
    for value in (load().get("font", ""), *FONTS):
        if value and path(value).exists():
            return str(path(value))
    return None


def font(size: int):
    """Label font for review images and previews (a Pillow ImageFont)."""
    from PIL import ImageFont

    p = font_path()
    if p:
        return ImageFont.truetype(p, size)
    try:
        return ImageFont.load_default(size)
    except TypeError:  # Pillow < 10.1 has no sized default font
        return ImageFont.load_default()


def codex_images() -> Path:
    return path(load().get("codexImages") or "~/.codex/generated_images")


def api_key_file() -> Path:
    return path(load().get("robloxApiKeyFile") or "~/.config/roblox/api_key")


def load_api_key() -> str:
    """The Open Cloud key from $ROBLOX_API_KEY or the key file. Never print it."""
    key = os.environ.get("ROBLOX_API_KEY", "").strip()
    if not key and api_key_file().is_file():
        key = api_key_file().read_text(encoding="utf-8").strip()
    if not key:
        raise SystemExit(f"No Open Cloud API key: set ROBLOX_API_KEY or put the key in {api_key_file()}.")
    return key


def creator() -> dict:
    """{"userId": "..."} or {"groupId": "..."} from the config. Uploads stop while it is empty."""
    raw = load().get("robloxCreator") or {}
    c = {k: str(raw[k]).strip() for k in ("userId", "groupId") if raw.get(k) is not None and str(raw[k]).strip()}
    if len(c) > 1:
        raise SystemExit('robloxCreator: set either userId or groupId, not both.')
    if not c:
        raise SystemExit('Set "robloxCreator" in pipeline.config.json, e.g. {"userId": "123"} (see _tools/setup.py).')
    return c


def scratch(name: str) -> Path:
    base = load().get("scratch") or os.path.join(tempfile.gettempdir(), "voxel_pipeline")
    p = path(base) / name
    p.mkdir(parents=True, exist_ok=True)
    return p


def rubrics() -> Path:
    return path(load().get("rubrics") or "third_party/quality-score/rubrics")


def score_log() -> Path:
    value = load().get("scoreLog")
    return path(value) if value else work("assets", "scores.jsonl")
