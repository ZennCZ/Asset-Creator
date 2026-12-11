#!/usr/bin/env python3
"""Driver (system python3): engine export of a biome pack's animals for the zip (not the Creator Store model).

    python3 tools/export/biome_engine_export.py <Biome> [--only <Id>,<Id>] [--jobs 3]

1. exports/<Biome>/textures/<Id>/: <Id>_Base / _Golden / _Crystal / _Tint / _Spectral (+ _p<k> per atlas page) and
   <Id>_Icon (+ _Icon_Golden / _Icon_Crystal / _Icon_Spectral); the masks atlas_keep / atlas_skin are never copied.
   Face expressions (rig.json "expressions"): <Id>_Face_<Name> (+ _Golden / _Crystal / _Spectral) per non-default
   expression, the swap textures of the Face page (its own page <Id>_Base_p<k> is the default face); never face masks.
   Clip markers "Face" become the actions' pose markers "Face:<Name>" like every other marker.
2. One headless Blender per animal: blender_biome_pack.py -> exports/<Biome>/models/{fbx,glb,blend}/, models/obj/<Id>/.
3. blender_verify.py on every FBX, GLB and OBJ -> biomes/<Biome>/verify_report.json, then
   blender_biome_pages.py (one texture per atlas page, every face on its part's page) -> .../pages_report.json.
4. Privacy scan (no local folder inside a shipped file), biomes/<Biome>/engine_stats.json.
With --only, the reports and engine_stats.json keep the entries of the other animals (re-run ones are replaced).
Exit 1 when a texture is missing, Blender fails, verify finds a problem or the privacy scan has a hit.
"""
import argparse
import concurrent.futures as cf
import importlib.util
import json
import os
import shutil
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "..", "anim"))
sys.path.insert(0, os.path.join(HERE, "..", "common"))
sys.dont_write_bytecode = True
import anim_port as AP  # noqa: E402
import config as CFG  # noqa: E402
from pngclean import clean_png  # noqa: E402

BLENDER = CFG.blender()

BIOMES = os.path.normpath(os.path.join(HERE, "..", "..", "exports"))
DATA = os.path.normpath(os.path.join(HERE, "..", "..", "biomes"))
SCRATCH = str(CFG.scratch("biome_export"))
VARIANTS = ("Golden", "Crystal", "Tint", "Spectral")


def page_file(base, page):
    return f"{base}.png" if page == 1 else f"{base}_p{page}.png"


def pages_of(ident):
    rig = json.load(open(os.path.join(AP.ANIMALS, ident, "rig.json"), encoding="utf-8"))
    return len(rig.get("atlases") or [None])


def face_pairs(ident):
    """(source file, texture suffix) of the face expression textures (rig.json "expressions"); [] without them"""
    rig = json.load(open(os.path.join(AP.ANIMALS, ident, "rig.json"), encoding="utf-8"))
    e = rig.get("expressions")
    if not e:
        return []
    pairs = []
    for name in e["names"]:
        if name != e["default"]:
            pairs.append((f"face_{name}.png", f"Face_{name}"))
            pairs += [(f"face_{name}_{v}.png", f"Face_{name}_{v}") for v in ("Golden", "Crystal", "Spectral")]
    return pairs


def copy_textures(biome, ident):
    src = os.path.join(AP.ANIMALS, ident)
    dst = os.path.join(BIOMES, biome, "textures", ident)
    if os.path.isdir(dst):
        shutil.rmtree(dst)  # no stale pages of an earlier build
    os.makedirs(dst, exist_ok=True)
    pairs = []
    for page in range(1, pages_of(ident) + 1):
        suffix = "" if page == 1 else f"_p{page}"
        pairs.append((page_file("atlas", page), f"Base{suffix}"))
        pairs += [(page_file(f"atlas_{v}", page), f"{v}{suffix}") for v in VARIANTS]
    pairs += face_pairs(ident)
    pairs += [("icon.png", "Icon")] + [(f"icon_{v}.png", f"Icon_{v}") for v in ("Golden", "Crystal", "Spectral")]
    missing = []
    for name, suffix in pairs:
        s = os.path.join(src, name)
        if os.path.exists(s):
            clean_png(s, os.path.join(dst, f"{ident}_{suffix}.png"))
        else:
            missing.append(name)
    return missing


