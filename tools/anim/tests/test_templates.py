"""Every template in tools/anim/templates produces six clips that pass motioncheck on a synthetic rig of its type;
the quadruped also passes clipcheck on the voxelised rig (paws do not slide, no deep leg burial, legs follow the
Body in Spawn / Celebrate).

    uv run --no-project --with pytest --with pillow python -m pytest "tools/anim/tests/test_templates.py" -q
"""
import importlib.util
import json
import subprocess
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
ANIM = HERE.parent
sys.path.insert(0, str(ANIM))
sys.path.insert(0, str(HERE))
import clipcheck as CC  # noqa: E402
import motioncheck  # noqa: E402
import synthetic as S  # noqa: E402

CASES = [pytest.param("quadruped", S.QUADRUPED, "quadruped", 17, id="quadruped-17"),
         pytest.param("quadruped", S.QUADRUPED, "quadruped", 28, id="quadruped-28"),
         pytest.param("quadruped", S.QUADRUPED, "quadruped", 60, id="quadruped-60"),
         pytest.param("quadruped", S.QUADRUPED_NO_NECK, "quadruped", 28, id="quadruped-noneck-28"),
         pytest.param("quadruped", S.QUADRUPED_THIGHS, "quadruped", 28, id="quadruped-thighs-28"),
         pytest.param("quadruped", S.QUADRUPED_THIGHS, "quadruped", 60, id="quadruped-thighs-60"),
         pytest.param("flyer", S.FLYER, "flyer", 17, id="flyer-17"),
         pytest.param("bird", S.BIRD, "flyer", 39, id="bird-39")]
QUADS = [c for c in CASES if c.values[0] == "quadruped"]


