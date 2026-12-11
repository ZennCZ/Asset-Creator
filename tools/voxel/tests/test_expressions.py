"""Face expressions in voxlib / mutations (2026-12-02): "ownPage", spec "expressions", face_<Name>*.png.

    uv run --no-project --with pytest --with pillow python -m pytest "tools/voxel/tests/test_expressions.py" -q
"""
import json
import sys
from pathlib import Path

import pytest
from PIL import Image, ImageChops

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import mutations  # noqa: E402
import voxlib  # noqa: E402

PAL = {"fur": [100, 100, 110], "fur dark": [50, 50, 60], "eye": [230, 230, 220], "ink": [20, 20, 25],
       "lime": [180, 255, 60]}
EYES = {"box": [-2, 8, -7, -1, 9, -6], "color": "eye", "op": "paint", "mirror": "x"}


def make_spec(expressions=True, own=True, paged=True) -> dict:
    s = {"id": "T", "grid": 0.1, "pixelsPerCell": 4, "padding": 2, "palette": PAL,
         "mutationKeep": ["eye", "ink", "lime"],
         "parts": [
             {"name": "Body", "parent": "Root", "pivot": [0, 3, 0], "shapes": [{"box": [-4, 0, -4, 4, 6, 4],
                                                                              "color": "fur"}]},
             {"name": "Head", "parent": "Body", "pivot": [0, 6, -2], "shapes": [{"box": [-3, 6, -6, 3, 11, -1],
                                                                               "color": "fur"}]},
             {"name": "Face", "parent": "Head", "pivot": [0, 8, -6.5], "shapes": [
                 {"box": [-3, 7, -7, 3, 10, -6], "color": "fur"}, EYES]},
         ]}
    if paged:
        s["maxAtlas"] = 256
    if own:
        s["parts"][2]["ownPage"] = True
    if expressions:
        s["expressions"] = {"part": "Face", "default": "Neutral", "sets": {
            "Blink": [{"box": [-2, 8, -7, -1, 9, -6], "color": "fur dark", "op": "paint", "mirror": "x"}],
            "Ping": [{"box": [-2, 8, -7, -1, 9, -6], "color": "lime", "op": "paint", "mirror": "x"}],
            "Same": []}}
    return s


def rgb_diff(a: Image.Image, b: Image.Image):
    return ImageChops.difference(a.convert("RGB"), b.convert("RGB")).getbbox()


# ----------------------------------------------------------------------------- ownPage
def test_own_page_part_sits_alone_on_the_last_page():
    spec = make_spec(expressions=False)
    parts = voxlib.load_parts(spec)
    meshed = [(p, voxlib.greedy_mesh(set(p.cells))) for p in parts]
    ppc = voxlib._part_ppc(spec, 4)
    plain = voxlib._group_pages(meshed, ppc, 2, 256)
    own = voxlib._group_pages(meshed, ppc, 2, 256, {"Face"})
    assert plain == [["Body", "Head", "Face"]]
    assert own == [["Body", "Head"], ["Face"]]
    # the other parts are grouped exactly as without the own-page part
    rest = [(p, q) for p, q in meshed if p.name != "Face"]
    assert own[:-1] == voxlib._group_pages(rest, ppc, 2, 256)


def test_own_page_is_ignored_without_pages_and_changes_nothing_else():
    a = voxlib.build(make_spec(expressions=False, own=False, paged=False))
    b = voxlib.build(make_spec(expressions=False, own=True, paged=False))
    assert a["rig"] == b["rig"] and a["mesh"] == b["mesh"]
    assert a["atlas"].tobytes() == b["atlas"].tobytes()
    assert "expressions" not in b["rig"] and b["faces"] == []


def test_build_without_expressions_has_no_faces():
    res = voxlib.build(make_spec(expressions=False))
    assert res["faces"] == [] and "expressions" not in res["rig"]
    assert [pg["parts"] for pg in res["rig"]["atlases"]] == [["Body", "Head"], ["Face"]]


