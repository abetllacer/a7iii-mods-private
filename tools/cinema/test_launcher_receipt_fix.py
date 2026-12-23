#!/usr/bin/env python3
"""Offline tests of the launcher receipt read fix (private repo issue #7), on the fake camera of
test_run_a7m3_ram_test.py (3-byte GET_FILE2 body required, 1 byte = 0x10000201 as on the camera)."""
import contextlib
import importlib.util
import io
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

V5 = ROOT / "experimental" / "final_update_v5"
PACK = ROOT / "experimental" / "hud_pendfix"
DONE = b"A7M3_RAM_READY im_pid=163\nA7M3_RAM_INSTALLED\nA7M3_RAM_PERSISTENT_UNCHANGED\nA7M3_RAM_USB_DONE\n"


def load(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class ReceiptRead(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        p = Path(cls.tmp.name) / "launcher_fixed.py"
        p.write_text(fix_receipt_read((V5 / "run_a7m3_ram_test.py").read_text()))
        cls.R = load(p, "launcher_fixed")
        cls.V5R = load(V5 / "run_a7m3_ram_test.py", "launcher_v5")

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def launch(self, R, files):
        cam = T.FakeCamera(files)
        events = []
        text = R.execute_ram_launch(cam.stack(), b"L" * 100, b"T" * 50000, events, poll_sleep=0)
        self.assertTrue(cam.stopped and not cam.mounted, "service mode left, unmounted")
        self.assertNotIn("/tmp/jiritsu/libJit.so", cam.files, "libJit.so deleted")
        return cam, text, events

    def test_v5_launcher_reproduces_issue_7(self):
        cam, text, events = self.launch(self.V5R, {"/tmp_bt/mlv2/receipt": DONE})
        self.assertIsNone(text, "the 1-byte body never reads the receipt")
        self.assertTrue(any("0x10000201" in e.get("event", "") for e in events))

    def test_finished_receipt_read_once(self):
        cam, text, events = self.launch(self.R, {"/tmp_bt/mlv2/receipt": DONE})
        self.assertEqual(text, DONE.decode())
        self.assertEqual(cam.codes.count(T.R.JIRITSU_GET_FILE2), 1)
        self.assertEqual(self.R.receipt_verdict(text), "ok")
        self.assertIn("receipt_read_ok", [e.get("event", "") for e in events])

    def test_refusal_is_final(self):
        cam, text, _ = self.launch(self.R, {"/tmp_bt/mlv2/receipt": b"A7M3_RAM_REFUSED persistent file /setting/x\n"})
        self.assertEqual(cam.codes.count(T.R.JIRITSU_GET_FILE2), 1)
        self.assertEqual(self.R.receipt_verdict(text), "bad")

    def test_unfinished_receipt_read_three_times(self):
        cam, text, _ = self.launch(self.R, {"/tmp_bt/mlv2/receipt": b"A7M3_RAM_USB_WAIT\ncard.tar: OK\n"})
        self.assertEqual(cam.codes.count(T.R.JIRITSU_GET_FILE2), 3)
        self.assertEqual(self.R.receipt_verdict(text), "unknown")

    def test_missing_receipt_is_not_fatal(self):
        cam, text, events = self.launch(self.R, {})
        self.assertIsNone(text)
        self.assertEqual(cam.codes.count(T.R.JIRITSU_GET_FILE2), 6, "3 reads x 2 path forms")
        skipped = [e.get("event", "") for e in events if e.get("event", "").startswith("receipt_read_skipped")]
        self.assertEqual(len(skipped), 1)
        self.assertIn("0x10000202", skipped[0])
        self.assertNotIn("0x10000201", skipped[0])

    def test_only_reads_added(self):
        """Same writes, uploads and deletes as v5's launcher; the fix adds reads only."""
        cam5, _, _ = self.launch(self.V5R, {"/tmp_bt/mlv2/receipt": DONE})
        cam, _, _ = self.launch(self.R, {"/tmp_bt/mlv2/receipt": DONE})
        reads = {T.R.JIRITSU_SET_FILE_PATH, T.R.JIRITSU_GET_FILE2}
        self.assertEqual([c for c in cam.codes if c not in reads], [c for c in cam5.codes if c not in reads])


@unittest.skipUnless((PACK / "run_a7m3_ram_test.py").exists(), "pack not built")
class PackMain(unittest.TestCase):
    def run_main(self, receipt):
        with tempfile.TemporaryDirectory() as d:
            for f in ("MLV2.TAR", "libJit.so", "run_a7m3_ram_test.py"):
                shutil.copy2(PACK / f, Path(d) / f)
            R = load(Path(d) / "run_a7m3_ram_test.py", "launcher_pack_" + str(abs(hash(receipt))))
            cam = T.FakeCamera({"/tmp_bt/mlv2/receipt": receipt} if receipt else {})
            R.load_usb_stack = lambda p: cam.stack()
            out, err = io.StringIO(), io.StringIO()
            with mock.patch.object(R.time, "sleep", lambda s: None), \
                    contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
                rc = R.main(["--run", "--yes", "--bundle-dir", d])
            return rc, out.getvalue(), err.getvalue()

    def test_pack_launcher_is_the_fixed_one(self):
        self.assertEqual((PACK / "run_a7m3_ram_test.py").read_text().count("GET_FILE2, b\"\\x00\""), 0)

    def test_refusal_exits_1(self):
        rc, out, err = self.run_main(b"A7M3_RAM_GUARD_REFUSED rc=3\n")
        self.assertEqual(rc, 1)
        self.assertIn("CAMERA REFUSED", err)
        self.assertNotIn("SUCCESS", out)
        self.assertIn("A7M3_RAM_GUARD_REFUSED", out, "the receipt is printed")

    def test_success_prints_receipt(self):
        rc, out, err = self.run_main(DONE)
        self.assertEqual(rc, 0, err)
        self.assertIn("A7M3_RAM_USB_DONE", out)
        self.assertIn("SUCCESS", out)
        self.assertNotIn("NOTE:", out)

    def test_no_receipt_notes_it(self):
        rc, out, err = self.run_main(None)
        self.assertEqual(rc, 0, err)
        self.assertIn("NOTE: the camera's receipt was not read", out)
        self.assertIn("SUCCESS", out)


if __name__ == "__main__":
    unittest.main(verbosity=2)
