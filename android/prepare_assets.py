"""Verify and package an explicitly selected repository bundle for Android."""
import argparse, ast, hashlib, io, json, pathlib, shutil, tarfile
ROOT = pathlib.Path(__file__).resolve().parent.parent
CINEMA_SOURCE = "2cd8b0061fb7b97e175c9d14b1d1fa31c5cfa3fc"
CINEMA_PINS = {
    "MLV2.TAR": (286720, "411ea459976689729a910db1ae265bdd95cf2e69fbe152317728412c125c241e"),
    "libJit.so": (17116, "5db725505ccd8dcbd7a46f673334cd4bbc92b11545b8621afcd59a515ab28cf3"),
}
STABLE_PINS = {
    "MLV2.TAR": (286720, "128439d9861bddefee652d9cb51b3ff8e1d1d81ac9c9a83c304845e88fb9f6d8"),
    "libJit.so": (17116, "9275ed7202451a3b9ebb2b87ce32d29f8b155293842b0642c16eb07fe7264f8d"),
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
    bundle = ROOT if variant == "stable" else ROOT/"experimental"/"cinema_update"
    expected = STABLE_PINS if variant == "stable" else CINEMA_PINS
    manifest = json.loads((bundle/"manifest.json").read_text())
    if (manifest.get("target"), manifest.get("firmware")) != ("ILCE-7M3", "4.04"):
        raise ValueError("Wrong camera or firmware")
    if variant == "cinema" and (manifest.get("stable") is not False or manifest.get("version") != "cinema-update-experimental"):
        raise ValueError("Missing experimental pack marker")
    if variant == "stable" and manifest.get("stable") is False:
        raise ValueError("Experimental pack cannot be packaged as stable")
    pins = literal_assignment(bundle/"run_a7m3_ram_test.py", "PINNED_FILES")
    payload = {}
    for name, pin in expected.items():
        data = (bundle/name).read_bytes()
        entry = manifest["files"][name]
        if pins[name] != pin or (entry["bytes"], entry["sha256"]) != pin or fingerprint(data) != pin:
            raise ValueError(f"Bundle verification failed: {name}")
        if len(data) > 4*1024*1024:
            raise ValueError("Asset exceeds Android transfer limit")
        payload[name] = data
    if expected["MLV2.TAR"][1].encode("ascii") not in payload["libJit.so"]:
        raise ValueError("Bootstrap does not contain the TAR pin")
    mods = {name for name in manifest["files"] if name.endswith(".mod")}
    required = {"CinemaHUD.mod", "Pro422Advanced.mod"} if variant == "cinema" else {"Pro422Bitrate.mod"}
    forbidden = {"Pro422Bitrate.mod"} if variant == "cinema" else {"CinemaHUD.mod", "Pro422Advanced.mod"}
    if not required <= mods or forbidden & mods or len(mods) > 16:
        raise ValueError("Unexpected mod inventory")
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
    lines = ["target=ILCE-7M3", "firmware=4.04", f"variant={variant}",
             f"source.commit={CINEMA_SOURCE if variant == 'cinema' else 'a97287ae (renamed production pack)'}"]
    for name, (size, sha) in expected.items():
        (out/name).write_bytes(payload[name])
        lines += [f"{name}.bytes={size}", f"{name}.sha256={sha}"]
    (out/"pack.properties").write_text("\n".join(lines)+"\n")
    shutil.copyfile(bundle/"manifest.json", out/"manifest.json")
    for kind in ("Sha1", "Sha256"):
        keys = literal_assignment(ROOT/"pmca/usb/constants.py", "senserKeys"+kind)
        if len(keys) != 3:
            raise ValueError("Unexpected PMCA key count")
        for index, key in enumerate(keys):
            (out/f"{kind}_{index}.bin").write_bytes(key)
    for source in (ROOT/"pmca"/"LICENSE", ROOT/"LICENSE", ROOT/"LICENSE.md"):
        if source.is_file():
            shutil.copyfile(source, out/("license-"+source.parent.name+"-"+source.name))
    print(f"Verified {variant} pack ({len(mods)} mods), TAR {expected['MLV2.TAR'][1]}")
if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("output", type=pathlib.Path)
    parser.add_argument("--variant", choices=("stable", "cinema"), default="stable")
    args = parser.parse_args()
    prepare(args.output, args.variant)
