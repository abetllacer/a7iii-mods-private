#!/usr/bin/env python3
"""Offline tests of the launcher old-pack check (launcher_stale_check.py) on the fake camera of
test_run_a7m3_ram_test.py. The camera writes its receipt only when a load runs: here, when usb_ready arrives."""
import contextlib
import importlib.util
import io
import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(HERE))
import test_run_a7m3_ram_test as T  # noqa: E402
from launcher_receipt_fix import fix_receipt_read  # noqa: E402
from launcher_stale_check import add_stale_check  # noqa: E402

V5 = ROOT / "experimental" / "final_update_v5"
PACK = ROOT / "experimental" / "expo_info"
DONE = b"A7M3_RAM_READY im_pid=163\nA7M3_RAM_INSTALLED\nA7M3_RAM_PERSISTENT_UNCHANGED\nA7M3_RAM_USB_DONE\n"
OLD = b"A7M3_RAM_LAUNCH_START pid=765 kit=/tmp_bt/kit\nA7M3_RAM_INSTALLED\nA7M3_RAM_USB_DONE\n"
RECEIPT = "/tmp_bt/mlv2/receipt"


class LaunchFiles(dict):
    """The camera's files; writing usb_ready runs the load, which writes the receipt."""

    def __init__(self, init, receipt):
        super().__init__(init)
        self.receipt = receipt

    def __setitem__(self, key, value):
        super().__setitem__(key, value)
        if key == "/tmp_bt/mlv2/usb_ready" and self.receipt is not None:
            super().__setitem__(RECEIPT, self.receipt)


def camera(old=None, new=DONE):
    cam = T.FakeCamera({})
    cam.files = LaunchFiles({RECEIPT: old} if old is not None else {}, new)
    return cam


