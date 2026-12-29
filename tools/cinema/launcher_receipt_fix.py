"""Launcher receipt read fix (private repo issue #7), applied by build_ogrowtest_pack.py to a pack's copied launcher.

--run read the camera's receipt with a 1-byte GET_FILE2 body, which the camera always rejects (0x10000201; the
owner's own run logs show it on every run), so --run printed SUCCESS without ever showing the camera's result. The
patched launcher reads it with the 3-byte body and the paths of --fetch-logs, up to 3 times until the receipt has a
final line, and reports a refusal instead of SUCCESS. Read-only: no new write, upload or delete.
"""

RECEIPT_OLD = r'''        try:
            jiritsu_cmd(senser, JIRITSU_SET_FILE_PATH, b"\x00" + f"{RAM_STAGE_PREFIX}/receipt".encode("ascii") + b"\x00", events)
            raw = jiritsu_cmd(senser, JIRITSU_GET_FILE2, b"\x00", events)
            receipt_text = raw.decode("utf-8", errors="replace")
            events.append({"t": _utc_now(), "event": "receipt_read_ok", "receipt": receipt_text})
        except Exception as exc:  # noqa: BLE001 - non-fatal if camera already finished or busy
            events.append({"t": _utc_now(), "event": f"receipt_read_skipped: {exc!r}"})
'''
RECEIPT_NEW = r'''        receipt_text = read_receipt(senser, events, poll_sleep=poll_sleep)
'''

FUNC_ANCHOR = "def execute_fetch_logs("
FUNC_NEW = r'''# Final lines of the camera's receipt (components/mlv2_ram_launch.sh): the launch script has finished.
RECEIPT_OK = ("A7M3_RAM_USB_DONE", "A7M3_RAM_PERSISTENT_UNCHANGED")
RECEIPT_BAD = ("A7M3_RAM_REFUSED", "A7M3_RAM_NOT_READY", "A7M3_RAM_USB_TIMEOUT", "A7M3_RAM_BAD_MEMBER",
               "A7M3_RAM_GUARD_REFUSED", "A7M3_RAM_VERIFY_FAILED", "A7M3_RAM_PERSISTENT_CHANGED", "A7M3_RAM_LOCKED")


def read_receipt(senser, events: list[dict], *, poll_sleep: float = 0.5) -> str | None:
    """Read-only: the camera's /tmp_bt/mlv2/receipt with the 3-byte GET_FILE2 body of --fetch-logs (a 1-byte body is
    rejected with 0x10000201). Up to 3 reads, 2 s apart, until the receipt has a final line."""
    text, errors = None, []
    for attempt in range(3):
        if attempt and poll_sleep > 0:
            time.sleep(2.0)
        for via in FETCH_VIAS:
            try:
                jiritsu_cmd(senser, JIRITSU_SET_FILE_PATH,
                            b"\x00" + (via + "/tmp_bt/mlv2/receipt").encode("ascii") + b"\x00", events)
                text = jiritsu_cmd(senser, JIRITSU_GET_FILE2, GET_FILE2_ARGS, events).decode("utf-8", errors="replace")
                break
            except Exception as exc:  # noqa: BLE001 - non-fatal: the camera may still be busy
                errors.append(f"{via}: {exc.status:#010x}" if isinstance(exc, JiritsuStatus) else f"{via}: {exc!r}")
        if text is not None and any(m in text for m in RECEIPT_OK + RECEIPT_BAD):
            break
    if text is None:
        events.append({"t": _utc_now(), "event": "receipt_read_skipped: " + "; ".join(errors)})
    else:
        events.append({"t": _utc_now(), "event": "receipt_read_ok", "receipt": text})
    return text


def receipt_verdict(text: str | None) -> str:
    """'bad' = the camera refused or failed (the mods are not loaded), 'ok' = finished cleanly, else 'unknown'."""
    if text and any(m in text for m in RECEIPT_BAD):
        return "bad"
    if text and any(m in text for m in RECEIPT_OK):
        return "ok"
    return "unknown"


def execute_fetch_logs('''

MAIN_OLD = r'''        print("SUCCESS: MLV2.TAR staged to RAM and camera exited service mode.")
        print("Unplug USB, press MENU -> check Tab 7 (Mods). Pull battery anytime to return 100% to stock.")
'''
MAIN_NEW = r'''        verdict = receipt_verdict(receipt_text)
        if verdict == "bad":
            print("CAMERA REFUSED: the receipt above shows why; the mods are NOT loaded. Do a Full Cold Reset.",
                  file=sys.stderr)
            exit_code = 1
        else:
            if verdict == "unknown":
                print("NOTE: the camera's receipt was not read or not finished; check the MODS tab after MENU.")
            print("SUCCESS: MLV2.TAR staged to RAM and camera exited service mode.")
            print("Unplug USB, press MENU -> check Tab 7 (Mods). Pull battery anytime to return 100% to stock.")
'''


def fix_receipt_read(runner: str) -> str:
    for old, new in ((RECEIPT_OLD, RECEIPT_NEW), (FUNC_ANCHOR, FUNC_NEW), (MAIN_OLD, MAIN_NEW)):
        if runner.count(old) != 1:
            raise SystemExit(f"launcher: expected text not found exactly once: {old[:60]!r}")
        runner = runner.replace(old, new)
    return runner
