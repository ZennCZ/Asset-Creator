"""Review tools: rubric weights, medians and totals, pass / fail, fix brief, review pack gate, timing.

    uv run --no-project --with pytest python -m pytest "tools/review/tests" -q
"""
import json
import os
import re
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import make_review_pack as pack  # noqa: E402
import review_median as rm  # noqa: E402
import timing  # noqa: E402

FULL_RUN = ("build", "kfs", "clipcheck", "motioncheck", "mutations", "icons", "preview", "bigsheet")
CLIPS_RUN = ("kfs", "clipcheck", "motioncheck", "preview", "bigsheet")


def test_rubric_weights_from_skill_files():
    w = rm.weights("model")
    assert list(w)[:3] == ["V1", "V2", "V3"] and w["V1"][1] == 3
    a = rm.weights("animation")
    assert set(a) == {"P1", "P2", "P3", "P4", "P5", "P6", "P7"} and a["P1"][1] == 3
    assert "X1" in rm.weights("vfx")


def test_total_formula():
    w = {"A": ("a", 3), "B": ("b", 1)}
    assert rm.total({"A": 2, "B": 0}, w) == 7.5      # 10 * (3*2/2 + 0) / 4
    assert rm.total({"A": 2, "B": 2}, w) == 10.0


def test_total_never_rounds_up_to_the_bar():
    w = rm.weights("vfx")                             # X1 3, X2 3, X3 2, X4 2, X5 1, X6 2 = 13
    pts = dict(zip(w, (2, 2, 2, 1, 0, 2)))            # 10 * 11 / 13 = 8.46
    assert rm.passes(pts, w) is False
    assert rm.total(pts, w) == 8.4                    # shown truncated, never 8.5


# ---------------------------------------------------------------- review_median

def write_round(animal, n, answers, kinds=None, **meta):
    d = animal / "review" / f"round{n}"
    d.mkdir(parents=True)
    for i, a in enumerate(answers, 1):
        (d / f"r{i}.json").write_text(json.dumps(a), encoding="utf-8")
    if kinds is not None:
        (d / "pack.json").write_text(json.dumps({"kinds": kinds, **meta}), encoding="utf-8")
    return d


def full(kind, pts, note="ok"):
    return {c: pts for c in rm.weights(kind)}, {c: note for c in rm.weights(kind)}


def answer(i, **kinds):
    notes = {}
    for k in kinds:
        notes.update({c: "ok" for c in rm.weights(k)})
    return {"reviewer": f"r{i}", **kinds, "notes": notes}


def test_median_pass_and_fail(tmp_path):
    animal = tmp_path / "Fox"
    good_m, notes_m = full("model", 2)
    good_a, notes_a = full("animation", 2)
    weak_a = dict(good_a, P1=0, P2=1)
    answers = [{"reviewer": f"r{i}", "model": good_m, "animation": good_a if i < 3 else weak_a,
                "notes": {**notes_m, **notes_a, "P1": "walk = run"}} for i in (1, 2, 3)]
    write_round(animal, 1, answers)
    res = rm.median_round(animal, 1)
    assert res["model"]["total"] == 10.0 and res["model"]["pass"] is True
    assert res["animation"]["median"]["P1"] == 2 and res["animation"]["pass"] is True
    answers = [dict(a, animation=weak_a) for a in answers]
    write_round(animal, 2, answers)
    res = rm.median_round(animal, 2)
    assert res["animation"]["pass"] is False
    fix = (animal / "review" / "round2" / "fix.md").read_text(encoding="utf-8")
    assert "P1" in fix and "walk = run" in fix


def test_round_needs_three_reviews(tmp_path):
    animal = tmp_path / "Fox"
    m, n = full("model", 2)
    write_round(animal, 1, [{"reviewer": "r1", "model": m, "notes": n}])
    with pytest.raises(SystemExit, match="3"):
        rm.median_round(animal, 1)


def test_round_needs_exactly_three_reviews(tmp_path):
    animal = tmp_path / "Fox"
    m, _ = full("model", 2)
    a, _ = full("animation", 2)
    write_round(animal, 1, [answer(i, model=m, animation=a) for i in (1, 2, 3, 4)])
    with pytest.raises(SystemExit, match="4 reviews"):
        rm.median_round(animal, 1)


