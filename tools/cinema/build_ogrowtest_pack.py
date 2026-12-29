#!/usr/bin/env python3
"""Build the Open Gate HD 24p FRONT-END test pack (a12u) into experimental/opengate_hdfront/.

Base: the final pack 2026-12-22b (experimental/final_update_v2/MLV2.TAR, sha-pinned: loader core + 12 mods).
One change: OpenGate7M3.mod a10 -> a7mods-a12u, the HD test build (build_opengate_7m3.py --rowtest): a third menu
item "HD Test" (+16 fixed | Full fixed | FE stock). a12r-a12t raised 26 FE record 12 fields that sit after the
vertical scaler (record 28 shows which: gen_og_fhd.fe_class); every taller frame came up short. a12u raises only the
fields before the scaler: +16 rows, and the full 3:2 height (+208); FE stock = +16 rows with FE record 12 untouched
(control). XAVC S 4K 24p is R726 as in a10. NOT camera-tested. Every other entry is the final pack's own bytes. The
production root pack and the experimental cinema_update, final_update, final_update_v2, fntiles_update, opengate_fhd,
opengate_rowtest, opengate_hdbisect and opengate_hdmargin folders are checked unchanged.
Outputs: MLV2.TAR, libJit.so, manifest.json, run_a7m3_ram_test.py, BUILD_INFO.txt, SHA256SUMS.
With --hd60: the HD 60p test pack (a13t) into experimental/opengate_hd60/ (a12u's folder then protected too).
With --hd: the HD Open Gate test pack (a13u, the public build) into experimental/opengate_hd/ (a12u, a13t protected).
With --hd120: the HD 120p test pack (a14t) into experimental/opengate_hd120/ (every earlier pack protected; built at
commit 6a2b6f4, its pinned module no longer rebuilds from this tree).
With --hd120b: the HD 120p test pack 2 (a14u) into experimental/opengate_hd120b/ (every earlier pack protected; built at
commit cb4df82, its pinned module no longer rebuilds from this tree).
With --hd120c: the HD 120p test pack 3 (a14v) into experimental/opengate_hd120c/ (every earlier pack protected; built at
commit aa68fc4, its pinned module no longer rebuilds from this tree).
With --hd120d: the HD 120p test pack 4 (a14w) into experimental/opengate_hd120d/ (every earlier pack protected).
With --hudfix: the Cinema HUD red-frame clean-up test pack into experimental/hud_redframe/ = the a14w pack
(experimental/opengate_hd120d) with CinemaHUD.mod -> the red-frame clean-up build (every earlier pack protected).
With --hudblink: the same with the blink fix too, into experimental/hud_blink/ (hud_redframe protected).
With --hd120e: the HD 120p test pack 5 (a14x) into experimental/opengate_hd120e/ = experimental/hud_redframe (a14w +
the camera-verified Cinema HUD red-frame clean-up) with OpenGate7M3.mod a14w -> a14x (every earlier pack protected;
built at commit 240bbc2, its pinned module no longer rebuilds from this tree).
With --hd120f: the HD 120p test pack 6 (a14y, live-view readout) into experimental/opengate_hd120f/ =
experimental/hud_redframe with OpenGate7M3.mod a14w -> a14y (every earlier pack protected; built at commit 6a1c91b,
its pinned module no longer rebuilds from this tree).
With --final: the same bytes as the new final build 2026-12-23 into experimental/final_update_v3/ (all packs protected).
With --final4: the final build 2026-12-23b (v4) into experimental/final_update_v4/ = experimental/hud_redframe (final
v3's mods + the camera-verified Cinema HUD red-frame clean-up) with OpenGate7M3.mod a14w -> a15b (public build: 4K
24p R726, HD 24p / 30p / 60p FHD, HD 120p FHD120 = a14y's LV +180, switching by itself at Playback entries). Every
earlier pack protected (built at commit 325092f; its Open Gate a15b no longer rebuilds from this tree).
With --f120test: the Face Track 120p + Open Gate test pack into experimental/opengate_f120/ = experimental/final_update_v4
(camera-verified by the owner 2026-12-23) with OpenGate7M3.mod a15b -> a15c (Face Track 120p may stay ON). v4 and every
earlier pack protected.
With --final5: the final build 2026-12-23c (v5) into experimental/final_update_v5/ = experimental/final_update_v4 with
OpenGate7M3.mod a15b -> a15c (the experimental/opengate_f120 module, camera-verified by the owner: Face Track 120p
with Open Gate 120p). Every earlier pack protected.
With --hudpend: the Cinema HUD clean-up test pack into experimental/hud_pendfix/ = experimental/final_update_v5 with
CinemaHUD.mod -> Sony's "full redraws pending" count clean-up + render-paced blink (private repo issue #12 method),
and the launcher's receipt read fixed (3-byte GET_FILE2, issue #7). v5 and every earlier pack protected.
With --expo: the Exposure Info test pack into experimental/expo_info/ = experimental/final_update_v5 with CinemaHUD.mod ->
the hud_pendfix build + "Exposure Info" (layout H "EV scale", owner's pick 2026-12-23; micro line in short strips), and
the launcher's receipt read fixed. v5, hud_pendfix and every earlier pack protected.
(Earlier packs built by this script: a12r row test at commit d1a435f, a12s bisect at commit 6ff87c6, a12t margin
test at commit 991028d.)
"""
import hashlib
import io
import json
import re
import struct
import sys
import tarfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
import build_custom_pack as bcp  # noqa: E402
sys.path.insert(0, str(Path(__file__).resolve().parent))
from launcher_receipt_fix import fix_receipt_read  # noqa: E402
from launcher_stale_check import add_stale_check  # noqa: E402
from launcher_quiet_usb import stop_on_usb_gone  # noqa: E402

OUT = ROOT / "experimental" / "opengate_hdfront"
VERSION = "opengate-hd24-frontend-a12u"
BASE = ROOT / "experimental" / "final_update_v2"
BASE_TAR_SHA = "86d2715f3efd6ccf465101c3d7dd47c860bbeb8d3ae8a3a7dc9e8297dec99e14"
NAME = "OpenGate7M3.mod"
NEW = ROOT / "src" / "opengate_7m3" / "build_rowtest" / NAME
NEW_SHA = "c64b12da3dc831fcc2241716cfcc27464b10f94910b6a97f7538f996c6e89cee"     # a7mods-a12u HD front-end test
SHIPPED_SHA = "3ad4f7f128dc65e651a19aa40f9cd800d4b272d31df607016d7de36a330a0ddb"  # a10 in the final pack
PROD = ["MLV2.TAR", "libJit.so", "manifest.json", "run_a7m3_ram_test.py"]
KEEP = ["cinema_update", "final_update", "final_update_v2", "fntiles_update", "opengate_fhd", "opengate_rowtest",
        "opengate_hdbisect", "opengate_hdmargin"]
INFO = ["Open Gate HD 24p FRONT-END test pack (a12u) = final pack 2026-12-22b with OpenGate7M3.mod a10 -> a12u.",
        "Menu: Open Gate 3:2 -> HD Test +16 fixed | Full fixed | FE stock. XAVC S HD 24p at ON (6K OFF): +16 rows"
        " and +208 rows with only the FE fields before the vertical scaler raised; +16 rows with FE record 12"
        " stock. 4K 24p = R726.",
        "a12t on the camera: +4, +12, +16 spare all repeat every second frame, same 5 damaged bottom rows."]
if "--hd60" in sys.argv[1:]:
    # a13t HD 60p test pack (build_opengate_7m3.py --hd60): same base, OpenGate7M3.mod a10 -> a13t
    OUT = ROOT / "experimental" / "opengate_hd60"
    VERSION = "opengate-hd60-a13t"
    NEW = ROOT / "src" / "opengate_7m3" / "build_hd60" / NAME
    NEW_SHA = "89bd5516847cb54c058029ea21a2f83d407b7a16c33cdbf91ab164c42752580d"  # a7mods-a13t HD 60p test
    KEEP = KEEP + ["opengate_hdfront"]
    INFO = ["Open Gate HD 60p test pack (a13t) = final pack 2026-12-22b with OpenGate7M3.mod a10 -> a13t.",
            "Menu: Open Gate 3:2 -> HD60 Test +128 rows | Full P860 | Full P800. XAVC S HD 60p at ON (6K OFF): the a12u"
            " front-end recipe (camera-tested at HD 24p) on timing rows 18 + 19; +128 rows at the stock transfer pace"
            " (97.1 % of the 60p frame); +208 rows (3:2) at pace 860 (97.5 %) and 800 (90.7 %). 4K 24p = R726.",
            "a12u on the camera (HD 24p, tripod): Full fixed squeeze 1.184, 0 repeated frames, clean bottom rows."]
if "--hd" in sys.argv[1:]:
    # a13u HD Open Gate test pack (public build_opengate_7m3.py): same base, OpenGate7M3.mod a10 -> a13u
    OUT = ROOT / "experimental" / "opengate_hd"
    VERSION = "opengate-hd-a13u"
    NEW = ROOT / "src" / "opengate_7m3" / "build" / NAME
    NEW_SHA = "d99df769dec4f3323fb0a3d1880273dfe4d8a08d1e6580cf381060d947893394"  # a7mods-a13u public HD mode
    KEEP = KEEP + ["opengate_hdfront", "opengate_hd60"]
    INFO = ["Open Gate HD test pack (a13u) = final pack 2026-12-22b with OpenGate7M3.mod a10 -> a13u (public build).",
            "Menu unchanged from a10 (Open Gate, LV Desqueeze, 3/2 File Tag). At ON from Playback: XAVC S 4K 24p ="
            " R726; XAVC S HD 24p / 30p / 60p with 6K OFF = FHD (the a13t Full P800 table: front-end fix, +208 rows,"
            " transfer pace 800 on timing rows 18 + 19); XAVC S HD 24p with 6K ON = R726 through the 6K path (a12).",
            "a13t on the camera (HD 60p, tripod): Full P800 squeeze 1.182, 0 repeated frames, clean bottom rows. HD 24p"
            " and 30p at pace 800: not yet camera-tested (this pack's test)."]
if "--hd120" in sys.argv[1:]:
    # a14t HD 120p test pack (build_opengate_7m3.py --hd120): same base, OpenGate7M3.mod a10 -> a14t
    OUT = ROOT / "experimental" / "opengate_hd120"
    VERSION = "opengate-hd120-a14t"
    NEW = ROOT / "src" / "opengate_7m3" / "build_hd120" / NAME
    NEW_SHA = "128b82978c186bf3659b4c7ac5839a27b8ca792bfffd4cfd09812d7304afe671"  # a7mods-a14t HD 120p test
    KEEP = KEEP + ["opengate_hdfront", "opengate_hd60", "opengate_hd", "final_update_v3"]
    INFO = ["Open Gate HD 120p test pack (a14t) = final pack 2026-12-22b with OpenGate7M3.mod a10 -> a14t (= final"
            " build 2026-12-23 with Open Gate a13u -> a14t). NOT camera-tested.",
            "Menu: Open Gate 3:2 -> HD120 Test A +64 rows | L +148 rows | N +180 rows. XAVC S HD 120p at ON (6K OFF,"
            " Face Track 120p OFF): the a13u front-end recipe on the 120p stripes (FE records 6 + 1) and DFE lists;"
            " A = Sony's 120p timing 455 x 1320 (1.684:1); L = timing row 20 at 429 x 1400 (1.574:1); N = 420 x 1430"
            " (1.536:1). No 3:2 file tag. 4K 24p = R726. HD 24p / 30p / 60p Open Gate is not in this build.",
            "a13u on the camera: HD 24p / 30p / 60p 3:2 owner-verified 2026-12-23 (final build v3)."]
if "--hd120b" in sys.argv[1:]:
    # a14u HD 120p test pack (build_opengate_7m3.py --hd120 at the a14u tables): same base, OpenGate7M3.mod a10 -> a14u
    OUT = ROOT / "experimental" / "opengate_hd120b"
    VERSION = "opengate-hd120-a14u"
    NEW = ROOT / "src" / "opengate_7m3" / "build_hd120" / NAME
    NEW_SHA = "c11a296453d00dfcea2ffd046a639acf296dda8f0b21225003ba7f9f498de7e4"  # a7mods-a14u HD 120p test
    KEEP = KEEP + ["opengate_hdfront", "opengate_hd60", "opengate_hd", "final_update_v3", "opengate_hd120"]
    INFO = ["Open Gate HD 120p test pack 2 (a14u) = final pack 2026-12-22b with OpenGate7M3.mod a10 -> a14u (= final"
            " build 2026-12-23 with Open Gate a13u -> a14u). NOT camera-tested.",
            "Menu: Open Gate 3:2 -> HD120 Test 429 +72 rows | 420 +100 rows | 390 +204 rows. XAVC S HD 120p at ON (6K"
            " OFF, Face Track 120p OFF): the a14t stripe/list/window recipe with a shorter line so the readout ends no"
            " later than Sony's; timing row 20 (ROM, T14) and its side tables rt_t10 +0x12, rt_t18 / rt_t40 +0x04 /"
            " +0x10 / +0x18 written to match. No 3:2 file tag. 4K 24p = R726.",
            "a14t on the camera: +64 at 455 stuttered, 429 +148 and 420 +180 broke live view (S-Ele Refresh loop,"
            " AIF busy, ParamSetError 0x2206): the readout ended too close to the next frame."]
if "--hd120d" in sys.argv[1:]:
    # a14w HD 120p test pack 4 (build_opengate_7m3.py --hd120 at the a14w tables): same base, OpenGate7M3.mod a10 -> a14w
    OUT = ROOT / "experimental" / "opengate_hd120d"
    VERSION = "opengate-hd120-a14w"
    NEW = ROOT / "src" / "opengate_7m3" / "build_hd120" / NAME
    NEW_SHA = "7004a53785fa0560e9702711ccc468b87d8d855786dd26fd03cf3e55495f42d2"  # a7mods-a14w HD 120p test
    KEEP = KEEP + ["opengate_hdfront", "opengate_hd60", "opengate_hd", "final_update_v3", "opengate_hd120",
                   "opengate_hd120b", "opengate_hd120c"]
    INFO = ["Open Gate HD 120p test pack 4 (a14w) = final pack 2026-12-22b with OpenGate7M3.mod a10 -> a14w (= final"
            " build 2026-12-23 with Open Gate a13u -> a14w). NOT camera-tested.",
            "Menu: Open Gate 3:2 -> HD120 Test +64 rows 15:9 | +72 rows 15:9 | +64 rows 3:2. XAVC S HD 120p at ON (6K"
            " OFF, Face Track 120p OFF): R726's full stripe set on the 120p front-end stripes at Sony's 455 x 1320"
            " timing; the 15:9 choices use the CalcRC 15:9 case byte (0x33) so Sony keeps the full width (the 3:2 byte"
            " cut it to 0.891 on the camera). No 3:2 file tag. 4K 24p = R726.",
            "+64 rows 3:2 = a14v's camera-verified 455 +64 (docs/OPENGATE_HD120_PLAN.md 3e / 3f)."]
if "--hd120c" in sys.argv[1:]:
    # a14v HD 120p test pack 3 (build_opengate_7m3.py --hd120 at the a14v tables): same base, OpenGate7M3.mod a10 -> a14v
    OUT = ROOT / "experimental" / "opengate_hd120c"
    VERSION = "opengate-hd120-a14v"
    NEW = ROOT / "src" / "opengate_7m3" / "build_hd120" / NAME
    NEW_SHA = "076adc55901d5849c75281281649eb76d2930b97d144d4f4aeb2c7d897974fcc"  # a7mods-a14v HD 120p test
    KEEP = KEEP + ["opengate_hdfront", "opengate_hd60", "opengate_hd", "final_update_v3", "opengate_hd120",
                   "opengate_hd120b"]
    INFO = ["Open Gate HD 120p test pack 3 (a14v) = final pack 2026-12-22b with OpenGate7M3.mod a10 -> a14v (= final"
            " build 2026-12-23 with Open Gate a13u -> a14v). NOT camera-tested.",
            "Menu: Open Gate 3:2 -> HD120 Test 455 +64 rows | 420 +100 rows | 390 +204 rows. XAVC S HD 120p at ON (6K"
            " OFF, Face Track 120p OFF): R726's full stripe set on the 120p front-end stripes (records 6 + 1: full"
            " height +X, half +X/2, quarter +X/4, V step scaled), 120p DFE lists, sensor window; the two shorter-line"
            " choices also write timing row 20 and its side tables. No 3:2 file tag. 4K 24p = R726.",
            "a14t / a14u failed (AIF busy loop): they kept 26 stripe fields at Sony's height with the single-record rule;"
            " in every scaled stripe record those fields sit before the scaler (docs/OPENGATE_HD120_PLAN.md 3d)."]
if "--hudfix" in sys.argv[1:]:
    # Cinema HUD red-frame clean-up (camera 2026-12-23: the frame stayed after a recording, Open Gate OFF), on top of
    # the a14w pack so the same load can also run the untested +72 rows 15:9.
    OUT = ROOT / "experimental" / "hud_redframe"
    VERSION = "hud-redframe-on-a14w"
    BASE = ROOT / "experimental" / "opengate_hd120d"
    BASE_TAR_SHA = "bb54d95cec10199c91fba462ede929d7f2dc1631abef2d5a85783702f6630fbe"
    NAME = "CinemaHUD.mod"
    NEW = ROOT / "src" / "cinema_hud" / "build" / NAME
    NEW_SHA = "ad1b887d881fdf772ae47a16f77c6e9e6affd7455c61d20b5361a13943c16bbf"     # red-frame clean-up
    SHIPPED_SHA = "e21eaffef816f8240c438773ad45e4eba7be1e77772610d7940c2812adf92074"  # Cinema HUD a19 in every pack
    KEEP = KEEP + ["opengate_hdfront", "opengate_hd60", "opengate_hd", "final_update_v3", "opengate_hd120",
                   "opengate_hd120b", "opengate_hd120c", "opengate_hd120d"]
    INFO = ["Cinema HUD red-frame test pack = Open Gate HD 120p test pack 4 (a14w, experimental/opengate_hd120d) with"
            " CinemaHUD.mod a19 -> the red-frame clean-up build. NOT camera-tested.",
            "Cinema HUD: when the red frame goes off (recording ends, or a blink-off phase), the next 4 renders ask"
            " Sony to repaint the whole screen (libObj +0x5e1320, the full-redraw request the Fn tiles already use),"
            " so the old red lines no longer stay on the LCD. Every other entry is the a14w pack's own bytes.",
            "Open Gate = a14w: HD120 Test +64 rows 15:9 (camera-verified 2026-12-23) | +72 rows 15:9 (untested) |"
            " +64 rows 3:2."]
if "--hudblink" in sys.argv[1:]:
    # Cinema HUD red-frame clean-up + blink that flips at Sony's renders (camera 2026-12-23: with Blink on the frame
    # blinked a while, then stayed), on the a14w pack like --hudfix.
    OUT = ROOT / "experimental" / "hud_blink"
    VERSION = "hud-blink-on-a14w"
    BASE = ROOT / "experimental" / "opengate_hd120d"
    BASE_TAR_SHA = "bb54d95cec10199c91fba462ede929d7f2dc1631abef2d5a85783702f6630fbe"
    NAME = "CinemaHUD.mod"
    NEW = ROOT / "src" / "cinema_hud" / "build" / NAME
    NEW_SHA = "244a225b20f1f92da45c1134fc77f1c839a5d6e4571ee7b962c77bc576cc2633"     # clean-up + render blink
    SHIPPED_SHA = "e21eaffef816f8240c438773ad45e4eba7be1e77772610d7940c2812adf92074"  # Cinema HUD a19 in every pack
    KEEP = KEEP + ["opengate_hdfront", "opengate_hd60", "opengate_hd", "final_update_v3", "opengate_hd120",
                   "opengate_hd120b", "opengate_hd120c", "opengate_hd120d", "hud_redframe"]
    INFO = ["Cinema HUD blink test pack = Open Gate HD 120p test pack 4 (a14w, experimental/opengate_hd120d) with"
            " CinemaHUD.mod a19 -> red-frame clean-up + render-driven blink. NOT camera-tested.",
            "Cinema HUD: the red-frame clean-up of experimental/hud_redframe (camera-verified 2026-12-23: the frame"
            " goes away after a recording) plus Blink flipping at a Sony render once 450 ms have passed since the last"
            " flip, instead of a 500/500 ms clock that matched Sony's once-a-second renders while recording.",
            "Open Gate = a14w: HD120 Test +64 rows 15:9 | +72 rows 15:9 (both camera-verified 2026-12-23) | +64 rows 3:2."]
if "--hd120e" in sys.argv[1:]:
    # a14x HD 120p test pack 5: does a shorter sensor line fail with the rows that work at Sony's line (W64)?
    OUT = ROOT / "experimental" / "opengate_hd120e"
    VERSION = "opengate-hd120-a14x"
    BASE = ROOT / "experimental" / "hud_redframe"
    BASE_TAR_SHA = "524ea5ca7373170d3fa5e074ad3bdb13fdb3f57bca9dcb9d4c6befc376b0ff2d"
    NEW = ROOT / "src" / "opengate_7m3" / "build_hd120" / NAME
    NEW_SHA = "92c5e526828d4f28e52b273b3674509e4cf866301a8826468466bb65f45acdd5"  # a7mods-a14x HD 120p test
    SHIPPED_SHA = "7004a53785fa0560e9702711ccc468b87d8d855786dd26fd03cf3e55495f42d2"  # a14w in hud_redframe
    KEEP = KEEP + ["opengate_hdfront", "opengate_hd60", "opengate_hd", "final_update_v3", "opengate_hd120",
                   "opengate_hd120b", "opengate_hd120c", "opengate_hd120d", "hud_redframe", "hud_blink"]
    INFO = ["Open Gate HD 120p test pack 5 (a14x) = experimental/hud_redframe (a14w + Cinema HUD red-frame clean-up,"
            " camera-verified) with OpenGate7M3.mod a14w -> a14x. NOT camera-tested.",
            "Menu: Open Gate 3:2 -> HD120 Test 420 +64 rows | 429 +64 rows | +72 rows 15:9. XAVC S HD 120p at ON (6K OFF,"
            " Face Track 120p OFF): the rows of the clean W64 with a shorter sensor line (420 x 1430, 429 x 1400; timing"
            " row 20 + side tables as a14u / a14v), and the W72 keeper (455 x 1320). All with the CalcRC 15:9 byte."
            " No 3:2 file tag. 4K 24p = R726.",
            "Question: does a shorter line fail by itself (sensor timing class: next route = the live-view sensor"
            " family) or only with more rows (front-end pace: W72 is about the 120p ceiling)?"]
