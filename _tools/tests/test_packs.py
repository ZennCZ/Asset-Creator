# _tools/tests/test_packs.py
import json
import re

import packs as PK

NOTE = "---\ntags: [x]\nstage: {stage}\nsummary: S.\nupdated: 2026-12-11\n---\n# {title}\n\n> [!tldr]\n> T.\n"


def pack_json(**over):
    data = {"id": "prop", "title": "Props", "shipped": False, "hubs": ["Start – Prop Build"],
            "styles": ["lowpoly"], "inputs": ["text"], "sheetPrompt": "packs/prop/_templates/sheet.md",
            "builderBrief": "packs/prop/_templates/brief.md", "glossary": "Glossary – Props",
            "gate": "python3 tools/prop/check.py {asset}", "gateOk": "PROP OK",
            "rubrics": ["third_party/quality-score/rubrics/model.md"], "bar": 8.5, "tools": ["tools/prop"],
            "kit": [], "requires": ["blender"], "exports": ["fbx"]}
    data.update(over)
    return json.dumps(data)


def style_json(**over):
    data = {"id": "lowpoly", "title": "Low-poly", "look": "LOOK: low-poly.", "keywords": ["low-poly"],
            "build": {"prop": "sculta-blender"}, "budgets": {"prop": {"tris": [200, 3000], "textures": 1,
            "textureSize": 512}}, "rubricAddendum": "core/styles/lowpoly/Rubric addendum.md"}
    data.update(over)
    return json.dumps(data)


def good_vault(make_vault, **pack_over):
    return make_vault({
        "packs/prop/pack.json": pack_json(**pack_over),
        "packs/prop/02 Build/Start – Prop Build.md": NOTE.format(stage="02 Build", title="Start – Prop Build"),
        "packs/prop/02 Build/Glossary – Props.md": NOTE.format(stage="02 Build", title="Glossary – Props"),
        "packs/prop/_templates/sheet.md": "<<LOOK>>\n<<KEYWORDS>>\n",
        "packs/prop/_templates/brief.md": "Game-ready terms: <<KEYWORDS>>\n",
        "tools/prop/check.py": "",
        "third_party/quality-score/rubrics/model.md": "# r\n",
        "core/styles/lowpoly/style.json": style_json(),
        "core/styles/lowpoly/Rubric addendum.md": NOTE.format(stage="lowpoly", title="Rubric addendum"),
    })


def test_good_vault_has_no_problems(make_vault):
    root = good_vault(make_vault)
    assert PK.problems(root) == []
    assert set(PK.load_packs(root)) == {"prop"} and set(PK.load_styles(root)) == {"lowpoly"}


def test_missing_key_is_reported(make_vault):
    root = good_vault(make_vault)
    data = json.loads((root / "packs/prop/pack.json").read_text())
    del data["gate"]
    (root / "packs/prop/pack.json").write_text(json.dumps(data))
    assert "packs/prop/pack.json: missing 'gate'" in PK.problems(root)


def test_broken_json_is_reported(make_vault):
    root = good_vault(make_vault)
    (root / "packs/prop/pack.json").write_text("{oops")
    assert any(p.startswith("packs/prop/pack.json: not valid JSON") for p in PK.problems(root))


def test_wrong_paths_hubs_styles_inputs(make_vault):
    root = good_vault(make_vault, sheetPrompt="packs/prop/_templates/nope.md", hubs=["Start – Nowhere"],
                      styles=["lowpoly", "cel"], inputs=["text", "video"], tools=["tools/none"])
    probs = PK.problems(root)
    assert "packs/prop/pack.json: sheetPrompt packs/prop/_templates/nope.md does not exist" in probs
    assert "packs/prop/pack.json: hub [[Start – Nowhere]] is not a note of the pack" in probs
    assert "packs/prop/pack.json: style cel is not in core/styles/" in probs
    assert "packs/prop/pack.json: input video is not one of text, picture" in probs
    assert "packs/prop/pack.json: tools path tools/none does not exist" in probs


def test_id_must_match_folder(make_vault):
    root = good_vault(make_vault, id="props")
    assert "packs/prop/pack.json: id 'props' does not match its folder 'prop'" in PK.problems(root)


def test_templates_need_keyword_slot(make_vault):
    root = good_vault(make_vault)
    (root / "packs/prop/_templates/sheet.md").write_text("<<LOOK>>\n")
    assert "packs/prop/_templates/sheet.md: no <<KEYWORDS>> slot" in PK.problems(root)