def nominal(ident):
    sys.path.insert(0, os.path.join(AP.PROJECT, "tools", "anim"))
    spec = importlib.util.spec_from_file_location(f"anims_{ident}", os.path.join(AP.ANIMALS, ident, "anims.py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return float(mod.NOMINAL["Walk"]), float(mod.NOMINAL["Run"])


def run_one(biome, ident, formats):
    os.makedirs(os.path.join(SCRATCH, "logs"), exist_ok=True)
    stats = os.path.join(SCRATCH, f"{ident}.json")
    if os.path.exists(stats):
        os.remove(stats)
    odir = os.path.join(BIOMES, biome, "models", "obj", ident)
    if "obj" in formats.split(",") and os.path.isdir(odir):
        shutil.rmtree(odir)  # no stale page textures next to the OBJ
    walk, run = nominal(ident)
    cmd = [BLENDER, "-b", "--factory-startup", "-P", os.path.join(HERE, "blender_biome_pack.py"), "--", ident, stats,
           "--biome", biome, "--nominal", f"{walk:.4f},{run:.4f}", "--formats", formats]
    proc = subprocess.run(cmd, capture_output=True, text=True)
    with open(os.path.join(SCRATCH, "logs", f"{ident}.log"), "w", encoding="utf-8") as f:
        f.write(proc.stdout + "\n" + proc.stderr)
    ok = f"PACK_OK {ident}" in proc.stdout
    return ident, ok, (json.load(open(stats, encoding="utf-8")) if ok else None)


def shipped_files(biome, ids):
    models = os.path.join(BIOMES, biome, "models")
    files = [os.path.join(models, fmt, f"{i}.{fmt}") for i in ids for fmt in ("fbx", "glb")]
    files += [os.path.join(models, "obj", i, f"{i}.obj") for i in ids]
    return [f for f in files if os.path.exists(f)]


def run_check(script, report, files):
    """One Blender check over the given files; the per-file results (or one failure entry per file)."""
    if os.path.exists(report):
        os.remove(report)
    proc = subprocess.run([BLENDER, "-b", "--factory-startup", "-P", os.path.join(HERE, script), "--", report]
                          + files, capture_output=True, text=True)
    if not os.path.exists(report):
        tail = (proc.stdout + proc.stderr)[-400:]
        return [{"file": f, "ok": False, "problems": [f"{script} wrote no report: {tail}"]} for f in files]
    return json.load(open(report, encoding="utf-8"))


def merge_reports(path, fresh, ids):
    """Report file of the biome: entries of re-run animals replaced, the others kept."""
    rel = lambda p: os.path.relpath(p, BIOMES) if os.path.isabs(p) else p  # noqa: E731
    for r in fresh:
        r["file"] = rel(r["file"])
    old = json.load(open(path, encoding="utf-8")) if os.path.exists(path) else []
    stem = lambda r: os.path.splitext(os.path.basename(r["file"]))[0]  # noqa: E731
    keep = [r for r in old if stem(r) not in ids]
    with open(path, "w", encoding="utf-8") as f:
        json.dump(keep + fresh, f, indent=1)


def file_bytes(biome, st):
    pack = os.path.join(BIOMES, biome)
    out = {}
    for v in st["variants"]:
        for fmt, rel in v["files"].items():
            p = os.path.join(pack, rel)
            if fmt == "obj":
                odir = os.path.dirname(p)
                out["obj"] = sum(os.path.getsize(os.path.join(odir, x)) for x in os.listdir(odir))
            elif os.path.exists(p):
                out[fmt] = os.path.getsize(p)
    tdir = os.path.join(pack, "textures", st["id"])
    out["textures"] = sum(os.path.getsize(os.path.join(tdir, x)) for x in os.listdir(tdir))
    return out


def privacy_scan(biome):
    """No local folder may end up in a shipped file (for one biome pack)."""
    home = os.path.expanduser("~").encode()
    needles = [home, b"/Users/", b"\\Users\\", b"/home/", b"C:\\Users\\", b"claude-501"]
    hits = []
    pack = os.path.join(BIOMES, biome)
    for root in (os.path.join(pack, "models"), os.path.join(pack, "textures")):
        for dp, _, fs in os.walk(root):
            for name in fs:
                p = os.path.join(dp, name)
                data = open(p, "rb").read()
                if data[:4] == b"\x28\xb5\x2f\xfd":  # zstd (compressed .blend)
                    data = subprocess.run(["zstd", "-dc", p], capture_output=True).stdout
                for n in needles:
                    if n in data:
                        hits.append((os.path.relpath(p, pack), n.decode(errors="replace")))
                        break
    return hits


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("biome")
    ap.add_argument("--only", default="")
    ap.add_argument("--jobs", type=int, default=3)
    ap.add_argument("--formats", default="fbx,glb,obj,blend")
    args = ap.parse_args()
    data = json.load(open(os.path.join(DATA, args.biome, "animals.json"), encoding="utf-8"))
    known = [a["id"] for a in data["animals"]]
    only = [i for i in args.only.split(",") if i]
    unknown = [i for i in only if i not in known]
    if unknown:
        sys.exit(f"not in animals.json: {unknown}")
    ids = [i for i in known if not only or i in only]
    bad = []
    for ident in ids:
        missing = copy_textures(args.biome, ident)
        if missing:
            bad.append((ident, "missing " + ", ".join(missing)))
    print("textures", "ok" if not bad else bad, flush=True)
    stats = []
    with cf.ThreadPoolExecutor(max_workers=args.jobs) as pool:
        for ident, ok, st in pool.map(lambda i: run_one(args.biome, i, args.formats), ids):
            print(ident, "PACK_OK" if ok else f"FAILED (log {SCRATCH}/logs/{ident}.log)", flush=True)
            if ok:
                st["bytes"] = file_bytes(args.biome, st)
                stats.append(st)
            else:
                bad.append((ident, "blender"))
    done = [s["id"] for s in stats]
    files = shipped_files(args.biome, done)
    build = os.path.join(DATA, args.biome)
    problems = []
    for script, name in (("blender_verify.py", "verify_report.json"), ("blender_biome_pages.py", "pages_report.json")):
        fresh = run_check(script, os.path.join(SCRATCH, name), files) if files else []
        problems += [(script, r) for r in fresh if not r.get("ok")]
        merge_reports(os.path.join(build, name), fresh, done)
    bad += [(os.path.basename(r["file"]), f"{s}: " + "; ".join(r["problems"])) for s, r in problems]
    hits = privacy_scan(args.biome)
    bad += hits
    out = os.path.join(build, "engine_stats.json")
    old = json.load(open(out, encoding="utf-8"))["models"] if os.path.exists(out) else []
    models = [m for m in old if m["id"] not in done and m["id"] in known] + stats
    models.sort(key=lambda m: known.index(m["id"]))
    with open(out, "w", encoding="utf-8") as f:
        json.dump({"biome": args.biome, "fps": AP.FPS, "clips": list(AP.CLIP_ORDER), "models": models}, f, indent=1)
    print("verify", "ok" if not problems else f"{len(problems)} problem(s)", "| privacy", "ok" if not hits else hits)
    print("FAILED", bad if bad else "none")
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
