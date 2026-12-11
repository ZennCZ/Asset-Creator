"""Upload one file to Roblox with the Open Cloud Assets API (v1) and record it in work/assets/ledger.json.

Written for this vault from the Roblox Open Cloud documentation (Assets API: create asset, get operation).
    python3 tools/upload/opencloud.py <file> <Model|Decal|Animation|Audio> "<name>" [--desc ...] [--ledger <key>]

The API key comes from $ROBLOX_API_KEY or the key file named in pipeline.config.json. It is sent only in the
x-api-key header and is redacted from every error. Assets belong to "robloxCreator" from the config.
"""
from __future__ import annotations

import argparse
import datetime as dt
import email.utils
import http.client
import json
import math
import os
import pathlib
import sys
import tempfile
import time
import urllib.error
import urllib.request
import uuid

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "common"))
import config as CFG  # noqa: E402

ROOT = CFG.ROOT
WORK = CFG.WORK
LEDGER = WORK / "assets" / "ledger.json"
API = "https://apis.roblox.com/assets/v1"
POLL_SECONDS, POLL_TRIES = 2, 90
POLL_DEADLINE_S = 300  # wall-clock limit for polling, on top of the try budget
MAX_WAIT = 60.0  # no server-supplied wait is ever longer
POST_TIMEOUT, GET_TIMEOUT = 180, 30
RATE_LIMIT_WAIT = 10  # poll wait after a 429 without Retry-After
POST_TRIES, POST_BACKOFF = 4, 5
CONTENT_TYPES = {
    ".fbx": "model/fbx",
    ".glb": "model/gltf-binary",
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".rbxm": "model/x-rbxm",
    ".rbxmx": "model/x-rbxm",
    ".ogg": "audio/ogg",
    ".mp3": "audio/mpeg",
}


def load_key() -> str:
    return CFG.load_api_key()


def _multipart(parts: dict[str, tuple[str | None, str, bytes]]) -> tuple[bytes, str]:
    """{field: (filename or None, content type, data)} -> (body, Content-Type header value)."""
    boundary = f"----vap{uuid.uuid4().hex}"
    chunks = []
    for name, (filename, ctype, data) in parts.items():
        disposition = f'form-data; name="{name}"' + (f'; filename="{filename}"' if filename else "")
        head = f"--{boundary}\r\nContent-Disposition: {disposition}\r\nContent-Type: {ctype}\r\n\r\n"
        chunks.append(head.encode() + data + b"\r\n")
    chunks.append(f"--{boundary}--\r\n".encode())
    return b"".join(chunks), f"multipart/form-data; boundary={boundary}"


def _call(method: str, url: str, key: str, body: bytes | None = None, ctype: str | None = None) -> tuple[int, dict]:
    """One HTTP request -> (status, JSON dict). Status 0 means no usable answer (network error, timeout, non-JSON).

    A Retry-After header on an HTTP error is passed on as "_retryAfter" in the dict.
    """
    req = urllib.request.Request(url, data=body, method=method, headers={"x-api-key": key})
    if ctype:
        req.add_header("Content-Type", ctype)

    def parse(raw: bytes) -> dict:
        value = json.loads(raw or b"{}")
        return value if isinstance(value, dict) else {"value": value}

    timeout = POST_TIMEOUT if method == "POST" else GET_TIMEOUT
    try:
        with urllib.request.urlopen(req, timeout=timeout) as res:
            return res.status, parse(res.read())
    except urllib.error.HTTPError as err:
        try:
            text = err.read().decode("utf-8", "replace")
        except (OSError, http.client.HTTPException):
            text = ""
        try:
            out = parse(text.encode())
        except ValueError:
            out = {"error": _redact(text, key)[:800]}
        wait = err.headers.get("Retry-After") if err.headers else None
        if wait:
            out["_retryAfter"] = wait
        return err.code, out
    except OSError as err:  # URLError, timeouts, connection resets
        return 0, {"error": _redact(str(getattr(err, "reason", None) or err) or type(err).__name__, key)[:200]}
    except http.client.HTTPException as err:  # IncompleteRead, BadStatusLine, ...
        return 0, {"error": _redact(type(err).__name__, key)[:200]}
    except (json.JSONDecodeError, UnicodeDecodeError):  # body was not JSON
        return 0, {"error": "response was not valid JSON"}
    except ValueError:  # e.g. invalid header value: usually a line break inside the key file
        return 0, {"error": "API key file contains invalid characters (line break?)"}


def _redact(value, key: str) -> str:
    text = value if isinstance(value, str) else json.dumps(value)
    return text.replace(key, "[redacted]")[:800]


def _failed(path: pathlib.Path, status: int, value, key: str, operation: str | None = None) -> dict:
    out = {"file": path.name, "status": status, "error": _redact(value, key)}
    if operation:
        out["operation"] = operation  # the asset may already exist: the user can look this operation up
        print(f"hint: the upload was accepted; check GET {API}/{operation} to recover the asset id.", file=sys.stderr)
    return out


def _retry_wait(op: dict, default: float) -> float:
    """Seconds to wait before retrying, always finite and within [0, MAX_WAIT].

    Retry-After may be a number of seconds or an HTTP date; anything unusable gives `default` (also clamped).
    """
    raw = op.get("_retryAfter")
    seconds = None
    if isinstance(raw, (int, float)) and not isinstance(raw, bool):
        seconds = float(raw)
    elif isinstance(raw, str) and raw.strip():
        try:
            seconds = float(raw)
        except ValueError:
            try:
                when = email.utils.parsedate_to_datetime(raw)
                if when.tzinfo is None:
                    when = when.replace(tzinfo=dt.timezone.utc)
                seconds = (when - dt.datetime.now(dt.timezone.utc)).total_seconds()
            except (TypeError, ValueError, IndexError, OverflowError):
                seconds = None
    if seconds is None or not math.isfinite(seconds):
        seconds = default
    if not math.isfinite(seconds):
        seconds = MAX_WAIT
    return min(max(seconds, 0.0), MAX_WAIT)


