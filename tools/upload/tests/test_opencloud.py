import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import opencloud as OC  # noqa: E402


@pytest.fixture(autouse=True)
def offline(monkeypatch):
    monkeypatch.setattr(OC, "load_key", lambda: "SECRET")
    monkeypatch.setattr(OC.CFG, "creator", lambda: {"userId": "1"})
    monkeypatch.setattr(OC.time, "sleep", lambda s: None)


def test_upload_polls_operation_until_done(tmp_path, monkeypatch):
    f = tmp_path / "a.png"
    f.write_bytes(b"png")
    calls = []

    def fake(method, url, key, body=None, ctype=None):
        calls.append((method, url))
        if method == "POST":
            assert b'name="request"' in body and b'name="fileContent"; filename="a.png"' in body
            return 200, {"path": "operations/7", "done": False}
        return 200, {"done": True, "response": {"assetId": "123", "moderationResult": {"moderationState": "Approved"}}}

    monkeypatch.setattr(OC, "_call", fake)
    assert OC.upload(f, "Decal", "A", "d") == {"file": "a.png", "assetId": 123, "moderation": "Approved"}
    assert calls == [("POST", f"{OC.API}/assets"), ("GET", f"{OC.API}/operations/7")]


def test_unsupported_type(tmp_path):
    f = tmp_path / "a.xyz"
    f.write_bytes(b"x")
    assert OC.upload(f, "Decal", "A", "d")["error"] == "unsupported file type .xyz"


def test_error_never_contains_the_key(tmp_path, monkeypatch):
    f = tmp_path / "a.png"
    f.write_bytes(b"png")
    monkeypatch.setattr(OC, "_call", lambda *a, **k: (401, {"error": "bad key SECRET"}))
    out = OC.upload(f, "Decal", "A", "d")
    assert out["status"] == 401 and "SECRET" not in json.dumps(out)


def test_write_ledger(tmp_path, monkeypatch):
    monkeypatch.setattr(OC, "ROOT", tmp_path)
    monkeypatch.setattr(OC, "WORK", tmp_path)
    monkeypatch.setattr(OC, "LEDGER", tmp_path / "assets" / "ledger.json")
    f = tmp_path / "assets" / "animals" / "X" / "icon.png"
    f.parent.mkdir(parents=True)
    f.write_bytes(b"png")
    OC.write_ledger("animals/X/icon", {"assetId": 5}, "Decal", f, "test")
    entry = json.loads(OC.LEDGER.read_text(encoding="utf-8"))["animals/X/icon"]
    assert entry["assetId"] == 5 and entry["file"] == "assets/animals/X/icon.png" and entry["source"] == "test"


# ---- robustness tests -------------------------------------------------------------------------------------

import io  # noqa: E402
import urllib.error  # noqa: E402


@pytest.fixture
def png(tmp_path):
    f = tmp_path / "a.png"
    f.write_bytes(b"png")
    return f


@pytest.fixture
def sleeps(monkeypatch):
    waited = []
    monkeypatch.setattr(OC.time, "sleep", waited.append)
    return waited


def scripted(monkeypatch, replies):
    """_call replays `replies` in order and records (method, url)."""
    seen = []
    queue = list(replies)

    def fake(method, url, key, body=None, ctype=None):
        seen.append((method, url))
        return queue.pop(0)

    monkeypatch.setattr(OC, "_call", fake)
    return seen


def test_write_ledger_atomic_keeps_other_fields_and_entries(tmp_path, monkeypatch):
    monkeypatch.setattr(OC, "ROOT", tmp_path)
    monkeypatch.setattr(OC, "WORK", tmp_path)
    monkeypatch.setattr(OC, "LEDGER", tmp_path / "assets" / "ledger.json")
    OC.LEDGER.parent.mkdir(parents=True)
    OC.LEDGER.write_text(json.dumps({"other": {"assetId": 1}, "k": {"assetId": 2, "pack": "P", "sha1": "abc"}}), encoding="utf-8")
    f = tmp_path / "x.png"
    f.write_bytes(b"x")
    replaced = []
    real_replace = OC.os.replace
    monkeypatch.setattr(OC.os, "replace", lambda a, b: (replaced.append((a, b)), real_replace(a, b))[1])
    OC.write_ledger("k", {"assetId": 9}, "Decal", f, "src")
    text = OC.LEDGER.read_text(encoding="utf-8")
    data = json.loads(text)
    assert text.endswith("\n") and text.startswith('{\n  "')
    assert data["other"] == {"assetId": 1}
    assert data["k"]["assetId"] == 9 and data["k"]["pack"] == "P" and data["k"]["sha1"] == "abc"
    assert data["k"]["uploaded"] and data["k"]["type"] == "Decal"
    assert len(replaced) == 1 and replaced[0][1] == OC.LEDGER
    assert Path(replaced[0][0]).parent == OC.LEDGER.parent
    assert [p.name for p in OC.LEDGER.parent.iterdir()] == ["ledger.json"]


