#!/usr/bin/env python3
"""Offline tests of the quiet-USB launcher fix (launcher_quiet_usb.py) on the fake camera of test_run_a7m3_ram_test.py.
The fake camera here writes its receipt only when usb_ready arrives (as the real one does) and can stop answering over
USB a given number of commands later (as the real one does when it leaves service mode)."""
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
from launcher_stale_check import add_stale_check  # noqa: E402
from launcher_quiet_usb import stop_on_usb_gone, READ_NEW, CLEAN_NEW  # noqa: E402

V5 = ROOT / "experimental" / "final_update_v5"
PACKS = ("hud_hdmi4k", "final_update_v6", "hud_focus", "hud_focus_b", "hud_audio", "hud_dispprobe", "hud_dispprobe_b",
         "hud_keepscreen", "hud_hdinfo", "hud_hdinfo_b", "hud_hdinfo_c", "hud_hdinfo_d", "hud_focus_c",
         "hud_focus_d", "hud_oglabel", "hud_oglabel_b", "final_update_v7")      # packs built with QUIET_USB
EARLY = b"A7M3_RAM_LAUNCH_START pid=765 kit=/tmp_bt/kit\nA7M3_RAM_PRE preload=absent\n"
# The launcher's own waits with poll_sleep=0.5: service-mode poll, settle after it, before the upload, after usb_ready.
BASE_SLEEPS = [0.5, 2.0, 1.5, 3.0]
DONE = b"A7M3_RAM_READY im_pid=163\nA7M3_RAM_INSTALLED\nA7M3_RAM_PERSISTENT_UNCHANGED\nA7M3_RAM_USB_DONE\n"


