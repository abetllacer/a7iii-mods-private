#!/usr/bin/env python3
"""Make a PRIVATE share of the final pack v5 with its full sources (folder + zip), scrubbed of personal paths.

Owner 2026-12-23: "can u make a private build with sources. i will be sharing it to my colleague. complete build."

Layout of the share (default: <repo>/../private_share/<NAME>/ and <NAME>.zip next to it):
  README_FIRST.md   what it is, how to load the pack, how to rebuild, licences
  pack/             experimental/final_update_v5 + pmca/ + LICENSES/: ready to load (python run_a7m3_ram_test.py --run)
  source/           every tracked file of this repo at HEAD (git archive, no git history), personal paths rewritten
  SHA256SUMS        every file of the share

What is never in it: git history (author e-mail), Sony firmware or firmware dumps, camera logs, clips, the local
virtualenvs, the upstream checkouts. Personal absolute paths in the Python build/test scripts become settings
(environment variables with a default under ~); in text files the home folder becomes "~". The script stops if any
trace of the home folder, user name, e-mail or agent scratch folder is left.
"""
import hashlib
import os
import pathlib
import re
import shutil
import subprocess
import sys
import tarfile
import io
import zipfile

ROOT = pathlib.Path(__file__).resolve().parents[2]
HOME = str(pathlib.Path.home())
USER = pathlib.Path.home().name
NAME = "A7III-MODS-v5-private-20261223c"
PACK = "experimental/final_update_v5"
PACK_TAR_SHA = "03abe2cbae3dd8e9b42f07ebbee8a16cd2c7261ccb65d3e59472d71e2d5a956b"
PACK_JIT_SHA = "97950f59e0c17d021b99cce8b795a115cf3bf855b044dfad254ad3963def292e"
SCRATCH_RE = re.compile(r"/private/tmp/claude-\d+/[^\s\"'`)]*")
BRAIN = f"{HOME}/.gemini/antigravity/brain/9ae097a2-c108-466b-8b59-cff87720e01c"


def env_expr(var, default):
    return f'__import__("os").path.expanduser(__import__("os").environ.get("{var}", "{default}"))'


# Exact rewrites first (Python sources), then prefix rewrites.
CODE_EXACT = [
    (f'"{HOME}/Movies/Sony-A7III-10bit-Research/research/tools/re_venv/bin/python"',
     '__import__("os").environ.get("A7M3_RE_PYTHON", __import__("sys").executable)'),
    (f'"{BRAIN}/"\n    "scratch/recipe-lab-sony-pmca/src/com/voxivoid/recipelab/Recipes.java"',
     env_expr("RECIPE_LAB_SRC", "~/recipe-lab-sony-pmca") + ' + "/src/com/voxivoid/recipelab/Recipes.java"'),
]
# Paths the scripts derive from the repo's own location (the repo normally sits inside the research folder).
CODE_RELATIVE = [
    ('ROOT.parent / "emulator"', '__import__("pathlib").Path(' + env_expr("A7M3_WORK", "~/A7M3_WORK") + ') / "emulator"'),
    ('HERE.parents[2] / "research/', 'HERE.parents[1] / "research/'),   # kit files shipped in source/research/
]
# Research kit sources (ours, not firmware) that two table generators read; shipped under source/research/.
RESEARCH_FILES = [
    "research/tenbit/hd_60p_c16_fev7h_422_200m/m3c16_fev7h_base.c",
    "research/tenbit/hd_6k_native_v3_test/m3pipe1_422.c",
]
CODE_PREFIX = [
    (f'"{HOME}/Movies/Sony-A7III-10bit-Research', "A7M3_WORK", "~/A7M3_WORK"),
    (f'"{BRAIN}/scratch/bionz-x-research', "A7M3_BIONZ", "~/bionz-x-research"),
    (f'"{HOME}/.gemini/antigravity/scratch/ZVE10-Plugin', "A7M3_ZVE10", "~/ZVE10-Plugin"),
]


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def scrub_text(s):
    s = SCRATCH_RE.sub("<agent-scratch>", s)
    return s.replace(HOME + "/", "~/").replace(HOME, "~")


def scrub_py(s):
    for a, b in CODE_EXACT:
        s = s.replace(a, b)
    for a, b in CODE_RELATIVE:
        s = s.replace(a, b)
    for lit, var, default in CODE_PREFIX:
        s = s.replace(lit, env_expr(var, default) + ' + "')
    if HOME in s:
        raise SystemExit("unmapped home path left in a Python file: " +
                         ", ".join(sorted(set(re.findall(re.escape(HOME) + r"[^\"'\s]*", s)))))
    return scrub_text(s)


def _git_email():
    r = subprocess.run(["git", "-C", str(ROOT), "config", "user.email"], capture_output=True, text=True)
    return r.stdout.strip().lower()


EMAIL = _git_email()
TRACES = [w.encode() for w in (HOME.lower(), USER.lower(), EMAIL, EMAIL.split("@")[0], f"claude-{os.getuid()}") if w]


def leaks(data):
    low = data.lower()
    return [w.decode() for w in TRACES if w in low]