def test_write_ledger_creates_missing_file(tmp_path, monkeypatch):
    monkeypatch.setattr(OC, "ROOT", tmp_path)
    monkeypatch.setattr(OC, "WORK", tmp_path)
    monkeypatch.setattr(OC, "LEDGER", tmp_path / "new" / "ledger.json")
    OC.write_ledger("k", {"assetId": 3}, "Model", tmp_path / "m.fbx", "s")
    assert json.loads(OC.LEDGER.read_text(encoding="utf-8"))["k"]["assetId"] == 3


def test_poll_retries_429_with_retry_after_and_503(png, monkeypatch, sleeps):
    seen = scripted(monkeypatch, [
        (200, {"path": "operations/7", "done": False}),
        (429, {"error": "slow", "_retryAfter": "13"}),
        (503, {"error": "down"}),
        (0, {"error": "reset"}),
        (200, {"done": True, "response": {"assetId": "55"}}),
    ])
    assert OC.upload(png, "Decal", "A", "d") == {"file": "a.png", "assetId": 55}
    assert [m for m, _ in seen] == ["POST", "GET", "GET", "GET", "GET"]
    assert sleeps == [OC.POLL_SECONDS, 13, OC.POLL_SECONDS, OC.POLL_SECONDS]


def test_poll_429_without_retry_after_waits_longer(png, monkeypatch, sleeps):
    scripted(monkeypatch, [(200, {"path": "operations/7"}), (429, {}), (200, {"done": True, "response": {"assetId": 1}})])
    assert OC.upload(png, "Decal", "A", "d")["assetId"] == 1
    assert sleeps[1] > OC.POLL_SECONDS


def test_poll_exhaustion_keeps_operation_id(png, monkeypatch, sleeps, capsys):
    monkeypatch.setattr(OC, "POLL_TRIES", 3)
    seen = scripted(monkeypatch, [(200, {"path": "operations/abc", "done": False})] + [(503, {"error": "down"})] * 3)
    out = OC.upload(png, "Decal", "A", "d")
    assert "assetId" not in out and out["operation"] == "operations/abc" and "abc" in out["error"] + out["operation"]
    assert len(seen) == 4
    assert "operations/abc" in capsys.readouterr().err


def test_poll_hard_error_keeps_operation_id(png, monkeypatch, sleeps):
    scripted(monkeypatch, [(200, {"operationId": "zz"}), (404, {"error": "gone"})])
    out = OC.upload(png, "Decal", "A", "d")
    assert out["status"] == 404 and out["operation"] == "operations/zz"


def test_post_retries_429_then_succeeds(png, monkeypatch, sleeps):
    seen = scripted(monkeypatch, [(429, {"_retryAfter": "4"}), (429, {}), (200, {"done": True, "response": {"assetId": 8}})])
    assert OC.upload(png, "Decal", "A", "d")["assetId"] == 8
    assert [m for m, _ in seen] == ["POST"] * 3 and sleeps[0] == 4


def test_post_not_retried_on_other_errors(png, monkeypatch, sleeps):
    seen = scripted(monkeypatch, [(400, {"error": "bad"})])
    out = OC.upload(png, "Decal", "A", "d")
    assert out["status"] == 400 and len(seen) == 1 and "operation" not in out


def test_post_gives_up_after_few_tries(png, monkeypatch, sleeps):
    seen = scripted(monkeypatch, [(429, {})] * 10)
    assert OC.upload(png, "Decal", "A", "d")["status"] == 429
    assert len(seen) == OC.POST_TRIES


def fake_urlopen(monkeypatch, *, result=None, exc=None):
    seen = {}

    class Res:
        status = 200

        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

        def read(self):
            return result

    def opener(req, timeout=None):
        seen["req"] = req
        if exc:
            raise exc
        return Res()

    monkeypatch.setattr(OC.urllib.request, "urlopen", opener)
    return seen


@pytest.mark.parametrize("exc", [TimeoutError("timed out"), ConnectionResetError("reset by SECRET"),
                                 urllib.error.URLError("no route")])
def test_call_network_errors_return_status_0(monkeypatch, exc):
    fake_urlopen(monkeypatch, exc=exc)
    status, body = OC._call("GET", "https://x", "SECRET")
    assert status == 0 and body["error"] and "SECRET" not in json.dumps(body)


def test_call_non_json_body_returns_status_0(monkeypatch):
    fake_urlopen(monkeypatch, result=b"<html>oops</html>")
    status, body = OC._call("GET", "https://x", "SECRET")
    assert status == 0 and "error" in body


