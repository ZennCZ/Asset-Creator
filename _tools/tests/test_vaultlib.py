import json

import vaultlib as V
from helpers import NOTE
from vaultlib import iter_notes, parse_frontmatter, parse_tldr, read_note, words


def test_frontmatter_values_and_lists():
    meta, rest = parse_frontmatter("---\ntags: [a, b]\nsummary: One line.\n---\n# Title\n")
    assert meta == {"tags": ["a", "b"], "summary": "One line."}
    assert rest.startswith("# Title")


def test_no_frontmatter():
    assert parse_frontmatter("# Title\n") == ({}, "# Title\n")


def test_tldr_joins_callout_lines():
    body = "# T\n\n> [!tldr]\n> First line.\n>\n> Second line.\n\nText"
    assert parse_tldr(body) == "First line. Second line."


def test_iter_notes_skips_tool_folders_and_exempt_root_files(make_vault):
    root = make_vault({
        "03 Voxel Model/A.md": NOTE(),
        "tools/README.md": "x",
        "_templates/T.md": "x",
        "ROUTER.md": "x",
        "CLAUDE.md": "x",
        "Decisions.md": NOTE(stage="root"),
    })
    assert [n.rel for n in iter_notes(root)] == ["03 Voxel Model/A.md", "Decisions.md"]


def test_links_ignore_code(tmp_path):
    path = tmp_path / "A.md"
    path.write_text("See [[B|bee]] and `[[Not a link]]`\n```\n[[Nope]]\n```\n[[C#Part]]\n", encoding="utf-8")
    assert read_note(path, tmp_path).links == ["B", "C"]


def test_words_drop_stop_words_and_stem():
    assert words("The paws sliding") == ["paw", "slid"]


def test_frontmatter_block_list():
    meta, _ = parse_frontmatter("---\ntags:\n  - a\n  - \"b\"\nempty:\nsummary: S\n---\nx")
    assert meta == {"tags": ["a", "b"], "empty": "", "summary": "S"}


def test_headings_links_tldr_ignore_fences(tmp_path):
    text = ("---\nsummary: s\n---\n# Real\n```bash\n# comment\n[[In fence]]\n```\n~~~~\n# tilde\n~~~\n# still\n~~~~\n"
            "````\n```\n# nested\n```\n````\n``a `[[x]]` b`` [[Ok]]\n## After\n")
    path = tmp_path / "A.md"
    path.write_text(text, encoding="utf-8")
    note = read_note(path, tmp_path)
    assert note.headings == ["Real", "After"]
    assert note.links == ["Ok"]
    assert parse_tldr("```\n> [!tldr]\n> hidden\n```\n") == ""


def test_unclosed_fence_runs_to_end(tmp_path):
    path = tmp_path / "A.md"
    path.write_text("# A\n```\n# no\n[[X]]\n", encoding="utf-8")
    note = read_note(path, tmp_path)
    assert note.headings == ["A"] and note.links == []


def test_table_escaped_alias_pipe(tmp_path):
    path = tmp_path / "A.md"
    path.write_text("| [[a\\|b]] | [[c#h\\|d]] | ![[x.png]] | [[e|f]] |\n", encoding="utf-8")
    assert read_note(path, tmp_path).links == ["a", "c", "x.png", "e"]


def test_bom_and_crlf(tmp_path):
    path = tmp_path / "A.md"
    path.write_bytes("﻿---\r\nsummary: S\r\n---\r\n# T\r\n".encode("utf-8"))
    note = read_note(path, tmp_path)
    assert note.meta == {"summary": "S"} and note.headings == ["T"]
    assert parse_frontmatter("---\r\nk: v\r\n---\r\nbody")[0] == {"k": "v"}


def test_quotes_only_unwrapped_when_matching():
    meta, _ = parse_frontmatter("---\nsummary: Use the \"foo\"\nt: 'x'\nl: [\"a\", b\"]\n---\n")
    assert meta == {"summary": 'Use the "foo"', "t": "x", "l": ["a", 'b"']}


def test_closing_delimiter_must_be_exact():
    meta, rest = parse_frontmatter("---\nk: v\n----\nk2: w\n---foo\n---  \nbody")
    assert meta == {"k": "v", "k2": "w"}
    assert rest == "body"


def test_dot_and_env_folders_are_not_indexed(make_vault):
    from vaultlib import link_targets
    root = make_vault({
        "03 Voxel Model/A.md": NOTE(),
        ".pytest_cache/README.md": "x",
        ".venv/x.md": "x",
        "venv/y.md": "x",
        "node_modules/z.md": "x",
        "03 Voxel Model/__pycache__/w.md": "x",
    })
    assert [n.rel for n in iter_notes(root)] == ["03 Voxel Model/A.md"]
    titles, files = link_targets(root)
    assert titles == {"A"} and files == {"A.md"}


def test_disabled_pack_is_skipped(make_vault):
    root = make_vault({"packs/animal/01 A/Start – A.md": NOTE(stage="01 A"),
                       "packs/prop/01 P/Start – P.md": NOTE(stage="01 P"),
                       "work/profile.json": json.dumps({"packs": ["animal"]})})
    titles = {n.title for n in V.iter_notes(root)}
    assert "Start – A" in titles and "Start – P" not in titles


def test_no_profile_means_every_pack(make_vault):
    root = make_vault({"packs/prop/01 P/Start – P.md": NOTE(stage="01 P")})
    assert [n.title for n in V.iter_notes(root)] == ["Start – P"]


def test_all_packs_flag(make_vault):
    root = make_vault({"packs/prop/01 P/Start – P.md": NOTE(stage="01 P"),
                       "work/profile.json": json.dumps({"packs": ["animal"]})})
    assert [n.title for n in V.iter_notes(root, all_packs=True)] == ["Start – P"]


def test_broken_profile_means_every_pack(make_vault):
    root = make_vault({"packs/prop/x/N.md": NOTE(stage="x"), "work/profile.json": "{oops"})
    assert V.enabled_packs(root) is None and len(V.iter_notes(root)) == 1


def test_profile_packs_not_strings_means_every_pack(make_vault):
    root = make_vault({"packs/prop/x/N.md": NOTE(stage="x"), "work/profile.json": json.dumps({"packs": [["x"]]})})
    assert V.enabled_packs(root) is None and len(V.iter_notes(root)) == 1


def test_root_readme_is_exempt(make_vault):
    root = make_vault({"README.md": "# Repo\n", "03 Voxel Model/A.md": NOTE()})
    assert [n.title for n in V.iter_notes(root)] == ["A"]
