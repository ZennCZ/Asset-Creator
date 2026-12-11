#!/usr/bin/env python3
"""One-line Studio MCP execute_luau code for InstallBiomeAnimals (build tool, not shipped).

    python3 tools/roblox/biome_snippet.py <check|images|install> <Biome> <Id>

Options go in a 4th Luau argument, added by hand: ("images", ..., { limit = 4, offset = 0 }) or { keys = {...} },
("install", ..., { force = true }) to replace a model that has AnimSaves (see InstallBiomeAnimals.luau).
Prints the call (pass it as `code` to execute_luau with datamodel_type "Edit") and also writes it to
$TMPDIR/biome_<mode>_<Id>.luau. Needs Rojo connected to the vault (default.project.json): it syncs tools/roblox/InstallBiomeAnimals.luau to ServerStorage.BiomePackTools.InstallBiomeAnimals
and biomes to ServerStorage.BiomePackTools.Bundles (one ModuleScript per <Biome>/<Id>.json).
"""
import os
import re
import sys
import tempfile
from pathlib import Path

MODES = ("check", "images", "install")
NAME = re.compile(r"^[A-Za-z][A-Za-z0-9_]*$")


def main():
    if len(sys.argv) != 4:
        sys.exit(__doc__)
    mode, biome, ident = sys.argv[1:4]
    if mode not in MODES:
        sys.exit("mode must be " + ", ".join(MODES))
    if not (NAME.match(biome) and NAME.match(ident)):
        sys.exit("Biome and Id must be plain names like <Biome> <AnimalId>")
    code = ('return require(game.ServerStorage.BiomePackTools.InstallBiomeAnimals:Clone())'
            f'("{mode}", "{biome}", "{ident}")')
    out = Path(os.environ.get("TMPDIR", tempfile.gettempdir())) / f"biome_{mode}_{ident}.luau"
    out.write_text(code + "\n", encoding="utf-8")
    print(code)


if __name__ == "__main__":
    main()
