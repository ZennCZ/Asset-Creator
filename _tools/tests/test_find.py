import find
from helpers import NOTE


def _vault(make_vault):
    return make_vault({
        "05 Animation/Foot Slip.md": NOTE(stage="05 Animation", summary="Paws sliding in Walk and Run.",
                                          tldr="Use the NOMINAL ground speed.", tags="[animation, slip]"),
        "03 Voxel Model/Atlas Pages.md": NOTE(summary="Why an atlas gets 4 pages.", tldr="Lower pixelsPerCell."),
    })


def test_search_ranks_by_title_tags_summary_tldr(make_vault):
    root = _vault(make_vault)
    hits = find.search(find.V.iter_notes(root), "paws slide in walk")
    assert [n.title for _, n in hits] == ["Foot Slip"]


def test_main_prints_tldr_only(make_vault, capsys):
    root = _vault(make_vault)
    assert find.main(["atlas", "pages"], root) == 0
    out = capsys.readouterr().out
    assert "1. Atlas Pages  (03 Voxel Model/Atlas Pages.md)" in out
    assert "Lower pixelsPerCell." in out


def test_read_one_section(make_vault, capsys):
    body = "## Common mistakes\n- Stretching clips in time.\n\n## Checklist\n- [ ] CLEAN"
    root = make_vault({"05 Animation/Start – Animation.md": NOTE(stage="05 Animation", body=body)})
    assert find.main(["--read", "Start – Animation", "common mistakes"], root) == 0
    out = capsys.readouterr().out
    assert "Stretching clips in time." in out
    assert "Checklist" not in out


def test_sections_lists_headings(make_vault, capsys):
    root = make_vault({"05 Animation/Start – Animation.md": NOTE(stage="05 Animation", body="## Inputs\n## Commands")})
    assert find.main(["--sections", "start animation"], root) == 0
    out = capsys.readouterr().out
    assert "- Inputs" in out and "- Commands" in out


def test_no_match_exit_1(make_vault):
    root = make_vault({"03 Voxel Model/A.md": NOTE()})
    assert find.main(["zebra"], root) == 1


def test_fence_comment_is_not_a_heading(make_vault, capsys):
    body = "## Steps\n```bash\n# comment\nrun it\n```\nafter\n## Next\nz"
    root = make_vault({"05 Animation/A.md": NOTE(stage="05 Animation", body=body)})
    assert find.main(["--read", "A", "steps"], root) == 0
    out = capsys.readouterr().out
    assert "run it" in out and "after" in out and "Next" not in out
    assert find.main(["--sections", "A"], root) == 0
    assert "- comment" not in capsys.readouterr().out


def test_unknown_heading_and_note_exit_1(make_vault):
    root = make_vault({"05 Animation/A.md": NOTE(stage="05 Animation", body="## Inputs")})
    assert find.main(["--read", "A", "zebra"], root) == 1
    assert find.main(["--sections", "zebra"], root) == 1
    assert find.main(["--read", "zebra", "inputs"], root) == 1


def test_hub_outranks_keyword_note(make_vault):
    root = make_vault({
        "04 Roblox/Start – Roblox.md": NOTE(stage="04 Roblox", tags="[hub]",
                                            summary="Uploading Restricted assets and installing into Roblox Studio."),
        "04 Roblox/Roblox Upload Notes.md": NOTE(stage="04 Roblox", summary="Misc notes."),
    })
    hits = find.search(find.V.iter_notes(root), "upload restricted roblox")
    assert hits[0][1].title == "Start – Roblox"


def test_n_clamped(make_vault, capsys):
    root = make_vault({"03 Voxel Model/Atlas.md": NOTE()})
    assert find.main(["atlas", "-n", "0"], root) == 0