if "--hd120f" in sys.argv[1:]:
    # a14y HD 120p test pack 6: 120p on Sony's live-view sensor readout (column 5 copy) at 420 x 1430
    OUT = ROOT / "experimental" / "opengate_hd120f"
    VERSION = "opengate-hd120-a14y"
    BASE = ROOT / "experimental" / "hud_redframe"
    BASE_TAR_SHA = "524ea5ca7373170d3fa5e074ad3bdb13fdb3f57bca9dcb9d4c6befc376b0ff2d"
    NEW = ROOT / "src" / "opengate_7m3" / "build_hd120" / NAME
    NEW_SHA = "d95a928bfc7707812e3c799e0f647f2bbbd89adcc8c9be761273548247924b14"  # a7mods-a14y HD 120p test
    SHIPPED_SHA = "7004a53785fa0560e9702711ccc468b87d8d855786dd26fd03cf3e55495f42d2"  # a14w in hud_redframe
    KEEP = KEEP + ["opengate_hdfront", "opengate_hd60", "opengate_hd", "final_update_v3", "opengate_hd120",
                   "opengate_hd120b", "opengate_hd120c", "opengate_hd120d", "hud_redframe", "hud_blink",
                   "opengate_hd120e"]
    INFO = ["Open Gate HD 120p test pack 6 (a14y) = experimental/hud_redframe (a14w + Cinema HUD red-frame clean-up,"
            " camera-verified) with OpenGate7M3.mod a14w -> a14y. NOT camera-tested.",
            "Menu: Open Gate 3:2 -> HD120 Test LV +180 rows | LV +72 rows | 462 +32 rows. XAVC S HD 120p at ON (6K OFF,"
            " Face Track 120p OFF). LV = Sony's live-view sensor readout (column 5 copy in the free column 19, mode 20"
            " column word 17 -> 19) at 420 x 1430: +180 (~98% of 3:2, CalcRC 3:2 byte) / +72 (W72's rows, 15:9 byte)."
            " 462 +32 = HD readout on a longer line (timing-write check). No 3:2 file tag. 4K 24p = R726.",
            "a14x (opengate_hd120e): the HD readout can't run a shorter line (CamCore Start Error 0x820a); W72 is"
            " the 120p keeper (in hud_redframe)."]
if "--f120test" in sys.argv[1:]:
    # Owner 2026-12-23: "we gotta patch the face tracking in opengate 120p bro. we need it"
    OUT = ROOT / "experimental" / "opengate_f120"
    VERSION = "opengate-f120-test-a15c"
    BASE = ROOT / "experimental" / "final_update_v4"
    BASE_TAR_SHA = "70f151954565a4cea4d361b83860a9c349d8d4719ec9fb7da4c40f8e4d7de870"
    NEW = ROOT / "src" / "opengate_7m3" / "build" / NAME
    NEW_SHA = "636dce7fe660087a49677b8380f7b1d106340d7132d0549fd8b27eff1a6f3712"  # a7mods-a15c public
    SHIPPED_SHA = "9ea6da28cada9e54d12bb0da3b207ab7f418304eb06c25adddcc0193905719a0"  # a15b in final_update_v4
    KEEP = KEEP + ["opengate_hdfront", "opengate_hd60", "opengate_hd", "final_update_v3", "opengate_hd120",
                   "opengate_hd120b", "opengate_hd120c", "opengate_hd120d", "hud_redframe", "hud_blink",
                   "opengate_hd120e", "opengate_hd120f", "final_update_v4"]
    INFO = ["Face Track 120p + Open Gate TEST pack = final build 2026-12-23b (v4, camera-verified by the owner) with"
            " OpenGate7M3.mod a15b -> a7mods-a15c. NOT camera-tested.",
            "a15c: Face Track 120p may stay ON with Open Gate (any mode, HD 120p included). The lockout was a precaution"
            " of the first port; og_footprints: no byte written or checked by both. Face Track's 5 av-cam sites are"
            " still read and logged (f120=on); a map error still refuses; turning Face Track OFF/ON while Open Gate is"
            " ON rewrites nothing (same_tables). Everything else is a15b."]
elif "--final5" in sys.argv[1:]:
    # Final pack 2026-12-23c (v5). Owner: "dont mind. its all working anyway. lets build v5"
    OUT = ROOT / "experimental" / "final_update_v5"
    VERSION = "final-update-20261223c"
    BASE = ROOT / "experimental" / "final_update_v4"
    BASE_TAR_SHA = "70f151954565a4cea4d361b83860a9c349d8d4719ec9fb7da4c40f8e4d7de870"
    NEW = ROOT / "src" / "opengate_7m3" / "build" / NAME
    NEW_SHA = "636dce7fe660087a49677b8380f7b1d106340d7132d0549fd8b27eff1a6f3712"  # a7mods-a15c public
    SHIPPED_SHA = "9ea6da28cada9e54d12bb0da3b207ab7f418304eb06c25adddcc0193905719a0"  # a15b in final_update_v4
    KEEP = KEEP + ["opengate_hdfront", "opengate_hd60", "opengate_hd", "final_update_v3", "opengate_hd120",
                   "opengate_hd120b", "opengate_hd120c", "opengate_hd120d", "hud_redframe", "hud_blink",
                   "opengate_hd120e", "opengate_hd120f", "final_update_v4", "opengate_f120"]
    INFO = ["Final build 2026-12-23c (12 mods) = final build 2026-12-23b (v4, owner-verified) with OpenGate7M3.mod"
            " a15b -> a7mods-a15c. See README.md.",
            "a15c: Face Track 120p may stay ON with Open Gate in every mode (the lockout was a first-port precaution; no"
            " byte written or checked by both). Camera 2026-12-23 (experimental/opengate_f120, same module): HD 120p Open"
            " Gate with Face Track ON, face boxes on faces at the top and bottom of the frame, 120p clip with no repeated"
            " frames. Known: Sony's log repeats 'Open: ERR_DMM_RET_CODE!: -5' + 'FATAL! Sequence_HfrMovieSplit.cpp:422'"
            " in that combination (no visible effect; whether Face Track alone does it is not checked).",
            "Everything else is v4 byte for byte."]
elif "--final4" in sys.argv[1:]:
    # Final pack 2026-12-23b (v4): Open Gate HD 120p 3:2 (owner: "make new final pack with 120p and red frame fix")
    OUT = ROOT / "experimental" / "final_update_v4"
    VERSION = "final-update-20261223b"
    BASE = ROOT / "experimental" / "hud_redframe"
    BASE_TAR_SHA = "524ea5ca7373170d3fa5e074ad3bdb13fdb3f57bca9dcb9d4c6befc376b0ff2d"
    NEW = ROOT / "src" / "opengate_7m3" / "build" / NAME
    NEW_SHA = "9ea6da28cada9e54d12bb0da3b207ab7f418304eb06c25adddcc0193905719a0"  # a7mods-a15b public
    # Cinema HUD red-frame clean-up (ad1b887d, camera-verified) + the HD Open Gate check for the guide geometry
    EXTRA = [("CinemaHUD.mod", ROOT / "src" / "cinema_hud" / "build" / "CinemaHUD.mod",
              "2eda7b20a772aee3442808fbbedeac6db0a537d4ce0b4c4273b584f443245769",
              "ad1b887d881fdf772ae47a16f77c6e9e6affd7455c61d20b5361a13943c16bbf")]
    SHIPPED_SHA = "7004a53785fa0560e9702711ccc468b87d8d855786dd26fd03cf3e55495f42d2"  # a14w in hud_redframe
    KEEP = KEEP + ["opengate_hdfront", "opengate_hd60", "opengate_hd", "final_update_v3", "opengate_hd120",
                   "opengate_hd120b", "opengate_hd120c", "opengate_hd120d", "hud_redframe", "hud_blink",
                   "opengate_hd120e", "opengate_hd120f"]
    INFO = ["Final build 2026-12-23b (12 mods) = final build 2026-12-23 (v3) with Cinema HUD -> the red-frame clean-up"
            " (camera-verified 2026-12-23, experimental/hud_redframe) and OpenGate7M3.mod a13u -> a7mods-a15b. See"
            " README.md.",
            "new: Open Gate 3:2 in XAVC S HD 120p (mode FHD120 = test a14y LV +180: Sony's live-view sensor readout at"
            " 420 x 1430, +180 rows; camera-verified 2026-12-23 in experimental/opengate_hd120f: 97.8 % x 97.7 % of a"
            " 3:2 photo, squeeze 1.183), now with the 3:2 file tag. 4K 24p R726 and HD 24p / 30p / 60p: the same"
            " tables as v3 (unit for unit).",
            "a15: Open Gate follows the Record Setting by itself: at each Playback entry a changed Record Setting, 6K or"
            " Face Track 120p restores the held mode and applies the matching one (every check of a manual ON; a"
            " failed switch stops switching until the next manual ON; an unsupported setting leaves it idle).",
            "a15b: while Playback stays open (Record Setting changed from MENU in Playback) the check also runs about once"
            " a second, so the switch happens before movie mode. A Record Setting changed in movie mode runs the new drive"
            " on the old mode's values until Playback (camera 2026-12-23: 60p -> 120p half-screen glitch, AIF errors).",
            "Cinema HUD 2eda7b20 = ad1b887d (red-frame clean-up, camera-verified) + Guide Area Auto also detects HD Open"
            " Gate (FHD / FHD120 front-end words, read-only): camera 2026-12-23 the grid used the 16:9 geometry in HD"
            " Open Gate (hud_og 01620c60). The parked render-paced blink is compiled out (HUD_BLINK_RENDERS=0).",
            "not seen on camera with this exact module: the auto switch, the combined table (HD and 120p in one build; every mode now"
            " also checks the other's sites as stock before it writes), the 120p 3:2 file tag and the 120p power-on"
            " repair."]
elif "--final" in sys.argv[1:]:
    # Final pack 2026-12-23 (v3): the a13u test pack's exact bytes (owner: "i tested it and its all working"),
    # written as the new final build; every earlier pack is protected.
    OUT = ROOT / "experimental" / "final_update_v3"
    VERSION = "final-update-20261223"
    NEW = ROOT / "src" / "opengate_7m3" / "build" / NAME
    NEW_SHA = "d99df769dec4f3323fb0a3d1880273dfe4d8a08d1e6580cf381060d947893394"  # a7mods-a13u, camera-tested
    KEEP = KEEP + ["opengate_hdfront", "opengate_hd60", "opengate_hd"]
    INFO = ["Final build 2026-12-23 (12 mods) = final build 2026-12-22b with OpenGate7M3.mod a10 -> a7mods-a13u. See"
            " README.md.",
            "new: Open Gate 3:2 in XAVC S HD 24p / 30p / 60p (Sony's HD drives, 6K OFF), camera-verified by the owner"
            " 2026-12-23 (test pack experimental/opengate_hd, same MLV2.TAR bytes); 4K 24p R726 and HD 24p via 6K"
            " unchanged.",
            "not seen on camera: the power-on repair (Playback after power OFF/ON) with the HD table."]

if "--hudpend" in sys.argv[1:]:
    # Owner 2026-12-23: "do both but must stay in private in our private build only" (private repo issues #12, #7)
    OUT = ROOT / "experimental" / "hud_pendfix"
    VERSION = "hud-pendfix-on-v5"
    BASE = ROOT / "experimental" / "final_update_v5"
    BASE_TAR_SHA = "03abe2cbae3dd8e9b42f07ebbee8a16cd2c7261ccb65d3e59472d71e2d5a956b"
    NAME = "CinemaHUD.mod"
    NEW = ROOT / "src" / "cinema_hud" / "build" / NAME
    NEW_SHA = "3a4a16dbc1b7de34d138e5270a4d946853975301ff712ecc8191e26d2fb1547c"     # pending-count clean-up
    SHIPPED_SHA = "2eda7b20a772aee3442808fbbedeac6db0a537d4ce0b4c4273b584f443245769"  # Cinema HUD in v4/v5
    KEEP = KEEP + ["opengate_hdfront", "opengate_hd60", "opengate_hd", "final_update_v3", "opengate_hd120",
                   "opengate_hd120b", "opengate_hd120c", "opengate_hd120d", "hud_redframe", "hud_blink",
                   "opengate_hd120e", "opengate_hd120f", "final_update_v4", "opengate_f120", "final_update_v5"]
    RECEIPT_FIX = True
    INFO = ["Cinema HUD clean-up TEST pack = final build 2026-12-23c (v5, owner-verified) with CinemaHUD.mod -> the"
            " 'full redraws pending' clean-up build, and the launcher's receipt read fixed. NOT camera-tested.",
            "Cinema HUD: when the red frame goes off (recording ends, or a blink-off phase), the render callback sets"
            " Sony's one-byte 'full redraws pending' count (libObj +0x12f3430) to 1 if it is 0, and Sony's next render"
            " repaints the whole screen (method from the private repo's issue #12). Used only if Sony's reader,"
            " count-down and render code hold the 4.04 bytes; otherwise the v5 clean-up runs. Blink: the render-paced"
            " phase (flips at a render >= 450 ms after the last flip) instead of v5's 500 ms clock.",
            "Launcher: the receipt read after the upload used a 1-byte GET_FILE2 body that the camera always rejects"
            " (0x10000201), so --run never showed the camera's result; it now uses the 3-byte body of --fetch-logs,"
            " reads up to 3 times until the receipt has a final line, and reports a refusal (issue #7;"
            " tools/cinema/launcher_receipt_fix.py).",
            "Every other entry is v5's own bytes."]

if "--expo" in sys.argv[1:]:
    # Owner 2026-12-23: design D ("micro line") picked for our own shutter / ISO / aperture readout. Private.
    OUT = ROOT / "experimental" / "expo_info"
    VERSION = "expo-info-h9-on-v5"
    STALE_CHECK = True        # --run stops if the camera still runs an earlier pack (no battery pull)
    BASE = ROOT / "experimental" / "final_update_v5"
    BASE_TAR_SHA = "03abe2cbae3dd8e9b42f07ebbee8a16cd2c7261ccb65d3e59472d71e2d5a956b"
    NAME = "CinemaHUD.mod"
    NEW = ROOT / "src" / "cinema_hud" / "build" / NAME
    NEW_SHA = "8ebde067d02e5892533f8851b5e759df5d9d98a7f000336df315dafaf9b741f9"     # Exposure Info H g + Sony Info h9 (hide before draw)
    SCAN_LOGS = True
    SHIPPED_SHA = "2eda7b20a772aee3442808fbbedeac6db0a537d4ce0b4c4273b584f443245769"  # Cinema HUD in v4/v5
    KEEP = KEEP + ["opengate_hdfront", "opengate_hd60", "opengate_hd", "final_update_v3", "opengate_hd120",
                   "opengate_hd120b", "opengate_hd120c", "opengate_hd120d", "hud_redframe", "hud_blink",
                   "opengate_hd120e", "opengate_hd120f", "final_update_v4", "opengate_f120", "final_update_v5",
                   "hud_pendfix"]
    RECEIPT_FIX = True
    INFO = ["Exposure Info TEST pack = final build 2026-12-23c (v5, owner-verified) with CinemaHUD.mod -> the hud_pendfix"
            " build (not camera-tested) + Exposure Info, and the launcher's receipt read fixed. NOT camera-tested.",
            "Cinema HUD -> Exposure Info (new 5th item, default Off): our own exposure readout in an opaque black strip"
            " from the bottom of the picture to the bottom of the LCD, over Sony's exposure line. Layout H 'EV scale'"
            " when the strip has 52+ rows (16:9 video, Open Gate LV Top): shutter + iris left, ISO right (16 px white),"
            " a -2..+2 EV scale between them (the movie-mode limit) with an amber marker and value (14 px); the micro line"
            " ('1/50 · F2.8 · ISO 800 · +0.3', 14 px) in the 26-row strip of Open Gate centred. Own stroke font."
            " Movie mode live view only, hidden under Sony menus. Values from Sony's own viewUnified2 getters (shutter,"
            " ISO, aperture, exposure comp.), each used only if its first bytes match 4.04, read on Sony's UI thread"
            " inside the render at most every 100 ms; each raw value logged on its own line when it changes (hud_exp_*).",
            "Build b (after camera test a, 12-23): scale -2..+2 instead of -3..+3 (the dial's +-3 read back as +-2.0,"
            " Sony's movie limit), and one log line per changed value instead of five (test a filled the 400 lines"
            " before the probe step).",
            "Test c (after camera test b, 12-23): the seven probe getters are gone (test b: picture profile and frame"
            " rate never moved; ids 0x151-0x158 are image size). New model reader: Sony's own settings query"
            " (CmnViewModelIfWrapper::getModelInfo + libObj ParamList ctor / get / dtor), each used only if its first"
            " bytes match 4.04 (hud_exp_fp 0007fffe = all 18 parts), always with a list it constructed and destructed.",
            "White balance drawn: right of ISO in layout H, at the end of the micro line ('AWB', 'DAY', 'SHADE',"
            " 'CLOUD', 'TUNG', 'FL-1'..'FL+2', 'FLASH', 'UW', '5600K' for C.Temp., 'C1'..'C3'), read every third"
            " read (about 3 times a second) from '@M00B' group 0x13 ids 0x138 / 0x141; hud_exp_wb = mode << 16 | K/100.",
            "Settings scan (logged only): 217 groups of 6 models that Sony's own code reads (fixed list,"
            " src/cinema_hud/expo_scan_slots.h), 6 groups per read when not recording, a pass every ~4 s; a group is"
            " written when first seen and when it changes (at most 12 times per group per ON; a group that changes on 3"
            " passes in a row is muted after one 'zz' line) to /tmp_bt/mods/cinema_sc0..15.log (~15 kB each). Runs only if Sony's get() returns an element of the list's"
            " own array (hud_sc_walk 0001xxxx). Purpose: find which values follow Picture Profile, Record Setting and"
            " battery for the top bar (test d).",
            "Test d (after camera test c, 12-23: WB labels confirmed, PP found at 'model/CAMERA' 0x4a id 0x275):"
            " picture profile drawn at the strip's top-left in layout H ('PP10', 'PP OFF'; 14 px) and after WB on the"
            " micro line, read with WB every third read (hud_exp_pp). Scan 16 groups per read (6 ms budget) instead of 6:"
            " Sony redraws only ~1.7 times/s in movie standby, so test c's pass took ~22 s; now ~9 s. Pass lines carry"
            " the movie model name and time.",
            "Test e (after camera test d, 12-23: PP read right, but design H puts it in the top bar; the scan muted the"
            " record-quality group 0x6f because of heap addresses): PP no longer drawn (still read and logged,"
            " hud_exp_pp). The scan's change check skips address values (types 2, 3, 6) and reads type 5 by its low"
            " byte; a group is muted after 5 changed passes in a row instead of 3; a 'gap <ms>' line marks each return"
            " from a menu, Playback or recording (4 s or more without a scan step).",
            "Test f (after camera test e, 12-23: record setting found at movie model group 0x0a ids 0x206 / 0x207 /"
            " 0x200; battery % at 'model/POWER' group 1 id 0x10c, Sony's battery icon's own query): design H's top bar"
            " over the 60 rows above the 16:9 picture, 12 px grey: 'HD 24P' / '4K 30P' / 'HD 120P' left; 'PP8', a battery"
            " outline filled to the level and '72%' right. Drawn only while the battery % reads (then it covers Sony's top"
            " icons); not in Open Gate LV Desqueeze (no rows above the picture). Record setting read with WB every third"
            " read (hud_exp_rec = size << 16 | rate << 8 | bitrate class), battery every sixth (hud_exp_bat = index << 16"
            " | %). The battery query builds its one request element the way Sony's icon does (its clone helper +"
            " ParamList::add; the list's destructor deletes it); 3 more fingerprints (hud_exp_fp 003ffffe = all 21 parts)."
            " If the list does not take the element: hud_exp_bbad and no more battery reads this ON.",
            "Test g (after camera test f, 12-23: labels, PP and battery % exact; owner picked 'Top A' and 'Centred A'"
            " for Open Gate): the top info also shows with Open Gate LV Desqueeze Centred, in the 26-row black band above"
            " the picture, and with LV Desqueeze Top as a 12 px row inside the 52-row strip, above shutter / ISO (left at"
            " x 20, right ending at x 622). Nothing is drawn over the picture.",
            "Test h (after camera test g, 12-23: owner wants Sony's own movie live-view items gone so only our readout"
            " shows): Cinema HUD -> Sony Info (new 6th item, default Show). Hide (acts only while Exposure Info is On)"
            " hides 14 Sony item classes in the movie live view: shutter, F, EV, ISO, the two dial guides, STBY/REC,"
            " the two record-time labels, the movie exposure-mode icon, the rec battery icon and level, the movie card"
            " icon and the audio meter. Done by Sony's own UI: one loader hook on libObj Widget::setMode (+0x5e255c,"
            " the loader checks its 12 stock bytes) turns that item's mode into Sony's own 'hidden' mode 3, only while"
            " Sony's movie rec view is open (getMovieModeStatus) and no playback is (getCurrentViewPbBase), both only"
            " if their bytes match 4.04 (hud_si_fp 00000003). Items come back the next time Sony sets their mode with"
            " Show (DISP, mode dial). Each hidden / kept item is logged once per ON with its Sony widget ID and up to 6"
            " parent IDs (hud_si / hud_si_w / hud_si_a, totals hud_si_n), written outside setMode.",
            "Test h2 (camera test h, 12-23: Hide had no visible effect; Sony's model said hidden for 136 items, yet every"
            " item stayed on screen with live values: the mode was changed while Sony was still building the screen)."
            " Now setMode leaves Sony's build alone and only records the item (widget, Sony's widget ID, the mode Sony"
            " asked). Hiding happens afterwards, in the HUD's step right after a screen update (Sony's UI thread): Sony's"
            " own setMode(item, 3), at most 16 items per step, then Sony's 'full redraws pending' count so the next"
            " render repaints the whole screen. Show, Exposure Info Off, photo mode, playback or the HUD switched OFF:"
            " Sony's own setMode(item, the mode Sony asked) brings each item back at once. A second loader hook on"
            " libObj Widget::~Widget (+0x5e25f8, the loader checks its 12 stock bytes; its two PC-relative loads are"
            " replayed in the stub) drops destroyed items, and each item's vtable and widget ID are checked again before"
            " any call. Log: hud_si (class, mode before, visible bit before/after), hud_si_n (hidden / shown again),"
            " hud_si_t (tracked / table full), hud_si_r and hud_si_rv (items that came back by themselves).",
            "Test h3 (camera test h2, 12-23: the hiding works, the EVF went clean and the audio meters went on the LCD,"
            " but the LCD shooting screen draws WB, focus, PP, DRO, card remaining and record format with other item"
            " classes). Hide now covers 48 classes: the 14 plus 34 status classes of Sony's shooting layouts"
            " (master_camera.uxc), each with the same setMode / reset / default-mode slots. Warnings, focus frames, MF /"
            " zoom bars, histogram, grid / markers and photo-only items stay Sony's. Table 128 items (was 64); log"
            " hud_si_cs / hud_si_cs2 (classes seen) and hud_si_ch / hud_si_ch2 (classes hidden). Also: during movie"
            " playback the screen stays see-through, so the strip and guides kept drawing; now Sony's view-status"
            " getters stop the guides over a playback view and keep the Exposure Info strip to the movie live view"
            " (log hud_allow: 3 both, 1 guides only, 0 none).",
            "Test h4 (camera test h3, 12-23: the EVF went clean, but on the LCD only the audio meters went and Sony's"
            " shutter value still followed the dial; the log shows only 18-19 items per screen reach setMode, WB /"
            " focus / PP / DRO / card / format never do: the LCD's items were built before the mod loaded). Once a"
            " second while Hide applies, the HUD's step (Sony's UI thread) walks Sony's widget tree read-only with"
            " Sony's own libObj Widget::getParent / getPrevSibling / getNextSibling / getFirstChild (each used only if"
            " its bytes and its node helpers' bytes match 4.04, hud_si_fp bit 2): from each tracked item up to its top,"
            " to the first of the top's siblings, then every item below them (at most 1024 items, 24 levels). Items of"
            " the 48 classes not already hidden by Sony are tracked and hidden exactly like the setMode ones; Show"
            " gives each the mode it had when found. Every read stays inside Sony's objects (all WidgetBase classes are"
            " over 0x13c bytes; the node's child-list virtual only returns node + 0x10). Log: hud_st_w (walk, items),"
            " hud_st_r (tops), hud_st_ms (walk ms), hud_st / hud_stx + hud_stn (census per class: vtable, items,"
            " visible; the first 4 different ones), hud_st_a (items added), hud_st_b (walk cut short), hud_st_mx.",
            "Test h5 (camera test h4, 12-23: the walk ran in 1-2 ms and every item of the 48 classes it met went off the"
            " LCD, but it stopped at 1024 items and Picture Profile, Picture Effect, the remote / card / AF / SteadyShot"
            " icons and a 0:00 stayed). 22 more classes (70 in all, a second list hud_si_vt2): PictureProfile,"
            " ArtFilter, RemoteControl, MediaMovieDualRec, LabelMovieRemainRelayRec, AfPoint, SmileShutter,"
            " MovieFileFormat, CautionSteady, Bluetooth, NFC, Airplane, LocationInfo, Copyright, transfer status,"
            " smartphone control, SLog display assist, SteadyShotBody, the two S&Q items and the two card-writing"
            " animations, each with the same setMode / reset / default-mode slots. The walk no longer goes below a"
            " viewUnified2 item whose visible bit is 0 (Sony doesn't draw it or its children), up to 2048 items and 32"
            " levels; its census counts an item as on screen only if every item above it is (hud_st_p = subtrees"
            " skipped). Class lookup by a hash built at ON (hook and walk); class masks in three words"
            " (hud_si_cs3 / hud_si_ch3); hud_si_ob = Sony's getParent address this boot.",
            "Test h6 (camera test h5, 12-24: only a 0:00 stayed, but after DISP Sony's full screen showed for up to a"
            " second before going). The walk runs at every hud_step (after each render), 200 ms apart only after a walk"
            " of 4 ms or more, and keeps hiding while a census is being logged; 64 hides per step. A census is logged"
            " only when a walk found nothing new (6 at most, 500 ms apart), followed by up to 16 items still on screen"
            " that are not containers: hud_sv (vtable), hud_svw (widget ID), hud_svp / hud_svpw (parent), hud_svq"
            " (grandparent).",
            "Test h7 (camera test h6, 12-24: DISP now hides almost at once; only a 0:00 stayed, bottom left in Open Gate"
            " Top and Centred, gone while recording; owner asked for our own recording time). The 0:00 is hidden by its"
            " place: a PAS_LabelFixedFont right on a libObj LayoutMaster under a WidgetNode (the one item still drawn in"
            " every h6 census), only when it is the only such label on screen, has stayed 2 walks and 250 ms, and no"
            " Sony menu was on the plane meanwhile (the Fn menu uses the same label kind); Sony's setMode keeps it"
            " hidden, Show / OFF give it back (hud_si_l, hud_si_lp / hud_si_lq = its parent's children, hud_si_l2 = more"
            " than one candidate). Our own timer in the top bar (owner's pick: top bar centre, STBY 0:00:00 grey): a red"
            " dot and H:MM:SS white while recording, counted from when the HUD sees the recording start; in Open Gate"
            " LV Top right after the record label. With Hide on, Sony's setMode asks for a whole-screen repaint once the"
            " second on screen is stale (at most every 400 ms); hud_tm / hud_tm_d / hud_tm_s log requests, setMode calls,"
            " timer draws, the longest gap and our count at each recording's end. ':' added to our font.",
            "Test h8 (camera test h7, 12-24: a 0:00 still stayed; our timer stayed 'STBY 0:00:00'). The log showed the"
            " timer counted (11 draws in 11 s) but Sony put on the LCD only what changed on its own screen: its render"
            " repaints its dirty area and skips the frame when nothing is dirty, so with Hide on our drawing showed"
            " only now and then (renders up to 29 s apart). A third loader hook, on Sony's GraphicsEngine render entry"
            " (libObj +0x5e8490, 12 stock bytes checked and replayed), sets Sony's 'full redraws pending' count (the"
            " issue #12 method) when our drawing changed since the last whole-screen repaint, when the timer's second"
            " changed, or when Hide applies and Sony has not rendered for 500 ms; at most one every 150 ms; no log or"
            " file inside the hook (hud_rh = calls << 16 | repaints << 8 | reasons per 10 s window, hud_tm_f = repaints"
            " for the timer per recording). Our timer is drawn only with Sony Info: Hide (with Show, Sony's own shows)."
            " The 0:00 rule also covers PAS_LabelCustom (the one label still drawn after h7's hide), same place and"
            " rules, own log lines hud_si_m / _mx / _ms / _mt / _mp / _mq / _m2. Each hidden label and each item still"
            " on screen is logged with its place (x << 16 | y) and size words (hud_si_lx / _ls / _lt, hud_svx / _svs /"
            " _svt); 13 such items per census.",
            "Test h9 (camera test h8, 12-24: Sony's own items all gone, our timer counting each second; but DISP"
            " still showed Sony's screen for a moment): the setMode hook records the new screen's items, but hud_step"
            " hid them only after the render that drew them. Now a hook that records a new item (or sees a tracked one"
            " destroyed) flags it, and the next render entry (the h8 hook, before Sony reads its dirty area) walks"
            " quietly and hides them with Sony's own setMode(3), then sets the 'full redraws pending' count, so Sony"
            " never draws them. The 0:00 label at the very place and size of the last one hidden by the 2-walk / 250 ms"
            " rule is hidden at once (no Sony menu on the plane). An item we hid that comes back on screen in mode 3 gets"
            " Sony's setMode(its mode) then setMode(3), once per item. No new hook or address; no log inside the hook"
            " (hud_rh_p = passes << 16 | items hidden per 10 s window, hud_si_lf, hud_si_rh).",
            "Launcher: --run first reads the camera's receipt once, before uploading anything; if it is there, a pack"
            " is still running since the last battery pull (the 02:26 h8 run and the 22:52 h2 run never took), so it"
            " uploads nothing and says to do the Full Cold Reset (exit code 3). tools/cinema/launcher_stale_check.py.",
            "Cinema HUD also has hud_pendfix's clean-up through Sony's 'full redraws pending' count and the"
            " render-paced blink (same code; not camera-tested yet).",
            "Every other entry is v5's own bytes."]