def test_call_http_error_reports_retry_after(monkeypatch):
    err = urllib.error.HTTPError("https://x", 429, "Too Many", {"Retry-After": "7"}, io.BytesIO(b'{"error":"slow"}'))
    fake_urlopen(monkeypatch, exc=err)
    status, body = OC._call("GET", "https://x", "SECRET")
    assert status == 429 and body["error"] == "slow" and body["_retryAfter"] == "7"


def test_request_json_and_key_header(tmp_path, monkeypatch, sleeps):
    f = tmp_path / "a.png"
    f.write_bytes(b"png")
    seen = fake_urlopen(monkeypatch, result=b'{"done": true, "response": {"assetId": "4"}}')
    assert OC.upload(f, "Decal", "n" * 80, "d" * 2000)["assetId"] == 4
    req = seen["req"]
    assert req.get_header("X-api-key") == "SECRET"
    body = req.data.decode("latin-1")
    meta = json.loads(body.split('name="request"')[1].split("\r\n\r\n", 1)[1].split("\r\n--", 1)[0])
    assert meta["assetType"] == "Decal" and meta["creationContext"] == {"creator": {"userId": "1"}}
    assert len(meta["displayName"]) == 50 and len(meta["description"]) == 1000


def test_creator_group_id(png, monkeypatch, sleeps):
    monkeypatch.setattr(OC.CFG, "creator", lambda: {"groupId": "9"})
    seen = fake_urlopen(monkeypatch, result=b'{"done": true, "response": {"assetId": 4}}')
    OC.upload(png, "Model", "n", "d")
    assert b'"groupId": "9"' in seen["req"].data and b"userId" not in seen["req"].data


def test_key_never_in_errors_from_network(png, monkeypatch, sleeps):
    fake_urlopen(monkeypatch, exc=OSError("boom SECRET boom"))
    out = OC.upload(png, "Decal", "A", "d")
    assert out["status"] == 0 and "SECRET" not in json.dumps(out)