# ----------------------------------------------------------------------------- expressions
def test_expressions_render_only_the_face_texels():
    res = voxlib.build(make_spec())
    e = res["rig"]["expressions"]
    assert e == {"part": "Face", "page": 2, "default": "Neutral", "names": ["Neutral", "Blink", "Ping", "Same"],
                 "files": {"Blink": "face_Blink.png", "Ping": "face_Ping.png", "Same": "face_Same.png"}}
    page = res["pages"][1]
    faces = {f["name"]: f for f in res["faces"]}
    for f in faces.values():
        assert f["atlas"].size == page["atlas"].size and f["keep"].size == page["keep"].size
        # same packing: the alpha (which texels are covered) never changes
        assert ImageChops.difference(f["atlas"].getchannel("A"), page["atlas"].getchannel("A")).getbbox() is None
    # an empty set re-renders the page exactly (same AO, jitter, packing)
    assert faces["Same"]["atlas"].tobytes() == page["atlas"].tobytes()
    assert faces["Same"]["keep"].tobytes() == page["keep"].tobytes()
    assert rgb_diff(faces["Blink"]["atlas"], page["atlas"]) is not None
    # Blink paints the eyes fur: they leave the keep mask; Ping paints them lime (a keep colour): they stay
    assert sum(mutations._pixels(faces["Blink"]["keep"])) < sum(mutations._pixels(page["keep"]))
    assert faces["Ping"]["keep"].tobytes() == page["keep"].tobytes()
    # page 1 is untouched by the expressions
    assert res["pages"][0]["atlas"].tobytes() == voxlib.build(make_spec(expressions=False))["pages"][0]["atlas"].tobytes()


@pytest.mark.parametrize("change, message", [
    (lambda s: s["expressions"]["sets"]["Blink"][0].update(color="gold"), "unknown palette colour"),
    (lambda s: s["expressions"]["sets"]["Blink"][0].pop("op"), '"op" must be "paint"'),
    (lambda s: s["expressions"]["sets"]["Blink"][0].update(op="add"), '"op" must be "paint"'),
    (lambda s: s["parts"][2].pop("ownPage"), '"ownPage": true'),
    (lambda s: s.pop("maxAtlas"), "need atlas pages"),
    (lambda s: s["expressions"].update(part="Tail"), "not a part of the spec"),
    (lambda s: s["expressions"]["sets"].update(Neutral=[]), "clashes with Neutral"),
    (lambda s: s["expressions"]["sets"].update(blink=[]), "clashes with Blink"),
    (lambda s: s["expressions"]["sets"].update(Wide_Eyes=[]), "letters and digits"),
    (lambda s: s["expressions"].update(default="Neutral face"), "letters and digits"),
])
def test_bad_expressions_fail_clearly(change, message):
    spec = make_spec()
    change(spec)
    with pytest.raises(ValueError, match=message):
        voxlib.build(spec)


def test_a_set_may_not_change_the_cells(monkeypatch):
    spec = make_spec()
    parts = voxlib.load_parts(spec)
    real = voxlib.voxelize_part
    # paint can never add cells, so simulate a voxelizer that would (the guard behind the "paint" rule)
    monkeypatch.setattr(voxlib, "voxelize_part", lambda shapes: {**real(shapes), (9, 9, 9): "fur"})
    with pytest.raises(ValueError, match="1 added, 0 removed"):
        voxlib._expression_cells(spec, parts, spec["palette"], True)


# ----------------------------------------------------------------------------- files
def write(tmp: Path, spec: dict) -> dict:
    (tmp / "spec.json").write_text(json.dumps(spec), encoding="utf-8")
    return voxlib.write_outputs(tmp / "spec.json", tmp)