if "--final6" in sys.argv[1:]:
    # Final pack 2026-12-24 (v6). Owner: "Build v6" (after camera test h9). Private: never pushed.
    OUT = ROOT / "experimental" / "final_update_v6"
    VERSION = "final-update-20261224"
    STALE_CHECK = True
    BASE = ROOT / "experimental" / "final_update_v5"
    BASE_TAR_SHA = "03abe2cbae3dd8e9b42f07ebbee8a16cd2c7261ccb65d3e59472d71e2d5a956b"
    NAME = "CinemaHUD.mod"
    NEW = ROOT / "src" / "cinema_hud" / "build" / NAME
    NEW_SHA = "8ebde067d02e5892533f8851b5e759df5d9d98a7f000336df315dafaf9b741f9"     # = camera test h9 (expo_info)
    SCAN_LOGS = True
    SHIPPED_SHA = "2eda7b20a772aee3442808fbbedeac6db0a537d4ce0b4c4273b584f443245769"  # Cinema HUD in v4/v5
    KEEP = KEEP + ["opengate_hdfront", "opengate_hd60", "opengate_hd", "final_update_v3", "opengate_hd120",
                   "opengate_hd120b", "opengate_hd120c", "opengate_hd120d", "hud_redframe", "hud_blink",
                   "opengate_hd120e", "opengate_hd120f", "final_update_v4", "opengate_f120", "final_update_v5",
                   "hud_pendfix", "expo_info"]
    RECEIPT_FIX = True
    QUIET_USB = True          # 12-24 owner "Yes, update v6": the camera-checked faster launcher (hud_hdmi4k 7.76 s)
    INFO = ["Final build 2026-12-24 (v6, 12 mods) = final build 2026-12-23c (v5, owner-verified) with CinemaHUD.mod"
            " 2eda7b20 -> 8ebde067 (Exposure Info + Sony Info + rec timer + clean-up through Sony's redraw count) and"
            " the launcher's receipt read fixed + old-pack check. See README.md.",
            "Cinema HUD 8ebde067 is byte for byte the module of camera test h9 (experimental/expo_info, 2026-12-24"
            " 03:28): no Sony flash at DISP, Frame Blink blinks the whole recording; h8: Sony's items hidden, timer"
            " counts every second; tests f/g: top bar, battery, Open Gate Top A / Centred A. Exposure Info and Sony"
            " Info default Off / Show, so at load Cinema HUD behaves like v5 (red frame clean-up through Sony's count).",
            "Settings scan (diagnostic) still in this module: with Exposure Info On, not while recording, Sony's own"
            " setting groups are read and changes written to /tmp_bt/mods/cinema_sc0..15.log (RAM, about 15 kB each,"
            " at most 16 files, then it stops).",
            "Every other entry is v5's own bytes.",
            "Launcher update 2026-12-24 (PC side only, the files sent to the camera are unchanged): the quiet-USB fix"
            " (tools/cinema/launcher_quiet_usb.py): --run reads the camera's receipt once and skips the unmount once"
            " the camera no longer answers over USB. Camera-checked with test pack hud_hdmi4k: a load took 7.76 s"
            " instead of 37.0 s."]

if "--noscan" in sys.argv[1:]:
    # Test pack 2026-12-24 (hud_noscan): v6 with the settings scan removed from Cinema HUD (owner: "okay go").
    # Private: never pushed. v6's launcher already has the receipt fix and the old-pack check: copied as it is,
    # only its 16 scan-log fetch lines are dropped.
    OUT = ROOT / "experimental" / "hud_noscan"
    VERSION = "hud-noscan-20261224"
    BASE = ROOT / "experimental" / "final_update_v6"
    BASE_TAR_SHA = "feb16a0f358111e305b66a534c280d2d3aef2c4683ae534894d1f9b888898b00"
    NAME = "CinemaHUD.mod"
    NEW = ROOT / "src" / "cinema_hud" / "build" / NAME
    NEW_SHA = "572a0a513f95870bf75b62679a53efea221126438e8e7cb4538829b925c3b232"     # h10: h9 minus the settings scan
    SHIPPED_SHA = "8ebde067d02e5892533f8851b5e759df5d9d98a7f000336df315dafaf9b741f9"  # Cinema HUD h9 in v6
    SCAN_LOGS = False
    DROP_SCAN_LOGS = True
    RECEIPT_FIX = False
    STALE_CHECK = False
    KEEP = KEEP + ["opengate_hdfront", "opengate_hd60", "opengate_hd", "final_update_v3", "opengate_hd120",
                   "opengate_hd120b", "opengate_hd120c", "opengate_hd120d", "hud_redframe", "hud_blink",
                   "opengate_hd120e", "opengate_hd120f", "final_update_v4", "opengate_f120", "final_update_v5",
                   "hud_pendfix", "expo_info", "final_update_v6"]
    INFO = ["Test pack 2026-12-24 (hud_noscan, 12 mods) = final build v6 with CinemaHUD.mod 8ebde067 -> 572a0a51"
            " (h10): the Exposure Info settings scan is removed. It was a diagnostic (tests c-f) that read Sony's"
            " setting groups and wrote /tmp_bt/mods/cinema_sc0..15.log. Nothing on screen changes.",
            "Removed: the scan code, its group list (expo_scan_slots.h), its 1120-byte state (Cinema HUD BSS"
            " 7088 -> 5968) and the 'hud_sc_walk' layout check. The strip, top bar, WB, PP, record setting, battery,"
            " Sony Info: Hide, the timer and the blink are the h9 code.",
            "Launcher: v6's (receipt fix + old-pack check) without the 16 cinema_sc fetch lines.",
            "Every other entry is v6's own bytes."]

if "--meter" in sys.argv[1:]:
    # Test pack 2026-12-24 (hud_meter): hud_noscan (camera-OK 12-24 13:04) with Cinema HUD h11: the EV scale follows
    # Sony's meter (owner: "the exposure metering should be responsive to the exposure like the normal metering").
    # Private: never pushed. hud_noscan's launcher is copied as it is.
    OUT = ROOT / "experimental" / "hud_meter"
    VERSION = "hud-meter-20261224"
    BASE = ROOT / "experimental" / "hud_noscan"
    BASE_TAR_SHA = "ebf2e2c7dbd6100261caea2a3dd70d97501f6bcd3c9b458893be41c537762b1e"
    NAME = "CinemaHUD.mod"
    NEW = ROOT / "src" / "cinema_hud" / "build" / NAME
    NEW_SHA = "cecd2dfd5210c570cd9d320d0be06d7e02a6585c84b9aec2bb7b64997e129126"     # h11
    SHIPPED_SHA = "572a0a513f95870bf75b62679a53efea221126438e8e7cb4538829b925c3b232"  # h10 in hud_noscan
    SCAN_LOGS = False
    RECEIPT_FIX = False
    STALE_CHECK = False
    KEEP = KEEP + ["opengate_hdfront", "opengate_hd60", "opengate_hd", "final_update_v3", "opengate_hd120",
                   "opengate_hd120b", "opengate_hd120c", "opengate_hd120d", "hud_redframe", "hud_blink",
                   "opengate_hd120e", "opengate_hd120f", "final_update_v4", "opengate_f120", "final_update_v5",
                   "hud_pendfix", "expo_info", "final_update_v6", "hud_noscan"]
    INFO = ["Test pack 2026-12-24 (hud_meter, 12 mods) = test pack hud_noscan (v6 + h10, camera-OK) with CinemaHUD.mod"
            " 572a0a51 -> cecd2dfd (h11): the EV scale follows Sony's meter when Sony shows one (M.M.), else the"
            " exposure comp as before.",
            "Meter: Sony's \"@M00B\" group 0x2f, read the way Sony's live-view exposure icon reads it (id 0x19d = 0:"
            " meter shown; id 0x19f: meter in steps; id 0x1a0: 1 = 1/3 EV, 2 = 1/2 EV). Past +-2.0 the marker sits at"
            " the end and blinks (625 ms), like Sony's. With Sony Info: Hide the screen is refreshed every 250 ms while"
            " the meter shows (else 500 ms). Read-only; one more getModelInfo per 100 ms read. Not camera-tested.",
            "Every other entry is hud_noscan's own bytes."]

if "--hdmi4k" in sys.argv[1:]:
    # Test pack 2026-12-24 (hud_hdmi4k): hud_meter (camera-OK 12-24) with Cinema HUD h12: a 7th menu item "HDMI 4K
    # Info+Face" = klauckter's three patches from the private repo's issue #13 (GPL-3.0), with readback, rollback and
    # R-X pages added. Owner: "Into Cinema HUD" (12-mod limit). Private: never pushed. hud_meter's launcher as it is.
    OUT = ROOT / "experimental" / "hud_hdmi4k"
    VERSION = "hud-hdmi4k-20261224"
    BASE = ROOT / "experimental" / "hud_meter"
    BASE_TAR_SHA = "fcd9f8a53371a4df3135e63b75107fabdaa00424276ed26f8c9651177311a216"
    NAME = "CinemaHUD.mod"
    NEW = ROOT / "src" / "cinema_hud" / "build" / NAME
    NEW_SHA = "d307ef5b1ae2eb96251e794575cbcb6f02dab60fb5ec24aba2e2173997600316"     # h12
    SHIPPED_SHA = "cecd2dfd5210c570cd9d320d0be06d7e02a6585c84b9aec2bb7b64997e129126"  # h11 in hud_meter
    SCAN_LOGS = False
    RECEIPT_FIX = False
    STALE_CHECK = False
    QUIET_USB = True          # 12-24 owner "Fix it": --run reads the receipt once, no 30 s of USB timeouts
    KEEP = KEEP + ["opengate_hdfront", "opengate_hd60", "opengate_hd", "final_update_v3", "opengate_hd120",
                   "opengate_hd120b", "opengate_hd120c", "opengate_hd120d", "hud_redframe", "hud_blink",
                   "opengate_hd120e", "opengate_hd120f", "final_update_v4", "opengate_f120", "final_update_v5",
                   "hud_pendfix", "expo_info", "final_update_v6", "hud_noscan", "hud_meter"]
    INFO = ["Test pack 2026-12-24 (hud_hdmi4k, 12 mods) = test pack hud_meter (v6 + h10 + h11, camera-OK) with"
            " CinemaHUD.mod cecd2dfd -> d307ef5b (h12): new menu item MODS > Cinema HUD > HDMI 4K Info+Face (Off|On,"
            " default Off).",
            "On = klauckter's three patches (private repo issue #13, Hdmi4K8.mod, GPL-3.0, reviewed 12-24: binary ="
            " source): in XAVC S 4K with HDMI the info layer stays on (viewUnified2 +0x2d2b3c), the face frame is"
            " drawn on HDMI too (+0x2d2b8a, destination 3 -> 7), and libObj's 4K + HDMI face rule is off (+0xb49448).",
            "Added in Cinema HUD: all 118 bytes checked first (fail closed), never restores a patch it did not make,"
            " readback with rollback, pages back to R-X, Off / Cinema HUD OFF put the stock bytes back. 89 emulator"
            " tests. Not camera-tested in Cinema HUD.",
            "Every other entry is hud_meter's own bytes.",
            "Launcher (PC side only): hud_meter's, plus the quiet-USB fix (tools/cinema/launcher_quiet_usb.py): --run"
            " reads the camera's receipt once instead of up to 3 times and skips the unmount once the camera no longer"
            " answers over USB, so a load takes about 8-10 s instead of about 37 s. The files sent to the camera are"
            " unchanged."]

if "--focus" in sys.argv[1:]:
    # Test pack 2026-12-24 (hud_focus): hud_hdmi4k with Cinema HUD h13: an 8th menu item "Focus Frame" (Stock|Yellow)
    # that recolours Sony's idle AF frame (two MapGen run tables in av-cam RAM, docs/FOCUS_FRAME_COLOR_RESEARCH.md).
    # Owner: "Recolour Sony's frames", then "Idle frame only", colours "Yellow". Private: never pushed.
    OUT = ROOT / "experimental" / "hud_focus"
    VERSION = "hud-focus-20261224"
    BASE = ROOT / "experimental" / "hud_hdmi4k"
    BASE_TAR_SHA = "964c07757340388721b77f7df0e56b52423d50d679f488651d78b3225978920c"
    NAME = "CinemaHUD.mod"
    NEW = ROOT / "src" / "cinema_hud" / "build" / NAME
    NEW_SHA = "338e85379254f43f5db7e3eac0e21c13b6f1d4cd551b03542f518fae0ec7cf13"     # h13
    SHIPPED_SHA = "d307ef5b1ae2eb96251e794575cbcb6f02dab60fb5ec24aba2e2173997600316"  # h12 in hud_hdmi4k
    SCAN_LOGS = False
    RECEIPT_FIX = False
    STALE_CHECK = False
    QUIET_USB = True          # already in hud_hdmi4k's launcher (idempotent)
    KEEP = KEEP + ["opengate_hdfront", "opengate_hd60", "opengate_hd", "final_update_v3", "opengate_hd120",
                   "opengate_hd120b", "opengate_hd120c", "opengate_hd120d", "hud_redframe", "hud_blink",
                   "opengate_hd120e", "opengate_hd120f", "final_update_v4", "opengate_f120", "final_update_v5",
                   "hud_pendfix", "expo_info", "final_update_v6", "hud_noscan", "hud_meter", "hud_hdmi4k"]
    INFO = ["Test pack 2026-12-24 (hud_focus, 12 mods) = test pack hud_hdmi4k with CinemaHUD.mod d307ef5b -> 338e8537"
            " (h13): new menu item MODS > Cinema HUD > Focus Frame (Stock|Yellow, default Stock).",
            "Yellow = Sony's own idle (grey) AF frame drawn yellow (RGBA4444 0xfe0f, the HUD's guide yellow; the black"
            " outline stays). av-cam's MapGen draws that frame from two run tables in av-cam RAM (thick: OSD type 0x1e;"
            " thin: 0x1f, 0x24, 0x25) and re-reads the colour on every draw: 28 halfwords on one page (PA 0x04743000),"
            " data, not code (no power switch cycle), not hardware registers.",
            "Rules: the four MapGen stubs pointing at the tables must hold the 4.04 bytes (read-only page 0x03765000);"
            " every byte of both tables must be stock before the first store (fail closed); Open Gate's /dev/mem"
            " route (O_RDWR|O_CLOEXEC, no O_SYNC, one 4 KiB map); readback with rollback; Stock / Cinema HUD OFF put"
            " Sony's grey back only where this mod put yellow. No overlap with any other mod (og_footprints).",
            "98 emulator tests (9 new). Not camera-tested.",
            "Every other entry, and the launcher, are hud_hdmi4k's own bytes."]

if "--focusb" in sys.argv[1:]:
    # Test pack 2026-12-24 (hud_focus_b): hud_hdmi4k with Cinema HUD h13b. Camera test of hud_focus (h13): every value
    # written and read back (hud_ffc_on 0000000a x3) but the frame stayed grey ("nope. still stock"). h13b writes
    # through the O_SYNC alias (Film Sims 3D's route in the same av-cam data area) behind Open Gate's mmap.debug gate,
    # dsb after the stores; hud_ffc_off now logs the state before the restore too. Private: never pushed.
    OUT = ROOT / "experimental" / "hud_focus_b"
    VERSION = "hud-focus-b-20261224"
    BASE = ROOT / "experimental" / "hud_hdmi4k"
    BASE_TAR_SHA = "964c07757340388721b77f7df0e56b52423d50d679f488651d78b3225978920c"
    NAME = "CinemaHUD.mod"
    NEW = ROOT / "src" / "cinema_hud" / "build" / NAME
    NEW_SHA = "727f5513cbf08ca530b209a008d215a513e4ecd7c8ed2d8a3b94faa4f682ae9e"     # h13b
    SHIPPED_SHA = "d307ef5b1ae2eb96251e794575cbcb6f02dab60fb5ec24aba2e2173997600316"  # h12 in hud_hdmi4k
    SCAN_LOGS = False
    RECEIPT_FIX = False
    STALE_CHECK = False
    QUIET_USB = True          # already in hud_hdmi4k's launcher (idempotent)
    KEEP = KEEP + ["opengate_hdfront", "opengate_hd60", "opengate_hd", "final_update_v3", "opengate_hd120",
                   "opengate_hd120b", "opengate_hd120c", "opengate_hd120d", "hud_redframe", "hud_blink",
                   "opengate_hd120e", "opengate_hd120f", "final_update_v4", "opengate_f120", "final_update_v5",
                   "hud_pendfix", "expo_info", "final_update_v6", "hud_noscan", "hud_meter", "hud_hdmi4k",
                   "hud_focus"]
    INFO = ["Test pack 2026-12-24 (hud_focus_b, 12 mods) = test pack hud_hdmi4k with CinemaHUD.mod d307ef5b -> 727f5513"
            " (h13b): menu item MODS > Cinema HUD > Focus Frame (Stock|Yellow, default Stock).",
            "hud_focus (h13) camera test: hud_ffc_on 0000000a three times (all 28 values written and read back), but"
            " the frame stayed grey. h13 wrote through the cacheable /dev/mem alias, so its readback only showed the"
            " Linux core's own copy.",
            "h13b: /dev/mem O_RDWR|O_SYNC|O_CLOEXEC (Open Gate's OG_DEVMEM_OSYNC flags; Film Sims 3D's route, whose"
            " live hooks and look changes sit in the same av-cam data area), only when"
            " /sys/module/mmap/parameters/debug reads 0 (hud_ffc_mmdbg otherwise; every camera log so far: mmdbg=0);"
            " dsb after the stores, readback through the non-cacheable map. hud_ffc_off <before << 8 | after>.",
            "Same tables, same 28 halfwords, same checks, rollback and restore as h13. 99 emulator tests (10 Focus"
            " Frame). Not camera-tested.",
            "Every other entry, and the launcher, are hud_hdmi4k's own bytes."]