def test_results_json_is_not_a_review(tmp_path):
    animal = tmp_path / "Fox"
    m, _ = full("model", 2)
    a, _ = full("animation", 2)
    d = write_round(animal, 1, [answer(i, model=m, animation=a) for i in (1, 2, 3)])
    (d / "results.json").write_text(json.dumps({"junk": True}), encoding="utf-8")
    (d / "r1_old.json").write_text(json.dumps({"junk": True}), encoding="utf-8")
    res = rm.median_round(animal, 1)
    assert set(res) == {"model", "animation"} and res["model"]["pass"] is True


def test_vfx_846_fails(tmp_path):
    animal = tmp_path / "Fox"
    w = rm.weights("vfx")
    pts = dict(zip(w, (2, 2, 2, 1, 0, 2)))
    write_round(animal, "v1", [answer(i, vfx=pts) for i in (1, 2, 3)], kinds=["vfx"])
    res = rm.median_round(animal, "v1")
    assert set(res) == {"vfx"}
    assert res["vfx"]["pass"] is False and res["vfx"]["total"] < 8.5
    saved = json.loads((animal / "review" / "roundv1" / "median.json").read_text(encoding="utf-8"))
    assert saved["vfx"]["pass"] is False
    assert "vfx" in (animal / "review" / "roundv1" / "fix.md").read_text(encoding="utf-8")


def test_kind_in_only_some_answers_is_an_error(tmp_path):
    animal = tmp_path / "Fox"
    m, _ = full("model", 2)
    a, _ = full("animation", 2)
    x, _ = full("vfx", 2)
    answers = [answer(1, model=m, animation=a, vfx=x), answer(2, model=m, animation=a, vfx=x),
               answer(3, model=m, animation=a)]
    write_round(animal, 1, answers)
    with pytest.raises(SystemExit, match="vfx.*r3.json"):
        rm.median_round(animal, 1)


def test_required_kinds_from_pack_json(tmp_path):
    animal = tmp_path / "Fox"
    m, _ = full("model", 2)
    a, _ = full("animation", 2)
    write_round(animal, 1, [answer(i, model=m, animation=a) for i in (1, 2, 3)],
                kinds=["model", "animation", "vfx"])
    with pytest.raises(SystemExit, match="vfx"):
        rm.median_round(animal, 1)


def test_default_kinds_without_pack_json(tmp_path):
    animal = tmp_path / "Fox"
    m, _ = full("model", 2)
    write_round(animal, 1, [answer(i, model=m) for i in (1, 2, 3)])
    with pytest.raises(SystemExit, match="animation"):
        rm.median_round(animal, 1)


def test_empty_kinds_is_an_error(tmp_path):
    animal = tmp_path / "Fox"
    m, _ = full("model", 2)
    write_round(animal, 1, [answer(i, model=m) for i in (1, 2, 3)], kinds=[])
    with pytest.raises(SystemExit):
        rm.median_round(animal, 1)


def test_string_points_are_converted(tmp_path):
    animal = tmp_path / "Fox"
    m, _ = full("model", "2")
    a, _ = full("animation", 2)
    write_round(animal, 1, [answer(i, model=m, animation=a) for i in (1, 2, 3)])
    res = rm.median_round(animal, 1)
    assert res["model"]["median"]["V1"] == 2 and res["model"]["pass"] is True


@pytest.mark.parametrize("bad", ["3", -1, 1.5, "two", None, True])
def test_bad_points_name_file_and_criterion(tmp_path, bad):
    animal = tmp_path / "Fox"
    m, _ = full("model", 2)
    a, _ = full("animation", 2)
    answers = [answer(i, model=m, animation=a) for i in (1, 2, 3)]
    answers[1]["model"] = dict(m, V4=bad)
    write_round(animal, 1, answers)
    with pytest.raises(SystemExit, match=r"r2\.json.*model.*V4"):
        rm.median_round(animal, 1)


def test_missing_criterion_names_file_and_criterion(tmp_path):
    animal = tmp_path / "Fox"
    m, _ = full("model", 2)
    a, _ = full("animation", 2)
    answers = [answer(i, model=m, animation=a) for i in (1, 2, 3)]
    answers[2]["animation"] = {c: p for c, p in a.items() if c != "P6"}
    write_round(animal, 1, answers)
    with pytest.raises(SystemExit, match=r"r3\.json.*animation.*P6"):
        rm.median_round(animal, 1)