def test_write_outputs_and_stale_face_files(tmp_path):
    spec = make_spec()
    write(tmp_path, spec)
    names = sorted(p.name for p in tmp_path.glob("face_*.png"))
    assert names == ["face_Blink.png", "face_Blink_keep.png", "face_Ping.png", "face_Ping_keep.png",
                     "face_Same.png", "face_Same_keep.png"]
    rig = json.loads((tmp_path / "rig.json").read_text())
    assert rig["expressions"]["page"] == 2
    (tmp_path / "face_Ping_Golden.png").write_bytes((tmp_path / "face_Ping.png").read_bytes())  # a mutation file
    (tmp_path / "face_notes.txt").write_text("not a face texture")
    del spec["expressions"]["sets"]["Ping"]
    write(tmp_path, spec)
    names = sorted(p.name for p in tmp_path.glob("face_*"))
    assert names == ["face_Blink.png", "face_Blink_keep.png", "face_Same.png", "face_Same_keep.png", "face_notes.txt"]
    del spec["expressions"]
    write(tmp_path, spec)
    assert sorted(p.name for p in tmp_path.glob("face_*")) == ["face_notes.txt"]
    assert "expressions" not in json.loads((tmp_path / "rig.json").read_text())


def test_fossil_skin_masks_follow_the_expression(tmp_path):
    spec = make_spec()
    spec["fossilSkin"] = ["fur", "fur dark"]
    write(tmp_path, spec)
    blink_skin = Image.open(tmp_path / "face_Blink_skin.png")
    page_skin = Image.open(tmp_path / "atlas_skin_p2.png")
    assert sum(mutations._pixels(blink_skin)) > sum(mutations._pixels(page_skin))  # Blink's lids are fur: more skin texels
    (tmp_path / "face_Blink_Fossil.png").write_bytes(b"old")
    spec.pop("fossilSkin")
    write(tmp_path, spec)
    assert not list(tmp_path.glob("face_*_skin.png")) and not (tmp_path / "face_Blink_Fossil.png").exists()


# ----------------------------------------------------------------------------- mutations
def test_mutations_write_face_variants_with_the_page_normalisation(tmp_path):
    spec = make_spec()
    spec["fossilSkin"] = ["fur", "fur dark"]
    write(tmp_path, spec)
    pages = mutations.pages_of(tmp_path)
    faces = mutations.faces_of(tmp_path)
    assert faces == ["Blink", "Ping", "Same"]
    gold = mutations.make_variant(tmp_path, pages, "Golden", mutations.RAMPS["Golden"], faces)
    assert [p.name for p in gold] == ["atlas_Golden.png", "atlas_Golden_p2.png", "face_Blink_Golden.png",
                                      "face_Ping_Golden.png", "face_Same_Golden.png"]
    # an unchanged expression maps exactly like its page: the same gain (taken over the pages only)
    assert (tmp_path / "face_Same_Golden.png").read_bytes() == (tmp_path / "atlas_Golden_p2.png").read_bytes()
    pages_only = {p.name: p.read_bytes() for p in gold[:2]}
    mutations.make_variant(tmp_path, pages, "Golden", mutations.RAMPS["Golden"], [])
    assert pages_only == {p.name: (tmp_path / p.name).read_bytes() for p in gold[:2]}  # faces never change the pages
    fossil = mutations.make_fossil(tmp_path, pages, faces)
    assert (tmp_path / "face_Same_Fossil.png").read_bytes() == (tmp_path / "atlas_Fossil_p2.png").read_bytes()
    assert "face_Blink_Fossil.png" in [p.name for p in fossil]
    assert not list(tmp_path.glob("face_*_Tint.png"))


def test_mutations_fail_clearly_when_a_face_file_is_missing(tmp_path):
    write(tmp_path, make_spec())
    (tmp_path / "face_Ping.png").unlink()
    with pytest.raises(FileNotFoundError, match="face_Ping.png is missing"):
        mutations.make_variant(tmp_path, mutations.pages_of(tmp_path), "Golden", mutations.RAMPS["Golden"],
                               mutations.faces_of(tmp_path))


def test_animal_without_expressions_has_no_faces(tmp_path):
    write(tmp_path, make_spec(expressions=False))
    assert mutations.faces_of(tmp_path) == []
    out = mutations.make_variant(tmp_path, mutations.pages_of(tmp_path), "Crystal", mutations.RAMPS["Crystal"],
                                 mutations.faces_of(tmp_path))
    assert [p.name for p in out] == ["atlas_Crystal.png", "atlas_Crystal_p2.png"]
    assert mutations.faces_of(tmp_path / "missing") == []