if "--audio" in sys.argv[1:]:
    # Test pack 2026-12-24 (hud_audio): hud_hdmi4k with Cinema HUD h14: our own CH1 / CH2 audio meter in design H's top
    # bar while Sony Info is Hide (Sony's own meter is one of the items Hide takes away). Owner: "we need to draw our own
    # audio channel indicator"; all three designs approved, so Sony Info becomes Show | Hide: Segments | Hide: Lines |
    # Hide: Butterfly; shown always with Hide, in standby too. Includes h13b's Focus Frame item. Private: never pushed.
    OUT = ROOT / "experimental" / "hud_audio"
    VERSION = "hud-audio-20261224"
    BASE = ROOT / "experimental" / "hud_hdmi4k"
    BASE_TAR_SHA = "964c07757340388721b77f7df0e56b52423d50d679f488651d78b3225978920c"
    NAME = "CinemaHUD.mod"
    NEW = ROOT / "src" / "cinema_hud" / "build" / NAME
    NEW_SHA = "1077b6516a2250f89c428b445bf2c38a12d409f853ec44d2adad11e685fea188"     # h14
    SHIPPED_SHA = "d307ef5b1ae2eb96251e794575cbcb6f02dab60fb5ec24aba2e2173997600316"  # h12 in hud_hdmi4k
    SCAN_LOGS = False
    RECEIPT_FIX = False
    STALE_CHECK = False
    QUIET_USB = True          # already in hud_hdmi4k's launcher (idempotent)
    KEEP = KEEP + ["opengate_hdfront", "opengate_hd60", "opengate_hd", "final_update_v3", "opengate_hd120",
                   "opengate_hd120b", "opengate_hd120c", "opengate_hd120d", "hud_redframe", "hud_blink",
                   "opengate_hd120e", "opengate_hd120f", "final_update_v4", "opengate_f120", "final_update_v5",
                   "hud_pendfix", "expo_info", "final_update_v6", "hud_noscan", "hud_meter", "hud_hdmi4k",
                   "hud_focus", "hud_focus_b"]
    INFO = ["Test pack 2026-12-24 (hud_audio, 12 mods) = test pack hud_hdmi4k with CinemaHUD.mod d307ef5b -> 1077b651"
            " (h14): MODS > Cinema HUD > Sony Info is now Show | Hide: Segments | Hide: Lines | Hide: Butterfly"
            " (default Show). Each Hide hides Sony's items as before (h9-h11) and draws our own CH1 / CH2 audio meter in"
            " that style in design H's top bar, left of PP, in standby and while recording.",
            "Values: what Sony's own meter widget reads (viewUnified2 4.04 +0x4a17b8): getModelInfo(\"model/AUDIO_LEVEL"
            "_METER\", 2 / 3) ids 0x104 / 0x105 (two halfwords each, CH1 and CH2), turned into Sony's 15 steps against"
            " the 15 thresholds Sony's widget reads with BackupManager::Bkup_Read(0x0107069f + i) (+0x4a19a0), step 15"
            " only when model/MIC group 7 id 0x1200c006 == 6 (+0x4a1738). Read-only calls, through Sony's own"
            " functions and Bkup_Read's own PLT stub (+0x159c54). Sony's show rule (backup 0x010703d0 + group 1 id"
            " 0x101) is logged only: the owner wants the meter always with Hide.",
            "Fail closed: both names and the stub's 12 bytes must be Sony's 4.04 bytes (hud_am_fp 0000000f), else no"
            " meter and none of these calls. No writes to Sony memory or settings. While the meter shows sound the"
            " render hook asks Sony for a repaint every 150 ms (reason bit 4); in silence the 500 ms Hide beat.",
            "Also in this build: h13b's Focus Frame item (Stock|Yellow, default Stock; camera: still grey) and h12's"
            " HDMI 4K Info+Face (default Off). 105 emulator tests (6 audio meter). Not camera-tested.",
            "Every other entry, and the launcher, are hud_hdmi4k's own bytes."]

if "--dprobe" in sys.argv[1:]:
    # Test pack 2026-12-24 (hud_dispprobe): hud_audio with Cinema HUD h15 = h14 + the read-only display probe
    # (build_cinema_hud.py --dprobe, cinema_dprobe.inc.h). Owner: "i need a display still in my a73 coz in 1080p its just
    # black with that hdmi settings" (HDMI Info. Display On), then "Build the probe". Private: never pushed.
    OUT = ROOT / "experimental" / "hud_dispprobe"
    VERSION = "hud-dispprobe-20261224"
    BASE = ROOT / "experimental" / "hud_audio"
    BASE_TAR_SHA = "5d54b59d13eb9907c117f8a278685bed3c51cce3110e0c068b06944527405b25"
    NAME = "CinemaHUD.mod"
    NEW = ROOT / "src" / "cinema_hud" / "build_dprobe" / NAME
    NEW_SHA = "17a46e898e08f1862c66e674fca101071094f97876ecc0a5c21770e17f1310fe"     # h15 probe build
    SHIPPED_SHA = "1077b6516a2250f89c428b445bf2c38a12d409f853ec44d2adad11e685fea188"  # h14 in hud_audio
    SCAN_LOGS = False
    RECEIPT_FIX = False
    STALE_CHECK = False
    QUIET_USB = True          # already in hud_audio's launcher (idempotent)
    KEEP = KEEP + ["opengate_hdfront", "opengate_hd60", "opengate_hd", "final_update_v3", "opengate_hd120",
                   "opengate_hd120b", "opengate_hd120c", "opengate_hd120d", "hud_redframe", "hud_blink",
                   "opengate_hd120e", "opengate_hd120f", "final_update_v4", "opengate_f120", "final_update_v5",
                   "hud_pendfix", "expo_info", "final_update_v6", "hud_noscan", "hud_meter", "hud_hdmi4k",
                   "hud_focus", "hud_focus_b", "hud_audio"]
    INFO = ["Test pack 2026-12-24 (hud_dispprobe, 12 mods) = test pack hud_audio with CinemaHUD.mod 1077b651 -> 17a46e89"
            " (h15 = h14 + a read-only display probe, TEST BUILD ONLY). Same menu, same features as h14.",
            "Probe, 3 s after ON, once: the backup ids ObjDisplay's display device exclusion table uses (libObj 4.04"
            " +0xcbb7ac / GetResourceExclusion01): flags 0x2a0003 / 0x2a0040, power save 0x2a0006, size 0x2a0023, the"
            " screen's ids 0x5f0007 / 0x5f0023, the EVF's 0x600000 / 0x60001c, types 0x2a0024, then each entry's"
            " pair count and record. Each read = Sony's own Backup_get_datasize then Backup_read (only when the size"
            " fits 40 bytes), through libObj's own PLT stubs. Then, all the time: model/DISPLAY groups 0-79, ids"
            " 0x12006000-0x1200605f, logged when new / changed / gone (hud_dp_t ms since ON).",
            "Fail closed: 11 parts (2 PLT stubs, ObjDisplay's id arrays and literals, the model name) must hold the"
            " 4.04 bytes (hud_dp_fp 000087ff), else no reads. Nothing is written to Sony's memory, settings or backup"
            " data. At most 900 probe lines per ON. 113 emulator tests (8 probe). Not camera-tested.",
            "Every other entry, and the launcher, are hud_audio's own bytes."]

if "--focus-d" in sys.argv[1:]:
    # Test pack 2026-12-24 (hud_focus_d): hud_audio with Cinema HUD h13c (256-slot AF + quad overdrive) + h17d + h18.
    # Private: never pushed.
    OUT = ROOT / "experimental" / "hud_focus_d"
    VERSION = "hud-focus-d-20261224"
    BASE = ROOT / "experimental" / "hud_audio"
    BASE_TAR_SHA = "5d54b59d13eb9907c117f8a278685bed3c51cce3110e0c068b06944527405b25"
    NAME = "CinemaHUD.mod"
    NEW = ROOT / "src" / "cinema_hud" / "build_hdinfo" / NAME
    NEW_SHA = "e60a1cb4a7675d0e8733a1349f7156e29107a49393a56fade071dbe1ef15296e"     # h13c v2 + h17d + h18 test build
    SHIPPED_SHA = "1077b6516a2250f89c428b445bf2c38a12d409f853ec44d2adad11e685fea188"  # h14 in hud_audio
    SCAN_LOGS = False
    RECEIPT_FIX = False
    STALE_CHECK = False
    QUIET_USB = True          # already in hud_audio's launcher (idempotent)
    KEEP = KEEP + ["opengate_hdfront", "opengate_hd60", "opengate_hd", "final_update_v3", "opengate_hd120",
                   "opengate_hd120b", "opengate_hd120c", "opengate_hd120d", "hud_redframe", "hud_blink",
                   "opengate_hd120e", "opengate_hd120f", "final_update_v4", "opengate_f120", "final_update_v5",
                   "hud_pendfix", "expo_info", "final_update_v6", "hud_noscan", "hud_meter", "hud_hdmi4k",
                   "hud_focus", "hud_focus_b", "hud_audio", "hud_dispprobe", "hud_dispprobe_b", "hud_keepscreen",
                   "hud_hdinfo", "hud_hdinfo_b", "hud_hdinfo_c", "hud_hdinfo_d", "hud_focus_c"]
    INFO = ["Test pack 2026-12-24 (hud_focus_d, 12 mods) = test pack hud_audio with CinemaHUD.mod 1077b651 ->"
            " e60a1cb4 (h13c v2 + h17d + h18, TEST BUILD ONLY).",
            "h13c v2 Focus Frame Yellow: bumps FFC_UI_MAX 48 -> 256 (0 slot overflow), excludes parent container"
            " PAS_AfWindowFlex_C (+0x8d8600) so dynamic Flexible Spot PAS_AfWindow_C (+0x8dc020) children tint"
            " once without double-multiply, adds PAS_AssistFrame_C (+0x8d9fa8), PAS_IconMario (+0x8dced0) and"
            " PAS_IconRosario (+0x8d9c10), and hooks libObj +0x80aa40/+0x80a758 on sentinel {0xff,0xee,0x01} to"
            " boost vertex RGB floats to (2.75, 2.55, 0.0) so Sony's ~45% grey bitmaps render vivid neon yellow"
            " while black 1px outlines and pure green in-focus frames remain intact.",
            "Preserves all verified h17d Fixes 1/2/3 (quick DISP, 1080p HDMI Face Box, zero-dropout Both Screens),"
            " h13b av-cam MapGen recolour and h18 see-through Exposure Info. Every other entry, and the launcher,"
            " are hud_audio's own bytes."]

if "--og-label" in sys.argv[1:]:
    # Test pack 2026-12-24 (hud_oglabel): hud_audio with Cinema HUD (OPENGATE label on Centred & Top LV Desqueeze).
    # Private: never pushed.
    OUT = ROOT / "experimental" / "hud_oglabel"
    VERSION = "hud-oglabel-20261224"
    BASE = ROOT / "experimental" / "hud_audio"
    BASE_TAR_SHA = "5d54b59d13eb9907c117f8a278685bed3c51cce3110e0c068b06944527405b25"
    NAME = "CinemaHUD.mod"
    NEW = ROOT / "src" / "cinema_hud" / "build_hdinfo" / NAME
    NEW_SHA = "ec6b238788a0901072b2aab153b2a595363323efeea68c6d96e549a746098aae"     # OPENGATE readout + h13c v2 + h17d + h18
    SHIPPED_SHA = "1077b6516a2250f89c428b445bf2c38a12d409f853ec44d2adad11e685fea188"  # h14 in hud_audio
    SCAN_LOGS = False
    RECEIPT_FIX = False
    STALE_CHECK = False
    QUIET_USB = True          # already in hud_audio's launcher (idempotent)
    KEEP = KEEP + ["opengate_hdfront", "opengate_hd60", "opengate_hd", "final_update_v3", "opengate_hd120",
                   "opengate_hd120b", "opengate_hd120c", "opengate_hd120d", "hud_redframe", "hud_blink",
                   "opengate_hd120e", "opengate_hd120f", "final_update_v4", "opengate_f120", "final_update_v5",
                   "hud_pendfix", "expo_info", "final_update_v6", "hud_noscan", "hud_meter", "hud_hdmi4k",
                   "hud_focus", "hud_focus_b", "hud_audio", "hud_dispprobe", "hud_dispprobe_b", "hud_keepscreen",
                   "hud_hdinfo", "hud_hdinfo_b", "hud_hdinfo_c", "hud_hdinfo_d", "hud_focus_c", "hud_focus_d"]
    INFO = ["Test pack 2026-12-24 (hud_oglabel, 12 mods) = test pack hud_audio with CinemaHUD.mod 1077b651 ->"
            " ec6b2387 (OPENGATE readout + h13c v2 + h17d + h18, TEST BUILD ONLY).",
            "Exposure Info top bar prefixes 'OPENGATE ' beside the record format ('OPENGATE HD 24P',"
            " 'OPENGATE HD 30P', 'OPENGATE 4K 24P', 'OPENGATE HD 120P', etc.) whenever Open Gate is active,"
            " across squeezed (16:9), Centred LV Desqueeze, and Top LV Desqueeze (timer moved cleanly to bottom-left"
            " under shutter/iris in Top LV Desqueeze so it never collides with the EV scale).",
            "Preserves h17d Fixes 1/2/3, h13c Focus Frame Yellow, h13b av-cam MapGen, and h18 see-through Exposure Info."]

if "--og-label-b" in sys.argv[1:]:
    # Test pack 2026-12-25 (hud_oglabel_b): hud_audio with Cinema HUD (OPENGATE label + top-centre timer in LV Top).
    # Private: never pushed.
    OUT = ROOT / "experimental" / "hud_oglabel_b"
    VERSION = "hud-oglabel-b-20261225"
    BASE = ROOT / "experimental" / "hud_audio"
    BASE_TAR_SHA = "5d54b59d13eb9907c117f8a278685bed3c51cce3110e0c068b06944527405b25"
    NAME = "CinemaHUD.mod"
    NEW = ROOT / "src" / "cinema_hud" / "build_hdinfo" / NAME
    NEW_SHA = "99fedf1948455cb0ee3869b3e229d9af3e199ebb5446addf2a3b664eaa9e167f"     # OPENGATE + floating top timer in LV Top
    SHIPPED_SHA = "1077b6516a2250f89c428b445bf2c38a12d409f853ec44d2adad11e685fea188"  # h14 in hud_audio
    SCAN_LOGS = False
    RECEIPT_FIX = False
    STALE_CHECK = False
    QUIET_USB = True          # already in hud_audio's launcher (idempotent)
    KEEP = KEEP + ["opengate_hdfront", "opengate_hd60", "opengate_hd", "final_update_v3", "opengate_hd120",
                   "opengate_hd120b", "opengate_hd120c", "opengate_hd120d", "hud_redframe", "hud_blink",
                   "opengate_hd120e", "opengate_hd120f", "final_update_v4", "opengate_f120", "final_update_v5",
                   "hud_pendfix", "expo_info", "final_update_v6", "hud_noscan", "hud_meter", "hud_hdmi4k",
                   "hud_focus", "hud_focus_b", "hud_audio", "hud_dispprobe", "hud_dispprobe_b", "hud_keepscreen",
                   "hud_hdinfo", "hud_hdinfo_b", "hud_hdinfo_c", "hud_hdinfo_d", "hud_focus_c", "hud_focus_d",
                   "hud_oglabel"]
    INFO = ["Test pack 2026-12-25 (hud_oglabel_b, 12 mods) = test pack hud_audio with CinemaHUD.mod 1077b651 ->"
            " 99fedf19 (OPENGATE readout + floating top-centre timer in LV Top, TEST BUILD ONLY).",
            "In Top LV Desqueeze (Sony Info: Hide), floats STBY 0:00:00 / REC timer centred at y=12 (clears"
            " Thick Red Frame and keeps the bottom strip clear for OPENGATE HD 24P / shutter / iris / EV / ISO).",
            "Preserves Centred LV Desqueeze OPENGATE readout, h17d Fixes 1/2/3, h13c Focus Frame Yellow, and h18."]

if "--dprobeb" in sys.argv[1:]:
    # Test pack 2026-12-24 (hud_dispprobe_b): hud_audio with Cinema HUD h15b. Camera run of hud_dispprobe: h15 took the
    # table's type bytes (0x2a0023, 14 bytes) for its size, so it dumped entry 0 only. h15b reads the size from 0x2a0024
    # (as Sony's lookup does, +0xcbb800) and stamps the log at least every 2 s. Private: never pushed.
    OUT = ROOT / "experimental" / "hud_dispprobe_b"
    VERSION = "hud-dispprobe-b-20261224"
    BASE = ROOT / "experimental" / "hud_audio"
    BASE_TAR_SHA = "5d54b59d13eb9907c117f8a278685bed3c51cce3110e0c068b06944527405b25"
    NAME = "CinemaHUD.mod"
    NEW = ROOT / "src" / "cinema_hud" / "build_dprobe" / NAME
    NEW_SHA = "edcf5bde9d3d5732279f9e48916dc66b7f804d277736ee5cd8cc4ae9e82da36e"     # h15b probe build
    SHIPPED_SHA = "1077b6516a2250f89c428b445bf2c38a12d409f853ec44d2adad11e685fea188"  # h14 in hud_audio
    SCAN_LOGS = False
    RECEIPT_FIX = False
    STALE_CHECK = False
    QUIET_USB = True          # already in hud_audio's launcher (idempotent)
    KEEP = KEEP + ["opengate_hdfront", "opengate_hd60", "opengate_hd", "final_update_v3", "opengate_hd120",
                   "opengate_hd120b", "opengate_hd120c", "opengate_hd120d", "hud_redframe", "hud_blink",
                   "opengate_hd120e", "opengate_hd120f", "final_update_v4", "opengate_f120", "final_update_v5",
                   "hud_pendfix", "expo_info", "final_update_v6", "hud_noscan", "hud_meter", "hud_hdmi4k",
                   "hud_focus", "hud_focus_b", "hud_audio", "hud_dispprobe"]
    INFO = ["Test pack 2026-12-24 (hud_dispprobe_b, 12 mods) = test pack hud_audio with CinemaHUD.mod 1077b651 ->"
            " edcf5bde (h15b = h14 + the read-only display probe, TEST BUILD ONLY). Same menu, same features as h14.",
            "Fix of hud_dispprobe (h15): the table size is backup id 0x2a0024 and the type bytes 0x2a0023 (Sony's"
            " lookup, libObj 4.04 +0xcbb800 / +0xcbb824; the camera: 0x2a0024 = 14, 0x2a0023 = 14 bytes). h15 had them"
            " swapped and dumped entry 0 only. h15b dumps all entries (at most 14) and logs hud_dp_t at least every"
            " 2 s.",
            "Same reads as h15 otherwise: Sony's own Backup_get_datasize then Backup_read (only when the size fits 40"
            " bytes) through libObj's own PLT stubs; model/DISPLAY groups 0-79 logged when new / changed / gone."
            " 11 parts fingerprinted (hud_dp_fp 000087ff), else no reads. Nothing written to Sony's memory, settings"
            " or backup data. At most 900 probe lines per ON. 115 emulator tests (10 probe). Not camera-tested.",
            "Every other entry, and the launcher, are hud_audio's own bytes."]

if "--focus-d" in sys.argv[1:]:
    # Test pack 2026-12-24 (hud_focus_d): hud_audio with Cinema HUD h13c (256-slot AF + quad overdrive) + h17d + h18.
    # Private: never pushed.
    OUT = ROOT / "experimental" / "hud_focus_d"
    VERSION = "hud-focus-d-20261224"
    BASE = ROOT / "experimental" / "hud_audio"
    BASE_TAR_SHA = "5d54b59d13eb9907c117f8a278685bed3c51cce3110e0c068b06944527405b25"
    NAME = "CinemaHUD.mod"
    NEW = ROOT / "src" / "cinema_hud" / "build_hdinfo" / NAME
    NEW_SHA = "e60a1cb4a7675d0e8733a1349f7156e29107a49393a56fade071dbe1ef15296e"     # h13c v2 + h17d + h18 test build
    SHIPPED_SHA = "1077b6516a2250f89c428b445bf2c38a12d409f853ec44d2adad11e685fea188"  # h14 in hud_audio
    SCAN_LOGS = False
    RECEIPT_FIX = False
    STALE_CHECK = False
    QUIET_USB = True          # already in hud_audio's launcher (idempotent)
    KEEP = KEEP + ["opengate_hdfront", "opengate_hd60", "opengate_hd", "final_update_v3", "opengate_hd120",
                   "opengate_hd120b", "opengate_hd120c", "opengate_hd120d", "hud_redframe", "hud_blink",
                   "opengate_hd120e", "opengate_hd120f", "final_update_v4", "opengate_f120", "final_update_v5",
                   "hud_pendfix", "expo_info", "final_update_v6", "hud_noscan", "hud_meter", "hud_hdmi4k",
                   "hud_focus", "hud_focus_b", "hud_audio", "hud_dispprobe", "hud_dispprobe_b", "hud_keepscreen",
                   "hud_hdinfo", "hud_hdinfo_b", "hud_hdinfo_c", "hud_hdinfo_d", "hud_focus_c"]
    INFO = ["Test pack 2026-12-24 (hud_focus_d, 12 mods) = test pack hud_audio with CinemaHUD.mod 1077b651 ->"
            " e60a1cb4 (h13c v2 + h17d + h18, TEST BUILD ONLY).",
            "h13c v2 Focus Frame Yellow: bumps FFC_UI_MAX 48 -> 256 (0 slot overflow), excludes parent container"
            " PAS_AfWindowFlex_C (+0x8d8600) so dynamic Flexible Spot PAS_AfWindow_C (+0x8dc020) children tint"
            " once without double-multiply, adds PAS_AssistFrame_C (+0x8d9fa8), PAS_IconMario (+0x8dced0) and"
            " PAS_IconRosario (+0x8d9c10), and hooks libObj +0x80aa40/+0x80a758 on sentinel {0xff,0xee,0x01} to"
            " boost vertex RGB floats to (2.75, 2.55, 0.0) so Sony's ~45% grey bitmaps render vivid neon yellow"
            " while black 1px outlines and pure green in-focus frames remain intact.",
            "Preserves all verified h17d Fixes 1/2/3 (quick DISP, 1080p HDMI Face Box, zero-dropout Both Screens),"
            " h13b av-cam MapGen recolour and h18 see-through Exposure Info. Every other entry, and the launcher,"
            " are hud_audio's own bytes."]

