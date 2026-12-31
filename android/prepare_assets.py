"""Verify and package the private FX3 Final v8 bundle for Android."""
import argparse, ast, hashlib, io, json, pathlib, shutil, tarfile

PACK_DIR = (pathlib.Path(__file__).resolve().parent.parent / "pack") if (pathlib.Path(__file__).resolve().parent.parent / "pack").is_dir() else pathlib.Path(__file__).resolve().parent.parent
CINEMA_PINS = {
    "MLV2.TAR": (501760, "bd6f973e14cdd22322c3fa5a611ab749339858e85514b2672867dd916a13be04"),
    "libJit.so": (17116, "7c2308d6e770637e393b16dec81c680d3fab9e31c79306ddf8ffd71deffd377c"),
}
MOD_INVENTORY = {
    "Pro422Advanced.mod",
    "CinemaHUD.mod",
    "Face120p.mod",
    "FilmSims3D.mod",
    "RecipeLab.mod",
    "ArriCurves.mod",
    "MenuTouchFull.mod",
    "Sixk2430.mod",
    "ModsTabLook.mod",
    "OpenGate7M3.mod",
    "FalseColor.mod",
    "AboutCredits.mod",
    "XavcSI.mod",
    "PhotoColorFix.mod",
    "ModsControl.mod",
}


def literal_assignment(path, name):
    tree = ast.parse(path.read_text(encoding="utf-8"))
    for node in tree.body:
        if isinstance(node, ast.Assign) and any(isinstance(t, ast.Name) and t.id == name for t in node.targets):
            return ast.literal_eval(node.value)
    raise ValueError(f"Missing {name} in {path}")


def fingerprint(data):
    return len(data), hashlib.sha256(data).hexdigest()


def prepare(out, variant):
    if variant != "cinema":
        raise ValueError("This private pack builds only the cinema (v8 FX3 Final) variant")
    bundle = PACK_DIR
    expected = CINEMA_PINS
    manifest = json.loads((bundle / "manifest.json").read_text())
    if (manifest.get("target"), manifest.get("firmware")) != ("ILCE-7M3", "4.04"):
        raise ValueError("Wrong camera or firmware")
    if manifest.get("stable") is not False or manifest.get("version") not in ("fx3-final-v8-0.9.7", "v0.9.7-2026", "v0.9.8"):
        raise ValueError("Unexpected pack manifest version")
    pins = literal_assignment(bundle / "run_a7m3_ram_test.py", "PINNED_FILES")
    payload = {}
    for name, pin in expected.items():
        data = (bundle / name).read_bytes()
        entry = manifest["files"][name]
        if pins[name] != pin or (entry["bytes"], entry["sha256"]) != pin or fingerprint(data) != pin:
            raise ValueError(f"Bundle verification failed: {name}")
        if len(data) > 4 * 1024 * 1024:
            raise ValueError("Asset exceeds Android transfer limit")
        payload[name] = data
    if expected["MLV2.TAR"][1].encode("ascii") not in payload["libJit.so"]:
        raise ValueError("Bootstrap does not contain the TAR pin")
    mods = {name for name in manifest["files"] if name.endswith(".mod")}
    if mods != MOD_INVENTORY or len(mods) > 16:
        raise ValueError(f"Unexpected mod inventory: {sorted(mods)}")
    with tarfile.open(fileobj=io.BytesIO(payload["MLV2.TAR"]), mode="r:") as tar:
        members = tar.getmembers()
        if len({m.name for m in members}) != len(members) or any(not m.isfile() or "/" in m.name for m in members):
            raise ValueError("Unexpected TAR layout")
        if {m.name for m in members if m.name.endswith(".mod")} != mods:
            raise ValueError("Manifest/TAR mod inventory mismatch")
        for name in mods:
            e = manifest["files"][name]
            if fingerprint(tar.extractfile(name).read()) != (e["bytes"], e["sha256"]):
                raise ValueError(f"Mod verification failed: {name}")
    out.mkdir(parents=True, exist_ok=True)
    lines = [
        "target=ILCE-7M3",
        "firmware=4.04",
        f"variant={variant}",
        "pack.version=fx3-final-v8-0.9.7",
    ]
    for name, (size, sha) in expected.items():
        (out / name).write_bytes(payload[name])
        lines += [f"{name}.bytes={size}", f"{name}.sha256={sha}"]
    (out / "pack.properties").write_text("\n".join(lines) + "\n")
    shutil.copyfile(bundle / "manifest.json", out / "manifest.json")
    for kind in ("Sha1", "Sha256"):
        keys = literal_assignment(bundle / "pmca" / "usb" / "constants.py", "senserKeys" + kind)
        if len(keys) != 3:
            raise ValueError("Unexpected PMCA key count")
        for index, key in enumerate(keys):
            (out / f"{kind}_{index}.bin").write_bytes(key)
    if (bundle / "LICENSES" / "pmca-LICENSE").is_file():
        shutil.copyfile(bundle / "LICENSES" / "pmca-LICENSE", out / "license-pmca-LICENSE")
    for name in ("GPL-3.0.txt", "MIT-prism-research-ivica00.txt", "MIT-sony-pmca-re-ma1co.txt"):
        source = bundle / "LICENSES" / name
        if not source.is_file():
            raise ValueError(f"Required license missing: {name}")
        shutil.copyfile(source, out / ("license-" + name))
    (out / "credits.txt").write_text(
        "Upstream credits: ivica00 / AlphaPrism-dev/prism-research (MIT); ma1co / Sony-PMCA-RE (MIT); "
        "voxivoid / recipe-lab-sony-pmca (GPL-3.0); nolan2628 / ZVE10-Plugin (GPL-3.0). "
        "Open Gate research: AlexAzarcoya97, AlphaPrism contributors and ArcaneLantern (see repository notices). "
        "Integration & mods: abetllacer & contributors. See bundled license files and repository README.\n",
        encoding="utf-8",
    )
    print(f"Verified {variant} pack ({len(mods)} mods), TAR {expected['MLV2.TAR'][1]}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("output", type=pathlib.Path)
    parser.add_argument("--variant", choices=("cinema",), default="cinema")
    args = parser.parse_args()
    prepare(args.output, args.variant)