def weak_animation():
    a, _ = full("animation", 2)
    return dict(a, P2=1, P5=1, P7=0)                 # dict order P2, P5, P7; weakest first P7, P2, P5


def test_fix_and_ledger_use_the_same_weakest_first_order(tmp_path, monkeypatch):
    monkeypatch.setattr(rm, "LEDGER", tmp_path / "ledger.jsonl")
    animal = tmp_path / "Fox"
    m, _ = full("model", 2)
    write_round(animal, 2, [answer(i, model=m, animation=weak_animation()) for i in (1, 2, 3)])
    rm.median_round(animal, 2)
    fix = (animal / "review" / "round2" / "fix.md").read_text(encoding="utf-8")
    ids = re.findall(r"^- (P\d)", fix, flags=re.M)
    assert ids == ["P7", "P2", "P5"]
    rm.log(animal, 2, "test cycle")                   # no round1: the first score is this round's
    rows = [json.loads(ln) for ln in (tmp_path / "ledger.jsonl").read_text(encoding="utf-8").splitlines()]
    anim = next(r for r in rows if r["type"] == "animation")
    assert anim["low_criteria_first"] == ["P7", "P2", "P5"]
    assert anim["first_score"] == anim["final_score"] and anim["rounds"] == 1


def test_log_named_rounds(tmp_path, monkeypatch):
    monkeypatch.setattr(rm, "LEDGER", tmp_path / "ledger.jsonl")
    animal = tmp_path / "Fox"
    w = rm.weights("vfx")
    weak = dict(zip(w, (2, 2, 2, 1, 0, 2)))
    good, _ = full("vfx", 2)
    write_round(animal, "v1", [answer(i, vfx=weak) for i in (1, 2, 3)], kinds=["vfx"])
    write_round(animal, "v2", [answer(i, vfx=good) for i in (1, 2, 3)], kinds=["vfx"])
    rm.median_round(animal, "v1")
    rm.median_round(animal, "v2")
    rm.log(animal, "v2", "fx cycle")
    rows = [json.loads(ln) for ln in (tmp_path / "ledger.jsonl").read_text(encoding="utf-8").splitlines()]
    assert len(rows) == 1 and rows[0]["type"] == "vfx"
    assert rows[0]["first_score"] == 8.4 and rows[0]["final_score"] == 10.0 and rows[0]["rounds"] == 2
    assert rows[0]["low_criteria_first"] == ["X5", "X4"]