if "--og-label" in sys.argv[1:]:
    # Test pack 2026-12-24 (hud_oglabel): hud_audio with Cinema HUD (OPENGATE label on Centred & Top LV Desqueeze).
    # Private: never pushed.
    OUT = ROOT / "experimental" / "hud_oglabel"
    VERSION = "hud-oglabel-20261224"
    BASE = ROOT / "experimental" / "hud_audio"
    BASE_TAR_SHA = "5d54b59d13eb9907c117f8a278685bed3c51cce3110e0c068b06944527405b25"
    NAME = "CinemaHUD.mod"
    NEW = ROOT / "src" / "cinema_hud" / "build_hdinfo" / NAME
    NEW_SHA = "ec6b238788a0901072b2aab153b2a595363323efeea68c6d96e549a746098aae"     # OPENGATE readout + h13c v2 + h17d + h18
    SHIPPED_SHA = "1077b6516a2250f89c428b445bf2c38a12d409f853ec44d2adad11e685fea188"  # h14 in hud_audio
    SCAN_LOGS = False
    RECEIPT_FIX = False
    STALE_CHECK = False
    QUIET_USB = True          # already in hud_audio's launcher (idempotent)
    KEEP = KEEP + ["opengate_hdfront", "opengate_hd60", "opengate_hd", "final_update_v3", "opengate_hd120",
                   "opengate_hd120b", "opengate_hd120c", "opengate_hd120d", "hud_redframe", "hud_blink",
                   "opengate_hd120e", "opengate_hd120f", "final_update_v4", "opengate_f120", "final_update_v5",
                   "hud_pendfix", "expo_info", "final_update_v6", "hud_noscan", "hud_meter", "hud_hdmi4k",
                   "hud_focus", "hud_focus_b", "hud_audio", "hud_dispprobe", "hud_dispprobe_b", "hud_keepscreen",
                   "hud_hdinfo", "hud_hdinfo_b", "hud_hdinfo_c", "hud_hdinfo_d", "hud_focus_c", "hud_focus_d"]
    INFO = ["Test pack 2026-12-24 (hud_oglabel, 12 mods) = test pack hud_audio with CinemaHUD.mod 1077b651 ->"
            " ec6b2387 (OPENGATE readout + h13c v2 + h17d + h18, TEST BUILD ONLY).",
            "Exposure Info top bar prefixes 'OPENGATE ' beside the record format ('OPENGATE HD 24P',"
            " 'OPENGATE HD 30P', 'OPENGATE 4K 24P', 'OPENGATE HD 120P', etc.) whenever Open Gate is active,"
            " across squeezed (16:9), Centred LV Desqueeze, and Top LV Desqueeze (timer moved cleanly to bottom-left"
            " under shutter/iris in Top LV Desqueeze so it never collides with the EV scale).",
            "Preserves h17d Fixes 1/2/3, h13c Focus Frame Yellow, h13b av-cam MapGen, and h18 see-through Exposure Info."]

if "--og-label-b" in sys.argv[1:]:
    # Test pack 2026-12-25 (hud_oglabel_b): hud_audio with Cinema HUD (OPENGATE label + top-centre timer in LV Top).
    # Private: never pushed.
    OUT = ROOT / "experimental" / "hud_oglabel_b"
    VERSION = "hud-oglabel-b-20261225"
    BASE = ROOT / "experimental" / "hud_audio"
    BASE_TAR_SHA = "5d54b59d13eb9907c117f8a278685bed3c51cce3110e0c068b06944527405b25"
    NAME = "CinemaHUD.mod"
    NEW = ROOT / "src" / "cinema_hud" / "build_hdinfo" / NAME
    NEW_SHA = "99fedf1948455cb0ee3869b3e229d9af3e199ebb5446addf2a3b664eaa9e167f"     # OPENGATE + floating top timer in LV Top
    SHIPPED_SHA = "1077b6516a2250f89c428b445bf2c38a12d409f853ec44d2adad11e685fea188"  # h14 in hud_audio
    SCAN_LOGS = False
    RECEIPT_FIX = False
    STALE_CHECK = False
    QUIET_USB = True          # already in hud_audio's launcher (idempotent)
    KEEP = KEEP + ["opengate_hdfront", "opengate_hd60", "opengate_hd", "final_update_v3", "opengate_hd120",
                   "opengate_hd120b", "opengate_hd120c", "opengate_hd120d", "hud_redframe", "hud_blink",
                   "opengate_hd120e", "opengate_hd120f", "final_update_v4", "opengate_f120", "final_update_v5",
                   "hud_pendfix", "expo_info", "final_update_v6", "hud_noscan", "hud_meter", "hud_hdmi4k",
                   "hud_focus", "hud_focus_b", "hud_audio", "hud_dispprobe", "hud_dispprobe_b", "hud_keepscreen",
                   "hud_hdinfo", "hud_hdinfo_b", "hud_hdinfo_c", "hud_hdinfo_d", "hud_focus_c", "hud_focus_d",
                   "hud_oglabel"]
    INFO = ["Test pack 2026-12-25 (hud_oglabel_b, 12 mods) = test pack hud_audio with CinemaHUD.mod 1077b651 ->"
            " 99fedf19 (OPENGATE readout + floating top-centre timer in LV Top, TEST BUILD ONLY).",
            "In Top LV Desqueeze (Sony Info: Hide), floats STBY 0:00:00 / REC timer centred at y=12 (clears"
            " Thick Red Frame and keeps the bottom strip clear for OPENGATE HD 24P / shutter / iris / EV / ISO).",
            "Preserves Centred LV Desqueeze OPENGATE readout, h17d Fixes 1/2/3, h13c Focus Frame Yellow, and h18."]

if "--dscreen" in sys.argv[1:]:
    # Test pack 2026-12-24 (hud_keepscreen): hud_audio with Cinema HUD h16 = h15b probe + Keep Screen (build_cinema_hud.py
    # --dscreen, cinema_dscreen.inc.h). Owner: camera screen black with HDMI Info. Display On; "Build the test".
    # Private: never pushed.
    OUT = ROOT / "experimental" / "hud_keepscreen"
    VERSION = "hud-keepscreen-20261224"
    BASE = ROOT / "experimental" / "hud_audio"
    BASE_TAR_SHA = "5d54b59d13eb9907c117f8a278685bed3c51cce3110e0c068b06944527405b25"
    NAME = "CinemaHUD.mod"
    NEW = ROOT / "src" / "cinema_hud" / "build_dscreen" / NAME
    NEW_SHA = "9b617fe752818a691dadc2e0f6b00f14f5bac520b7d0278006b8dc6bfa532f82"     # h16 Keep Screen test build
    SHIPPED_SHA = "1077b6516a2250f89c428b445bf2c38a12d409f853ec44d2adad11e685fea188"  # h14 in hud_audio
    SCAN_LOGS = False
    RECEIPT_FIX = False
    STALE_CHECK = False
    QUIET_USB = True          # already in hud_audio's launcher (idempotent)
    KEEP = KEEP + ["opengate_hdfront", "opengate_hd60", "opengate_hd", "final_update_v3", "opengate_hd120",
                   "opengate_hd120b", "opengate_hd120c", "opengate_hd120d", "hud_redframe", "hud_blink",
                   "opengate_hd120e", "opengate_hd120f", "final_update_v4", "opengate_f120", "final_update_v5",
                   "hud_pendfix", "expo_info", "final_update_v6", "hud_noscan", "hud_meter", "hud_hdmi4k",
                   "hud_focus", "hud_focus_b", "hud_audio", "hud_dispprobe", "hud_dispprobe_b"]
    INFO = ["Test pack 2026-12-24 (hud_keepscreen, 12 mods) = test pack hud_audio with CinemaHUD.mod 1077b651 ->"
            " 9b617fe7 (h16 = h14 + the h15b display probe + Keep Screen, TEST BUILD ONLY). Menu: MODS > Cinema HUD >"
            " HDMI 4K Info+Face gets a third value, Keep Screen (it leaves the HDMI 4K patches off).",
            "Keep Screen: while HDMI is connected (model/DISPLAY group 6 id 0x12006007 = 4), HDMI Info. Display is On"
            " (Bkup 0x01070a47 = 1), Bkup 0x01070b63 = 1, and Sony has had the camera screen off for 2 s (group 0x20 id"
            " 0x1200600b = 0): one call of Sony's own viewUnified2 4.04 helper +0x2d1a0c = the request Sony itself"
            " sends for Info Off (requestModelExecute(\"model/DISPLAY\", 0x13, {0x12006010: 0}), queued on Sony's"
            " event queue). Judged 3 s later (hud_ds_ok / hud_ds_fail); after a fail, nothing more until HDMI or Info"
            " changes. At most 10 requests per ON, 3 s apart.",
            "Undo: option away from Keep Screen, or Cinema HUD OFF, after ours: one call of Sony's own helper +0x2d196c"
            " = Sony's Info On request. Fail closed: both helpers (80 bytes each), three literals, the model name,"
            " the Bkup_Read stub and the model reader must hold the 4.04 bytes (hud_ds_fp 0000071f). No /dev/mem, no"
            " code patch, no backup write. 123 emulator tests (8 Keep Screen). Not camera-tested.",
            "Every other entry, and the launcher, are hud_audio's own bytes."]

if "--focus-d" in sys.argv[1:]:
    # Test pack 2026-12-24 (hud_focus_d): hud_audio with Cinema HUD h13c (256-slot AF + quad overdrive) + h17d + h18.
    # Private: never pushed.
    OUT = ROOT / "experimental" / "hud_focus_d"
    VERSION = "hud-focus-d-20261224"
    BASE = ROOT / "experimental" / "hud_audio"
    BASE_TAR_SHA = "5d54b59d13eb9907c117f8a278685bed3c51cce3110e0c068b06944527405b25"
    NAME = "CinemaHUD.mod"
    NEW = ROOT / "src" / "cinema_hud" / "build_hdinfo" / NAME
    NEW_SHA = "e60a1cb4a7675d0e8733a1349f7156e29107a49393a56fade071dbe1ef15296e"     # h13c v2 + h17d + h18 test build
    SHIPPED_SHA = "1077b6516a2250f89c428b445bf2c38a12d409f853ec44d2adad11e685fea188"  # h14 in hud_audio
    SCAN_LOGS = False
    RECEIPT_FIX = False
    STALE_CHECK = False
    QUIET_USB = True          # already in hud_audio's launcher (idempotent)
    KEEP = KEEP + ["opengate_hdfront", "opengate_hd60", "opengate_hd", "final_update_v3", "opengate_hd120",
                   "opengate_hd120b", "opengate_hd120c", "opengate_hd120d", "hud_redframe", "hud_blink",
                   "opengate_hd120e", "opengate_hd120f", "final_update_v4", "opengate_f120", "final_update_v5",
                   "hud_pendfix", "expo_info", "final_update_v6", "hud_noscan", "hud_meter", "hud_hdmi4k",
                   "hud_focus", "hud_focus_b", "hud_audio", "hud_dispprobe", "hud_dispprobe_b", "hud_keepscreen",
                   "hud_hdinfo", "hud_hdinfo_b", "hud_hdinfo_c", "hud_hdinfo_d", "hud_focus_c"]
    INFO = ["Test pack 2026-12-24 (hud_focus_d, 12 mods) = test pack hud_audio with CinemaHUD.mod 1077b651 ->"
            " e60a1cb4 (h13c v2 + h17d + h18, TEST BUILD ONLY).",
            "h13c v2 Focus Frame Yellow: bumps FFC_UI_MAX 48 -> 256 (0 slot overflow), excludes parent container"
            " PAS_AfWindowFlex_C (+0x8d8600) so dynamic Flexible Spot PAS_AfWindow_C (+0x8dc020) children tint"
            " once without double-multiply, adds PAS_AssistFrame_C (+0x8d9fa8), PAS_IconMario (+0x8dced0) and"
            " PAS_IconRosario (+0x8d9c10), and hooks libObj +0x80aa40/+0x80a758 on sentinel {0xff,0xee,0x01} to"
            " boost vertex RGB floats to (2.75, 2.55, 0.0) so Sony's ~45% grey bitmaps render vivid neon yellow"
            " while black 1px outlines and pure green in-focus frames remain intact.",
            "Preserves all verified h17d Fixes 1/2/3 (quick DISP, 1080p HDMI Face Box, zero-dropout Both Screens),"
            " h13b av-cam MapGen recolour and h18 see-through Exposure Info. Every other entry, and the launcher,"
            " are hud_audio's own bytes."]

if "--og-label" in sys.argv[1:]:
    # Test pack 2026-12-24 (hud_oglabel): hud_audio with Cinema HUD (OPENGATE label on Centred & Top LV Desqueeze).
    # Private: never pushed.
    OUT = ROOT / "experimental" / "hud_oglabel"
    VERSION = "hud-oglabel-20261224"
    BASE = ROOT / "experimental" / "hud_audio"
    BASE_TAR_SHA = "5d54b59d13eb9907c117f8a278685bed3c51cce3110e0c068b06944527405b25"
    NAME = "CinemaHUD.mod"
    NEW = ROOT / "src" / "cinema_hud" / "build_hdinfo" / NAME
    NEW_SHA = "ec6b238788a0901072b2aab153b2a595363323efeea68c6d96e549a746098aae"     # OPENGATE readout + h13c v2 + h17d + h18
    SHIPPED_SHA = "1077b6516a2250f89c428b445bf2c38a12d409f853ec44d2adad11e685fea188"  # h14 in hud_audio
    SCAN_LOGS = False
    RECEIPT_FIX = False
    STALE_CHECK = False
    QUIET_USB = True          # already in hud_audio's launcher (idempotent)
    KEEP = KEEP + ["opengate_hdfront", "opengate_hd60", "opengate_hd", "final_update_v3", "opengate_hd120",
                   "opengate_hd120b", "opengate_hd120c", "opengate_hd120d", "hud_redframe", "hud_blink",
                   "opengate_hd120e", "opengate_hd120f", "final_update_v4", "opengate_f120", "final_update_v5",
                   "hud_pendfix", "expo_info", "final_update_v6", "hud_noscan", "hud_meter", "hud_hdmi4k",
                   "hud_focus", "hud_focus_b", "hud_audio", "hud_dispprobe", "hud_dispprobe_b", "hud_keepscreen",
                   "hud_hdinfo", "hud_hdinfo_b", "hud_hdinfo_c", "hud_hdinfo_d", "hud_focus_c", "hud_focus_d"]
    INFO = ["Test pack 2026-12-24 (hud_oglabel, 12 mods) = test pack hud_audio with CinemaHUD.mod 1077b651 ->"
            " ec6b2387 (OPENGATE readout + h13c v2 + h17d + h18, TEST BUILD ONLY).",
            "Exposure Info top bar prefixes 'OPENGATE ' beside the record format ('OPENGATE HD 24P',"
            " 'OPENGATE HD 30P', 'OPENGATE 4K 24P', 'OPENGATE HD 120P', etc.) whenever Open Gate is active,"
            " across squeezed (16:9), Centred LV Desqueeze, and Top LV Desqueeze (timer moved cleanly to bottom-left"
            " under shutter/iris in Top LV Desqueeze so it never collides with the EV scale).",
            "Preserves h17d Fixes 1/2/3, h13c Focus Frame Yellow, h13b av-cam MapGen, and h18 see-through Exposure Info."]

if "--og-label-b" in sys.argv[1:]:
    # Test pack 2026-12-25 (hud_oglabel_b): hud_audio with Cinema HUD (OPENGATE label + top-centre timer in LV Top).
    # Private: never pushed.
    OUT = ROOT / "experimental" / "hud_oglabel_b"
    VERSION = "hud-oglabel-b-20261225"
    BASE = ROOT / "experimental" / "hud_audio"
    BASE_TAR_SHA = "5d54b59d13eb9907c117f8a278685bed3c51cce3110e0c068b06944527405b25"
    NAME = "CinemaHUD.mod"
    NEW = ROOT / "src" / "cinema_hud" / "build_hdinfo" / NAME
    NEW_SHA = "99fedf1948455cb0ee3869b3e229d9af3e199ebb5446addf2a3b664eaa9e167f"     # OPENGATE + floating top timer in LV Top
    SHIPPED_SHA = "1077b6516a2250f89c428b445bf2c38a12d409f853ec44d2adad11e685fea188"  # h14 in hud_audio
    SCAN_LOGS = False
    RECEIPT_FIX = False
    STALE_CHECK = False
    QUIET_USB = True          # already in hud_audio's launcher (idempotent)
    KEEP = KEEP + ["opengate_hdfront", "opengate_hd60", "opengate_hd", "final_update_v3", "opengate_hd120",
                   "opengate_hd120b", "opengate_hd120c", "opengate_hd120d", "hud_redframe", "hud_blink",
                   "opengate_hd120e", "opengate_hd120f", "final_update_v4", "opengate_f120", "final_update_v5",
                   "hud_pendfix", "expo_info", "final_update_v6", "hud_noscan", "hud_meter", "hud_hdmi4k",
                   "hud_focus", "hud_focus_b", "hud_audio", "hud_dispprobe", "hud_dispprobe_b", "hud_keepscreen",
                   "hud_hdinfo", "hud_hdinfo_b", "hud_hdinfo_c", "hud_hdinfo_d", "hud_focus_c", "hud_focus_d",
                   "hud_oglabel"]
    INFO = ["Test pack 2026-12-25 (hud_oglabel_b, 12 mods) = test pack hud_audio with CinemaHUD.mod 1077b651 ->"
            " 99fedf19 (OPENGATE readout + floating top-centre timer in LV Top, TEST BUILD ONLY).",
            "In Top LV Desqueeze (Sony Info: Hide), floats STBY 0:00:00 / REC timer centred at y=12 (clears"
            " Thick Red Frame and keeps the bottom strip clear for OPENGATE HD 24P / shutter / iris / EV / ISO).",
            "Preserves Centred LV Desqueeze OPENGATE readout, h17d Fixes 1/2/3, h13c Focus Frame Yellow, and h18."]

if "--hdinfo" in sys.argv[1:]:
    # Test pack 2026-12-24 (hud_hdinfo): hud_audio with Cinema HUD h17 = h15b probe + Both Screens (build_cinema_hud.py
    # --hdinfo, cinema_hdinfo.inc.h). Owner: in 1080p keep the camera screen on AND the info on the HDMI monitor;
    # "Build the test". Private: never pushed.
    OUT = ROOT / "experimental" / "hud_hdinfo"
    VERSION = "hud-hdinfo-20261224"
    BASE = ROOT / "experimental" / "hud_audio"
    BASE_TAR_SHA = "5d54b59d13eb9907c117f8a278685bed3c51cce3110e0c068b06944527405b25"
    NAME = "CinemaHUD.mod"
    NEW = ROOT / "src" / "cinema_hud" / "build_hdinfo" / NAME
    NEW_SHA = "c1702b9bc2d23be603e54bea0d90e1db0adf44a49fcc6f05aa49ded3483beda6"     # h17 Both Screens test build
    SHIPPED_SHA = "1077b6516a2250f89c428b445bf2c38a12d409f853ec44d2adad11e685fea188"  # h14 in hud_audio
    SCAN_LOGS = False
    RECEIPT_FIX = False
    STALE_CHECK = False
    QUIET_USB = True          # already in hud_audio's launcher (idempotent)
    KEEP = KEEP + ["opengate_hdfront", "opengate_hd60", "opengate_hd", "final_update_v3", "opengate_hd120",
                   "opengate_hd120b", "opengate_hd120c", "opengate_hd120d", "hud_redframe", "hud_blink",
                   "opengate_hd120e", "opengate_hd120f", "final_update_v4", "opengate_f120", "final_update_v5",
                   "hud_pendfix", "expo_info", "final_update_v6", "hud_noscan", "hud_meter", "hud_hdmi4k",
                   "hud_focus", "hud_focus_b", "hud_audio", "hud_dispprobe", "hud_dispprobe_b", "hud_keepscreen"]
    INFO = ["Test pack 2026-12-24 (hud_hdinfo, 12 mods) = test pack hud_audio with CinemaHUD.mod 1077b651 ->"
            " c1702b9b (h17 = h14 + the h15b display probe + Both Screens, TEST BUILD ONLY). Menu: MODS > Cinema HUD >"
            " HDMI 4K Info+Face gets a third value, Both Screens (it leaves the HDMI 4K patches off).",
            "Both Screens: while HDMI is connected (model/DISPLAY group 6 id 0x12006007 = 4), HDMI Info. Display is Off"
            " (Bkup 0x01070a47 = 0), Bkup 0x01070b63 = 1, Bkup 0x01070ee6 (4K Output Sel.) = 0, Sony has the camera"
            " screen on (group 0x20 id 0x1200600b = 1) and the HDMI info layer off (group 0x0c id 0x1200600b = 0) for"
            " 2 s, not recording: one call of Sony's own viewUnified2 4.04 helper +0x2d196c = the request Sony itself"
            " sends at HDMI unplug (requestModelExecute(\"model/DISPLAY\", 0x13, {0x12006010: 1}), queued on Sony's"
            " event queue), the value klauckter's camera-tested 4K patch sends in this mode. Judged 3 s later"
            " (hud_ds_ok / hud_ds_fail); after a fail, nothing more until HDMI or a setting changes. Sony resetting the"
            " layer after its menus re-arms it: at most 40 requests per HDMI connection, 3 s apart.",
            "Undo: option away from Both Screens, or Cinema HUD OFF, after ours: one call of Sony's own helper"
            " +0x2d1a0c = Sony's own Info Off request. Fail closed: both helpers (80 bytes each), three literals, the"
            " model name, the Bkup_Read stub and the model reader must hold the 4.04 bytes (hud_ds_fp 0000071f). No"
            " /dev/mem, no code patch, no backup write. 131 emulator tests (8 Both Screens). Not camera-tested.",
            "Every other entry, and the launcher, are hud_audio's own bytes."]

if "--focus-d" in sys.argv[1:]:
    # Test pack 2026-12-24 (hud_focus_d): hud_audio with Cinema HUD h13c (256-slot AF + quad overdrive) + h17d + h18.
    # Private: never pushed.
    OUT = ROOT / "experimental" / "hud_focus_d"
    VERSION = "hud-focus-d-20261224"
    BASE = ROOT / "experimental" / "hud_audio"
    BASE_TAR_SHA = "5d54b59d13eb9907c117f8a278685bed3c51cce3110e0c068b06944527405b25"
    NAME = "CinemaHUD.mod"
    NEW = ROOT / "src" / "cinema_hud" / "build_hdinfo" / NAME
    NEW_SHA = "e60a1cb4a7675d0e8733a1349f7156e29107a49393a56fade071dbe1ef15296e"     # h13c v2 + h17d + h18 test build
    SHIPPED_SHA = "1077b6516a2250f89c428b445bf2c38a12d409f853ec44d2adad11e685fea188"  # h14 in hud_audio
    SCAN_LOGS = False
    RECEIPT_FIX = False
    STALE_CHECK = False
    QUIET_USB = True          # already in hud_audio's launcher (idempotent)
    KEEP = KEEP + ["opengate_hdfront", "opengate_hd60", "opengate_hd", "final_update_v3", "opengate_hd120",
                   "opengate_hd120b", "opengate_hd120c", "opengate_hd120d", "hud_redframe", "hud_blink",
                   "opengate_hd120e", "opengate_hd120f", "final_update_v4", "opengate_f120", "final_update_v5",
                   "hud_pendfix", "expo_info", "final_update_v6", "hud_noscan", "hud_meter", "hud_hdmi4k",
                   "hud_focus", "hud_focus_b", "hud_audio", "hud_dispprobe", "hud_dispprobe_b", "hud_keepscreen",
                   "hud_hdinfo", "hud_hdinfo_b", "hud_hdinfo_c", "hud_hdinfo_d", "hud_focus_c"]
    INFO = ["Test pack 2026-12-24 (hud_focus_d, 12 mods) = test pack hud_audio with CinemaHUD.mod 1077b651 ->"
            " e60a1cb4 (h13c v2 + h17d + h18, TEST BUILD ONLY).",
            "h13c v2 Focus Frame Yellow: bumps FFC_UI_MAX 48 -> 256 (0 slot overflow), excludes parent container"
            " PAS_AfWindowFlex_C (+0x8d8600) so dynamic Flexible Spot PAS_AfWindow_C (+0x8dc020) children tint"
            " once without double-multiply, adds PAS_AssistFrame_C (+0x8d9fa8), PAS_IconMario (+0x8dced0) and"
            " PAS_IconRosario (+0x8d9c10), and hooks libObj +0x80aa40/+0x80a758 on sentinel {0xff,0xee,0x01} to"
            " boost vertex RGB floats to (2.75, 2.55, 0.0) so Sony's ~45% grey bitmaps render vivid neon yellow"
            " while black 1px outlines and pure green in-focus frames remain intact.",
            "Preserves all verified h17d Fixes 1/2/3 (quick DISP, 1080p HDMI Face Box, zero-dropout Both Screens),"
            " h13b av-cam MapGen recolour and h18 see-through Exposure Info. Every other entry, and the launcher,"
            " are hud_audio's own bytes."]

