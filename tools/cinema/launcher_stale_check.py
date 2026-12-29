"""Launcher old-pack check, applied by build_ogrowtest_pack.py (after launcher_receipt_fix) to a pack's copied launcher.

Twice (test h2 at 22:52 and test h8 at 02:26, 2026-12-23/24) --run uploaded a new pack while the camera was still
running the previous one: the battery had not come out, so the camera never ran the new pack, and --run printed the
previous load's receipt as if it were the new one. The camera's receipt lives in RAM (/tmp_bt/mlv2/receipt) and is
written only by a load, so it exists before an upload only if a pack was already loaded since the last battery pull.

The patched --run reads that file once (both path forms of --fetch-logs) right after mounting, before anything is
uploaded. If it is there (and not empty), it uploads nothing, leaves service mode as usual and tells the owner to do the Full Cold
Reset (exit code 3). If it is not there (any camera status on both reads), the run goes on exactly as before.
Read-only: no new write, upload or delete.
"""

LAUNCH_OLD = '''        jiritsu_cmd(senser, JIRITSU_MOUNT, b"\\x00\\x00", events)
        mounted = True
        uploaded_lib = True
'''
LAUNCH_NEW = '''        jiritsu_cmd(senser, JIRITSU_MOUNT, b"\\x00\\x00", events)
        mounted = True
        old_receipt = probe_old_receipt(senser, events)
        if old_receipt is not None:
            raise OldPackRunning(old_receipt)                    # nothing uploaded; the finally block cleans up
        uploaded_lib = True
'''

FUNC_ANCHOR = "def execute_ram_launch("
FUNC_NEW = '''class OldPackRunning(RuntimeError):
    """The camera still holds the receipt of an earlier load: a pack is running since the last battery pull."""

    def __init__(self, receipt: str):
        super().__init__("the camera is still running a pack loaded earlier")
        self.receipt = receipt


def probe_old_receipt(senser, events: list[dict]) -> str | None:
    """Read-only, before any upload: the camera's /tmp_bt/mlv2/receipt (RAM, written only by a load). One read per
    path form of --fetch-logs; text = a pack was loaded since the last battery pull, None = not there."""
    errors = []
    for via in FETCH_VIAS:
        try:
            jiritsu_cmd(senser, JIRITSU_SET_FILE_PATH,
                        b"\\x00" + (via + "/tmp_bt/mlv2/receipt").encode("ascii") + b"\\x00", events)
            text = jiritsu_cmd(senser, JIRITSU_GET_FILE2, GET_FILE2_ARGS, events).decode("utf-8", errors="replace")
        except JiritsuStatus as exc:
            errors.append(f"{via}: {exc.status:#010x}")
            continue
        if not text.strip():                                     # a load always writes lines: empty = not a receipt
            errors.append(f"{via}: empty")
            continue
        events.append({"t": _utc_now(), "event": "old_receipt_found", "receipt": text})
        return text
    events.append({"t": _utc_now(), "event": "old_receipt_none: " + "; ".join(errors)})
    return None


def execute_ram_launch('''

MAIN_OLD = '''    except Exception as exc:  # noqa: BLE001
        print(f"ERROR: {exc}", file=sys.stderr)
        exit_code = 1
    finally:
        log_path = args.bundle_dir / "a7m3_ram_test_log.json"
'''
MAIN_NEW = '''    except OldPackRunning as exc:
        first = exc.receipt.strip().splitlines()[:1]
        print("STOPPED, nothing uploaded: the camera is still running a pack loaded earlier"
              + (f" (its receipt: {first[0]})" if first else "") + ".", file=sys.stderr)
        print("The power switch alone keeps the old mods running, so a new pack would not take. Do the Full Cold "
              "Reset: power OFF -> battery out -> power switch ON 5 s -> OFF -> wait 10 s -> battery in. Press MENU: "
              "there must be no MODS tab. Then run this again.", file=sys.stderr)
        exit_code = 3
    except Exception as exc:  # noqa: BLE001
        print(f"ERROR: {exc}", file=sys.stderr)
        exit_code = 1
    finally:
        log_path = args.bundle_dir / "a7m3_ram_test_log.json"
'''


def add_stale_check(runner: str) -> str:
    if "def read_receipt(" not in runner:
        raise SystemExit("launcher: apply launcher_receipt_fix first (the old-pack check uses its read paths)")
    for old, new in ((LAUNCH_OLD, LAUNCH_NEW), (FUNC_ANCHOR, FUNC_NEW), (MAIN_OLD, MAIN_NEW)):
        if runner.count(old) != 1:
            raise SystemExit(f"launcher: expected text not found exactly once: {old[:60]!r}")
        runner = runner.replace(old, new)
    return runner