def build(tmp_path, template, rig, size):
    d = tmp_path / "Template"
    S.write_rig(d, rig)
    S.write_spec(d, rig)
    src = (ANIM / "templates" / f"{template}.py").read_text(encoding="utf-8")
    assert 'ID = "Template"' in src and "SIZE = " in src
    src = src.replace("SIZE = 28", f"SIZE = {size}", 1)
    (d / "anims.py").write_text(src, encoding="utf-8")
    spec = importlib.util.spec_from_file_location(f"tpl_{template}_{size}_{len(rig['parts'])}", d / "anims.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    clips = mod.clips(d / "rig.json")
    for c in clips:
        c.write(d / "anims" / f"{c.name}.rbxmx")
        assert c.check() == [], (c.name, c.check())
    return d, mod, clips


def close(a, b, tol=1e-6):
    if isinstance(a, dict):
        return isinstance(b, dict) and set(a) == set(b) and all(close(a[k], b[k], tol) for k in a)
    if isinstance(a, (tuple, list)):
        return len(a) == len(b) and all(close(x, y, tol) for x, y in zip(a, b))
    return abs(a - b) <= tol


@pytest.mark.parametrize("template,rig,kind,size", CASES)
def test_template_passes_motioncheck(tmp_path, template, rig, kind, size):
    d, mod, clips = build(tmp_path, template, rig, size)
    assert sorted(c.name for c in clips) == sorted(f"Template_{n}" for n in motioncheck.CLIPS)
    rep = motioncheck.run(d, size=size, rig=kind)
    assert rep["issues"] == [], rep["issues"]


@pytest.mark.parametrize("template,rig,kind,size", CASES)
def test_template_nominal(tmp_path, template, rig, kind, size):
    d, mod, clips = build(tmp_path, template, rig, size)
    assert 0 < mod.NOMINAL["Walk"] < mod.NOMINAL["Run"]


@pytest.mark.parametrize("template,rig,kind,size", CASES)
def test_idle_windows_scale_with_idle_length(tmp_path, template, rig, kind, size):
    """the Idle beats sit at fractions of T["Idle"]: a builder may change the Idle length and keep the loop seamless"""
    d, mod, clips = build(tmp_path, template, rig, size)
    L0 = mod.T["Idle"]
    fr = [i / 97 for i in range(97)]
    a = [mod.idle(f * L0) for f in fr]
    mod.T = dict(mod.T, Idle=L0 * 1.25)
    b = [mod.idle(f * L0 * 1.25) for f in fr]
    assert all(close(x, y) for x, y in zip(a, b))


def test_quadruped_without_neck_puts_the_whole_look_into_the_head(tmp_path):
    _, neck, _ = build(tmp_path / "neck", "quadruped", S.QUADRUPED, 28)
    _, bare, _ = build(tmp_path / "bare", "quadruped", S.QUADRUPED_NO_NECK, 28)
    for i in range(40):
        t = neck.T["Idle"] * i / 40
        p, q = neck.idle(t), bare.idle(t)
        assert "Neck" not in q
        assert abs((p["Neck"]["r"][1] + p["Head"]["r"][1]) / neck.LOOK[0] - q["Head"]["r"][1] / bare.LOOK[0]) < 1e-9
    assert bare.LOOK[0] < neck.LOOK[0]          # a neckless Head turns less (it would dig into the Body)


def test_size_class_bounds_come_from_motion_limits(monkeypatch):
    import smooth
    lim = json.loads((ANIM / "motion_limits.json").read_text(encoding="utf-8"))["classes"]
    for s in (5, lim["S"], lim["S"] + 0.5, lim["M"], lim["M"] + 0.5, 200):
        assert smooth.size_class(s) == motioncheck.size_class(s), s
    monkeypatch.setattr(smooth, "CLASSES", {"S": 10, "M": 20})
    assert (smooth.size_class(10), smooth.size_class(15), smooth.size_class(25)) == ("S", "M", "L")


# ----------------------------------------------------------------------------- quadruped on voxels (clipcheck)
def voxels(d):
    parts, grid = CC.load_model(d)
    return parts, grid, CC.load_clips(d), [n for n in parts if n.startswith("Leg")]


def leg_frame(parts, W, leg):
    """(top rise in the Body frame, lowest world y) of a leg, cells: the top rises when the leg is pushed up into
    the Body, the lowest y is where its paw is"""
    M = CC.compose(CC.inverse(W["Body"]), W[leg])
    tops, lows = [], []
    for c in parts[leg].cells:
        x = (c[0] + 0.5, c[1] + 0.5, c[2] + 0.5)
        tops.append(CC.mat_vec(M[0], x)[1] + M[1][1])
        lows.append(CC.mat_vec(W[leg][0], x)[1] + W[leg][1][1])
    return max(tops) - (parts[leg].hi[1] - 0.5), min(lows) - 0.5


def body_y(clip, t):
    return CC.sample(clip, t)["Body"][0][1]


@pytest.mark.parametrize("template,rig,kind,size", QUADS)
def test_quadruped_paws_do_not_slide(tmp_path, template, rig, kind, size):
    d, mod, _ = build(tmp_path, template, rig, size)
    parts, grid, clips, legs = voxels(d)
    nominal = CC.nominal_speeds(d)
    for name in ("Walk", "Run"):
        r = CC.paw_slip(parts, grid, clips[name], legs, nominal[name])
        assert r is not None, name
        assert r["median"] <= CC.SLIP_MEDIAN and r["p95"] <= CC.SLIP_P95, (name, r)
        assert r["stance_share"] >= CC.STANCE_MIN and r["unplanted"] == [], (name, r)     # the paws stand


@pytest.mark.parametrize("template,rig,kind,size", QUADS)
def test_quadruped_legs_ride_with_the_body_in_the_air_and_underground(tmp_path, template, rig, kind, size):
    d, mod, _ = build(tmp_path, template, rig, size)
    parts, grid, clips, legs = voxels(d)
    # Spawn t = 0: the Body is below the ground, the legs go down with it (not left standing up through it)
    spawn = clips["Spawn"]
    W = CC.world(parts, CC.sample(spawn, 0.0), grid)
    sunk = body_y(spawn, 0.0) / grid
    assert sunk < -0.3 * mod.H / grid
    for lg in legs:
        rise, low = leg_frame(parts, W, lg)
        assert rise <= 1.5, (lg, rise)
        assert low < 0.6 * sunk, (lg, low, sunk)
    # Celebrate jump apex: the paws leave the ground with the Body
    cel = clips["Celebrate"]
    ts = [cel["length"] * i / 400 for i in range(401)]
    apex = max(ts, key=lambda t: body_y(cel, t))
    up = body_y(cel, apex) / grid
    assert up > 0.05 * mod.H / grid
    W = CC.world(parts, CC.sample(cel, apex), grid)
    for lg in legs:
        rise, low = leg_frame(parts, W, lg)
        assert rise <= 1.5, (lg, rise)
        assert low >= 0.5 * up, (lg, low, up)


@pytest.mark.parametrize("template,rig,kind,size", QUADS)
def test_quadruped_passes_clipcheck(tmp_path, template, rig, kind, size):
    """no part intersections and no deep leg burial in any clip; paws never sink (Spawn from its EMERGE time)"""
    d, mod, _ = build(tmp_path, template, rig, size)
    (d / "clipcheck.json").write_text(json.dumps({"emerge": mod.EMERGE}), encoding="utf-8")
    out = d / "clipcheck_report.json"
    p = subprocess.run([sys.executable, str(ANIM / "clipcheck.py"), str(d), "--json", str(out)],
                       capture_output=True, text=True)
    rep = json.loads(out.read_text(encoding="utf-8"))
    assert set(rep["clips"]) == set(motioncheck.CLIPS)
    assert rep["rest"] == {}
    for name, r in rep["clips"].items():
        assert r["pairs"] == {}, (name, r["pairs"])
        assert r["paw_sink_cells"] <= CC.GROUND_TOL, (name, r["paw_sink_cells"], r["sink_at"])
    assert p.returncode == 0, p.stdout


def test_quadruped_legs_read_from_rig():
    """no spec.json next to the caller (tools/anim/tests): toe / heel from the leg's box in rig.json"""
    import smooth
    legs = smooth.legs_from_rig(S.QUADRUPED)
    assert set(legs) == {"LegFL", "LegFR", "LegBL", "LegBR"}
    (px, py, pz), toe, heel = legs["LegFL"]
    assert (px, py, pz) == (-0.7, 2.4, -1.5) and abs(toe - (-0.3)) < 1e-9 and abs(heel - 0.3) < 1e-9


def test_quadruped_sole_comes_from_the_lowest_voxel_row(tmp_path):
    """a thigh wider than the sole: toe / heel are the lowest row of voxels in spec.json next to anims.py (found
    without any change to the template's legs_from_rig(RIG) call), not the whole leg's box"""
    import smooth
    d, mod, _ = build(tmp_path, "quadruped", S.QUADRUPED_THIGHS, 28)
    for n, (z0, z1) in {"LegFL": (-1.6, -1.1), "LegBL": (1.0, 1.6)}.items():
        (px, py, pz), toe, heel = mod.LEGS[n]
        assert abs(toe - (z0 - pz)) < 1e-6 and abs(heel - (z1 - pz)) < 1e-6, (n, toe, heel)
    # explicit spec (file or folder) gives the same table; a rig without a spec keeps the box
    assert smooth.legs_from_rig(S.QUADRUPED_THIGHS, spec=d / "spec.json") == mod.LEGS
    assert smooth.legs_from_rig(S.QUADRUPED_THIGHS, spec=d) == mod.LEGS
    (_, _, pz), toe, heel = smooth.legs_from_rig(S.QUADRUPED_THIGHS)["LegBL"]
    assert abs(toe - (0.5 - pz)) < 1e-6 and abs(heel - (1.7 - pz)) < 1e-6
    # a spec.json of another animal is not used
    other = json.loads((d / "spec.json").read_text(encoding="utf-8"))
    other["id"] = "SomeoneElse"
    (tmp_path / "other").mkdir()
    (tmp_path / "other" / "spec.json").write_text(json.dumps(other), encoding="utf-8")
    with pytest.raises(ValueError):
        smooth.legs_from_rig(S.QUADRUPED_THIGHS, spec=tmp_path / "other")


def test_run_stride_is_capped_where_same_side_legs_would_collide(tmp_path):
    """compact rig: fit_gait shortens the Run stride so LegFL / LegBL keep clear; roomy rig: the stride stays; the
    Run still reads as a bound (longer stride and faster than the Walk)"""
    _, roomy, _ = build(tmp_path / "roomy", "quadruped", S.QUADRUPED, 28)
    assert abs(roomy.RUN["stride"] - 0.80 * roomy.HIP) < 1e-9
    assert abs(roomy.WALK["stride"] - 0.50 * roomy.HIP) < 1e-9
    _, tight, _ = build(tmp_path / "tight", "quadruped", S.QUADRUPED_THIGHS, 28)
    assert tight.RUN["stride"] < 0.80 * tight.HIP - 0.05
    for mod in (roomy, tight):
        assert mod.RUN["stride"] > 1.15 * mod.WALK["stride"], (mod.RUN["stride"], mod.WALK["stride"])
        assert mod.NOMINAL["Run"] > 1.5 * mod.NOMINAL["Walk"], mod.NOMINAL


def test_fit_gait_keeps_the_gait_and_only_lowers_the_stride():
    import smooth
    legs = smooth.legs_from_rig(S.QUADRUPED_THIGHS)
    hip = sum(v[0][1] for v in legs.values()) / len(legs)
    g = dict(length=0.75, duty=0.40, stride=1.2 * hip, lift=0.16 * hip, ramp=0.3,
             phase={"LegBL": 0.0, "LegBR": 0.08, "LegFL": 0.42, "LegFR": 0.50})
    f = smooth.fit_gait(S.QUADRUPED_THIGHS, legs, **g)
    assert {k: v for k, v in f.items() if k != "stride"} == {k: v for k, v in g.items() if k != "stride"}
    assert 0 < f["stride"] < g["stride"]
    assert smooth.fit_gait(S.QUADRUPED_THIGHS, legs, **dict(g, stride=0.2 * hip))["stride"] == 0.2 * hip


def test_eat_graze_is_gentler_without_a_neck(tmp_path):
    """the whole graze goes into a neckless Head: smaller pitch so the Head does not dig into the Body"""
    _, neck, _ = build(tmp_path / "neck", "quadruped", S.QUADRUPED, 28)
    _, bare, _ = build(tmp_path / "bare", "quadruped", S.QUADRUPED_NO_NECK, 28)
    pitch_neck = neck.eat(0.0)["Neck"]["r"][0] + neck.eat(0.0)["Head"]["r"][0]
    pitch_bare = bare.eat(0.0)["Head"]["r"][0]
    assert pitch_neck <= -20 and -16 <= pitch_bare < -6, (pitch_neck, pitch_bare)


def test_hold_envelope():
    import smooth
    assert smooth.hold(0.0, 1, 2, 3, 4) == 0.0
    assert smooth.hold(2.5, 1, 2, 3, 4) == 1.0
    assert smooth.hold(5.0, 1, 2, 3, 4) == 0.0
    assert 0.0 < smooth.hold(1.5, 1, 2, 3, 4) < 1.0
