"""Verify actual embedded APK assets match the selected pinned bundle."""
import hashlib, pathlib, sys, tempfile, zipfile
from prepare_assets import prepare
variant, apk = sys.argv[1:]
with tempfile.TemporaryDirectory() as tmp:
    p = pathlib.Path(tmp)
    prepare(p, variant)
    with zipfile.ZipFile(apk) as z:
        for expected in p.iterdir():
            name = "assets/" + expected.name
            if z.namelist().count(name) != 1 or z.read(name) != expected.read_bytes():
                raise SystemExit(f"Embedded asset mismatch: {name}")
        print("APK assets verified:", variant, hashlib.sha256(pathlib.Path(apk).read_bytes()).hexdigest())