def main():
    out_root = pathlib.Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else ROOT.parent / "private_share"
    out = out_root / NAME
    if out.exists() or (out_root / f"{NAME}.zip").exists():
        raise SystemExit(f"{out} or its zip already exists: move it away first")
    head = subprocess.run(["git", "-C", str(ROOT), "rev-parse", "--short", "HEAD"], check=True,
                          capture_output=True, text=True).stdout.strip()
    dirty = subprocess.run(["git", "-C", str(ROOT), "status", "--porcelain", "--", PACK], check=True,
                           capture_output=True, text=True).stdout.strip()
    if dirty:
        raise SystemExit(f"{PACK} has uncommitted changes: commit first")

    # source/: tracked files at HEAD, no history
    tar = subprocess.run(["git", "-C", str(ROOT), "archive", "--format=tar", "HEAD"], check=True,
                         capture_output=True).stdout
    src = out / "source"
    src.mkdir(parents=True)
    with tarfile.open(fileobj=io.BytesIO(tar)) as t:
        t.extractall(src, filter="data")
    for rf in RESEARCH_FILES:
        dst = src / rf
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(ROOT.parent / rf, dst)
    rewritten = []
    for p in sorted(src.rglob("*")):
        if not p.is_file():
            continue
        b = p.read_bytes()
        try:
            s = b.decode("utf-8")
        except UnicodeDecodeError:
            s = None
        if s is not None and "\x00" not in s:
            n = scrub_py(s) if p.suffix == ".py" else scrub_text(s)
            if n != s:
                p.write_text(n, encoding="utf-8")
                rewritten.append(str(p.relative_to(src)))
            if p.suffix == ".py":
                compile(p.read_text(encoding="utf-8"), str(p), "exec")   # syntax check, writes nothing
    # pack/: the final pack + the USB transport + licences, self-contained
    pk = out / "pack"
    shutil.copytree(src / PACK, pk)
    shutil.copytree(src / "pmca", pk / "pmca")
    shutil.copytree(src / "LICENSES", pk / "LICENSES")
    for lic in ("LICENSE-UPSTREAM-bionz-x-research.txt", "LICENSE-UPSTREAM-prism-mods.txt"):
        shutil.copy2(src / "src" / "opengate_7m3" / lic, pk / "LICENSES" / lic)
    if sha(pk / "MLV2.TAR") != PACK_TAR_SHA or sha(pk / "libJit.so") != PACK_JIT_SHA:
        raise SystemExit("pack hashes are not the v5 ones")
    for line in (pk / "SHA256SUMS").read_text().splitlines():
        h, f = line.split(None, 1)
        if sha(pk / f.strip().lstrip("*")) != h:
            raise SystemExit(f"pack SHA256SUMS mismatch: {f}")

    (out / "README_FIRST.md").write_text(README.format(head=head, tar=PACK_TAR_SHA, jit=PACK_JIT_SHA), encoding="utf-8")

    bad = []
    for p in sorted(out.rglob("*")):
        if p.is_file():
            if p.name in (".DS_Store",) or "__pycache__" in p.parts:
                p.unlink()
                continue
            f = leaks(p.read_bytes())
            if f:
                bad.append((str(p.relative_to(out)), f))
    if bad:
        raise SystemExit("personal traces left: " + repr(bad[:20]))

    files = sorted(p for p in out.rglob("*") if p.is_file())
    (out / "SHA256SUMS").write_text("".join(f"{sha(p)}  {p.relative_to(out)}\n" for p in files), encoding="utf-8")
    files.append(out / "SHA256SUMS")
    zp = out_root / f"{NAME}.zip"
    with zipfile.ZipFile(zp, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        for p in sorted(files):
            z.write(p, f"{NAME}/{p.relative_to(out)}")
    print(f"commit {head}: {len(files)} files, {len(rewritten)} rewritten for personal paths")
    print(f"folder {out}")
    print(f"zip    {zp}  {zp.stat().st_size} B  sha256={sha(zp)}")


README = """# A7 III MODS — final build v5 (2026-12-23c), private share with sources

**Private: for you only. Please don't upload it, post it or pass it on.**

Sony **ILCE-7M3 (A7 III), firmware 4.04 only.** Everything runs in RAM: nothing is written to the camera's flash or
settings, and a **Full Cold Reset** (battery out) always brings the camera back to stock. Use at your own risk.

| What | Where |
|---|---|
| Ready-to-load pack (12 mods) | `pack/` — user guide `pack/README.md`, full test checklist `pack/CAMERA_TEST.md` |
| All sources, build and test tools, research notes | `source/` (snapshot of commit `{head}`, no git history) |
| Checksums of every file | `SHA256SUMS` |

`pack/MLV2.TAR` sha256 `{tar}`
`pack/libJit.so` sha256 `{jit}`

## 1. Load the pack (macOS)

1. Python 3.11+ and a virtualenv with the USB packages:
   ```bash
   cd pack
   python3 -m venv .venv
   .venv/bin/pip install -r ../source/requirements.txt
   ```
2. Camera: firmware 4.04, NTSC, USB Connection = **Mass Storage**, a charged battery. Do a **Full Cold Reset**
   first (see `pack/README.md`).
3. Plug in USB and run, from `pack/`:
   ```bash
   sudo .venv/bin/python run_a7m3_ram_test.py --run
   ```
   Type `YES` when asked. The first lines must show `MLV2.TAR: 409600 B  sha256=03abe2cb…`.
4. Unplug USB, **press MENU once and close it** (the mods start at the first MENU opening). The **MODS** tab is in
   the menu.
5. Logs, if something goes wrong: `sudo .venv/bin/python run_a7m3_ram_test.py --fetch-logs` (they go to
   `pack/camera_logs/`).

`pmca/` (the USB transport) sits next to the launcher, so no `--pmca-dir` is needed.

## 2. What's in it

`pack/README.md` has the full list and how to use each mod: Pro 422 Advanced (H.264 4:2:2 10-bit), Cinema HUD,
Face Track 120p, Film Sims 3D, Recipe Lab, Arri Curves (ARRI Classic / S-Cinetone), Full Touch Menu, 6K 24p/30p,
Mods Tab Look, **Open Gate 3:2** (4K 24p and HD 24/30/60/120p, desqueezed LCD, 3:2 file tag), False Color, Fn Tiles.

## 3. Rebuild from source (optional)

Each mod lives in `source/src/<mod>/` with its `build_*.py` and an emulator test (`test_*_unicorn.py`, Unicorn).
The pack is assembled by `source/tools/cinema/build_ogrowtest_pack.py --final5` (from the v4 pack in
`source/experimental/final_update_v4/`, which itself chains back through the earlier packs kept in
`source/experimental/`).

What you need, and that is **not** included:
- **Python packages:** `ziglang==0.17.1` (compiler and linker), `pyelftools==0.33`, `unicorn==2.1.4`,
  `capstone==5.0.9`.
- **Sony firmware 4.04, unpacked** (proprietary: extract it yourself from Sony's updater). The scripts expect
  `emulator/a7m3_inputs/av-cam.bin` and `emulator/a7m3_extracted_404/usr/lib/` under `$A7M3_WORK`.
- **Upstream repositories** (public, clone them yourself):
  - `ivica00/bionz-x-research` (now `AlphaPrism-dev/prism-research`): the MLV2 mod linker script and layout.
    Point `A7M3_BIONZ` at it.
  - `nolan2628/ZVE10-Plugin` (Film Sims 3D looks): `A7M3_ZVE10`.
  - `voxivoid/recipe-lab-sony-pmca` (Recipe Lab recipes): `RECIPE_LAB_SRC`.
  - Open Gate's table generator and tests also use `AlexAzarcoya97/bionz-x-research` (`OG_UPSTREAM_BIONZ`), the
    `ArcaneLantern/a7iii-open-gate-test` K2 header (`OG_KIT_HEADER`), unpacked firmware partitions (`A7M3_FW_DEV`)
    and the prism mods folder (`PRISM_MODS_DIR`); see `source/src/opengate_7m3/test_opengate_7m3_unicorn.py`.

Settings (environment variables) the scripts read; the defaults are in brackets:
- `A7M3_RE_PYTHON` [the Python running the script]: the Python with the packages above.
- `A7M3_WORK` [`~/A7M3_WORK`]: your work folder (firmware inputs under `emulator/`, camera dumps under
  `experiments/` for a few tests).
- The two research kit files the Pro 422 and 6K table generators read are included in `source/research/`.
- `A7M3_BIONZ` [`~/bionz-x-research`], `A7M3_ZVE10` [`~/ZVE10-Plugin`], `RECIPE_LAB_SRC` [`~/recipe-lab-sony-pmca`].

Each build script prints the module's sha256: compare it with `pack/manifest.json`.
A few tests read private camera RAM dumps that aren't shared; those tests skip or fail without them.

## 4. Credits and licences

See the "Credits & Licensing" table in `source/README.md` and the texts in `pack/LICENSES/`:
- MLV2 loader core, MODS tab, launcher, guard, Arri Curves, Full Touch Menu, Mods Tab Look, the SMOD v2 toolchain:
  ivica00 / AlphaPrism-dev prism-research contributors (MIT).
- Recipe Lab: voxivoid, recipe-lab-sony-pmca (GPL-3.0). Film Sims 3D: nolan2628, ZVE10-Plugin (GPL-3.0). Their
  sources are in `source/src/recipe_lab/` and `source/src/film_sims_3d/`.
- Sony USB transport (`pmca/`): ma1co, Sony-PMCA-RE (MIT).
- Open Gate builds on AlphaPrism / bionz-x-research Open Gate research (licences next to its source).
- Pro 422 Advanced, Cinema HUD, Face Track 120p, 6K 24p/30p, False Color, Fn Tiles, the Open Gate A7 III port and
  integration: abetllacer and contributors.

Not affiliated with Sony. "Sony", "S-Cinetone", "ARRI" and "Atomos" are trademarks of their owners.
"""

if __name__ == "__main__":
    main()
