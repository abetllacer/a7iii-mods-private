"""Launcher fix 2026-12-24: --run no longer waits about 30 s after the upload. Applied by build_ogrowtest_pack.py
(QUIET_USB) to a launcher that already has the receipt read fix (launcher_receipt_fix.py).

Why: the receipt fix read the camera's receipt up to 3 times, 2 s apart, until it had a final line. On the camera the
first read (3 s after usb_ready) always gets only the first lines; a few seconds later the camera stops answering over
USB (it leaves service mode to start the mods). Every later read and the final unmount then waited for a USB timeout
of about 5 s: about 29 s in all, on all four loads since the fix (expo_info, hud_noscan, hud_meter, hud_hdmi4k;
receipt logs 2026-12-24). The retries never got a final line.

The fixed launcher reads once, as the launchers up to v4 did (they finished in about 8 s with a clean unmount). A read
that gets no answer over USB stops at once, logs "usb_gone", and the unmount is then skipped instead of waiting for
another timeout. Read-only change: no new write, upload or delete; the files sent to the camera are unchanged.
"""

READ_OLD = r'''    rejected with 0x10000201). Up to 3 reads, 2 s apart, until the receipt has a final line."""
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
'''
READ_NEW = r'''    rejected with 0x10000201). One read, 3 s after usb_ready: a few seconds later the camera stops answering over USB
    (it leaves service mode to start the mods), so later reads only waited for USB timeouts (about 5 s each, measured
    on four loads 2026-12-24). A read with no answer over USB stops at once and logs "usb_gone"."""
    text, errors = None, []
    for via in FETCH_VIAS:
        try:
            jiritsu_cmd(senser, JIRITSU_SET_FILE_PATH,
                        b"\x00" + (via + "/tmp_bt/mlv2/receipt").encode("ascii") + b"\x00", events)
            text = jiritsu_cmd(senser, JIRITSU_GET_FILE2, GET_FILE2_ARGS, events).decode("utf-8", errors="replace")
            break
        except JiritsuStatus as exc:  # the camera answered (for example: no such file): try the other path form
            errors.append(f"{via}: {exc.status:#010x}")
        except Exception as exc:  # noqa: BLE001 - no answer over USB: the camera has left service mode
            errors.append(f"{via}: {exc!r}")
            events.append({"t": _utc_now(), "event": "usb_gone"})
            break
'''

CLEAN_OLD = r'''        if mounted:
            try:
                jiritsu_cmd(senser, JIRITSU_MOUNT, b"\x00\x01", events)
                events.append({"t": _utc_now(), "event": "unmounted"})
            except Exception as exc:  # noqa: BLE001
                events.append({"t": _utc_now(), "event": f"cleanup_umount_error: {exc!r}"})
        _leave_service_mode(stack, svc_dev, svc_auth, events)
    return receipt_text
'''
CLEAN_NEW = r'''        if mounted and any(e.get("event") == "usb_gone" for e in events):
            events.append({"t": _utc_now(), "event": "cleanup_umount_skipped: the camera no longer answers over USB"})
        elif mounted:
            try:
                jiritsu_cmd(senser, JIRITSU_MOUNT, b"\x00\x01", events)
                events.append({"t": _utc_now(), "event": "unmounted"})
            except Exception as exc:  # noqa: BLE001
                events.append({"t": _utc_now(), "event": f"cleanup_umount_error: {exc!r}"})
        _leave_service_mode(stack, svc_dev, svc_auth, events)
    return receipt_text
'''


def stop_on_usb_gone(runner: str) -> str:
    """The launcher text with the quiet-USB fix; refuses a launcher it does not recognise."""
    if READ_NEW in runner and CLEAN_NEW in runner:
        return runner                                            # already fixed
    for old, new in ((READ_OLD, READ_NEW), (CLEAN_OLD, CLEAN_NEW)):
        if runner.count(old) != 1:
            raise SystemExit(f"launcher: expected text not found exactly once: {old[:60]!r}")
        runner = runner.replace(old, new)
    return runner