def test_forced_pack_is_marked_in_stdout_median_and_ledger(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(rm, "LEDGER", tmp_path / "ledger.jsonl")
    animal = tmp_path / "Fox"
    m, _ = full("model", 2)
    a, _ = full("animation", 2)
    write_round(animal, 1, [answer(i, model=m, animation=a) for i in (1, 2, 3)], kinds=["model", "animation"],
                forced=True, problems=["finish.json: motioncheck failed: boom"])
    monkeypatch.setattr(sys, "argv", ["review_median.py", str(animal), "--round", "1", "--log", "test cycle"])
    with pytest.raises(SystemExit) as e:
        rm.main()
    out = capsys.readouterr().out
    assert e.value.code == 0 and "FORCED PACK" in out and "motioncheck failed" in out and "PASS" in out
    med = json.loads((animal / "review" / "round1" / "median.json").read_text(encoding="utf-8"))
    assert set(med) == {"model", "animation"} and all(r["forced"] is True for r in med.values())
    rows = [json.loads(ln) for ln in (tmp_path / "ledger.jsonl").read_text(encoding="utf-8").splitlines()]
    assert len(rows) == 2 and all(r["forced"] is True for r in rows)


def test_unforced_pack_is_not_marked(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(rm, "LEDGER", tmp_path / "ledger.jsonl")
    animal = tmp_path / "Fox"
    m, _ = full("model", 2)
    a, _ = full("animation", 2)
    write_round(animal, 1, [answer(i, model=m, animation=a) for i in (1, 2, 3)], kinds=["model", "animation"],
                forced=False, problems=[])
    monkeypatch.setattr(sys, "argv", ["review_median.py", str(animal), "--round", "1", "--log", "test cycle"])
    with pytest.raises(SystemExit):
        rm.main()
    assert "FORCED" not in capsys.readouterr().out
    med = json.loads((animal / "review" / "round1" / "median.json").read_text(encoding="utf-8"))
    assert all(r["forced"] is False for r in med.values())
    rows = [json.loads(ln) for ln in (tmp_path / "ledger.jsonl").read_text(encoding="utf-8").splitlines()]
    assert all(r["forced"] is False for r in rows)


def test_forced_pack_round_trip(tmp_path):
    animal = make_animal(tmp_path)
    finish(animal, FULL_RUN, fail="motioncheck")
    out = pack.write_pack(animal, 1, tone="t", vfx=None, force=True)
    m, _ = full("model", 2)
    a, _ = full("animation", 2)
    for i in (1, 2, 3):
        (out.parent / f"r{i}.json").write_text(json.dumps(answer(i, model=m, animation=a)), encoding="utf-8")
    res = rm.median_round(animal, 1)
    assert res["model"]["forced"] is True and res["animation"]["forced"] is True


def test_median_cli_accepts_named_round(tmp_path, monkeypatch, capsys):
    animal = tmp_path / "Fox"
    good, _ = full("vfx", 2)
    write_round(animal, "v1", [answer(i, vfx=good) for i in (1, 2, 3)], kinds=["vfx"])
    monkeypatch.setattr(sys, "argv", ["review_median.py", str(animal), "--round", "v1"])
    with pytest.raises(SystemExit) as e:
        rm.main()
    assert e.value.code == 0 and "PASS" in capsys.readouterr().out


# ---------------------------------------------------------------- make_review_pack

def touch(path, t):
    path.parent.mkdir(parents=True, exist_ok=True)
    if not path.exists():
        path.write_bytes(b"x")
    os.utime(path, (t, t))


def finish(animal, steps=FULL_RUN, fail=None, t=None):
    rep = {s: {"ok": s != fail, "seconds": 1.0, "reason": None if s != fail else "boom", "tail": [f"{s} done"]}
           for s in steps}
    (animal / "finish.json").write_text(json.dumps(rep), encoding="utf-8")
    if t is not None:
        os.utime(animal / "finish.json", (t, t))


MUTATIONS = ("Golden", "Crystal", "Spectral", "Tint")
ICON_FILES = ("icon.png", "icon_Golden.png", "icon_Crystal.png", "icon_Spectral.png")


def page_suffixes(pages):
    return [""] + [f"_p{k}" for k in range(2, pages + 1)]


def make_animal(tmp_path, steps=FULL_RUN, clips=("Walk", "Run"), pages=1):
    """a finished animal in finish.py order: spec t=50, build (atlas pages t=100, review sheets t=110), clips t=200,
    mutation atlases t=250, icons t=300, previews t=400, finish.json now"""
    animal = tmp_path / "Fox"
    touch(animal / "spec.json", 50)
    for s in page_suffixes(pages):
        touch(animal / f"atlas{s}.png", 100)
        touch(animal / f"atlas_keep{s}.png", 100)
    for f in ("review.png", "review_vs_sheet.png"):
        touch(animal / f, 110)
    for c in clips:
        touch(animal / "anims" / f"Fox_{c}.rbxmx", 200)
    for m in MUTATIONS:
        for s in page_suffixes(pages):
            touch(animal / f"atlas_{m}{s}.png", 250)
    for f in ICON_FILES:
        touch(animal / f, 300)
    for c in clips:
        touch(animal / "anims" / "preview" / f"Fox_{c}_big.png", 400)
        touch(animal / "anims" / "preview" / f"Fox_{c}_strip.png", 400)
    finish(animal, steps)
    return animal


def refused(animal, *patterns, **kw):
    """write_pack refuses; every regex pattern is in the message; no prompt.md written"""
    with pytest.raises(SystemExit) as e:
        pack.write_pack(animal, 1, tone="t", vfx=None, **kw)
    msg = str(e.value)
    for p in patterns:
        assert re.search(p, msg), (p, msg)
    assert not (animal / "review" / "round1" / "prompt.md").exists()
    return msg


def schema_of(text):
    return json.loads(re.search(r"```json\n(.*?)\n```", text, flags=re.S).group(1))


def test_pack_prompt_lists_the_evidence(tmp_path):
    animal = make_animal(tmp_path)
    out = pack.write_pack(animal, 1, tone="cosy morning glade", vfx=None)
    text = out.read_text(encoding="utf-8")
    assert "review_vs_sheet.png" in text and "Fox_Walk_big.png" in text and "Fox_Run_strip.png" in text
    for f in ICON_FILES + ("review.png",):
        assert "`" + str(animal / f) + "`" in text
    assert "rubrics/model.md" in text and "rubrics/animation.md" in text and "rubrics/vfx.md" not in text
    assert '"reviewer"' in text and "round1/r<k>.json" in text and "cosy morning glade" in text
    assert "WARNING" not in text


def test_pack_schema_shows_numbers_for_every_criterion(tmp_path):
    animal = make_animal(tmp_path)
    schema = schema_of(pack.write_pack(animal, 1, tone="t", vfx=None).read_text(encoding="utf-8"))
    assert set(schema) == {"reviewer", "model", "animation", "notes"}
    for kind in ("model", "animation"):
        assert list(schema[kind]) == list(rm.weights(kind))
        assert all(isinstance(v, int) and not isinstance(v, bool) for v in schema[kind].values())


def test_pack_json_records_kinds(tmp_path):
    animal = make_animal(tmp_path)
    pack.write_pack(animal, 1, tone="t", vfx=None)
    meta = json.loads((animal / "review" / "round1" / "pack.json").read_text(encoding="utf-8"))
    assert meta["kinds"] == ["model", "animation"] and meta["forced"] is False


def test_tone_is_not_hard_coded(tmp_path):
    animal = make_animal(tmp_path)
    out = pack.write_pack(animal, 1, tone="spooky misty marsh, eerie but lovable", vfx=None)
    text = out.read_text(encoding="utf-8")
    assert "spooky misty marsh" in text and "never scary" not in text.lower()
    assert "never scary" in pack.DEFAULT_TONE.lower()


def test_pack_vfx_only_kinds(tmp_path):
    animal = tmp_path / "Fox"
    animal.mkdir()                                    # effects only: no finish.json needed
    frames = tmp_path / "fx_frames"
    for f in ("FxBurst_01.png", "FxBurst_02.jpg"):
        touch(frames / f, 500)
    out = pack.write_pack(animal, "v1", tone="t", vfx=str(frames), kinds=["vfx"])
    text = out.read_text(encoding="utf-8")
    assert out.parent.name == "roundv1"
    assert "rubrics/vfx.md" in text and "rubrics/model.md" not in text and "rubrics/animation.md" not in text
    assert set(schema_of(text)) == {"reviewer", "vfx", "notes"}
    assert "FxBurst_01.png" in text and "FxBurst_02.jpg" in text
    meta = json.loads((out.parent / "pack.json").read_text(encoding="utf-8"))
    assert meta["kinds"] == ["vfx"]


def test_pack_default_kinds_add_vfx_when_frames_given(tmp_path):
    animal = make_animal(tmp_path)
    frames = tmp_path / "fx_frames"
    touch(frames / "a.png", 500)
    text = pack.write_pack(animal, 1, tone="t", vfx=str(frames)).read_text(encoding="utf-8")
    assert set(schema_of(text)) == {"reviewer", "model", "animation", "vfx", "notes"}


def test_pack_vfx_kind_needs_frames(tmp_path):
    animal = make_animal(tmp_path)
    with pytest.raises(SystemExit, match="vfx"):
        pack.write_pack(animal, 1, tone="t", vfx=None, kinds=["vfx"])
    with pytest.raises(SystemExit, match="kind"):
        pack.write_pack(animal, 1, tone="t", vfx=None, kinds=["sound"])


def test_parse_kinds():
    assert pack.parse_kinds("vfx") == ["vfx"]
    assert pack.parse_kinds(" model, vfx ") == ["model", "vfx"]
    assert pack.parse_kinds(None) is None


@pytest.mark.parametrize("steps, fail, why", [
    (None, None, "finish.json"),                                       # no finish.json at all
    (FULL_RUN, "clipcheck", "clipcheck"),                              # a failed step
    (("build", "kfs", "clipcheck", "motioncheck", "mutations"), None, "preview"),   # --fast run
    (("build", "kfs", "clipcheck", "motioncheck", "preview", "bigsheet"), None, "icons"),  # built, no icons
    (("kfs", "clipcheck", "motioncheck", "preview"), None, "bigsheet"),
])
def test_pack_refuses_unusable_finish(tmp_path, steps, fail, why):
    animal = make_animal(tmp_path)
    if steps is None:
        (animal / "finish.json").unlink()
    else:
        finish(animal, steps, fail)
    with pytest.raises(SystemExit, match=why):
        pack.write_pack(animal, 1, tone="t", vfx=None)
    assert not (animal / "review" / "round1" / "prompt.md").exists()


def test_pack_refuses_broken_finish_json(tmp_path):
    animal = make_animal(tmp_path)
    (animal / "finish.json").write_text("{not json", encoding="utf-8")
    with pytest.raises(SystemExit, match="finish.json"):
        pack.write_pack(animal, 1, tone="t", vfx=None)


def test_pack_accepts_clips_only_run(tmp_path):
    animal = make_animal(tmp_path, steps=CLIPS_RUN)
    assert pack.write_pack(animal, 1, tone="t", vfx=None).exists()


def test_pack_refuses_stale_big_sheet(tmp_path):
    animal = make_animal(tmp_path)
    touch(animal / "anims" / "Fox_Run.rbxmx", 450)   # clip rebuilt after the previews
    with pytest.raises(SystemExit, match="Fox_Walk_big.png"):
        pack.write_pack(animal, 1, tone="t", vfx=None)


def test_pack_refuses_missing_big_sheet(tmp_path):
    animal = make_animal(tmp_path)
    (animal / "anims" / "preview" / "Fox_Run_big.png").unlink()
    with pytest.raises(SystemExit, match="Fox_Run"):
        pack.write_pack(animal, 1, tone="t", vfx=None)


def test_pack_refuses_stale_icon(tmp_path):
    animal = make_animal(tmp_path)
    touch(animal / "atlas_Golden.png", 350)           # mutation atlas rebuilt after the icons
    with pytest.raises(SystemExit, match="icon"):
        pack.write_pack(animal, 1, tone="t", vfx=None)


# ---- I-c: the model evidence is checked by its files, not only by the last finish.json

@pytest.mark.parametrize("name", pack.MODEL_EVIDENCE)
def test_pack_refuses_missing_model_evidence(tmp_path, name):
    animal = make_animal(tmp_path)
    (animal / name).unlink()
    refused(animal, re.escape(name))


def test_pack_refuses_new_animal_whose_model_steps_never_ran(tmp_path):
    """the re-review probe: the full run stopped at clipcheck (mutations, icons never ran), then a green
    --clips-only run rewrote finish.json without build / mutations / icons"""
    animal = make_animal(tmp_path, steps=CLIPS_RUN)
    for f in ICON_FILES:
        (animal / f).unlink()
    for m in MUTATIONS:
        (animal / f"atlas_{m}.png").unlink()
    refused(animal, r"icon\.png", r"atlas_Golden\.png", r"atlas_Tint\.png")


def test_pack_refuses_clips_only_run_after_a_model_rebuild_without_mutations(tmp_path):
    """build rewrote the atlas, mutations never ran, the icons were rendered again by hand: the icons are fresh but
    show the old mutation atlases"""
    animal = make_animal(tmp_path, steps=CLIPS_RUN)
    touch(animal / "atlas.png", 500)
    touch(animal / "review.png", 510)
    touch(animal / "review_vs_sheet.png", 510)
    for f in ICON_FILES:
        touch(animal / f, 800)
    refused(animal, r"atlas_Golden\.png.*older than atlas\.png")


def test_pack_refuses_model_rebuilt_after_the_icons(tmp_path):
    animal = make_animal(tmp_path, steps=CLIPS_RUN)
    for f in ("atlas.png", "review.png", "review_vs_sheet.png"):
        touch(animal / f, 500)
    refused(animal, r"atlas_Crystal\.png", r"icon_Spectral\.png")


def test_pack_refuses_review_sheet_older_than_the_atlas(tmp_path):
    animal = make_animal(tmp_path)
    touch(animal / "review_vs_sheet.png", 90)
    refused(animal, r"review_vs_sheet\.png.*older than atlas\.png")


def test_pack_refuses_spec_newer_than_the_model(tmp_path):
    animal = make_animal(tmp_path)
    touch(animal / "spec.json", 105)                  # spec_gen.py ran again, build did not
    refused(animal, r"spec\.json")


def test_pack_refuses_missing_mutation_page(tmp_path):
    animal = make_animal(tmp_path, pages=2)
    (animal / "atlas_Golden_p2.png").unlink()
    refused(animal, r"atlas_Golden_p2\.png")


def test_pack_accepts_full_run_then_clips_only_fix_round(tmp_path):
    animal = make_animal(tmp_path, pages=2)           # round 1 after a full run
    assert pack.write_pack(animal, 1, tone="t", vfx=None).exists()
    for c in ("Walk", "Run"):                         # fix round: clips re-tuned with finish.py --clips-only
        touch(animal / "anims" / f"Fox_{c}.rbxmx", 500)
        touch(animal / "anims" / "preview" / f"Fox_{c}_big.png", 600)
        touch(animal / "anims" / "preview" / f"Fox_{c}_strip.png", 600)
    finish(animal, CLIPS_RUN)
    text = pack.write_pack(animal, 2, tone="t", vfx=None).read_text(encoding="utf-8")
    assert "WARNING" not in text and "icon_Golden.png" in text
    assert "build / mutations / icons: not in this run" in text


def test_pack_animation_only_needs_no_model_evidence(tmp_path):
    """Biome 1.1 re-tune: --kinds animation after a --clips-only run"""
    animal = make_animal(tmp_path, steps=CLIPS_RUN)
    for f in ICON_FILES + ("review.png", "review_vs_sheet.png"):
        (animal / f).unlink()
    for m in MUTATIONS:
        (animal / f"atlas_{m}.png").unlink()
    text = pack.write_pack(animal, 1, tone="t", vfx=None, kinds=["animation"]).read_text(encoding="utf-8")
    assert "Fox_Walk_big.png" in text and "icon" not in text and "WARNING" not in text


# ---- I-d: finish.json must be at least as new as what it certifies

def test_pack_refuses_finish_json_older_than_the_clips(tmp_path):
    """the re-review probe: all-OK finish.json, then the clips re-made by hand (kfs.py, preview.py, bigsheet.py)"""
    animal = make_animal(tmp_path)
    finish(animal, FULL_RUN, t=350)
    for c in ("Walk", "Run"):
        touch(animal / "anims" / f"Fox_{c}.rbxmx", 500)
        touch(animal / "anims" / "preview" / f"Fox_{c}_big.png", 600)
        touch(animal / "anims" / "preview" / f"Fox_{c}_strip.png", 600)
    refused(animal, r"finish\.json is older than anims/Fox_(Walk|Run)\.rbxmx")
    refused(animal, r"finish\.json is older than anims/Fox_", kinds=["animation"])


def test_pack_refuses_finish_json_older_than_an_atlas_page_for_the_model(tmp_path):
    animal = make_animal(tmp_path)
    finish(animal, FULL_RUN, t=350)
    touch(animal / "atlas_Golden.png", 360)           # mutations.py run again by hand after the gate
    touch(animal / "icon_Golden.png", 370)
    refused(animal, r"finish\.json is older than atlas_Golden\.png")
    assert pack.write_pack(animal, 1, tone="t", vfx=None, kinds=["animation"]).exists()


def test_pack_ignores_template_leftovers(tmp_path):
    """anims/Template_*.rbxmx from a first kfs run before ID was set are not clips of this animal"""
    animal = make_animal(tmp_path)
    touch(animal / "anims" / "Template_Walk.rbxmx", 10)
    touch(animal / "anims" / "preview" / "Template_Walk_big.png", 20)
    touch(animal / "anims" / "preview" / "Template_Walk_strip.png", 20)
    touch(animal / "anims" / "Template_Run.rbxmx", 4_000_000_000)    # even newer than finish.json
    text = pack.write_pack(animal, 1, tone="t", vfx=None).read_text(encoding="utf-8")
    assert "Template_" not in text and "Fox_Walk_big.png" in text


def test_pack_force_writes_a_warning(tmp_path):
    animal = make_animal(tmp_path)
    finish(animal, FULL_RUN, fail="motioncheck")
    out = pack.write_pack(animal, 1, tone="t", vfx=None, force=True)
    text = out.read_text(encoding="utf-8")
    assert "WARNING" in text and "motioncheck failed" in text
    meta = json.loads((out.parent / "pack.json").read_text(encoding="utf-8"))
    assert meta["forced"] is True and meta["problems"]


def test_pack_cli_named_round_and_kinds(tmp_path, monkeypatch, capsys):
    animal = tmp_path / "Fox"
    animal.mkdir()
    frames = tmp_path / "fx_frames"
    touch(frames / "a.png", 500)
    monkeypatch.setattr(sys, "argv", ["make_review_pack.py", str(animal), "--round", "v1", "--kinds", "vfx",
                                      "--vfx", str(frames)])
    pack.main()
    out = Path(capsys.readouterr().out.strip())
    assert out.name == "prompt.md" and out.parent.name == "roundv1"
    assert set(schema_of(out.read_text(encoding="utf-8"))) == {"reviewer", "vfx", "notes"}


def test_pack_then_median_round_trip(tmp_path):
    animal = tmp_path / "Fox"
    animal.mkdir()
    frames = tmp_path / "fx_frames"
    touch(frames / "a.png", 500)
    out = pack.write_pack(animal, "v1", tone="t", vfx=str(frames), kinds=["vfx"])
    good, _ = full("vfx", 2)
    for i in (1, 2, 3):
        (out.parent / f"r{i}.json").write_text(json.dumps(answer(i, vfx=good)), encoding="utf-8")
    res = rm.median_round(animal, "v1")
    assert set(res) == {"vfx"} and res["vfx"]["pass"] is True


# ---------------------------------------------------------------- timing

def test_timing_minutes(tmp_path):
    animal = tmp_path / "Fox"
    animal.mkdir()
    timing.log(animal, "start", at=1000.0)
    timing.log(animal, "stop", at=1000.0 + 25 * 60)
    timing.log(animal, "start", at=1000.0 + 40 * 60)
    timing.log(animal, "stop", at=1000.0 + 45 * 60)
    assert timing.minutes(animal) == 30.0


def test_animation_pack_names_the_creature_addendum(tmp_path):
    """owner 2026-11-24: animation reviews read the calm-creature addendum (same IDs / weights); model-only packs do not"""
    animal = make_animal(tmp_path)
    text = pack.write_pack(animal, 1, tone="t", vfx=None).read_text(encoding="utf-8")
    assert "tools/review/rubrics/animation-creature-addendum.md" in text
    text = pack.write_pack(animal, 2, tone="t", vfx=None, kinds=["model"]).read_text(encoding="utf-8")
    assert "animation-creature-addendum" not in text
    addendum = (Path(pack.__file__).resolve().parent / "rubrics" / "animation-creature-addendum.md").read_text()
    for c in ("P1", "P2", "P3", "P4", "P5", "P6", "P7"):
        assert f"| {c} |" in addendum


def test_log_keeps_pack_and_style_from_asset_json(tmp_path, monkeypatch):
    monkeypatch.setattr(rm, "LEDGER", tmp_path / "ledger.jsonl")
    m, _ = full("model", 2)
    chest = tmp_path / "oak-chest"
    write_round(chest, 1, [answer(i, model=m) for i in (1, 2, 3)], kinds=["model"])
    (chest / "asset.json").write_text(json.dumps({"pack": "prop", "style": "lowpoly", "slug": "oak-chest"}),
                                      encoding="utf-8")
    fox = tmp_path / "Fox"
    write_round(fox, 1, [answer(i, model=m) for i in (1, 2, 3)], kinds=["model"])
    for a in (chest, fox):
        rm.median_round(a, 1)
        rm.log(a, 1, "test cycle")
    rows = [json.loads(ln) for ln in (tmp_path / "ledger.jsonl").read_text(encoding="utf-8").splitlines()]
    assert rows[0]["pack"] == "prop" and rows[0]["style"] == "lowpoly"
    assert "pack" not in rows[1] and "style" not in rows[1]