def test_main_prints_one_json_line_and_writes_ledger(png, tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(OC, "ROOT", tmp_path)
    monkeypatch.setattr(OC, "WORK", tmp_path)
    monkeypatch.setattr(OC, "LEDGER", tmp_path / "ledger.json")
    monkeypatch.setattr(OC, "upload", lambda *a: {"file": "a.png", "assetId": 6})
    monkeypatch.setattr(sys, "argv", ["opencloud.py", str(png), "Decal", "A", "--ledger", "k"])
    OC.main()
    out = capsys.readouterr().out
    assert json.loads(out) == {"file": "a.png", "assetId": 6} and out.count("\n") == 1
    assert json.loads(OC.LEDGER.read_text(encoding="utf-8"))["k"]["assetId"] == 6


def test_main_failure_exits_1_without_ledger(png, tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(OC, "LEDGER", tmp_path / "ledger.json")
    monkeypatch.setattr(OC, "upload", lambda *a: {"file": "a.png", "status": 500, "error": "x"})
    monkeypatch.setattr(sys, "argv", ["opencloud.py", str(png), "Decal", "A", "--ledger", "k"])
    with pytest.raises(SystemExit) as e:
        OC.main()
    assert e.value.code == 1 and not OC.LEDGER.exists()
    assert json.loads(capsys.readouterr().out)["status"] == 500


# ---- review-fix tests -------------------------------------------------------------------------------------

import http.client  # noqa: E402
import datetime as _dt  # noqa: E402
from email.utils import format_datetime  # noqa: E402


@pytest.mark.parametrize("raw", ["inf", "Infinity", "nan", "1e9", "-5", "", "garbage", None, "  "])
def test_retry_wait_always_finite_and_clamped(raw):
    wait = OC._retry_wait({"_retryAfter": raw}, 7)
    assert 0 <= wait <= 60 and wait == wait
    if raw in ("inf", "Infinity", "nan", "", "garbage", None, "  "):
        assert wait == 7
    elif raw == "1e9":
        assert wait == 60
    else:
        assert wait == 0


def test_retry_wait_infinite_default_is_clamped():
    assert OC._retry_wait({}, float("inf")) == 60


def test_retry_wait_http_date():
    when = _dt.datetime.now(_dt.timezone.utc) + _dt.timedelta(seconds=30)
    assert 20 <= OC._retry_wait({"_retryAfter": format_datetime(when, usegmt=True)}, 1) <= 31
    far = _dt.datetime.now(_dt.timezone.utc) + _dt.timedelta(days=2)
    assert OC._retry_wait({"_retryAfter": format_datetime(far, usegmt=True)}, 1) == 60
    past = _dt.datetime.now(_dt.timezone.utc) - _dt.timedelta(days=2)
    assert OC._retry_wait({"_retryAfter": format_datetime(past, usegmt=True)}, 1) == 0


def test_poll_5xx_honours_retry_after(png, monkeypatch, sleeps):
    scripted(monkeypatch, [(200, {"path": "operations/7"}), (503, {"_retryAfter": "9"}),
                           (200, {"done": True, "response": {"assetId": 1}})])
    assert OC.upload(png, "Decal", "A", "d")["assetId"] == 1
    assert sleeps == [OC.POLL_SECONDS, 9]


def test_poll_deadline_keeps_operation_id(png, monkeypatch, sleeps):
    ticks = iter([0, 0, 400, 400])
    monkeypatch.setattr(OC.time, "monotonic", lambda: next(ticks))
    seen = scripted(monkeypatch, [(200, {"path": "operations/abc"})] + [(200, {"done": False})] * 5)
    out = OC.upload(png, "Decal", "A", "d")
    assert "assetId" not in out and out["operation"] == "operations/abc"
    assert [m for m, _ in seen] == ["POST", "GET"]


def test_get_uses_short_timeout_post_long(monkeypatch):
    timeouts = []

    class Res:
        status = 200
        def __enter__(self): return self
        def __exit__(self, *a): return False
        def read(self): return b"{}"

    monkeypatch.setattr(OC.urllib.request, "urlopen", lambda req, timeout=None: (timeouts.append(timeout), Res())[1])
    OC._call("GET", "https://x", "K")
    OC._call("POST", "https://x", "K", b"x", "t")
    assert timeouts == [30, 180]


def test_missing_operation_path_fails_without_polling(png, monkeypatch, sleeps):
    seen = scripted(monkeypatch, [(200, {"done": False})])
    out = OC.upload(png, "Decal", "A", "d")
    assert "assetId" not in out and "operation" in out["error"] and len(seen) == 1


def test_post_503_not_retried(png, monkeypatch, sleeps):
    seen = scripted(monkeypatch, [(503, {"error": "down"})])
    assert OC.upload(png, "Decal", "A", "d")["status"] == 503
    assert len(seen) == 1


def test_call_incomplete_read_is_caught(monkeypatch):
    fake_urlopen(monkeypatch, exc=http.client.IncompleteRead(b"par"))
    status, body = OC._call("GET", "https://x", "SECRET")
    assert status == 0 and body["error"]


def test_call_http_error_body_read_failure_is_caught(monkeypatch):
    class Broken(io.BytesIO):
        def read(self, *a):
            raise http.client.IncompleteRead(b"")

    err = urllib.error.HTTPError("https://x", 502, "Bad", {}, Broken())
    fake_urlopen(monkeypatch, exc=err)
    status, body = OC._call("GET", "https://x", "SECRET")
    assert status == 502 and isinstance(body, dict)


def test_call_invalid_header_value_message_has_no_key(monkeypatch):
    fake_urlopen(monkeypatch, exc=ValueError("Invalid header value b'SECRET\\nx'"))
    status, body = OC._call("GET", "https://x", "SECRET")
    assert status == 0 and "line break" in body["error"] and "SECRET" not in body["error"]


def test_main_prints_before_failing_ledger_write_and_exits_2(png, tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(OC, "ROOT", tmp_path)
    monkeypatch.setattr(OC, "WORK", tmp_path)
    monkeypatch.setattr(OC, "LEDGER", tmp_path / "ledger.json")
    OC.LEDGER.write_text("{ not json", encoding="utf-8")
    monkeypatch.setattr(OC, "upload", lambda *a: {"file": "a.png", "assetId": 6})
    monkeypatch.setattr(sys, "argv", ["opencloud.py", str(png), "Decal", "A", "--ledger", "k"])
    with pytest.raises(SystemExit) as e:
        OC.main()
    cap = capsys.readouterr()
    assert e.value.code == 2 and json.loads(cap.out) == {"file": "a.png", "assetId": 6}
    assert "ledger not updated: assetId 6 (" in cap.err
    assert OC.LEDGER.read_text(encoding="utf-8") == "{ not json"


@pytest.mark.parametrize("content", ["[1, 2]", '{"k": 5}'])
def test_write_ledger_rejects_non_dict_and_keeps_file(tmp_path, monkeypatch, content):
    monkeypatch.setattr(OC, "ROOT", tmp_path)
    monkeypatch.setattr(OC, "WORK", tmp_path)
    monkeypatch.setattr(OC, "LEDGER", tmp_path / "ledger.json")
    OC.LEDGER.write_text(content, encoding="utf-8")
    with pytest.raises(ValueError, match="not overwriting"):
        OC.write_ledger("k", {"assetId": 1}, "Decal", tmp_path / "a.png", "s")
    assert OC.LEDGER.read_text(encoding="utf-8") == content
