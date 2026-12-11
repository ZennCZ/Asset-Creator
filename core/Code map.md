---
tags: [tools, graphify, maintenance]
stage: core
summary: How to map and query the tool code with graphify instead of reading files.
updated: 2026-12-11
---
# Code map

> [!tldr]
> For maintainers of the vault's code (`tools/`, `_tools/`, `examples/`), not for making assets. graphify reads the Python, Luau, PowerShell and shell files into a graph (`graphify-out/graph.json`), locally, with no LLM and no tokens. Ask the graph who calls what, what breaks when a function changes and how two functions connect, instead of opening file after file. Notes are not in the graph: search them with `python3 _tools/find.py`. `graphify-out/` is not shipped (gitignored); rebuild it after code changes.

## Rebuild
```bash
uvx --from graphifyy graphify update . --no-cluster
uvx --from graphifyy graphify cluster-only . --no-viz --no-label
uvx --from graphifyy graphify god-nodes --top 10
```
- `update` re-extracts the code with tree-sitter (AST only). `cluster-only` groups it into communities and writes `graphify-out/GRAPH_REPORT.md`; `--no-label` keeps the names `Community N`, because naming them would call an LLM.
- `uvx` runs graphify without installing it. The package is `graphifyy` (two y), the command `graphify`.
- `.graphifyignore` (root) keeps notes (`*.md`), JSON and `_attachments/` out, so the graph holds code only. `.gitignore` applies too, so `work/` never enters it.
- After a refactor that deletes code, add `--force` to `update` (it refuses a graph with fewer nodes otherwise).
- `GRAPH_REPORT.md` names the commit it was built from; compare with `git rev-parse HEAD` to see if it is stale.

## Query
Run from the vault root (the default graph is `graphify-out/graph.json`). Prefix each with `uvx --from graphifyy`.

| Question | Command |
|---|---|
| What in the code is about X? | `graphify query "<question>" --budget 1500` |
| What is this function, who calls it, what does it call? | `graphify explain "<function>"` |
| What breaks if it changes? | `graphify affected "<function>"` (reverse traversal, depth 2) |
| How does A reach B? | `graphify path "A" "B"` |
| Where are the hubs? | `graphify god-nodes --top 10` |

Function names carry their brackets, as in `explain "make_animal()"`. A name that exists in several files (`main()`, `Part`) is ambiguous: read the `Source:` line of the result, or ask about something more specific. `query` matches words loosely, so name the function or file in the question. `path` follows call direction; add `--undirected` when it finds no path.

## What the graph showed
[Measured 2026-12-11, commit `5f18331`] 1,398 nodes, 2,585 edges, 61 communities from 83 source files; 98 % of the edges are read from the code (`EXTRACTED`), 2 % inferred.
- The biggest hubs are test helpers: `make_animal()` (34 edges, `tools/review/tests/test_review.py`), `make_vault()` (`_tools/tests/conftest.py`), `NOTE()` (`_tools/tests/helpers.py`).
- The busiest production functions: `main()` in `tools/anim/clipcheck.py`, `wave()` in `tools/anim/gait.py`, `read_note()` and `parse_frontmatter()` in `_tools/vaultlib.py`, `metrics()` in `tools/anim/motion.py`, `median_round()` in `tools/review/review_median.py`, `write_pack()` in `tools/review/make_review_pack.py`, `build()` in `tools/voxel/voxlib.py`, `load()` in `tools/common/config.py`.
- Most code lives in `tools/anim` (animation), then `_tools` (vault scripts), `tools/review`, `tools/voxel`, `tools/export` and `tools/upload`.

## Known gaps
- **Luau parse errors.** graphify's Luau grammar stopped early in 5 files, so their functions are missing or partial: `tools/roblox/InstallBiomeAnimals.luau`, `tools/roblox/kit/VoxelAnimalKit/Animator.luau`, `ClipPlayer.luau` and `init.luau` (same folder), `tools/roblox/tests/BiomeKit.test.luau`. [Unverified] The likely cause is newer Luau syntax than graphify's grammar knows, not broken files; check them with a Luau parser (stylua) before trusting a "no callers" answer about them.
- **Dynamic calls** (functions picked by name, Blender's `bpy.ops`, scripts run as subprocesses) leave no edge. `affected` can miss those callers; `grep` for the name as well.

## Not used: the semantic pass
graphify can also read notes, papers and images with an LLM (`/graphify` in an AI assistant, or with an API key set). That pass costs tokens and is not used here: the notes already have frontmatter, a tl;dr and `ROUTER.md`, and `_tools/find.py` searches them.

## Checklist
- [ ] `graphify-out/` is in `.gitignore` and was not committed
- [ ] After a code change: `update`, then `cluster-only`
- [ ] Before changing a shared function: `graphify affected "<function>"`
