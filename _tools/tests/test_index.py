import index
import vaultlib as V
from helpers import NOTE


def test_router_lists_notes_by_stage_and_tag(make_vault):
    root = make_vault({
        "03 Voxel Model/Start – Voxel Model.md": NOTE(summary="Build the model."),
        "05 Animation/Clips.md": NOTE(stage="05 Animation", summary="Six clips.", tags="[animation, clips]"),
    })
    assert index.main([], root) == 0
    router = (root / "ROUTER.md").read_text(encoding="utf-8")
    assert "### 03 Voxel Model\n- [[Start – Voxel Model]]: Build the model." in router
    assert "- **clips**: [[Clips]]" in router


def test_check_clean_vault(make_vault, capsys):
    root = make_vault({
        "000 Start Here.md": NOTE(stage="root", body="[[A]] [[CREDITS]]"),
        "CREDITS.md": "credits",
        "03 Voxel Model/A.md": NOTE(body="![[pic.png]]"),
        "_attachments/pic.png": b"png",
    })
    assert index.main(["--check"], root) == 0
    assert "0 problem(s)" in capsys.readouterr().out


def test_check_reports_every_problem(make_vault):
    root = make_vault({
        "000 Start Here.md": NOTE(stage="root", body="[[A]] [[B]] [[C]] [[Missing]]"),
        "03 Voxel Model/A.md": "---\nstage: 03 Voxel Model\n---\n# A\nno tldr\n",
        "03 Voxel Model/B.md": NOTE(body="\n".join(["line"] * 260)),
        "03 Voxel Model/C.md": NOTE(extra="status: stub\n"),
        "03 Voxel Model/Lonely.md": NOTE(),
        "work/journal/2026-12-01 – x.md": NOTE(stage="90 Journal"),
        "99 Archive/Old.md": NOTE(stage="99 Archive"),
    })
    problems = index.check(index.V.iter_notes(root), root)
    assert "03 Voxel Model/A.md: missing > [!tldr]" in problems
    assert "03 Voxel Model/A.md: missing frontmatter 'summary'" in problems
    assert any(p.startswith("03 Voxel Model/B.md: ") and "split it" in p for p in problems)
    assert "03 Voxel Model/C.md: stub, write the content" in problems
    assert "000 Start Here.md: broken link [[Missing]]" in problems
    assert any(p.startswith("03 Voxel Model/Lonely.md: orphan") for p in problems)
    assert not any(p.startswith(("work/journal", "99 Archive")) for p in problems)


def test_check_exit_code_1_on_problem(make_vault):
    root = make_vault({"03 Voxel Model/Lonely.md": NOTE()})
    assert index.main(["--check"], root) == 1


def test_dotted_and_case_insensitive_links(make_vault):
    root = make_vault({
        "000 Start Here.md": NOTE(stage="root", body="[[Rojo 7.7]] [[Dr. Who]] [[my note]] [[Rojo 7.7.md]] [[pic.PNG]]"),
        "03 Voxel Model/Rojo 7.7.md": NOTE(),
        "03 Voxel Model/Dr. Who.md": NOTE(),
        "03 Voxel Model/My Note.md": NOTE(),
        "_attachments/pic.png": b"png",
    })
    assert index.check(index.V.iter_notes(root), root) == []


def test_note_title_wins_over_file_name_for_inbound(make_vault):
    root = make_vault({
        "000 Start Here.md": NOTE(stage="root", body="[[Item.md]]"),
        "03 Voxel Model/Item.md": NOTE(),
    })
    assert index.check(index.V.iter_notes(root), root) == []


def test_router_idempotent_and_not_indexed(make_vault):
    root = make_vault({"03 Voxel Model/A.md": NOTE()})
    index.main([], root)
    first = (root / "ROUTER.md").read_bytes()
    index.main([], root)
    assert (root / "ROUTER.md").read_bytes() == first
    assert b"\r" not in first and b"[[ROUTER]]" not in first


def test_work_journal_is_not_an_orphan(make_vault):
    import index as I
    root = make_vault({"work/journal/2026-12-11 – x.md": NOTE(stage="90 Journal")})
    assert not [p for p in I.check(V.iter_notes(root), root) if "orphan" in p]


def test_router_skips_disabled_pack_but_check_sees_it(make_vault, capsys):
    import json
    root = make_vault({"packs/animal/01 A/Start – A.md": NOTE(stage="01 A", summary="Animal hub."),
                       "packs/prop/01 P/Start – P.md": NOTE(stage="01 P", summary="Prop hub.", body="[[Nowhere]]"),
                       "work/profile.json": json.dumps({"packs": ["animal"]})})
    assert index.main([], root=root) == 0
    router = (root / "ROUTER.md").read_text(encoding="utf-8")
    assert "Start – A" in router and "Start – P" not in router
    capsys.readouterr()
    assert index.main(["--check"], root=root) == 1
    assert "packs/prop/01 P/Start – P.md: broken link [[Nowhere]]" in capsys.readouterr().out


def test_check_reports_pack_problems(make_vault, capsys):
    root = make_vault({"packs/prop/pack.json": "{oops"})
    assert index.main(["--check"], root=root) == 1
    assert "packs/prop/pack.json: not valid JSON" in capsys.readouterr().out


def test_check_before_init_gives_one_hint_for_starter_links(make_vault):
    root = make_vault({
        "000 Start Here.md": NOTE(stage="root", body="[[Decisions]] [[My Lessons]] [[Decisions]] [[Missing]]"),
        "_templates/work/Decisions.md": "# Decisions\n",
        "_templates/work/My Lessons.md": "# My Lessons\n",
    })
    problems = index.check(index.V.iter_notes(root), root)
    assert "000 Start Here.md: broken link [[Missing]]" in problems
    assert not any("[[Decisions]]" in p or "[[My Lessons]]" in p for p in problems)
    hint = [p for p in problems if p.startswith("work/: ")]
    assert hint == ["work/: no starter notes yet (3 links to Decisions, My Lessons): "
                    "run python3 _tools/vault_profile.py --init"]
