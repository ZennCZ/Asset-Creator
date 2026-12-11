"""The flying templates (bird = owl, flyer = butterfly) pass clipcheck on voxelised synthetic rigs (re-review I-b,
2026-11-24): no part intersections and no deep parent-child burial (the wings beat outside the Body), the bird's feet
never sink (Spawn from its EMERGE time, the Celebrate crouch keeps them planted) and stand on the ground in Idle / Eat;
motioncheck stays CLEAN on the same rigs.

    uv run --no-project --with pytest --with pillow python -m pytest "tools/anim/tests/test_templates_fly.py" -q

Rigs: the owl is synthetic.BIRD. The butterflies are defined here: synthetic.FLYER's front wings overlap its Head at rest
(120 cells, a rig fault no clip can fix), so BUTTERFLY copies the layout of an upright butterfly rig (upright,
wings on its back, a static Dew child on each front wing) and FLAT_BUTTERFLY lies flat (wings in the XZ plane).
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
from synthetic import part  # noqa: E402

# upright butterfly rig (rig.json layout): wings are 3-cell plates in the XY plane behind the Body;
# the boxed Head keeps a 1-cell gap to them (the real voxel head is rounded, its bounding box touches the wings)
BUTTERFLY = S.rig({
    "Body": part("Root", (0, 1.0, 0), (-0.9, 0.0, -0.7), (0.9, 3.1, 1.0)),
    "Head": part("Body", (0, 1.5, -0.1), (-1.3, 1.3, -1.0), (1.3, 3.6, 0.6)),
    "AntennaL": part("Head", (-0.45, 3.2, -0.2), (-0.9, 3.5, -0.6), (-0.5, 5.1, -0.2)),
    "AntennaR": part("Head", (0.45, 3.2, -0.2), (0.5, 3.5, -0.6), (0.9, 5.1, -0.2)),
    "WingFL": part("Body", (-0.45, 2.4, 0.8), (-3.8, 1.4, 0.7), (-0.3, 4.5, 1.0)),
    "WingFR": part("Body", (0.45, 2.4, 0.8), (0.3, 1.4, 0.7), (3.8, 4.5, 1.0)),
    "WingBL": part("Body", (-0.45, 0.8, 0.8), (-2.3, 0.0, 0.7), (-0.3, 1.2, 1.0)),
    "WingBR": part("Body", (0.45, 0.8, 0.8), (0.3, 0.0, 0.7), (2.3, 1.2, 1.0)),
    "DewL": part("WingFL", (-0.45, 2.4, 0.8), (-4.0, 1.1, 0.8), (-3.4, 2.3, 1.4)),
    "DewR": part("WingFR", (0.45, 2.4, 0.8), (3.4, 1.1, 0.8), (4.0, 2.3, 1.4)),
}, 5.1)

# flat butterfly: wings are 3-cell plates in the XZ plane beside the Body, the hind ones behind the front ones
FLAT_BUTTERFLY = S.rig({
    "Body": part("Root", (0, 1.5, 0), (-0.5, 1.0, -1.0), (0.5, 2.0, 1.2)),
    "Head": part("Body", (0, 1.6, -1.0), (-0.6, 1.1, -1.9), (0.6, 2.3, -0.9)),
    "AntennaL": part("Head", (-0.3, 2.2, -1.6), (-0.4, 2.2, -1.9), (-0.2, 3.0, -1.6)),
    "AntennaR": part("Head", (0.3, 2.2, -1.6), (0.2, 2.2, -1.9), (0.4, 3.0, -1.6)),
    "WingFL": part("Body", (-0.5, 1.7, -0.3), (-3.0, 1.6, -0.8), (-0.5, 1.9, 0.2)),
    "WingFR": part("Body", (0.5, 1.7, -0.3), (0.5, 1.6, -0.8), (3.0, 1.9, 0.2)),
    "WingBL": part("Body", (-0.5, 1.5, 0.6), (-2.2, 1.4, 0.3), (-0.5, 1.7, 1.2)),
    "WingBR": part("Body", (0.5, 1.5, 0.6), (0.5, 1.4, 0.3), (2.2, 1.7, 1.2)),
}, 3.0)

# (template, rig, size, clipcheck.json)
CASES = [pytest.param("bird", S.BIRD, 39, {}, id="owl-bird-39"),
         pytest.param("bird", S.BIRD, 17, {}, id="owl-bird-17"),
         pytest.param("flyer", BUTTERFLY, 17, {"static": [["DewL", "WingFL"], ["DewR", "WingFR"]], "ground": []},
                      id="butterfly-upright-17"),
         pytest.param("flyer", BUTTERFLY, 39, {"static": [["DewL", "WingFL"], ["DewR", "WingFR"]], "ground": []},
                      id="butterfly-upright-39"),
         pytest.param("flyer", FLAT_BUTTERFLY, 17, {"ground": []}, id="butterfly-flat-17")]


def build(tmp_path, template, rig, size, cfg):
    d = tmp_path / "Template"
    S.write_rig(d, rig)
    S.write_spec(d, rig)
    src = (ANIM / "templates" / f"{template}.py").read_text(encoding="utf-8")
    src = src.replace("SIZE = 28", f"SIZE = {size}", 1)
    (d / "anims.py").write_text(src, encoding="utf-8")
    spec = importlib.util.spec_from_file_location(f"tplfly_{template}_{size}_{len(rig['parts'])}", d / "anims.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    for c in mod.clips(d / "rig.json"):
        c.write(d / "anims" / f"{c.name}.rbxmx")
        assert c.check() == [], (c.name, c.check())
    cfg = dict(cfg, emerge=getattr(mod, "EMERGE", {}))
    (d / "clipcheck.json").write_text(json.dumps(cfg), encoding="utf-8")
    return d, mod


def clipcheck(d):
    out = d / "clipcheck_report.json"
    p = subprocess.run([sys.executable, str(ANIM / "clipcheck.py"), str(d), "--json", str(out)],
                       capture_output=True, text=True)
    return p, json.loads(out.read_text(encoding="utf-8"))


@pytest.mark.parametrize("template,rig,size,cfg", CASES)
def test_flying_template_passes_clipcheck(tmp_path, template, rig, size, cfg):
    d, mod = build(tmp_path, template, rig, size, cfg)
    p, rep = clipcheck(d)
    assert rep["rest"] == {}
    assert set(rep["clips"]) == set(motioncheck.CLIPS)
    for name, r in rep["clips"].items():
        assert r["pairs"] == {}, (name, r["pairs"])
        assert r["paw_sink_cells"] <= CC.GROUND_TOL, (name, r["paw_sink_cells"], r["sink_at"])
        assert not r.get("slip_issues"), (name, r["slip_issues"])
    assert p.returncode == 0, p.stdout


@pytest.mark.parametrize("template,rig,size,cfg", CASES)
def test_flying_template_passes_motioncheck(tmp_path, template, rig, size, cfg):
    d, mod = build(tmp_path, template, rig, size, cfg)
    rep = motioncheck.run(d, size=size, rig="flyer")
    assert rep["issues"] == [], rep["issues"]


# ----------------------------------------------------------------------------- bird feet
def foot_y(parts, grid, clip, t, legs=("LegL", "LegR")):
    """lowest foot voxel (cells, cell-centre based like clipcheck) at time t"""
    W = CC.world(parts, CC.sample(clip, t), grid)
    low = []
    for lg in legs:
        R, tr = W[lg]
        low.append(min(CC.mat_vec(R, (c[0] + 0.5, c[1] + 0.5, c[2] + 0.5))[1] + tr[1] for c in parts[lg].surface) - 0.5)
    return min(low)


@pytest.mark.parametrize("size", [39, 17])
def test_bird_stands_on_its_feet_and_spawn_emerges(tmp_path, size):
    d, mod = build(tmp_path, "bird", S.BIRD, size, {})
    parts, grid = CC.load_model(d)
    clips = CC.load_clips(d)
    # Idle / Eat / Celebrate crouch: the feet stay on the ground (no sinking, no floating) while the Body bobs / leans
    for name in ("Idle", "Eat"):
        c = clips[name]
        ys = [foot_y(parts, grid, c, c["length"] * i / 160) for i in range(160)]
        assert max(abs(y) for y in ys) <= CC.GROUND_TOL, (name, min(ys), max(ys))
    # Spawn: EMERGE is exported, before it the Body (and the tucked legs) are under the ground, from it the feet are up
    assert set(mod.EMERGE) == {"Spawn"} and 0 < mod.EMERGE["Spawn"] < mod.T["Spawn"]
    sp = clips["Spawn"]
    assert CC.sample(sp, 0.0)["Body"][0][1] < -0.3 * mod.H
    assert foot_y(parts, grid, sp, 0.0) < -0.3 * mod.H / grid
    assert abs(foot_y(parts, grid, sp, sp["length"])) <= CC.GROUND_TOL


def test_bird_wings_beat_outside_the_body_and_fold_at_rest(tmp_path):
    """character kept: Walk / Run beat the wings through >= 40 deg and never fold them in past the rest pose (inward
    = through the Body); Idle keeps them folded at the sides"""
    _, mod = build(tmp_path, "bird", S.BIRD, 39, {})
    for fn, length in ((mod.walk, mod.T["Walk"]), (mod.run, mod.T["Run"])):
        a = [-fn(length * i / 64)["WingL"]["r"][2] * mod.FLAP_SIGN for i in range(64)]   # WingL: rz = -a
        assert min(a) >= 0 and max(a) - min(a) >= 40, (fn.__name__, min(a), max(a))
    a = [mod.idle(mod.T["Idle"] * i / 64)["WingL"]["r"][2] for i in range(64)]
    assert max(abs(x) for x in a) <= 5


def test_flyer_wing_axis_follows_the_wing_plate(tmp_path):
    """upright wings (thin in z) open / close about the vertical axis, flat wings (thin in y) about the forward axis"""
    _, up = build(tmp_path / "up", "flyer", BUTTERFLY, 17, {"ground": []})
    _, flat = build(tmp_path / "flat", "flyer", FLAT_BUTTERFLY, 17, {"ground": []})
    pu, pf = up.idle(1.0), flat.idle(1.0)
    for n in ("WingFL", "WingFR", "WingBL", "WingBR"):
        assert pu[n]["r"][0] == 0 and pu[n]["r"][2] == 0 and pu[n]["r"][1] != 0, (n, pu[n])
        assert pf[n]["r"][0] == 0 and pf[n]["r"][1] == 0 and pf[n]["r"][2] != 0, (n, pf[n])