def load(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class Camera(T.FakeCamera):
    """receipt: written when usb_ready arrives (None = never). quiet_after: commands answered after usb_ready before
    the camera stops answering (None = keeps answering)."""

    def __init__(self, receipt=EARLY, quiet_after=None):
        super().__init__({})
        self.receipt, self.quiet_after = receipt, quiet_after
        self.after_ready = None            # commands sent after usb_ready (None = usb_ready not seen yet)
        self.unanswered = 0

    def stack(self):
        st = super().stack()
        cam, base = self, st["SonySenserDevice"]

        class Senser(base):
            def sendSenserPacket(self, pfunc, pkt):
                if cam.after_ready is not None:
                    if cam.quiet_after is not None and cam.after_ready >= cam.quiet_after:
                        cam.unanswered += 1
                        raise IOError("no answer (camera left service mode)")
                    cam.after_ready += 1
                out = super().sendSenserPacket(pfunc, pkt)
                if cam.after_ready is None and cam.path and cam.path.endswith("/usb_ready") and \
                        cam.codes[-1] == T.R.JIRITSU_SET_FILE2:
                    cam.after_ready = 0
                    if cam.receipt is not None:
                        cam.files["/tmp_bt/mlv2/receipt"] = cam.receipt
                return out
        st["SonySenserDevice"] = Senser
        return st


class QuietUsb(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        fixed = fix_receipt_read((V5 / "run_a7m3_ram_test.py").read_text())
        for name, text in (("old", fixed), ("new", stop_on_usb_gone(fixed))):
            p = Path(cls.tmp.name) / f"launcher_{name}.py"
            p.write_text(text)
            setattr(cls, name.upper(), load(p, f"launcher_quiet_{name}"))

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def launch(self, R, cam, *, sleeps=None):
        events = []
        with mock.patch.object(R.time, "sleep", lambda s: sleeps.append(s) if sleeps is not None else None):
            text = R.execute_ram_launch(cam.stack(), b"L" * 100, b"T" * 50000, events, poll_sleep=0.5)
        self.assertTrue(cam.stopped, "service mode left")
        self.assertNotIn("/tmp/jiritsu/libJit.so", cam.files, "libJit.so deleted")
        return text, [e.get("event", "") for e in events]

    def test_old_fix_reproduces_the_wait(self):
        """The receipt fix alone: unfinished receipt, camera quiet after the first read -> 2 more reads x 2 path forms
        and the unmount all hit the USB (5 unanswered commands = 5 timeouts on the camera, about 25 s)."""
        cam = Camera(quiet_after=2)
        sleeps = []
        text, ev = self.launch(self.OLD, cam, sleeps=sleeps)
        self.assertEqual(text, EARLY.decode())
        self.assertEqual(cam.unanswered, 5)
        self.assertEqual(sleeps, BASE_SLEEPS + [2.0, 2.0], "two 2 s retry waits after the usual ones")
        self.assertTrue(any(e.startswith("cleanup_umount_error") for e in ev))

    def test_one_read_then_clean_unmount(self):
        """The real camera's timing: it still answers 3 s after usb_ready (one read + the unmount), then goes quiet."""
        cam = Camera(quiet_after=3)
        sleeps = []
        text, ev = self.launch(self.NEW, cam, sleeps=sleeps)
        self.assertEqual(text, EARLY.decode())
        self.assertEqual(cam.codes.count(T.R.JIRITSU_GET_FILE2), 1)
        self.assertEqual(cam.unanswered, 0, "nothing waits for a timeout")
        self.assertFalse(cam.mounted, "unmounted cleanly")
        self.assertIn("unmounted", ev)
        self.assertEqual(sleeps, BASE_SLEEPS, "no retry wait")
        self.assertEqual(self.NEW.receipt_verdict(text), "unknown")

    def test_quiet_at_once_skips_the_rest(self):
        """No answer at all after usb_ready: one unanswered command, no second path form, no unmount attempt."""
        cam = Camera(quiet_after=0)
        text, ev = self.launch(self.NEW, cam)
        self.assertIsNone(text)
        self.assertEqual(cam.unanswered, 1)
        self.assertIn("usb_gone", ev)
        self.assertTrue(any(e.startswith("cleanup_umount_skipped") for e in ev))
        self.assertFalse(any(e.startswith("cleanup_umount_error") for e in ev))
        self.assertEqual(sum(e.startswith("receipt_read_skipped") for e in ev), 1)

    def test_quiet_between_read_and_unmount(self):
        """The read worked, then the camera went quiet: the unmount is tried once (as before) and fails without
        anything else waiting."""
        cam = Camera(quiet_after=2)
        text, ev = self.launch(self.NEW, cam)
        self.assertEqual(text, EARLY.decode())
        self.assertEqual(cam.unanswered, 1)
        self.assertTrue(any(e.startswith("cleanup_umount_error") for e in ev))

    def test_finished_and_refused_receipts_still_read(self):
        cam = Camera(receipt=DONE)
        text, _ = self.launch(self.NEW, cam)
        self.assertEqual(self.NEW.receipt_verdict(text), "ok")
        cam = Camera(receipt=b"A7M3_RAM_GUARD_REFUSED rc=3\n")
        text, _ = self.launch(self.NEW, cam)
        self.assertEqual(self.NEW.receipt_verdict(text), "bad")

    def test_missing_receipt_tries_both_path_forms(self):
        cam = Camera(receipt=None)
        text, ev = self.launch(self.NEW, cam)
        self.assertIsNone(text)
        self.assertEqual(cam.codes.count(T.R.JIRITSU_GET_FILE2), 2)
        self.assertFalse(cam.mounted)
        skipped = [e for e in ev if e.startswith("receipt_read_skipped")]
        self.assertEqual(len(skipped), 1)
        self.assertIn("0x10000202", skipped[0])

    def test_same_writes_as_before(self):
        """Only reads and the unmount timing change: uploads, writes and deletes are the same as the old fix's."""
        old, new = Camera(), Camera()
        self.launch(self.OLD, old)
        self.launch(self.NEW, new)
        reads = {T.R.JIRITSU_SET_FILE_PATH, T.R.JIRITSU_GET_FILE2}
        self.assertEqual([c for c in new.codes if c not in reads], [c for c in old.codes if c not in reads])

    def test_patch_refuses_unknown_launcher(self):
        with self.assertRaises(SystemExit):
            stop_on_usb_gone((V5 / "run_a7m3_ram_test.py").read_text())    # no receipt fix in it


class PackLauncher:
    PACK: Path

    def run_main(self, cam):
        with tempfile.TemporaryDirectory() as d:
            for f in ("MLV2.TAR", "libJit.so", "run_a7m3_ram_test.py"):
                shutil.copy2(self.PACK / f, Path(d) / f)
            R = load(Path(d) / "run_a7m3_ram_test.py", "launcher_pack_quiet_" + str(id(cam)))
            R.load_usb_stack = lambda p: cam.stack()
            out, err = io.StringIO(), io.StringIO()
            with mock.patch.object(R.time, "sleep", lambda s: None), \
                    contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
                rc = R.main(["--run", "--yes", "--bundle-dir", d])
            return rc, out.getvalue(), err.getvalue()

    def test_pack_has_the_fix(self):
        text = (self.PACK / "run_a7m3_ram_test.py").read_text()
        self.assertIn(READ_NEW, text)
        self.assertIn(CLEAN_NEW, text)
        self.assertIn("def probe_old_receipt(", text, "stale check kept")

    def test_pack_real_timing(self):
        cam = Camera(quiet_after=3)
        rc, out, err = self.run_main(cam)
        self.assertEqual(rc, 0, err)
        self.assertEqual(cam.unanswered, 0)
        self.assertIn("A7M3_RAM_PRE", out)
        self.assertIn("SUCCESS", out)

    def test_pack_stale_check_still_stops(self):
        cam = Camera()
        cam.files["/tmp_bt/mlv2/receipt"] = EARLY                     # an earlier load is still running
        rc, out, err = self.run_main(cam)
        self.assertEqual(rc, 3)
        self.assertIn("STOPPED, nothing uploaded", err)


for _name in PACKS:
    _pack = ROOT / "experimental" / _name
    _cls = type(f"Pack_{_name}", (PackLauncher, unittest.TestCase), {"PACK": _pack})
    globals()[_cls.__name__] = unittest.skipUnless((_pack / "run_a7m3_ram_test.py").exists(), "pack not built")(_cls)
del _name, _pack, _cls


if __name__ == "__main__":
    unittest.main(verbosity=2)