def test_shipped_pack_needs_15_glossary_terms(make_vault):
    root = good_vault(make_vault, shipped=True)
    assert "packs/prop: shipped, but Glossary – Props has 0 terms (min 15)" in PK.problems(root)
    terms = "".join(f"\n### Term {i}\nMeaning.\n" for i in range(15))
    gl = root / "packs/prop/02 Build/Glossary – Props.md"
    gl.write_text(gl.read_text() + terms)
    assert PK.problems(root) == [] and PK.shipped(root) == ("prop",)


def test_style_problems(make_vault):
    root = good_vault(make_vault)
    (root / "core/styles/lowpoly/style.json").write_text(style_json(id="lp", keywords=[]))
    probs = PK.problems(root)
    assert "core/styles/lowpoly/style.json: id 'lp' does not match its folder 'lowpoly'" in probs
    assert "core/styles/lowpoly/style.json: keywords is empty" in probs


def test_glossary_terms_in_order(make_vault):
    root = good_vault(make_vault)
    gl = root / "packs/prop/02 Build/Glossary – Props.md"
    gl.write_text(gl.read_text() + "\n### Texel density\nx\n### Pivot\ny\n")
    assert PK.glossary_terms(root, PK.load_packs(root)["prop"]) == ["Texel density", "Pivot"]


def test_real_vault_packs_and_styles_validate():
    assert PK.problems() == []
    assert "animal" in PK.shipped()


def test_wrong_types_are_reported(make_vault):
    root = good_vault(make_vault, hubs="Start – Prop Build", bar=True, shipped="yes", build=[])
    (root / "core/styles/lowpoly/style.json").write_text(style_json(keywords="low-poly", build=[], look=3))
    probs = PK.problems(root)
    assert "packs/prop/pack.json: hubs must be a list of strings" in probs
    assert "packs/prop/pack.json: bar must be a number" in probs
    assert "packs/prop/pack.json: shipped must be true or false" in probs
    assert "core/styles/lowpoly/style.json: keywords must be a list of strings" in probs
    assert "core/styles/lowpoly/style.json: build must be an object" in probs
    assert "core/styles/lowpoly/style.json: look must be a string" in probs


def test_paths_must_stay_inside_the_vault(make_vault):
    root = good_vault(make_vault, sheetPrompt="/etc/x", tools=["../outside"])
    probs = PK.problems(root)
    assert "packs/prop/pack.json: sheetPrompt /etc/x must be a path inside the vault" in probs
    assert "packs/prop/pack.json: tools ../outside must be a path inside the vault" in probs


def test_every_kit_has_licence_and_no_upload_call_in_vault_tools():
    root = PK.ROOT
    for pid, p in PK.load_packs().items():
        for kit in p["kit"]:
            assert (root / kit).is_dir(), kit
            assert (root / "third_party/fwjelaa/LICENSE.md").is_file()
    kit_upload = re.compile(r"(?<!\w)upload(_all|_asset)?\.py")  # the kits' upload scripts, never ours
    for py in [*(root / "tools").rglob("*.py"), *(root / "_tools").rglob("*.py")]:
        if py.name == "test_packs.py":
            continue
        assert not kit_upload.search(py.read_text(encoding="utf-8")), py


def test_unknown_build_route_is_reported(make_vault):
    root = good_vault(make_vault)
    (root / "core/styles/lowpoly/style.json").write_text(style_json(build={"prop": "magic"}))
    assert any("core/styles/lowpoly/style.json: build.prop magic is not a known route" in p
               for p in PK.problems(root))


def test_ai_tool_route_is_known_and_has_no_runner(make_vault):
    root = good_vault(make_vault)
    (root / "core/styles/lowpoly/style.json").write_text(style_json(build={"prop": "ai-3d-tool", "animal": None}))
    assert PK.problems(root) == []
    assert "ai-3d-tool" in PK.ROUTES and PK.NO_RUNNER == ("ai-3d-tool",)


def test_real_styles_send_lowpoly_and_pbr_props_to_the_ai_tool():
    styles = PK.load_styles()
    assert styles["lowpoly"]["build"]["prop"] == "ai-3d-tool"
    assert styles["pbr"]["build"]["prop"] == "ai-3d-tool"
    assert styles["voxel"]["build"]["prop"] == "voxel-builder"