if "--og-label" in sys.argv[1:]:
    # Test pack 2026-12-24 (hud_oglabel): hud_audio with Cinema HUD (OPENGATE label on Centred & Top LV Desqueeze).
    # Private: never pushed.
    OUT = ROOT / "experimental" / "hud_oglabel"
    VERSION = "hud-oglabel-20261224"
    BASE = ROOT / "experimental" / "hud_audio"
    BASE_TAR_SHA = "5d54b59d13eb9907c117f8a278685bed3c51cce3110e0c068b06944527405b25"
    NAME = "CinemaHUD.mod"
    NEW = ROOT / "src" / "cinema_hud" / "build_hdinfo" / NAME
    NEW_SHA = "ec6b238788a0901072b2aab153b2a595363323efeea68c6d96e549a746098aae"     # OPENGATE readout + h13c v2 + h17d + h18
    SHIPPED_SHA = "1077b6516a2250f89c428b445bf2c38a12d409f853ec44d2adad11e685fea188"  # h14 in hud_audio
    SCAN_LOGS = False
    RECEIPT_FIX = False
    STALE_CHECK = False
    QUIET_USB = True          # already in hud_audio's launcher (idempotent)
    KEEP = KEEP + ["opengate_hdfront", "opengate_hd60", "opengate_hd", "final_update_v3", "opengate_hd120",
                   "opengate_hd120b", "opengate_hd120c", "opengate_hd120d", "hud_redframe", "hud_blink",
                   "opengate_hd120e", "opengate_hd120f", "final_update_v4", "opengate_f120", "final_update_v5",
                   "hud_pendfix", "expo_info", "final_update_v6", "hud_noscan", "hud_meter", "hud_hdmi4k",
                   "hud_focus", "hud_focus_b", "hud_audio", "hud_dispprobe", "hud_dispprobe_b", "hud_keepscreen",
                   "hud_hdinfo", "hud_hdinfo_b", "hud_hdinfo_c", "hud_hdinfo_d", "hud_focus_c", "hud_focus_d"]
    INFO = ["Test pack 2026-12-24 (hud_oglabel, 12 mods) = test pack hud_audio with CinemaHUD.mod 1077b651 ->"
            " ec6b2387 (OPENGATE readout + h13c v2 + h17d + h18, TEST BUILD ONLY).",
            "Exposure Info top bar prefixes 'OPENGATE ' beside the record format ('OPENGATE HD 24P',"
            " 'OPENGATE HD 30P', 'OPENGATE 4K 24P', 'OPENGATE HD 120P', etc.) whenever Open Gate is active,"
            " across squeezed (16:9), Centred LV Desqueeze, and Top LV Desqueeze (timer moved cleanly to bottom-left"
            " under shutter/iris in Top LV Desqueeze so it never collides with the EV scale).",
            "Preserves h17d Fixes 1/2/3, h13c Focus Frame Yellow, h13b av-cam MapGen, and h18 see-through Exposure Info."]

if "--og-label-b" in sys.argv[1:]:
    # Test pack 2026-12-25 (hud_oglabel_b): hud_audio with Cinema HUD (OPENGATE label + top-centre timer in LV Top).
    # Private: never pushed.
    OUT = ROOT / "experimental" / "hud_oglabel_b"
    VERSION = "hud-oglabel-b-20261225"
    BASE = ROOT / "experimental" / "hud_audio"
    BASE_TAR_SHA = "5d54b59d13eb9907c117f8a278685bed3c51cce3110e0c068b06944527405b25"
    NAME = "CinemaHUD.mod"
    NEW = ROOT / "src" / "cinema_hud" / "build_hdinfo" / NAME
    NEW_SHA = "99fedf1948455cb0ee3869b3e229d9af3e199ebb5446addf2a3b664eaa9e167f"     # OPENGATE + floating top timer in LV Top
    SHIPPED_SHA = "1077b6516a2250f89c428b445bf2c38a12d409f853ec44d2adad11e685fea188"  # h14 in hud_audio
    SCAN_LOGS = False
    RECEIPT_FIX = False
    STALE_CHECK = False
    QUIET_USB = True          # already in hud_audio's launcher (idempotent)
    KEEP = KEEP + ["opengate_hdfront", "opengate_hd60", "opengate_hd", "final_update_v3", "opengate_hd120",
                   "opengate_hd120b", "opengate_hd120c", "opengate_hd120d", "hud_redframe", "hud_blink",
                   "opengate_hd120e", "opengate_hd120f", "final_update_v4", "opengate_f120", "final_update_v5",
                   "hud_pendfix", "expo_info", "final_update_v6", "hud_noscan", "hud_meter", "hud_hdmi4k",
                   "hud_focus", "hud_focus_b", "hud_audio", "hud_dispprobe", "hud_dispprobe_b", "hud_keepscreen",
                   "hud_hdinfo", "hud_hdinfo_b", "hud_hdinfo_c", "hud_hdinfo_d", "hud_focus_c", "hud_focus_d",
                   "hud_oglabel"]
    INFO = ["Test pack 2026-12-25 (hud_oglabel_b, 12 mods) = test pack hud_audio with CinemaHUD.mod 1077b651 ->"
            " 99fedf19 (OPENGATE readout + floating top-centre timer in LV Top, TEST BUILD ONLY).",
            "In Top LV Desqueeze (Sony Info: Hide), floats STBY 0:00:00 / REC timer centred at y=12 (clears"
            " Thick Red Frame and keeps the bottom strip clear for OPENGATE HD 24P / shutter / iris / EV / ISO).",
            "Preserves Centred LV Desqueeze OPENGATE readout, h17d Fixes 1/2/3, h13c Focus Frame Yellow, and h18."]

if "--hdinfo-b" in sys.argv[1:]:
    # Test pack 2026-12-24 (hud_hdinfo_b): hud_audio with Cinema HUD h17b. Camera run of hud_hdinfo: both screens on
    # (camera screen + Sony's info on the monitor, in a 4:3 box over the 16:9 picture), but after a DISP press the
    # info never came back: Sony resets the layer ~1.5 s after DISP, our next request was undone by more DISP presses
    # and judged failed, and h17 stopped for good. h17b sends again once Sony's screen is still. Private: never pushed.
    OUT = ROOT / "experimental" / "hud_hdinfo_b"
    VERSION = "hud-hdinfo-b-20261224"
    BASE = ROOT / "experimental" / "hud_audio"
    BASE_TAR_SHA = "5d54b59d13eb9907c117f8a278685bed3c51cce3110e0c068b06944527405b25"
    NAME = "CinemaHUD.mod"
    NEW = ROOT / "src" / "cinema_hud" / "build_hdinfo" / NAME
    NEW_SHA = "a3ec8e83cb0da897a611830ff96c3cbbce448e98fc68788219737b6e858b7574"     # h17b Both Screens test build
    SHIPPED_SHA = "1077b6516a2250f89c428b445bf2c38a12d409f853ec44d2adad11e685fea188"  # h14 in hud_audio
    SCAN_LOGS = False
    RECEIPT_FIX = False
    STALE_CHECK = False
    QUIET_USB = True          # already in hud_audio's launcher (idempotent)
    KEEP = KEEP + ["opengate_hdfront", "opengate_hd60", "opengate_hd", "final_update_v3", "opengate_hd120",
                   "opengate_hd120b", "opengate_hd120c", "opengate_hd120d", "hud_redframe", "hud_blink",
                   "opengate_hd120e", "opengate_hd120f", "final_update_v4", "opengate_f120", "final_update_v5",
                   "hud_pendfix", "expo_info", "final_update_v6", "hud_noscan", "hud_meter", "hud_hdmi4k",
                   "hud_focus", "hud_focus_b", "hud_audio", "hud_dispprobe", "hud_dispprobe_b", "hud_keepscreen",
                   "hud_hdinfo"]
    INFO = ["Test pack 2026-12-24 (hud_hdinfo_b, 12 mods) = test pack hud_audio with CinemaHUD.mod 1077b651 ->"
            " a3ec8e83 (h17b = h17 Both Screens with the re-send fix, TEST BUILD ONLY). Menu as hud_hdinfo: MODS >"
            " Cinema HUD > HDMI 4K Info+Face > Both Screens.",
            "Both Screens as in hud_hdinfo: with HDMI connected, Info Off, Bkup 0x01070b63 = 1, 4K Output Sel. = 0 and"
            " the camera screen on, Sony's own viewUnified2 4.04 helper +0x2d196c ({0x12006010: 1}, what Sony sends at"
            " HDMI unplug) when Sony has turned the HDMI info layer off. h17b: Sony turns it off ~1.5 s after each DISP"
            " press and ~5 s after each menu (camera run hud_hdinfo); a new request follows once the layer reads off"
            " for 1 s and Sony's screen (live-view items, menu, recording, HDMI / Info / screen state) is still for 2 s.",
            "Guards: 3 s between requests, at most 200 per HDMI connection. A request whose 3 s window saw Sony's screen"
            " change is hud_ds_skip (not a fail). A real fail (layer never on, screen unchanged): hud_ds_fail and a 30 s"
            " pause; 3 in a row: hud_ds_stop. Sony turning it off 3 times with no screen change: hud_ds_flap and a 30 s"
            " pause; 3 pauses: hud_ds_stop. Stopped until HDMI, Info, the camera screen or the option changes.",
            "Undo and fail-closed checks as hud_hdinfo (hud_ds_fp 0000071f). No /dev/mem, no code patch, no backup"
            " write. 134 emulator tests (11 Both Screens). Not camera-tested.",
            "Every other entry, and the launcher, are hud_audio's own bytes."]

if "--focus-d" in sys.argv[1:]:
    # Test pack 2026-12-24 (hud_focus_d): hud_audio with Cinema HUD h13c (256-slot AF + quad overdrive) + h17d + h18.
    # Private: never pushed.
    OUT = ROOT / "experimental" / "hud_focus_d"
    VERSION = "hud-focus-d-20261224"
    BASE = ROOT / "experimental" / "hud_audio"
    BASE_TAR_SHA = "5d54b59d13eb9907c117f8a278685bed3c51cce3110e0c068b06944527405b25"
    NAME = "CinemaHUD.mod"
    NEW = ROOT / "src" / "cinema_hud" / "build_hdinfo" / NAME
    NEW_SHA = "e60a1cb4a7675d0e8733a1349f7156e29107a49393a56fade071dbe1ef15296e"     # h13c v2 + h17d + h18 test build
    SHIPPED_SHA = "1077b6516a2250f89c428b445bf2c38a12d409f853ec44d2adad11e685fea188"  # h14 in hud_audio
    SCAN_LOGS = False
    RECEIPT_FIX = False
    STALE_CHECK = False
    QUIET_USB = True          # already in hud_audio's launcher (idempotent)
    KEEP = KEEP + ["opengate_hdfront", "opengate_hd60", "opengate_hd", "final_update_v3", "opengate_hd120",
                   "opengate_hd120b", "opengate_hd120c", "opengate_hd120d", "hud_redframe", "hud_blink",
                   "opengate_hd120e", "opengate_hd120f", "final_update_v4", "opengate_f120", "final_update_v5",
                   "hud_pendfix", "expo_info", "final_update_v6", "hud_noscan", "hud_meter", "hud_hdmi4k",
                   "hud_focus", "hud_focus_b", "hud_audio", "hud_dispprobe", "hud_dispprobe_b", "hud_keepscreen",
                   "hud_hdinfo", "hud_hdinfo_b", "hud_hdinfo_c", "hud_hdinfo_d", "hud_focus_c"]
    INFO = ["Test pack 2026-12-24 (hud_focus_d, 12 mods) = test pack hud_audio with CinemaHUD.mod 1077b651 ->"
            " e60a1cb4 (h13c v2 + h17d + h18, TEST BUILD ONLY).",
            "h13c v2 Focus Frame Yellow: bumps FFC_UI_MAX 48 -> 256 (0 slot overflow), excludes parent container"
            " PAS_AfWindowFlex_C (+0x8d8600) so dynamic Flexible Spot PAS_AfWindow_C (+0x8dc020) children tint"
            " once without double-multiply, adds PAS_AssistFrame_C (+0x8d9fa8), PAS_IconMario (+0x8dced0) and"
            " PAS_IconRosario (+0x8d9c10), and hooks libObj +0x80aa40/+0x80a758 on sentinel {0xff,0xee,0x01} to"
            " boost vertex RGB floats to (2.75, 2.55, 0.0) so Sony's ~45% grey bitmaps render vivid neon yellow"
            " while black 1px outlines and pure green in-focus frames remain intact.",
            "Preserves all verified h17d Fixes 1/2/3 (quick DISP, 1080p HDMI Face Box, zero-dropout Both Screens),"
            " h13b av-cam MapGen recolour and h18 see-through Exposure Info. Every other entry, and the launcher,"
            " are hud_audio's own bytes."]

if "--og-label" in sys.argv[1:]:
    # Test pack 2026-12-24 (hud_oglabel): hud_audio with Cinema HUD (OPENGATE label on Centred & Top LV Desqueeze).
    # Private: never pushed.
    OUT = ROOT / "experimental" / "hud_oglabel"
    VERSION = "hud-oglabel-20261224"
    BASE = ROOT / "experimental" / "hud_audio"
    BASE_TAR_SHA = "5d54b59d13eb9907c117f8a278685bed3c51cce3110e0c068b06944527405b25"
    NAME = "CinemaHUD.mod"
    NEW = ROOT / "src" / "cinema_hud" / "build_hdinfo" / NAME
    NEW_SHA = "ec6b238788a0901072b2aab153b2a595363323efeea68c6d96e549a746098aae"     # OPENGATE readout + h13c v2 + h17d + h18
    SHIPPED_SHA = "1077b6516a2250f89c428b445bf2c38a12d409f853ec44d2adad11e685fea188"  # h14 in hud_audio
    SCAN_LOGS = False
    RECEIPT_FIX = False
    STALE_CHECK = False
    QUIET_USB = True          # already in hud_audio's launcher (idempotent)
    KEEP = KEEP + ["opengate_hdfront", "opengate_hd60", "opengate_hd", "final_update_v3", "opengate_hd120",
                   "opengate_hd120b", "opengate_hd120c", "opengate_hd120d", "hud_redframe", "hud_blink",
                   "opengate_hd120e", "opengate_hd120f", "final_update_v4", "opengate_f120", "final_update_v5",
                   "hud_pendfix", "expo_info", "final_update_v6", "hud_noscan", "hud_meter", "hud_hdmi4k",
                   "hud_focus", "hud_focus_b", "hud_audio", "hud_dispprobe", "hud_dispprobe_b", "hud_keepscreen",
                   "hud_hdinfo", "hud_hdinfo_b", "hud_hdinfo_c", "hud_hdinfo_d", "hud_focus_c", "hud_focus_d"]
    INFO = ["Test pack 2026-12-24 (hud_oglabel, 12 mods) = test pack hud_audio with CinemaHUD.mod 1077b651 ->"
            " ec6b2387 (OPENGATE readout + h13c v2 + h17d + h18, TEST BUILD ONLY).",
            "Exposure Info top bar prefixes 'OPENGATE ' beside the record format ('OPENGATE HD 24P',"
            " 'OPENGATE HD 30P', 'OPENGATE 4K 24P', 'OPENGATE HD 120P', etc.) whenever Open Gate is active,"
            " across squeezed (16:9), Centred LV Desqueeze, and Top LV Desqueeze (timer moved cleanly to bottom-left"
            " under shutter/iris in Top LV Desqueeze so it never collides with the EV scale).",
            "Preserves h17d Fixes 1/2/3, h13c Focus Frame Yellow, h13b av-cam MapGen, and h18 see-through Exposure Info."]

if "--og-label-b" in sys.argv[1:]:
    # Test pack 2026-12-25 (hud_oglabel_b): hud_audio with Cinema HUD (OPENGATE label + top-centre timer in LV Top).
    # Private: never pushed.
    OUT = ROOT / "experimental" / "hud_oglabel_b"
    VERSION = "hud-oglabel-b-20261225"
    BASE = ROOT / "experimental" / "hud_audio"
    BASE_TAR_SHA = "5d54b59d13eb9907c117f8a278685bed3c51cce3110e0c068b06944527405b25"
    NAME = "CinemaHUD.mod"
    NEW = ROOT / "src" / "cinema_hud" / "build_hdinfo" / NAME
    NEW_SHA = "99fedf1948455cb0ee3869b3e229d9af3e199ebb5446addf2a3b664eaa9e167f"     # OPENGATE + floating top timer in LV Top
    SHIPPED_SHA = "1077b6516a2250f89c428b445bf2c38a12d409f853ec44d2adad11e685fea188"  # h14 in hud_audio
    SCAN_LOGS = False
    RECEIPT_FIX = False
    STALE_CHECK = False
    QUIET_USB = True          # already in hud_audio's launcher (idempotent)
    KEEP = KEEP + ["opengate_hdfront", "opengate_hd60", "opengate_hd", "final_update_v3", "opengate_hd120",
                   "opengate_hd120b", "opengate_hd120c", "opengate_hd120d", "hud_redframe", "hud_blink",
                   "opengate_hd120e", "opengate_hd120f", "final_update_v4", "opengate_f120", "final_update_v5",
                   "hud_pendfix", "expo_info", "final_update_v6", "hud_noscan", "hud_meter", "hud_hdmi4k",
                   "hud_focus", "hud_focus_b", "hud_audio", "hud_dispprobe", "hud_dispprobe_b", "hud_keepscreen",
                   "hud_hdinfo", "hud_hdinfo_b", "hud_hdinfo_c", "hud_hdinfo_d", "hud_focus_c", "hud_focus_d",
                   "hud_oglabel"]
    INFO = ["Test pack 2026-12-25 (hud_oglabel_b, 12 mods) = test pack hud_audio with CinemaHUD.mod 1077b651 ->"
            " 99fedf19 (OPENGATE readout + floating top-centre timer in LV Top, TEST BUILD ONLY).",
            "In Top LV Desqueeze (Sony Info: Hide), floats STBY 0:00:00 / REC timer centred at y=12 (clears"
            " Thick Red Frame and keeps the bottom strip clear for OPENGATE HD 24P / shutter / iris / EV / ISO).",
            "Preserves Centred LV Desqueeze OPENGATE readout, h17d Fixes 1/2/3, h13c Focus Frame Yellow, and h18."]

if "--hdinfo-c" in sys.argv[1:]:
    # Test pack 2026-12-24 (hud_hdinfo_c): hud_audio with Cinema HUD h17c + h18. Camera run of hud_hdinfo_b: the info
    # came back after DISP and menus (no fails) but 4-5 s later and not while recording; our own Exposure Info showed on
    # the monitor with black bars over the picture ("so ugly"). h17c: faster re-send, also while recording; h18:
    # Exposure Info see-through with Sony Info: Hide. Private: never pushed.
    OUT = ROOT / "experimental" / "hud_hdinfo_c"
    VERSION = "hud-hdinfo-c-20261224"
    BASE = ROOT / "experimental" / "hud_audio"
    BASE_TAR_SHA = "5d54b59d13eb9907c117f8a278685bed3c51cce3110e0c068b06944527405b25"
    NAME = "CinemaHUD.mod"
    NEW = ROOT / "src" / "cinema_hud" / "build_hdinfo" / NAME
    NEW_SHA = "cd2698202a21501f8e546c8324718a533dfe09e5390c54fd7b4b22ee2289e163"     # h17c + h18 Both Screens test build
    SHIPPED_SHA = "1077b6516a2250f89c428b445bf2c38a12d409f853ec44d2adad11e685fea188"  # h14 in hud_audio
    SCAN_LOGS = False
    RECEIPT_FIX = False
    STALE_CHECK = False
    QUIET_USB = True          # already in hud_audio's launcher (idempotent)
    KEEP = KEEP + ["opengate_hdfront", "opengate_hd60", "opengate_hd", "final_update_v3", "opengate_hd120",
                   "opengate_hd120b", "opengate_hd120c", "opengate_hd120d", "hud_redframe", "hud_blink",
                   "opengate_hd120e", "opengate_hd120f", "final_update_v4", "opengate_f120", "final_update_v5",
                   "hud_pendfix", "expo_info", "final_update_v6", "hud_noscan", "hud_meter", "hud_hdmi4k",
                   "hud_focus", "hud_focus_b", "hud_audio", "hud_dispprobe", "hud_dispprobe_b", "hud_keepscreen",
                   "hud_hdinfo", "hud_hdinfo_b"]
    INFO = ["Test pack 2026-12-24 (hud_hdinfo_c, 12 mods) = test pack hud_audio with CinemaHUD.mod 1077b651 ->"
            " cd269820 (h17c + h18, TEST BUILD ONLY). Menu as hud_hdinfo_b: MODS > Cinema HUD > HDMI 4K Info+Face >"
            " Both Screens.",
            "h17c: Both Screens re-sends Sony's own {0x12006010: 1} request (viewUnified2 4.04 +0x2d196c) 0.3 s after"
            " Sony turns the HDMI info layer off and once Sony's screen is still for 0.5 s (h17b: 1 s and 2 s), at most"
            " one per 1 s (h17b 3 s), polled every 150 ms (render hook reason bit 5 steps the HUD while it waits), and"
            " also while recording (h17b waited for the end). Judged 1.5 s later. Fail / flap / stop / cap guards and"
            " the undo as hud_hdinfo_b.",
            "h18: Exposure Info see-through with Sony Info: Hide (no black strip, no black top band; every glyph, line"
            " and icon drawn on its own 1 px black edge, the audio meter on a small dark backing). With Show the black"
            " strip and band stay (Sony's icons sit there). Also in the normal build (e5fc9077), not in any final pack.",
            "No /dev/mem, no code patch, no backup write. 136 emulator tests (12 Both Screens, 1 see-through). Not"
            " camera-tested.",
            "Every other entry, and the launcher, are hud_audio's own bytes."]