def load(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class OldPackCheck(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        base = fix_receipt_read((V5 / "run_a7m3_ram_test.py").read_text())
        for name, text in (("launcher_fixed", base), ("launcher_checked", add_stale_check(base))):
            (Path(cls.tmp.name) / f"{name}.py").write_text(text)
        cls.F = load(Path(cls.tmp.name) / "launcher_fixed.py", "launcher_fixed_sc")
        cls.C = load(Path(cls.tmp.name) / "launcher_checked.py", "launcher_checked_sc")

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_needs_the_receipt_fix_first(self):
        with self.assertRaises(SystemExit):
            add_stale_check((V5 / "run_a7m3_ram_test.py").read_text())

    def test_fresh_camera_loads_as_before(self):
        """After a battery pull there is no receipt: same writes, uploads and deletes as the fixed launcher, plus the
        two reads of the check (both path forms), then the new receipt read back."""
        cams = {}
        for k, R in (("fixed", self.F), ("checked", self.C)):
            cam = camera()
            events = []
            text = R.execute_ram_launch(cam.stack(), b"L" * 100, b"T" * 50000, events, poll_sleep=0)
            self.assertEqual(text, DONE.decode(), k)
            self.assertTrue(cam.stopped and not cam.mounted, "service mode left, unmounted")
            self.assertNotIn("/tmp/jiritsu/libJit.so", cam.files, "libJit.so deleted")
            self.assertIn("/tmp_bt/mlv2/p002", cam.files, "the pack uploaded")
            cams[k] = (cam, events)
        reads = {T.R.JIRITSU_SET_FILE_PATH, T.R.JIRITSU_GET_FILE2}
        f, c = cams["fixed"][0].codes, cams["checked"][0].codes
        self.assertEqual([x for x in c if x not in reads], [x for x in f if x not in reads])
        self.assertEqual(c.count(T.R.JIRITSU_GET_FILE2) - f.count(T.R.JIRITSU_GET_FILE2), 2)
        ev = [e.get("event", "") for e in cams["checked"][1]]
        none = [e for e in ev if e.startswith("old_receipt_none")]
        self.assertEqual(len(none), 1)
        self.assertIn("0x10000202", none[0])
        self.assertLess(ev.index(none[0]), ev.index("libjit_set_file2_ok"), "checked before the first upload")

    def test_old_pack_running_uploads_nothing(self):
        cam = camera(old=OLD)
        events = []
        with self.assertRaises(self.C.OldPackRunning) as cm:
            self.C.execute_ram_launch(cam.stack(), b"L" * 100, b"T" * 50000, events, poll_sleep=0)
        self.assertEqual(cm.exception.receipt, OLD.decode())
        self.assertNotIn(T.R.JIRITSU_SET_FILE2, cam.codes, "nothing written")
        self.assertNotIn(T.R.JIRITSU_FILE_DELETE2, cam.codes, "nothing deleted")
        self.assertEqual(cam.codes.count(T.R.JIRITSU_GET_FILE2), 1, "one read, found on the first path form")
        self.assertTrue(cam.stopped and not cam.mounted, "service mode left, unmounted")
        self.assertEqual(cam.files[RECEIPT], OLD, "the old receipt left as it was")
        found = [e for e in events if e.get("event") == "old_receipt_found"]
        self.assertEqual(found[0]["receipt"], OLD.decode())

    def test_empty_read_is_not_an_old_pack(self):
        cam = camera(old=b"")
        events = []
        text = self.C.execute_ram_launch(cam.stack(), b"L" * 100, b"T" * 50000, events, poll_sleep=0)
        self.assertEqual(text, DONE.decode())
        none = [e["event"] for e in events if e.get("event", "").startswith("old_receipt_none")]
        self.assertEqual(len(none), 1)
        self.assertIn("empty", none[0])

    def test_only_reads_before_the_check(self):
        cam = camera(old=OLD)
        with self.assertRaises(self.C.OldPackRunning):
            self.C.execute_ram_launch(cam.stack(), b"L" * 100, b"T" * 50000, [], poll_sleep=0)
        self.assertEqual(set(cam.codes) - {T.R.JIRITSU_MOUNT, T.R.JIRITSU_SET_FILE_PATH, T.R.JIRITSU_GET_FILE2},
                         set(), "mount, the read, unmount: nothing else")


@unittest.skipUnless((PACK / "run_a7m3_ram_test.py").exists(), "pack not built")
class PackMain(unittest.TestCase):
    def run_main(self, old):
        with tempfile.TemporaryDirectory() as d:
            for f in ("MLV2.TAR", "libJit.so", "run_a7m3_ram_test.py"):
                shutil.copy2(PACK / f, Path(d) / f)
            R = load(Path(d) / "run_a7m3_ram_test.py", "launcher_expo_" + str(abs(hash(old))))
            cam = camera(old=old)
            R.load_usb_stack = lambda p: cam.stack()
            out, err = io.StringIO(), io.StringIO()
            with mock.patch.object(R.time, "sleep", lambda s: None), \
                    contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
                rc = R.main(["--run", "--yes", "--bundle-dir", d])
            log = json.loads((Path(d) / "a7m3_ram_test_log.json").read_text())
            return rc, out.getvalue(), err.getvalue(), log, cam

    def test_pack_launcher_has_the_check(self):
        text = (PACK / "run_a7m3_ram_test.py").read_text()
        self.assertEqual(text.count("raise OldPackRunning(old_receipt)"), 1)
        self.assertEqual(text.count("GET_FILE2, b\"\\x00\""), 0, "and the receipt fix")

    def test_old_pack_stops_with_exit_3(self):
        rc, out, err, log, cam = self.run_main(OLD)
        self.assertEqual(rc, 3)
        self.assertIn("STOPPED, nothing uploaded", err)
        self.assertIn("battery out", err)
        self.assertIn("A7M3_RAM_LAUNCH_START pid=765", err, "the old receipt's first line shown")
        self.assertNotIn("SUCCESS", out)
        self.assertNotIn("--- Camera receipt ---", out, "the old receipt is not passed off as the new one")
        self.assertEqual(log["exit_code"], 3)
        self.assertNotIn(T.R.JIRITSU_SET_FILE2, cam.codes)

    def test_fresh_camera_succeeds(self):
        rc, out, err, log, cam = self.run_main(None)
        self.assertEqual(rc, 0, err)
        self.assertIn("A7M3_RAM_USB_DONE", out)
        self.assertIn("SUCCESS", out)
        self.assertNotIn("STOPPED", err)


if __name__ == "__main__":
    unittest.main(verbosity=2)