def _send_request(url: str, key: str, body: bytes, header: str) -> tuple[int, dict]:
    """POST; only 429 is retried. A 503 (or a timeout) might still have created the asset, and retrying it would
    risk a duplicate upload, so it is reported as a failure instead."""
    for attempt in range(1, POST_TRIES + 1):
        status, op = _call("POST", url, key, body, header)
        if status != 429 or attempt == POST_TRIES:
            break
        time.sleep(_retry_wait(op, POST_BACKOFF * attempt))
    return status, op


def upload(path, asset_type: str, display: str, description: str) -> dict:
    """One file -> {"file", "assetId", "moderation"?} on success, {"file", "status", "error"} on failure.

    A failure after the POST was accepted also carries "operation" (e.g. "operations/<id>").
    """
    path = pathlib.Path(path)
    ctype = CONTENT_TYPES.get(path.suffix.lower())
    if not ctype:
        return {"file": path.name, "status": 0, "error": f"unsupported file type {path.suffix}"}
    key = load_key()
    request = {"assetType": asset_type, "displayName": display[:50], "description": description[:1000],
               "creationContext": {"creator": CFG.creator()}}
    body, header = _multipart({"request": (None, "application/json", json.dumps(request).encode()),
                               "fileContent": (path.name, ctype, path.read_bytes())})
    status, op = _send_request(f"{API}/assets", key, body, header)
    if not 200 <= status < 300:
        return _failed(path, status, op.get("error", op), key)
    if op.get("path"):
        name = op["path"]
    elif op.get("operationId"):
        name = f"operations/{op['operationId']}"
    elif op.get("done"):
        name = ""  # finished right away: nothing to poll
    else:
        return _failed(path, status, "response has neither an operation path nor an operationId", key)
    wait = POLL_SECONDS
    deadline = time.monotonic() + POLL_DEADLINE_S
    for _ in range(POLL_TRIES):
        if op.get("done") or time.monotonic() >= deadline:
            break
        time.sleep(wait)
        status, op = _call("GET", f"{API}/{name}", key)
        if status in (0, 429) or status >= 500:  # transient: the asset exists, keep polling
            if status == 0:
                wait = POLL_SECONDS
            else:
                wait = _retry_wait(op, RATE_LIMIT_WAIT if status == 429 else POLL_SECONDS)
            continue
        wait = POLL_SECONDS
        if not 200 <= status < 300:
            return _failed(path, status, op.get("error", op), key, name)
    response = op.get("response") or {}
    if not op.get("done") or not response.get("assetId"):
        return _failed(path, status, op, key, name)
    out = {"file": path.name, "assetId": int(response["assetId"])}
    state = (response.get("moderationResult") or {}).get("moderationState")
    if state:
        out["moderation"] = state
    return out


def _ledger_entry_file(path) -> str:
    resolved = pathlib.Path(path).resolve()
    return resolved.relative_to(ROOT).as_posix() if resolved.is_relative_to(ROOT) else resolved.name


def write_ledger(key: str, result: dict, asset_type: str, path, source: str) -> None:
    """Record one uploaded asset: update (or add) ledger[key], keep its other fields and all other entries.

    The file is replaced atomically (temp file in the same folder, then os.replace).
    """
    try:
        ledger = json.loads(LEDGER.read_text(encoding="utf-8"))
    except FileNotFoundError:
        ledger = {}
    except ValueError as err:
        raise ValueError(f"{LEDGER} is not valid JSON ({err}); not overwriting it") from err
    if not isinstance(ledger, dict):
        raise ValueError(f"{LEDGER} top level is not a JSON object; not overwriting it")
    if key in ledger and not isinstance(ledger[key], dict):
        raise ValueError(f"{LEDGER} entry {key!r} is not a JSON object; not overwriting it")
    ledger[key] = {
        **ledger.get(key, {}),
        "assetId": result["assetId"],
        "type": asset_type,
        "file": _ledger_entry_file(path),
        "source": source,
        "uploaded": dt.date.today().isoformat(),
    }
    LEDGER.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=LEDGER.parent, prefix=LEDGER.name + ".", suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            fh.write(json.dumps(ledger, indent=2, ensure_ascii=False) + "\n")
        os.chmod(tmp, LEDGER.stat().st_mode & 0o777 if LEDGER.exists() else 0o644)
        os.replace(tmp, LEDGER)
    except BaseException:
        if os.path.exists(tmp):
            os.unlink(tmp)
        raise


def main() -> None:
    ap = argparse.ArgumentParser(description="Upload one file with Roblox Open Cloud.")
    ap.add_argument("file")
    ap.add_argument("type", choices=["Model", "Decal", "Animation", "Audio"])
    ap.add_argument("name")
    ap.add_argument("--desc", default="")
    ap.add_argument("--ledger", default="", help="ledger key to record the asset id under")
    ap.add_argument("--source", default="Voxel Animal Pipeline")
    args = ap.parse_args()
    result = upload(args.file, args.type, args.name, args.desc or args.name)
    succeeded = "assetId" in result
    print(json.dumps(result), flush=True)  # first: the asset id must never be lost to a ledger problem
    if not succeeded:
        sys.exit(1)
    if args.ledger:
        try:
            write_ledger(args.ledger, result, args.type, args.file, args.source)
        except (OSError, ValueError) as err:
            print(f"ledger not updated: assetId {result['assetId']} ({err})", file=sys.stderr)
            sys.exit(2)


if __name__ == "__main__":
    main()