if "--focus-d" in sys.argv[1:]:
    # Test pack 2026-12-24 (hud_focus_d): hud_audio with Cinema HUD h13c (256-slot AF + quad overdrive) + h17d + h18.
    # Private: never pushed.
    OUT = ROOT / "experimental" / "hud_focus_d"
    VERSION = "hud-focus-d-20261224"
    BASE = ROOT / "experimental" / "hud_audio"
    BASE_TAR_SHA = "5d54b59d13eb9907c117f8a278685bed3c51cce3110e0c068b06944527405b25"
    NAME = "CinemaHUD.mod"
    NEW = ROOT / "src" / "cinema_hud" / "build_hdinfo" / NAME
    NEW_SHA = "e60a1cb4a7675d0e8733a1349f7156e29107a49393a56fade071dbe1ef15296e"     # h13c v2 + h17d + h18 test build
    SHIPPED_SHA = "1077b6516a2250f89c428b445bf2c38a12d409f853ec44d2adad11e685fea188"  # h14 in hud_audio
    SCAN_LOGS = False
    RECEIPT_FIX = False
    STALE_CHECK = False
    QUIET_USB = True          # already in hud_audio's launcher (idempotent)
    KEEP = KEEP + ["opengate_hdfront", "opengate_hd60", "opengate_hd", "final_update_v3", "opengate_hd120",
                   "opengate_hd120b", "opengate_hd120c", "opengate_hd120d", "hud_redframe", "hud_blink",
                   "opengate_hd120e", "opengate_hd120f", "final_update_v4", "opengate_f120", "final_update_v5",
                   "hud_pendfix", "expo_info", "final_update_v6", "hud_noscan", "hud_meter", "hud_hdmi4k",
                   "hud_focus", "hud_focus_b", "hud_audio", "hud_dispprobe", "hud_dispprobe_b", "hud_keepscreen",
                   "hud_hdinfo", "hud_hdinfo_b", "hud_hdinfo_c", "hud_hdinfo_d", "hud_focus_c"]
    INFO = ["Test pack 2026-12-24 (hud_focus_d, 12 mods) = test pack hud_audio with CinemaHUD.mod 1077b651 ->"
            " e60a1cb4 (h13c v2 + h17d + h18, TEST BUILD ONLY).",
            "h13c v2 Focus Frame Yellow: bumps FFC_UI_MAX 48 -> 256 (0 slot overflow), excludes parent container"
            " PAS_AfWindowFlex_C (+0x8d8600) so dynamic Flexible Spot PAS_AfWindow_C (+0x8dc020) children tint"
            " once without double-multiply, adds PAS_AssistFrame_C (+0x8d9fa8), PAS_IconMario (+0x8dced0) and"
            " PAS_IconRosario (+0x8d9c10), and hooks libObj +0x80aa40/+0x80a758 on sentinel {0xff,0xee,0x01} to"
            " boost vertex RGB floats to (2.75, 2.55, 0.0) so Sony's ~45% grey bitmaps render vivid neon yellow"
            " while black 1px outlines and pure green in-focus frames remain intact.",
            "Preserves all verified h17d Fixes 1/2/3 (quick DISP, 1080p HDMI Face Box, zero-dropout Both Screens),"
            " h13b av-cam MapGen recolour and h18 see-through Exposure Info. Every other entry, and the launcher,"
            " are hud_audio's own bytes."]

if "--og-label" in sys.argv[1:]:
    # Test pack 2026-12-24 (hud_oglabel): hud_audio with Cinema HUD (OPENGATE label on Centred & Top LV Desqueeze).
    # Private: never pushed.
    OUT = ROOT / "experimental" / "hud_oglabel"
    VERSION = "hud-oglabel-20261224"
    BASE = ROOT / "experimental" / "hud_audio"
    BASE_TAR_SHA = "5d54b59d13eb9907c117f8a278685bed3c51cce3110e0c068b06944527405b25"
    NAME = "CinemaHUD.mod"
    NEW = ROOT / "src" / "cinema_hud" / "build_hdinfo" / NAME
    NEW_SHA = "ec6b238788a0901072b2aab153b2a595363323efeea68c6d96e549a746098aae"     # OPENGATE readout + h13c v2 + h17d + h18
    SHIPPED_SHA = "1077b6516a2250f89c428b445bf2c38a12d409f853ec44d2adad11e685fea188"  # h14 in hud_audio
    SCAN_LOGS = False
    RECEIPT_FIX = False
    STALE_CHECK = False
    QUIET_USB = True          # already in hud_audio's launcher (idempotent)
    KEEP = KEEP + ["opengate_hdfront", "opengate_hd60", "opengate_hd", "final_update_v3", "opengate_hd120",
                   "opengate_hd120b", "opengate_hd120c", "opengate_hd120d", "hud_redframe", "hud_blink",
                   "opengate_hd120e", "opengate_hd120f", "final_update_v4", "opengate_f120", "final_update_v5",
                   "hud_pendfix", "expo_info", "final_update_v6", "hud_noscan", "hud_meter", "hud_hdmi4k",
                   "hud_focus", "hud_focus_b", "hud_audio", "hud_dispprobe", "hud_dispprobe_b", "hud_keepscreen",
                   "hud_hdinfo", "hud_hdinfo_b", "hud_hdinfo_c", "hud_hdinfo_d", "hud_focus_c", "hud_focus_d"]
    INFO = ["Test pack 2026-12-24 (hud_oglabel, 12 mods) = test pack hud_audio with CinemaHUD.mod 1077b651 ->"
            " ec6b2387 (OPENGATE readout + h13c v2 + h17d + h18, TEST BUILD ONLY).",
            "Exposure Info top bar prefixes 'OPENGATE ' beside the record format ('OPENGATE HD 24P',"
            " 'OPENGATE HD 30P', 'OPENGATE 4K 24P', 'OPENGATE HD 120P', etc.) whenever Open Gate is active,"
            " across squeezed (16:9), Centred LV Desqueeze, and Top LV Desqueeze (timer moved cleanly to bottom-left"
            " under shutter/iris in Top LV Desqueeze so it never collides with the EV scale).",
            "Preserves h17d Fixes 1/2/3, h13c Focus Frame Yellow, h13b av-cam MapGen, and h18 see-through Exposure Info."]

if "--og-label-b" in sys.argv[1:]:
    # Test pack 2026-12-25 (hud_oglabel_b): hud_audio with Cinema HUD (OPENGATE label + top-centre timer in LV Top).
    # Private: never pushed.
    OUT = ROOT / "experimental" / "hud_oglabel_b"
    VERSION = "hud-oglabel-b-20261225"
    BASE = ROOT / "experimental" / "hud_audio"
    BASE_TAR_SHA = "5d54b59d13eb9907c117f8a278685bed3c51cce3110e0c068b06944527405b25"
    NAME = "CinemaHUD.mod"
    NEW = ROOT / "src" / "cinema_hud" / "build_hdinfo" / NAME
    NEW_SHA = "99fedf1948455cb0ee3869b3e229d9af3e199ebb5446addf2a3b664eaa9e167f"     # OPENGATE + floating top timer in LV Top
    SHIPPED_SHA = "1077b6516a2250f89c428b445bf2c38a12d409f853ec44d2adad11e685fea188"  # h14 in hud_audio
    SCAN_LOGS = False
    RECEIPT_FIX = False
    STALE_CHECK = False
    QUIET_USB = True          # already in hud_audio's launcher (idempotent)
    KEEP = KEEP + ["opengate_hdfront", "opengate_hd60", "opengate_hd", "final_update_v3", "opengate_hd120",
                   "opengate_hd120b", "opengate_hd120c", "opengate_hd120d", "hud_redframe", "hud_blink",
                   "opengate_hd120e", "opengate_hd120f", "final_update_v4", "opengate_f120", "final_update_v5",
                   "hud_pendfix", "expo_info", "final_update_v6", "hud_noscan", "hud_meter", "hud_hdmi4k",
                   "hud_focus", "hud_focus_b", "hud_audio", "hud_dispprobe", "hud_dispprobe_b", "hud_keepscreen",
                   "hud_hdinfo", "hud_hdinfo_b", "hud_hdinfo_c", "hud_hdinfo_d", "hud_focus_c", "hud_focus_d",
                   "hud_oglabel"]
    INFO = ["Test pack 2026-12-25 (hud_oglabel_b, 12 mods) = test pack hud_audio with CinemaHUD.mod 1077b651 ->"
            " 99fedf19 (OPENGATE readout + floating top-centre timer in LV Top, TEST BUILD ONLY).",
            "In Top LV Desqueeze (Sony Info: Hide), floats STBY 0:00:00 / REC timer centred at y=12 (clears"
            " Thick Red Frame and keeps the bottom strip clear for OPENGATE HD 24P / shutter / iris / EV / ISO).",
            "Preserves Centred LV Desqueeze OPENGATE readout, h17d Fixes 1/2/3, h13c Focus Frame Yellow, and h18."]

if "--hdinfo-d" in sys.argv[1:]:
    # Test pack 2026-12-24 (hud_hdinfo_d): hud_audio with Cinema HUD h17d + h18.
    # Fix 1: ds_sig hashes hides + shows + ds_chg so quick DISP presses with equal trk_n skip rather than fail.
    # Fix 2: send/undo {"@M00B", 0x78, {0x36f: 7 / 3}} (+0x2d1a5c / +0x2d19bc) for Face Box on HDMI in 1080p.
    # Fix 3: zero-dropout Both Screens patches enterConcurrentHdmiMode (+0x2d2b80..+0x2d2b91, 18 B) mutually
    # exclusive with h12 (CFG_HDMI == 1), fail-closed on non-stock bytes, with full rollback and R-X restore.
    # Private: never pushed.
    OUT = ROOT / "experimental" / "hud_hdinfo_d"
    VERSION = "hud-hdinfo-d-20261224"
    BASE = ROOT / "experimental" / "hud_audio"
    BASE_TAR_SHA = "5d54b59d13eb9907c117f8a278685bed3c51cce3110e0c068b06944527405b25"
    NAME = "CinemaHUD.mod"
    NEW = ROOT / "src" / "cinema_hud" / "build_hdinfo" / NAME
    NEW_SHA = "35d0aa7c4c5bc89bc5b3d0e4f15048fba548d03fd64c72eb6728d30ac6ea9c41"     # h17d + h18 Both Screens test build
    SHIPPED_SHA = "1077b6516a2250f89c428b445bf2c38a12d409f853ec44d2adad11e685fea188"  # h14 in hud_audio
    SCAN_LOGS = False
    RECEIPT_FIX = False
    STALE_CHECK = False
    QUIET_USB = True          # already in hud_audio's launcher (idempotent)
    KEEP = KEEP + ["opengate_hdfront", "opengate_hd60", "opengate_hd", "final_update_v3", "opengate_hd120",
                   "opengate_hd120b", "opengate_hd120c", "opengate_hd120d", "hud_redframe", "hud_blink",
                   "opengate_hd120e", "opengate_hd120f", "final_update_v4", "opengate_f120", "final_update_v5",
                   "hud_pendfix", "expo_info", "final_update_v6", "hud_noscan", "hud_meter", "hud_hdmi4k",
                   "hud_focus", "hud_focus_b", "hud_audio", "hud_dispprobe", "hud_dispprobe_b", "hud_keepscreen",
                   "hud_hdinfo", "hud_hdinfo_b", "hud_hdinfo_c"]
    INFO = ["Test pack 2026-12-24 (hud_hdinfo_d, 12 mods) = test pack hud_audio with CinemaHUD.mod 1077b651 ->"
            " 35d0aa7c (h17d + h18, TEST BUILD ONLY). Menu as hud_hdinfo_c: MODS > Cinema HUD > HDMI 4K Info+Face >"
            " Both Screens.",
            "h17d Fix 1 (quick DISP): ds_sig hashes si->hides + si->shows + si->ds_chg (tracked add/drop churn) in"
            " non-overlapping bits, so quick DISP presses that leave si->trk_n equal still count as hud_ds_skip,"
            " not hud_ds_fail (both Sony Info = Hide and Show).",
            "h17d Fix 2 (HDMI Face Box in 1080p): sends viewUnified2 +0x2d1a5c (@M00B 0x78 {0x36f: 7}) alongside"
            " {0x12006010: 1}, and restores +0x2d19bc ({0x36f: 3}) on undo. Both 76-byte helpers fingerprinted"
            " (hud_ds_fp 0000077f).",
            "h17d Fix 3 (zero-dropout Both Screens): patches viewUnified2 +0x2d2b80..+0x2d2b91 inside"
            " enterConcurrentHdmiMode (bl +0x2d196c + bl +0x2d1a5c) so Sony keeps both the info layer and Face Box"
            " on at HDMI plug, DISP and REC without waiting for a resend (resend loop stays as fallback). Mutually"
            " exclusive with h12 (CFG_HDMI == 1), fail-closed on non-stock/foreign bytes, with readback, rollback"
            " and R-X restore.",
            "h18 see-through Exposure Info preserved unchanged. Levels audit: PAS_WaterLeveling is a standard OSD"
            " widget in the same mirrored GLES canvas (no separate LCD-only hide path in viewUnified2.so/libObj.so;"
            " dropped earlier when DISP reset {0x12006010: 0}).",
            "139 emulator tests pass on all four builds. Not camera-tested.",
            "Every other entry, and the launcher, are hud_audio's own bytes."]

if "--focus-d" in sys.argv[1:]:
    # Test pack 2026-12-24 (hud_focus_d): hud_audio with Cinema HUD h13c (256-slot AF + quad overdrive) + h17d + h18.
    # Private: never pushed.
    OUT = ROOT / "experimental" / "hud_focus_d"
    VERSION = "hud-focus-d-20261224"
    BASE = ROOT / "experimental" / "hud_audio"
    BASE_TAR_SHA = "5d54b59d13eb9907c117f8a278685bed3c51cce3110e0c068b06944527405b25"
    NAME = "CinemaHUD.mod"
    NEW = ROOT / "src" / "cinema_hud" / "build_hdinfo" / NAME
    NEW_SHA = "e60a1cb4a7675d0e8733a1349f7156e29107a49393a56fade071dbe1ef15296e"     # h13c v2 + h17d + h18 test build
    SHIPPED_SHA = "1077b6516a2250f89c428b445bf2c38a12d409f853ec44d2adad11e685fea188"  # h14 in hud_audio
    SCAN_LOGS = False
    RECEIPT_FIX = False
    STALE_CHECK = False
    QUIET_USB = True          # already in hud_audio's launcher (idempotent)
    KEEP = KEEP + ["opengate_hdfront", "opengate_hd60", "opengate_hd", "final_update_v3", "opengate_hd120",
                   "opengate_hd120b", "opengate_hd120c", "opengate_hd120d", "hud_redframe", "hud_blink",
                   "opengate_hd120e", "opengate_hd120f", "final_update_v4", "opengate_f120", "final_update_v5",
                   "hud_pendfix", "expo_info", "final_update_v6", "hud_noscan", "hud_meter", "hud_hdmi4k",
                   "hud_focus", "hud_focus_b", "hud_audio", "hud_dispprobe", "hud_dispprobe_b", "hud_keepscreen",
                   "hud_hdinfo", "hud_hdinfo_b", "hud_hdinfo_c", "hud_hdinfo_d", "hud_focus_c"]
    INFO = ["Test pack 2026-12-24 (hud_focus_d, 12 mods) = test pack hud_audio with CinemaHUD.mod 1077b651 ->"
            " e60a1cb4 (h13c v2 + h17d + h18, TEST BUILD ONLY).",
            "h13c v2 Focus Frame Yellow: bumps FFC_UI_MAX 48 -> 256 (0 slot overflow), excludes parent container"
            " PAS_AfWindowFlex_C (+0x8d8600) so dynamic Flexible Spot PAS_AfWindow_C (+0x8dc020) children tint"
            " once without double-multiply, adds PAS_AssistFrame_C (+0x8d9fa8), PAS_IconMario (+0x8dced0) and"
            " PAS_IconRosario (+0x8d9c10), and hooks libObj +0x80aa40/+0x80a758 on sentinel {0xff,0xee,0x01} to"
            " boost vertex RGB floats to (2.75, 2.55, 0.0) so Sony's ~45% grey bitmaps render vivid neon yellow"
            " while black 1px outlines and pure green in-focus frames remain intact.",
            "Preserves all verified h17d Fixes 1/2/3 (quick DISP, 1080p HDMI Face Box, zero-dropout Both Screens),"
            " h13b av-cam MapGen recolour and h18 see-through Exposure Info. Every other entry, and the launcher,"
            " are hud_audio's own bytes."]

if "--og-label" in sys.argv[1:]:
    # Test pack 2026-12-24 (hud_oglabel): hud_audio with Cinema HUD (OPENGATE label on Centred & Top LV Desqueeze).
    # Private: never pushed.
    OUT = ROOT / "experimental" / "hud_oglabel"
    VERSION = "hud-oglabel-20261224"
    BASE = ROOT / "experimental" / "hud_audio"
    BASE_TAR_SHA = "5d54b59d13eb9907c117f8a278685bed3c51cce3110e0c068b06944527405b25"
    NAME = "CinemaHUD.mod"
    NEW = ROOT / "src" / "cinema_hud" / "build_hdinfo" / NAME
    NEW_SHA = "ec6b238788a0901072b2aab153b2a595363323efeea68c6d96e549a746098aae"     # OPENGATE readout + h13c v2 + h17d + h18
    SHIPPED_SHA = "1077b6516a2250f89c428b445bf2c38a12d409f853ec44d2adad11e685fea188"  # h14 in hud_audio
    SCAN_LOGS = False
    RECEIPT_FIX = False
    STALE_CHECK = False
    QUIET_USB = True          # already in hud_audio's launcher (idempotent)
    KEEP = KEEP + ["opengate_hdfront", "opengate_hd60", "opengate_hd", "final_update_v3", "opengate_hd120",
                   "opengate_hd120b", "opengate_hd120c", "opengate_hd120d", "hud_redframe", "hud_blink",
                   "opengate_hd120e", "opengate_hd120f", "final_update_v4", "opengate_f120", "final_update_v5",
                   "hud_pendfix", "expo_info", "final_update_v6", "hud_noscan", "hud_meter", "hud_hdmi4k",
                   "hud_focus", "hud_focus_b", "hud_audio", "hud_dispprobe", "hud_dispprobe_b", "hud_keepscreen",
                   "hud_hdinfo", "hud_hdinfo_b", "hud_hdinfo_c", "hud_hdinfo_d", "hud_focus_c", "hud_focus_d"]
    INFO = ["Test pack 2026-12-24 (hud_oglabel, 12 mods) = test pack hud_audio with CinemaHUD.mod 1077b651 ->"
            " ec6b2387 (OPENGATE readout + h13c v2 + h17d + h18, TEST BUILD ONLY).",
            "Exposure Info top bar prefixes 'OPENGATE ' beside the record format ('OPENGATE HD 24P',"
            " 'OPENGATE HD 30P', 'OPENGATE 4K 24P', 'OPENGATE HD 120P', etc.) whenever Open Gate is active,"
            " across squeezed (16:9), Centred LV Desqueeze, and Top LV Desqueeze (timer moved cleanly to bottom-left"
            " under shutter/iris in Top LV Desqueeze so it never collides with the EV scale).",
            "Preserves h17d Fixes 1/2/3, h13c Focus Frame Yellow, h13b av-cam MapGen, and h18 see-through Exposure Info."]

if "--og-label-b" in sys.argv[1:]:
    # Test pack 2026-12-25 (hud_oglabel_b): hud_audio with Cinema HUD (OPENGATE label + top-centre timer in LV Top).
    # Private: never pushed.
    OUT = ROOT / "experimental" / "hud_oglabel_b"
    VERSION = "hud-oglabel-b-20261225"
    BASE = ROOT / "experimental" / "hud_audio"
    BASE_TAR_SHA = "5d54b59d13eb9907c117f8a278685bed3c51cce3110e0c068b06944527405b25"
    NAME = "CinemaHUD.mod"
    NEW = ROOT / "src" / "cinema_hud" / "build_hdinfo" / NAME
    NEW_SHA = "99fedf1948455cb0ee3869b3e229d9af3e199ebb5446addf2a3b664eaa9e167f"     # OPENGATE + floating top timer in LV Top
    SHIPPED_SHA = "1077b6516a2250f89c428b445bf2c38a12d409f853ec44d2adad11e685fea188"  # h14 in hud_audio
    SCAN_LOGS = False
    RECEIPT_FIX = False
    STALE_CHECK = False
    QUIET_USB = True          # already in hud_audio's launcher (idempotent)
    KEEP = KEEP + ["opengate_hdfront", "opengate_hd60", "opengate_hd", "final_update_v3", "opengate_hd120",
                   "opengate_hd120b", "opengate_hd120c", "opengate_hd120d", "hud_redframe", "hud_blink",
                   "opengate_hd120e", "opengate_hd120f", "final_update_v4", "opengate_f120", "final_update_v5",
                   "hud_pendfix", "expo_info", "final_update_v6", "hud_noscan", "hud_meter", "hud_hdmi4k",
                   "hud_focus", "hud_focus_b", "hud_audio", "hud_dispprobe", "hud_dispprobe_b", "hud_keepscreen",
                   "hud_hdinfo", "hud_hdinfo_b", "hud_hdinfo_c", "hud_hdinfo_d", "hud_focus_c", "hud_focus_d",
                   "hud_oglabel"]
    INFO = ["Test pack 2026-12-25 (hud_oglabel_b, 12 mods) = test pack hud_audio with CinemaHUD.mod 1077b651 ->"
            " 99fedf19 (OPENGATE readout + floating top-centre timer in LV Top, TEST BUILD ONLY).",
            "In Top LV Desqueeze (Sony Info: Hide), floats STBY 0:00:00 / REC timer centred at y=12 (clears"
            " Thick Red Frame and keeps the bottom strip clear for OPENGATE HD 24P / shutter / iris / EV / ISO).",
            "Preserves Centred LV Desqueeze OPENGATE readout, h17d Fixes 1/2/3, h13c Focus Frame Yellow, and h18."]

if "--focus-c" in sys.argv[1:]:
    # Test pack 2026-12-24 (hud_focus_c): hud_audio with Cinema HUD h13c (AF UI Yellow) + h17d + h18.
    # Private: never pushed.
    OUT = ROOT / "experimental" / "hud_focus_c"
    VERSION = "hud-focus-c-20261224"
    BASE = ROOT / "experimental" / "hud_audio"
    BASE_TAR_SHA = "5d54b59d13eb9907c117f8a278685bed3c51cce3110e0c068b06944527405b25"
    NAME = "CinemaHUD.mod"
    NEW = ROOT / "src" / "cinema_hud" / "build_hdinfo" / NAME
    NEW_SHA = "d7196ce4193d7413d3eee0ac0011b8cd2505317ab4fa23b657b3ea00f45aafbb"     # h13c + h17d + h18 test build
    SHIPPED_SHA = "1077b6516a2250f89c428b445bf2c38a12d409f853ec44d2adad11e685fea188"  # h14 in hud_audio
    SCAN_LOGS = False
    RECEIPT_FIX = False
    STALE_CHECK = False
    QUIET_USB = True          # already in hud_audio's launcher (idempotent)
    KEEP = KEEP + ["opengate_hdfront", "opengate_hd60", "opengate_hd", "final_update_v3", "opengate_hd120",
                   "opengate_hd120b", "opengate_hd120c", "opengate_hd120d", "hud_redframe", "hud_blink",
                   "opengate_hd120e", "opengate_hd120f", "final_update_v4", "opengate_f120", "final_update_v5",
                   "hud_pendfix", "expo_info", "final_update_v6", "hud_noscan", "hud_meter", "hud_hdmi4k",
                   "hud_focus", "hud_focus_b", "hud_audio", "hud_dispprobe", "hud_dispprobe_b", "hud_keepscreen",
                   "hud_hdinfo", "hud_hdinfo_b", "hud_hdinfo_c", "hud_hdinfo_d"]
    INFO = ["Test pack 2026-12-24 (hud_focus_c, 12 mods) = test pack hud_audio with CinemaHUD.mod 1077b651 ->"
            " d7196ce4 (h13c + h17d + h18, TEST BUILD ONLY).",
            "h13c Focus Frame Yellow on Linux UI GLES AF widgets (PAS_AfWindow_C / Flex / Square / SemiWide,"
            " PAS_ZoneArea_C, PAS_FocusWindow, ACT_IconPinpointAF; never ACT_IconAfArea badge) via"
            " Widget::setFilterColor (libObj +0x5e2524 -> RenderAttr::setFilterColor +0x5f6bf4) + h13b av-cam"
            " MapGen table recolour. Works with Sony Info = Show or Hide and in Movie or Stills, preserves"
            " green/orange states and alpha, and restores exact prior filterColor on Stock / OFF / Playback.",
            "Preserves all verified h17d Fixes 1/2/3 (quick DISP, 1080p HDMI Face Box, zero-dropout Both Screens)"
            " and h18 see-through Exposure Info. Built with Zig 4.04 Unicorn suite (144 total tests across all"
            " 4 builds, including 5 new h13c tests; build_hdinfo runs 136 with 8 dscreen-only skipped).",
            "Every other entry, and the launcher, are hud_audio's own bytes."]

if "--focus-d" in sys.argv[1:]:
    # Test pack 2026-12-24 (hud_focus_d): hud_audio with Cinema HUD h13c (256-slot AF + quad overdrive) + h17d + h18.
    # Private: never pushed.
    OUT = ROOT / "experimental" / "hud_focus_d"
    VERSION = "hud-focus-d-20261224"
    BASE = ROOT / "experimental" / "hud_audio"
    BASE_TAR_SHA = "5d54b59d13eb9907c117f8a278685bed3c51cce3110e0c068b06944527405b25"
    NAME = "CinemaHUD.mod"
    NEW = ROOT / "src" / "cinema_hud" / "build_hdinfo" / NAME
    NEW_SHA = "e60a1cb4a7675d0e8733a1349f7156e29107a49393a56fade071dbe1ef15296e"     # h13c v2 + h17d + h18 test build
    SHIPPED_SHA = "1077b6516a2250f89c428b445bf2c38a12d409f853ec44d2adad11e685fea188"  # h14 in hud_audio
    SCAN_LOGS = False
    RECEIPT_FIX = False
    STALE_CHECK = False
    QUIET_USB = True          # already in hud_audio's launcher (idempotent)
    KEEP = KEEP + ["opengate_hdfront", "opengate_hd60", "opengate_hd", "final_update_v3", "opengate_hd120",
                   "opengate_hd120b", "opengate_hd120c", "opengate_hd120d", "hud_redframe", "hud_blink",
                   "opengate_hd120e", "opengate_hd120f", "final_update_v4", "opengate_f120", "final_update_v5",
                   "hud_pendfix", "expo_info", "final_update_v6", "hud_noscan", "hud_meter", "hud_hdmi4k",
                   "hud_focus", "hud_focus_b", "hud_audio", "hud_dispprobe", "hud_dispprobe_b", "hud_keepscreen",
                   "hud_hdinfo", "hud_hdinfo_b", "hud_hdinfo_c", "hud_hdinfo_d", "hud_focus_c"]
    INFO = ["Test pack 2026-12-24 (hud_focus_d, 12 mods) = test pack hud_audio with CinemaHUD.mod 1077b651 ->"
            " e60a1cb4 (h13c v2 + h17d + h18, TEST BUILD ONLY).",
            "h13c v2 Focus Frame Yellow: bumps FFC_UI_MAX 48 -> 256 (0 slot overflow), excludes parent container"
            " PAS_AfWindowFlex_C (+0x8d8600) so dynamic Flexible Spot PAS_AfWindow_C (+0x8dc020) children tint"
            " once without double-multiply, adds PAS_AssistFrame_C (+0x8d9fa8), PAS_IconMario (+0x8dced0) and"
            " PAS_IconRosario (+0x8d9c10), and hooks libObj +0x80aa40/+0x80a758 on sentinel {0xff,0xee,0x01} to"
            " boost vertex RGB floats to (2.75, 2.55, 0.0) so Sony's ~45% grey bitmaps render vivid neon yellow"
            " while black 1px outlines and pure green in-focus frames remain intact.",
            "Preserves all verified h17d Fixes 1/2/3 (quick DISP, 1080p HDMI Face Box, zero-dropout Both Screens),"
            " h13b av-cam MapGen recolour and h18 see-through Exposure Info. Every other entry, and the launcher,"
            " are hud_audio's own bytes."]

if "--og-label" in sys.argv[1:]:
    # Test pack 2026-12-24 (hud_oglabel): hud_audio with Cinema HUD (OPENGATE label on Centred & Top LV Desqueeze).
    # Private: never pushed.
    OUT = ROOT / "experimental" / "hud_oglabel"
    VERSION = "hud-oglabel-20261224"
    BASE = ROOT / "experimental" / "hud_audio"
    BASE_TAR_SHA = "5d54b59d13eb9907c117f8a278685bed3c51cce3110e0c068b06944527405b25"
    NAME = "CinemaHUD.mod"
    NEW = ROOT / "src" / "cinema_hud" / "build_hdinfo" / NAME
    NEW_SHA = "ec6b238788a0901072b2aab153b2a595363323efeea68c6d96e549a746098aae"     # OPENGATE readout + h13c v2 + h17d + h18
    SHIPPED_SHA = "1077b6516a2250f89c428b445bf2c38a12d409f853ec44d2adad11e685fea188"  # h14 in hud_audio
    SCAN_LOGS = False
    RECEIPT_FIX = False
    STALE_CHECK = False
    QUIET_USB = True          # already in hud_audio's launcher (idempotent)
    KEEP = KEEP + ["opengate_hdfront", "opengate_hd60", "opengate_hd", "final_update_v3", "opengate_hd120",
                   "opengate_hd120b", "opengate_hd120c", "opengate_hd120d", "hud_redframe", "hud_blink",
                   "opengate_hd120e", "opengate_hd120f", "final_update_v4", "opengate_f120", "final_update_v5",
                   "hud_pendfix", "expo_info", "final_update_v6", "hud_noscan", "hud_meter", "hud_hdmi4k",
                   "hud_focus", "hud_focus_b", "hud_audio", "hud_dispprobe", "hud_dispprobe_b", "hud_keepscreen",
                   "hud_hdinfo", "hud_hdinfo_b", "hud_hdinfo_c", "hud_hdinfo_d", "hud_focus_c", "hud_focus_d"]
    INFO = ["Test pack 2026-12-24 (hud_oglabel, 12 mods) = test pack hud_audio with CinemaHUD.mod 1077b651 ->"
            " ec6b2387 (OPENGATE readout + h13c v2 + h17d + h18, TEST BUILD ONLY).",
            "Exposure Info top bar prefixes 'OPENGATE ' beside the record format ('OPENGATE HD 24P',"
            " 'OPENGATE HD 30P', 'OPENGATE 4K 24P', 'OPENGATE HD 120P', etc.) whenever Open Gate is active,"
            " across squeezed (16:9), Centred LV Desqueeze, and Top LV Desqueeze (timer moved cleanly to bottom-left"
            " under shutter/iris in Top LV Desqueeze so it never collides with the EV scale).",
            "Preserves h17d Fixes 1/2/3, h13c Focus Frame Yellow, h13b av-cam MapGen, and h18 see-through Exposure Info."]

if "--og-label-b" in sys.argv[1:]:
    # Test pack 2026-12-25 (hud_oglabel_b): hud_audio with Cinema HUD (OPENGATE label + top-centre timer in LV Top).
    # Private: never pushed.
    OUT = ROOT / "experimental" / "hud_oglabel_b"
    VERSION = "hud-oglabel-b-20261225"
    BASE = ROOT / "experimental" / "hud_audio"
    BASE_TAR_SHA = "5d54b59d13eb9907c117f8a278685bed3c51cce3110e0c068b06944527405b25"
    NAME = "CinemaHUD.mod"
    NEW = ROOT / "src" / "cinema_hud" / "build_hdinfo" / NAME
    NEW_SHA = "99fedf1948455cb0ee3869b3e229d9af3e199ebb5446addf2a3b664eaa9e167f"     # OPENGATE + floating top timer in LV Top
    SHIPPED_SHA = "1077b6516a2250f89c428b445bf2c38a12d409f853ec44d2adad11e685fea188"  # h14 in hud_audio
    SCAN_LOGS = False
    RECEIPT_FIX = False
    STALE_CHECK = False
    QUIET_USB = True          # already in hud_audio's launcher (idempotent)
    KEEP = KEEP + ["opengate_hdfront", "opengate_hd60", "opengate_hd", "final_update_v3", "opengate_hd120",
                   "opengate_hd120b", "opengate_hd120c", "opengate_hd120d", "hud_redframe", "hud_blink",
                   "opengate_hd120e", "opengate_hd120f", "final_update_v4", "opengate_f120", "final_update_v5",
                   "hud_pendfix", "expo_info", "final_update_v6", "hud_noscan", "hud_meter", "hud_hdmi4k",
                   "hud_focus", "hud_focus_b", "hud_audio", "hud_dispprobe", "hud_dispprobe_b", "hud_keepscreen",
                   "hud_hdinfo", "hud_hdinfo_b", "hud_hdinfo_c", "hud_hdinfo_d", "hud_focus_c", "hud_focus_d",
                   "hud_oglabel"]
    INFO = ["Test pack 2026-12-25 (hud_oglabel_b, 12 mods) = test pack hud_audio with CinemaHUD.mod 1077b651 ->"
            " 99fedf19 (OPENGATE readout + floating top-centre timer in LV Top, TEST BUILD ONLY).",
            "In Top LV Desqueeze (Sony Info: Hide), floats STBY 0:00:00 / REC timer centred at y=12 (clears"
            " Thick Red Frame and keeps the bottom strip clear for OPENGATE HD 24P / shutter / iris / EV / ISO).",
            "Preserves Centred LV Desqueeze OPENGATE readout, h17d Fixes 1/2/3, h13c Focus Frame Yellow, and h18."]

if "--final7" in sys.argv[1:]:
    # Final pack 2026-12-25 (v7, 12 mods): clean non-probe CinemaHUD (Both Screens default 2, FnTiles merged ->
    # slot 12 filled with AboutCredits.mod), h18 always-transparent, h14 audio meter, OPENGATE + Pro 422 <RATE>, h13c.
    # Private: never pushed.
    OUT = ROOT / "experimental" / "final_update_v7"
    VERSION = "final-update-20261225"
    BASE = ROOT / "experimental" / "hud_audio"
    BASE_TAR_SHA = "5d54b59d13eb9907c117f8a278685bed3c51cce3110e0c068b06944527405b25"
    NAME = "CinemaHUD.mod"
    NEW = ROOT / "src" / "cinema_hud" / "build" / NAME
    NEW_SHA = "c91a202903444ccf3d66366b1660e4dcdd498f82e904bb8f5638bb4010041fcf"
    SHIPPED_SHA = "1077b6516a2250f89c428b445bf2c38a12d409f853ec44d2adad11e685fea188"
    DROP = ["FnTiles.mod"]
    EXTRA = [("OpenGate7M3.mod", ROOT / "src" / "opengate_7m3" / "build" / "OpenGate7M3.mod",
              "f92d860b216b8ede433de71749e1e2f5773f92f8b96bd3d9e65bfb2534e16e0b",
              "636dce7fe660087a49677b8380f7b1d106340d7132d0549fd8b27eff1a6f3712")]
    ADD = [("AboutCredits.mod", ROOT / "src" / "about_credits" / "build" / "AboutCredits.mod",
            "0b615178b000e3fe8870f367dbacb8f1b1d62fb65bff5542587e7f82ab45cc4b")]
    SCAN_LOGS = False
    RECEIPT_FIX = False
    STALE_CHECK = False
    QUIET_USB = True          # already in hud_audio's launcher (idempotent)
    KEEP = KEEP + ["opengate_hdfront", "opengate_hd60", "opengate_hd", "final_update_v3", "opengate_hd120",
                   "opengate_hd120b", "opengate_hd120c", "opengate_hd120d", "hud_redframe", "hud_blink",
                   "opengate_hd120e", "opengate_hd120f", "final_update_v4", "opengate_f120", "final_update_v5",
                   "hud_pendfix", "expo_info", "final_update_v6", "hud_noscan", "hud_meter", "hud_hdmi4k",
                   "hud_focus", "hud_focus_b", "hud_audio", "hud_dispprobe", "hud_dispprobe_b", "hud_keepscreen",
                   "hud_hdinfo", "hud_hdinfo_b", "hud_hdinfo_c", "hud_hdinfo_d", "hud_focus_c", "hud_focus_d",
                   "hud_oglabel", "hud_oglabel_b"]
    INFO = ["Final build 2026-12-25 (v7, 12 mods) = hud_audio base with CinemaHUD.mod 1077b651 -> c91a2029"
            " and OpenGate7M3.mod 636dce7f -> f92d860b (clean non-probe build with FnTiles merged, Cine View"
            " renamed, FnTiles.mod dropped, AboutCredits.mod added, 3/2 File Tag pasp 27:32, and dial-lag fix).",
            "Cine View & Dial Responsiveness: optimised geometric cinema OSD glyphs (~42% fewer GL fillRect"
            " calls/frame to eliminate 35-67 ms VBO stalls), Frame-1 dial pre-read in hud_render_hook at 16 ms / 60 Hz"
            " (1 render per dial click instead of 2), trimmed fast-tick IPCs, and 500 ms Both Screens check when HDMI unplugged.",
            "Open Gate 3/2 File Tag (libmpr +0x80D270 og_avc1_c + libmpr +0x817914 og_tkhd_c): alongside"
            " tkhd display size (3840x2560 / 1920x1280 / 1280x853.33), now writes the ISO-14496-12 / QuickTime"
            " 'pasp' PixelAspectRatioBox (hSpacing=27, vSpacing=32, 27:32 = 3:2 exact) inside 'avc1' for"
            " active 3:2 Open Gate modes (4K 24p R726, HD 24p/30p/60p/120p, HD 24p via 6K, and 720p proxy),"
            " with Pass 1/Pass 2 moov box-size consistency and real FW 4.04 libmpr.so Unicorn + ffprobe verification.",
            "Cinema HUD: clean build (--dprobe removed); Both Screens (h17d Fixes 1/2/3) promoted as default (2)"
            " under HDMI 4K Info+Face: Off|On|Both Screens; Fn Tiles merged inside (7/8 hooks: Drive->False Color,"
            " Flash->Guides, Wireless Flash->Grid, turning Cinema HUD OFF disables Fn tiles too).",
            "Cine View (Exposure Info): always-transparent 1 px outlined rendering (no black top/bottom bars on"
            " HDMI Out in Sony Info Show or Hide), h14 Audio Meter, OPENGATE <MODE> + Pro 422 Advanced live bitrate"
            " (422 100M / 150M / 194M / 200M; 3-column LV Top row at y=12), and h13c Focus Frame Yellow.",
            "Replaced separate FnTiles.mod (now inside CinemaHUD.mod) with AboutCredits.mod (Privacy-Notice-style 5-page full-screen About & Credits modal, PRH1 slot 4, 12/12 mods)."]

EXTRA = globals().get("EXTRA", [])
ADD = globals().get("ADD", [])
DROP = globals().get("DROP", [])
RECEIPT_FIX = globals().get("RECEIPT_FIX", False)


def sha(b):
    return hashlib.sha256(b).hexdigest()


def hook_ranges(raw):
    n = struct.unpack_from("<I", raw, 64)[0]
    return [struct.unpack_from("<IB", raw, 68 + i * 40) for i in range(n)]


def snapshot():
    s = {f: sha((ROOT / f).read_bytes()) for f in PROD}
    for k in KEEP:
        d = ROOT / "experimental" / k
        s.update({f"{k}/{p.name}": sha(p.read_bytes()) for p in sorted(d.glob("*")) if p.is_file()})
    return s


def main():
    before = snapshot()
    btar = (BASE / "MLV2.TAR").read_bytes()
    if sha(btar) != BASE_TAR_SHA:
        raise SystemExit(f"final pack MLV2.TAR is not the pinned one ({sha(btar)[:16]})")
    entries = []
    with tarfile.open(fileobj=io.BytesIO(btar), mode="r:") as t:
        for m in t.getmembers():
            if not m.isfile():
                raise SystemExit(f"unexpected tar member {m.name}")
            entries.append((m.name, t.extractfile(m).read(), m.mode))
    if sha(bcp.pack_ustar(entries)) != BASE_TAR_SHA:
        raise SystemExit("repacking the final pack's entries does not reproduce the pinned TAR")
    core_names = [n for n, _ in bcp.CORE_ORDER]
    assert [e[0] for e in entries[:len(core_names)]] == core_names

    idx = [i for i, e in enumerate(entries) if e[0] == NAME]
    if len(idx) != 1 or sha(entries[idx[0]][1]) != SHIPPED_SHA:
        raise SystemExit(f"the base pack's {NAME} is missing or not the expected build")
    raw = NEW.read_bytes()
    if sha(raw) != NEW_SHA:
        raise SystemExit(f"{NAME} {sha(raw)} is not the pinned test build {NEW_SHA}")
    entries[idx[0]] = (NAME, raw, entries[idx[0]][2])
    for xname, xpath, xnew, xshipped in EXTRA:
        xi = [i for i, e in enumerate(entries) if e[0] == xname]
        if len(xi) != 1 or sha(entries[xi[0]][1]) != xshipped:
            raise SystemExit(f"the base pack's {xname} is missing or not the expected build")
        xraw = xpath.read_bytes()
        if sha(xraw) != xnew:
            raise SystemExit(f"{xname} {sha(xraw)} is not the pinned build {xnew}")
        entries[xi[0]] = (xname, xraw, entries[xi[0]][2])
    for dname in DROP:
        di = [i for i, e in enumerate(entries) if e[0] == dname]
        if len(di) != 1:
            raise SystemExit(f"{dname} not in the base pack")
        del entries[di[0]]
    for aname, apath, asha in ADD:
        if any(e[0] == aname for e in entries):
            raise SystemExit(f"{aname} already in the base pack")
        araw = apath.read_bytes()
        if sha(araw) != asha:
            raise SystemExit(f"{aname} {sha(araw)} is not the pinned build {asha}")
        entries.append((aname, araw, 0o644))

    infos, spans = [], []
    tmp = OUT / ".verify"
    tmp.mkdir(parents=True, exist_ok=True)
    for name, r, _ in entries[len(core_names):]:
        p = tmp / name
        p.write_bytes(r)
        info = bcp.verify_smod_v2(p)
        for t, n in hook_ranges(r):
            for t2, n2, who in spans:
                if t < t2 + n2 and t2 < t + n:
                    raise SystemExit(f"hook overlap: {name} {t:#x}+{n} and {who} {t2:#x}+{n2}")
            spans.append((t, n, name))
        info["hook_addrs"] = [f"0x{t:08x}" for t, _ in hook_ranges(r)]
        infos.append(info)
        p.unlink()
    tmp.rmdir()

    tar = bcp.pack_ustar(entries)
    tsha = sha(tar)
    tpl = (ROOT / "components" / "template_libJit.so").read_bytes()
    old = bcp.ORIG_TAR_SHA256.encode()
    assert tpl.count(old) == 1
    lj = tpl.replace(old, tsha.encode(), 1)
    assert len(lj) == len(tpl)

    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "MLV2.TAR").write_bytes(tar)
    (OUT / "libJit.so").write_bytes(lj)
    files = {"MLV2.TAR": {"bytes": len(tar), "sha256": tsha}, "libJit.so": {"bytes": len(lj), "sha256": sha(lj)}}
    for i in infos:
        files[i["file"]] = {"display_name": i["display_name"], "bytes": i["bytes"], "sha256": i["sha256"]}
    (OUT / "manifest.json").write_text(json.dumps({
        "target": "ILCE-7M3", "firmware": "4.04", "version": VERSION,
        "stable": False, "base": f"{BASE.name} MLV2.TAR {BASE_TAR_SHA}", "files": files}, indent=2) + "\n")
    runner = (BASE / "run_a7m3_ram_test.py").read_text()
    pin = ("PINNED_FILES = {\n" f'    "MLV2.TAR": (\n        {len(tar)},\n        "{tsha}",\n    ),\n'
           f'    "libJit.so": (\n        {len(lj)},\n        "{sha(lj)}",\n    ),\n' "}")
    runner, n = re.subn(r"PINNED_FILES = \{.*?\n\}", pin, runner, count=1, flags=re.S)
    assert n == 1
    anchor = '    "/tmp_bt/mods/opengate_7m3.log",\n'
    assert runner.count(anchor) == 1
    if '"/tmp_bt/mods/og_camlog.txt"' not in runner:          # a11b/a12: the camera-log copy (diagnostic)
        runner = runner.replace(anchor, anchor + '    "/tmp_bt/mods/og_camlog.txt",\n')
    if '"/tmp_bt/mods/about_credits.log"' not in runner:
        runner = runner.replace(anchor, anchor + '    "/tmp_bt/mods/about_credits.log",\n')
    if globals().get("SCAN_LOGS"):                           # Exposure Info test c: the settings scan files
        hud = '    "/tmp_bt/mods/cinema_hud.log",\n'
        assert runner.count(hud) == 1
        if '"/tmp_bt/mods/cinema_sc0.log"' not in runner:
            runner = runner.replace(hud, hud + "".join(f'    "/tmp_bt/mods/cinema_sc{i}.log",\n' for i in range(16)))
    if globals().get("DROP_SCAN_LOGS"):                      # h10: no scan files to fetch any more
        runner, n = re.subn(r'    "/tmp_bt/mods/cinema_sc\d+\.log",\n', "", runner)
        assert n == 16, n
    if RECEIPT_FIX:
        runner = fix_receipt_read(runner)
    if globals().get("STALE_CHECK"):
        runner = add_stale_check(runner)
    if globals().get("QUIET_USB"):
        runner = stop_on_usb_gone(runner)
    (OUT / "run_a7m3_ram_test.py").write_text(runner)
    lines = INFO + [
             f"base: experimental/{BASE.name}/MLV2.TAR {BASE_TAR_SHA}",
             f"MLV2.TAR  {len(tar)} B  {tsha}", f"libJit.so {len(lj)} B  {sha(lj)}", f"mods: {len(infos)}"]
    lines += [f"  {i['file']:22s} {i['display_name']:22s} {i['bytes']:7d} B  {i['sha256'][:16]}  hooks "
              f"{i['hook_addrs']}" for i in infos]
    (OUT / "BUILD_INFO.txt").write_text("\n".join(lines) + "\n")
    sums = [f"{sha((OUT / f).read_bytes())}  {f}" for f in
            ("MLV2.TAR", "libJit.so", "manifest.json", "run_a7m3_ram_test.py", "BUILD_INFO.txt")]
    (OUT / "SHA256SUMS").write_text("\n".join(sums) + "\n")
    assert snapshot() == before, "a protected pack changed!"
    print((OUT / "BUILD_INFO.txt").read_text())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
