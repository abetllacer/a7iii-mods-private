/* Sony Info: Hide (test h9, 2026-12-24, EXPERIMENTAL; h8 camera-tested).
 *
 * With MODS -> Cinema HUD -> Sony Info = Hide and Exposure Info = On, Sony's own exposure / status items in the movie
 * live view are hidden, so only our Exposure Info readout shows. Sony's UI does the hiding itself, the way it hides an
 * item at run time: ux::wgtsys::Widget::setMode(3) (libObj 4.04 +0x5e255c; 3 = Sony's hidden: it stores the mode at
 * +0x21, calls Widget::reset(false) and gfxeng::Element::setVisible(this + 0x30, false)) on an item that is built and
 * on screen.
 *
 * Camera test h (12-23) changed the mode inside the FIRST setMode of each item, while Sony was still building the
 * layout (Sony asks mode 2 there; +0x138 then fills the item's pictures and text through +0x1a4): Sony's model said
 * hidden (136 items), yet every item stayed on screen with live values. So h2 leaves the build alone:
 *   1. hook 1, Widget::setMode: an item of the SI_N live-view classes (vtable compare, hud_si_vt) that Sony shows is
 *      only RECORDED (pointer, Sony's widget ID at +0x24, class, the mode Sony asked). The mode passes unchanged.
 *      Only an item we already hid gets 3 again if Sony sets its mode later.
 *   2. hud_step (Sony's UI thread, after a render), when Hide applies (Sony Info = Hide, Exposure Info = On, our
 *      strip's getters 4.04, Sony's movie rec view open (getMovieModeStatus), no playback (getCurrentViewPbBase)):
 *      Sony's own setMode(item, 3) for each recorded item, at most SI_STEP_MAX per step, then Sony's "full redraws
 *      pending" count (the red-frame clean-up) so the next render repaints the whole screen.
 *   3. When it no longer applies (Show, Exposure Info Off, photo mode, playback, the HUD OFF): Sony's own
 *      setMode(item, mode Sony asked) brings each item back, at once (hud_cfg / hud_life on the menu's UI thread, or
 *      hud_step).
 *   4. hook 2, ux::wgtsys::Widget::~Widget (libObj +0x5e25f8, every widget's destructor ends there): a destroyed
 *      item leaves the list before its memory is freed, so we never call Sony on a freed item. Before each call the
 *      item's vtable and widget ID are checked again (both change when C++ destroys it).
 * Photo-only and playback classes are not in the list (docs/EXPOSURE_READOUT_RESEARCH.md). The two Sony getters only
 * read Sony's view-status word; both are used only if their bytes hold the 4.04 values (si_ok bit 0).
 *
 * Camera test h2 (12-23): the hiding works (the EVF went clean, the audio meters went on the LCD), but the LCD
 * shooting screen draws most of its status with classes that were not in the list (WB, focus, PP, DRO, card, format).
 * h3 hides 48 classes: the 14, plus 34 status classes of master_camera.uxc (cinema_hud_trampoline.S hud_si_vt). Every
 * one has the same setMode / reset / getDefWidgetMode slots. Warnings, focus frames, bars, histogram and guides stay
 * Sony's. The table holds SI_TRK_MAX items; hud_si_cs / hud_si_cs2 / hud_si_cs3 log the classes seen (bits 0..31 /
 * 32..63 / 64..69), and hud_si_ch / hud_si_ch2 / hud_si_ch3 the classes hidden, each time they change.
 *
 * Camera test h3 (12-23): the EVF had no Sony icons; on the LCD only the audio meters went, and Sony's shutter value
 * still followed the dial. The log: only 18-19 items tracked per screen, WB / focus / PP / DRO / card / format classes
 * never seen. So the LCD's items mostly never pass through setMode after the mod loads (built earlier, kept). h4 finds
 * them by walking Sony's widget tree, read-only, with Sony's own Widget::getParent / getPrevSibling / getNextSibling /
 * getFirstChild (libObj 4.04, each used only if its bytes and its node helpers' bytes match: si_ok bit 2). Once a
 * second while Hide applies (hud_step, Sony's UI thread): from each tracked item up to its top widget, to the first
 * of that widget's siblings, then depth first over all of them (at most ST_NODE_MAX items, ST_DEPTH levels). Every
 * item of the SI_N classes that is not in Sony's hidden mode is tracked like the setMode ones (the mode it has now
 * is the one it gets back on Show). A census of every item class met (vtable, items, items visible) is logged the
 * first ST_DUMPS times it changes: hud_st_w (walk << 16 | items), hud_st_r (tops), then per class hud_st =
 * viewUnified2 vtable offset << 8 | min(items, 15) << 4 | min(visible, 15), or hud_stx (other vtable) + hud_stn
 * (items << 16 | visible); hud_st_a = items added by walks, hud_st_b = walks cut short (bit 0 nodes, bit 1 depth,
 *
 * Camera test h4 (12-23): the walk worked (hud_si_fp 7, 1-2 ms) and every item of the 48 classes it met went off
 * screen (Sony's shutter, F, ISO, EV, WB, STBY...), but it stopped at 1024 items (Sony's tree is bigger: other
 * screens' items too) and the LCD kept Picture Profile, Picture Effect, the remote / card / AF / SteadyShot icons and
 * a 0:00. h5: 22 more classes (hud_si_vt2, [48]..[69]); the walk does not go below a viewUnified2 item Sony doesn't
 * draw (its visible bit is 0: nor are its children; every viewUnified2 class in the tree is a Widget, element flags
 * at +0x38), so it covers what is on screen; the census counts an item as visible only if every item above it is
 * (hud_st_p = subtrees skipped); 2048 items, 32 levels; class lookup by a hash built at ON (hook and walk); masks in
 * three words (hud_si_cs3 / hud_si_ch3); hud_si_ob = Sony's getParent address this boot (names libObj vtables).
 *
 * Camera test h5 (12-24): only a 0:00 stayed on the LCD (walks of ~300 items, 0-1 ms). But after DISP Sony's full
 * screen showed for up to a second before going: a new screen's items are found only by the next walk (once a
 * second). h6: a walk on every hud_step (after each render; 200 ms apart only after a walk of 4 ms or more), 64 hides
 * per step, and the walk no longer waits while a census is being logged (it just doesn't count). A census is logged
 * only for a walk that found nothing new (the screen settled), at most ST_DUMPS (6), 500 ms apart, followed by up to
 * ST_SV items still on screen that are not containers (hud_sv own vtable, hud_svw its widget ID, hud_svp / hud_svpw
 * the parent's, hud_svq the grandparent's vtable; a viewUnified2 vtable as its offset, others as they are), to find
 * the 0:00.
 * bit 2 census full), hud_st_ms = that census's walk time in ms, hud_st_mx = the longest walk so far (when it grows).
 * All reads stay inside Sony's objects: every WidgetBase subclass in libObj 4.04 (Widget, 0x13c+ bytes, and one
 * larger class) is bigger than the +0x38 the walk reads, and the node's child-list virtual (+0xc) only returns
 * node + 0x10.
 *
 * Each hud_step also checks the items we hid: Sony's mode back to not-3 (hud_si_r high half: hidden again next step)
 * or the element's visible bit back on while the mode is still 3 (low half: something showed it without setMode; the
 * first SI_RV_LOG of these are logged as hud_si_rv = class << 24 | mode << 16 | visible bit).
 *
 * Camera test h8 (12-24): Sony's own items all off the LCD, our timer counting; but after DISP Sony's new screen
 * still showed for a moment: the setMode hook records the new screen's items, yet hud_step hides them only after the
 * render that drew them (postRender). h9: a hook that records a new item, or sees a tracked one destroyed, sets
 * si->fresh; the next render entry (hud_render_hook, before Sony reads its dirty area) runs si_pre: a quiet walk (no
 * census, no log) and si_apply, then Sony's "full redraws pending" count, so Sony never draws them. The 0:00 label
 * of the same kind at the very place and size of the last one the full rule hid is tracked at once (st_lbl_fast; no
 * Sony menu on the plane, still the only candidate). An item we hid that is back on screen in mode 3 gets Sony's own
 * setMode(the mode Sony asked) then setMode(3), once per item (hud_si_rh). Logged: hud_rh_p = passes << 16 | items
 * hidden (10 s window), hud_si_lf = labels hidden at once (PAS_LabelCustom << 16 | PAS_LabelFixedFont).
 *
 * No system call inside either hook. Log (hud_step, after the render): each hide with the mode and the element's
 * visible bit before / after (hud_si), Sony's widget ID and up to SI_ANC parent IDs (hud_si_w / hud_si_a, through
 * Sony's Widget::getParent, si_ok bit 1), totals hud_si_n (hidden << 16 | shown again), hud_si_t (items tracked
 * << 16 | table full) and hud_si_r. */

#define SI_N1       48u                           /* classes in hud_si_vt */
#define SI_N        70u                           /* ... and in hud_si_vt2 (h5) */
#define SI_LBL      SI_N                          /* h7: kind index of the leftover 0:00 label (see si_walk) */
#define SI_LBL2     (SI_N + 1u)                   /* h8: ... and of the PAS_LabelCustom left after it */
#define SI_NL       2u                            /* label kinds (st_label) */
#define SI_NT       (SI_N + SI_NL)                /* kinds tracked: the SI_N classes, SI_LBL and SI_LBL2 */
#define SI_LBL_MS   250u                          /* a 0:00 candidate must stay this long (ms) ... */
#define SI_LBL_WALKS 2u                           /* ... and this many walks, with no Sony menu on the plane */
#define SI_LBL_LOGP 8u                            /* children of its parent logged with the first one */
#define VU_LBL_VT   0x8d0eb0u                     /* PAS_LabelFixedFont vtable, viewUnified2 4.04 offset (h6 census) */
#define VU_LBL2_VT  0x8d68d0u                     /* PAS_LabelCustom vtable, viewUnified2 4.04 offset (h7 census) */
#define OB_LM_VT    0x1248268u                    /* libObj 4.04 vtables: LayoutMaster ... */
#define OB_WN_VT    0x121d200u                    /* ... and WidgetNode */
#define SI_EV_MAX   16u
#define SI_ANC      4u
#define SI_TRK_MAX  128u
#define SI_STEP_MAX 64u                          /* hides per hud_step */
#define SI_OFF      (16u + 256u)                 /* right after struct hud_state (build_cinema_hud.py BSS) */
#define SI_BYTES    2304u
#define SI_FLUSH_N  2u                            /* events written per hud_step (each = 2..6 short log lines) */
#define SI_RV_LOG   8u                            /* visible-again items logged one by one */
#define ST_OFF      (SI_OFF + SI_BYTES)          /* tree walk state, after the Sony Info state (build_cinema_hud.py BSS) */
#define ST_BYTES    3264u
#define ST_CH       128u                          /* class hash slots (SI_N vtables -> class index) */
#define ST_HASH     256u                          /* census hash slots (vtable -> counts) */
#define ST_VT_MAX   160u                          /* census: distinct item classes per walk (the rest: bit 2) */
#define ST_NODE_MAX 2048u                         /* items visited per walk */
#define ST_DEPTH    32u
#define VU_RW_LO    0x851000u                     /* viewUnified2 4.04 rw segment (its vtables), offsets */
#define VU_RW_LEN   0x211000u
#define ST_ROOT_MAX 4u
#define ST_DUMPS    6u                            /* census dumps logged per ON */
#define ST_DUMP_GAP 500u                          /* ms between two census dumps */
#define ST_SV       12u                           /* items still on screen logged with a census (h7 saw at most 12) */
#define ST_DUMP_N   24u                           /* census lines per hud_step */
#define ST_SLOW_MS  4u                            /* a walk this long (ms) or longer ... */
#define ST_BACK_MS  200u                          /* ... makes the next one wait this long */

/* hud_si_api (cinema_hud_trampoline.S, RLC1): [0] getMovieModeStatus, [1] getCurrentViewPbBase (viewUnified2),
 * [2] Widget::getParent, [3] its helper +0x5fb828 (libObj, fingerprint only), [4] getPrevSibling, [5] getNextSibling,
 * [6] getFirstChild, [7]..[11] their node helpers (fingerprint only). hud_si_vt: the SI_N class vtables.
 * hud_setmode_orig: Sony's own Widget::setMode without our hook (its first 12 bytes, then Sony's code). */
extern const uint32_t hud_si_api[] __attribute__((visibility("hidden")));
extern const uint32_t hud_si_vt[] __attribute__((visibility("hidden")));
extern const uint32_t hud_si_vt2[] __attribute__((visibility("hidden")));
static uint32_t si_vt(uint32_t i) { return i < SI_N1 ? hud_si_vt[i] : hud_si_vt2[i - SI_N1]; }
extern void hud_setmode_orig(uint32_t w, uint32_t mode) __attribute__((visibility("hidden")));

/* CmnForUseMultipleViewStatus::getMovieModeStatus(): ldr r3/r2 literals; add r3,pc; push; ldr r3,[r3,r2] (GOT);
 * ldr r0,[r3]; ubfx r0,r0,#11,#1; pop; literals 0x005f0038 / 0x5454. */
static const uint8_t SI_MOVST_FP[28] = {
    0x04, 0x4b, 0x05, 0x4a, 0x7b, 0x44, 0x80, 0xb5, 0x00, 0xaf, 0x9b, 0x58, 0x18, 0x68, 0xc0, 0xf3,
    0xc0, 0x20, 0x80, 0xbd, 0x38, 0x00, 0x5f, 0x00, 0x54, 0x54, 0x00, 0x00 };
/* CmnForUseMultipleViewStatus::getCurrentViewPbBase(): the same word read, bits 0x80 / 0x40 / 0x20 / 0x10 /
 * 0x20000000 -> that value, else 0; literals 0x005f0284 / 0x5454. */
static const uint8_t SI_PBBASE_FP[68] = {
    0x0e, 0x4b, 0x0f, 0x4a, 0x7b, 0x44, 0x80, 0xb5, 0x00, 0xaf, 0x9b, 0x58, 0x18, 0x68, 0x10, 0xf0,
    0x80, 0x0f, 0x0b, 0xd1, 0x10, 0xf0, 0x40, 0x0f, 0x0a, 0xd1, 0x10, 0xf0, 0x20, 0x0f, 0x09, 0xd1,
    0x10, 0xf0, 0x10, 0x0f, 0x08, 0xd1, 0x00, 0xf0, 0x00, 0x50, 0x80, 0xbd, 0x80, 0x20, 0x80, 0xbd,
    0x40, 0x20, 0x80, 0xbd, 0x20, 0x20, 0x80, 0xbd, 0x10, 0x20, 0x80, 0xbd, 0x84, 0x02, 0x5f, 0x00,
    0x54, 0x54, 0x00, 0x00 };
/* ux::wgtsys::Widget::getParent(): push {r7,lr}; add r7,sp,#0; bl +0x5fb848; pop {r7,pc}. */
static const uint8_t SI_GP_FP[8] = { 0x80, 0xb5, 0x00, 0xaf, 0x19, 0xf0, 0x1c, 0xf8 };
/* +0x5fb828..+0x5fb866: the tree-node checks (+0x826f4e) and the helper getParent calls (node -> parent widget). */
static const uint8_t SI_GPH_FP[62] = {
    0x98, 0xb5, 0x04, 0x1d, 0x00, 0xaf, 0x20, 0x46, 0x2b, 0xf2, 0x8d, 0xfb, 0x38, 0xb1, 0x20, 0x46,
    0x2b, 0xf2, 0x89, 0xfb, 0x2b, 0xf2, 0x87, 0xfb, 0x00, 0x38, 0x18, 0xbf, 0x01, 0x20, 0x98, 0xbd,
    0xb0, 0xb5, 0x00, 0xaf, 0x04, 0x46, 0xff, 0xf7, 0xeb, 0xff, 0x38, 0xb1, 0x20, 0x1d, 0xf7, 0xf7,
    0x9b, 0xf8, 0x18, 0xb1, 0xbd, 0xe8, 0xb0, 0x40, 0xf7, 0xf7, 0x88, 0xb8, 0xb0, 0xbd };

/* Widget::getPrevSibling / getNextSibling / (3 stubs) / getFirstChild, +0x5e283e..+0x5e288d: each calls a node helper
 * on the widget's tree node (this + 4) and returns that node's owner (+0x18). */
static const uint8_t SI_TW_FP[80] = {
    0x80, 0xb5, 0x00, 0xaf, 0x19, 0xf0, 0x10, 0xf8, 0x80, 0xbd, 0x80, 0xb5, 0x00, 0xaf, 0x19, 0xf0,
    0x16, 0xf8, 0x80, 0xbd, 0x80, 0xb5, 0x00, 0x20, 0x00, 0xaf, 0x80, 0xbd, 0x80, 0xb5, 0x00, 0x20,
    0x00, 0xaf, 0x80, 0xbd, 0x80, 0xb5, 0x00, 0x20, 0x00, 0xaf, 0x80, 0xbd, 0x80, 0xb5, 0x04, 0x30,
    0x00, 0xaf, 0xbd, 0xe8, 0x80, 0x40, 0x44, 0xf2, 0x99, 0xbb, 0x80, 0xb5, 0x04, 0x30, 0x00, 0xaf,
    0x44, 0xf2, 0xfa, 0xfa, 0x18, 0xb1, 0xbd, 0xe8, 0x80, 0x40, 0x10, 0xf0, 0x74, 0xb8, 0x80, 0xbd };
/* +0x5fb866..+0x5fb891: previous / next sibling node -> its owner. */
static const uint8_t SI_TW2_FP[44] = {
    0x80, 0xb5, 0x04, 0x30, 0x00, 0xaf, 0x2b, 0xf2, 0x75, 0xfb, 0x18, 0xb1, 0xbd, 0xe8, 0x80, 0x40,
    0xf7, 0xf7, 0x7d, 0xb8, 0x80, 0xbd, 0x80, 0xb5, 0x04, 0x30, 0x00, 0xaf, 0x2b, 0xf2, 0x0c, 0xfb,
    0x18, 0xb1, 0xbd, 0xe8, 0x80, 0x40, 0xf7, 0xf7, 0x72, 0xb8, 0x80, 0xbd };
/* +0x826e76..+0x826ead: first child (node vfunc +0xc, then the list head), last child, next sibling node. */
static const uint8_t SI_TW3_FP[56] = {
    0x03, 0x68, 0x80, 0xb5, 0x00, 0xaf, 0xdb, 0x68, 0x98, 0x47, 0x20, 0xb1, 0x08, 0xf0, 0x9d, 0xfa,
    0x08, 0xb1, 0x04, 0x38, 0x80, 0xbd, 0x80, 0xbd, 0x80, 0xb5, 0x04, 0x30, 0x00, 0xaf, 0x08, 0xf0,
    0x02, 0xfa, 0x00, 0xb1, 0x04, 0x38, 0x80, 0xbd, 0x80, 0xb5, 0x04, 0x30, 0x00, 0xaf, 0x08, 0xf0,
    0x85, 0xf8, 0x00, 0xb1, 0x04, 0x38, 0x80, 0xbd };
/* +0x826f4e..+0x826f69: parent node ([+0xc] & ~3), previous sibling node. */
static const uint8_t SI_TW4_FP[28] = {
    0xc0, 0x68, 0x80, 0xb5, 0x20, 0xf0, 0x03, 0x00, 0x00, 0xaf, 0x80, 0xbd, 0x80, 0xb5, 0x04, 0x30,
    0x00, 0xaf, 0x08, 0xf0, 0x39, 0xf8, 0x00, 0xb1, 0x04, 0x38, 0x80, 0xbd };
/* +0x82efb2..+0x82efe3: the link reads ([+0] next, [+4] & ~3 previous). */
static const uint8_t SI_TW5_FP[50] = {
    0x80, 0xb5, 0x00, 0xaf, 0x00, 0x68, 0x80, 0xbd, 0x03, 0x68, 0x80, 0xb5, 0x03, 0xf0, 0x03, 0x03,
    0x41, 0xea, 0x03, 0x03, 0x00, 0xaf, 0x03, 0x60, 0x80, 0xbd, 0x80, 0xb5, 0x20, 0xf0, 0x03, 0x00,
    0x00, 0xaf, 0x80, 0xbd, 0x80, 0xb5, 0x00, 0xaf, 0x40, 0x68, 0xbd, 0xe8, 0x80, 0x40, 0xff, 0xf7,
    0xf4, 0xbf };
/* +0x82f3c0..+0x82f3cd: list head -> node ([+0] & ~3). */
static const uint8_t SI_TW6_FP[14] = {
    0x80, 0xb5, 0x00, 0xaf, 0x00, 0x68, 0xbd, 0xe8, 0x80, 0x40, 0xff, 0xf7, 0xff, 0xbd };

#define SI_SHOWN    1u   /* tracked, shown by Sony */
#define SI_HIDDEN   2u   /* tracked, hidden by us */

struct si_trk {
    uint32_t w, wid;              /* widget address, Sony's widget ID (+0x24) when recorded */
    uint8_t  cls, asked, st, rv;  /* class index, the mode Sony asked, SI_SHOWN / SI_HIDDEN (0 = free), revis noted */
};
struct si_ev {
    uint8_t  cls, mode, vis, nanc; /* class, mode before, visible bit before << 4 | after, parents logged */
    uint32_t wid;
    uint32_t anc[SI_ANC];         /* parent widget IDs, nearest first */
};
struct si_state {
    uint32_t n, logged;           /* hide events stored / written to the log this ON */
    uint32_t hides, shows;        /* our setMode(3) / setMode(Sony's mode) calls this ON */
    uint32_t trk_n, full;         /* items tracked now; items not tracked (table full) */
    uint32_t remode, revis;       /* items we hid that Sony set to another mode / showed without setMode */
    uint32_t log_hides, log_shows, log_trk, log_full, log_re, log_ms;
    uint32_t rv_n, rv_logged;     /* visible-again items stored / logged */
    uint32_t rv[SI_RV_LOG];       /* class << 24 | mode << 16 | visible bit */
    uint32_t seen[3], hid[3];     /* classes tracked / hidden this ON (bit = class index) */
    uint32_t log_seen[3], log_hid[3];
    uint32_t fresh;               /* h9: set by the hooks (an item recorded, a tracked one destroyed): si_pre at render */
    uint32_t rehide, log_rehide;  /* h9: items we hid that came back on screen in mode 3, hidden again */
#if HUD_HDINFO
    uint32_t ds_chg;              /* h17d: tracked add/drop churn so DISP equal-trk_n transitions change ds_sig */
#endif
    struct si_ev ev[SI_EV_MAX];
    struct si_trk trk[SI_TRK_MAX];
};
_Static_assert(sizeof(struct si_state) <= SI_BYTES, "Sony Info state must fit its BSS part");
_Static_assert(SI_NT <= 96u && SI_NT < 256u, "kind index: one byte, three mask words");
#define SI ((volatile struct si_state *)(__smod_bss + SI_OFF))

struct si_tree {
    uint32_t walks, last_ms;      /* walks this ON, time of the last one */
    uint32_t dumps, dump_i;       /* census dumps started this ON; next census line to log + 1 (0 = none pending) */
    uint32_t sig, sig_logged;     /* census signature of the last walk / the last one logged */
    uint32_t added, log_added;    /* items added by walks this ON */
    uint32_t bad, log_bad;        /* walks cut short (bits) */
    uint32_t nodes, nroot;        /* items and tops of the last walk */
    uint32_t nvt;                 /* census entries of the last walk */
    uint32_t ms_max, log_ms;      /* longest walk (ms) / the value last logged */
    uint32_t pruned;              /* subtrees skipped in the last walk (an item Sony doesn't draw) */
    uint32_t last_dt, dump_ms;    /* the last walk's time (ms); when the last census dump started */
    uint32_t nsv, sv_i;           /* items in sv; next sv entry to log + 1 (0 = none pending) */
    uint32_t sv[ST_SV][8];        /* own vtable, widget ID, parent vtable, parent widget ID, grandparent vtable; h8: on-
                                   * screen x << 16 | y (st_pos), raw width and height words (Element +0x58 / +0x5c) */
    uint32_t lvt[SI_NL];          /* PAS_LabelFixedFont's (h7) / PAS_LabelCustom's (h8) vtable this boot (0 before si_on) */
    uint32_t lbl_w[SI_NL], lbl_ms[SI_NL];   /* per label kind: the candidate's widget (0 = none), when first seen */
    uint32_t lbl_walks[SI_NL];    /* walks it has been seen in, in a row */
    uint32_t lbl_n[SI_NL], lbl_multi[SI_NL];   /* labels tracked this ON; candidates in one walk if > 1 (logged once) */
    uint32_t lbl_pos[SI_NL];      /* h9: place (st_pos) and size words of the last label the full rule hid (0 = none) */
    uint32_t lbl_sw[SI_NL], lbl_sh[SI_NL];
    uint32_t lbl_fast[SI_NL], log_fast;   /* h9: labels hidden at once at that place / the value last logged */
    uint32_t vlo, vhi;            /* lowest / highest of the SI_N class vtables (cheap first test) */
    uint32_t cvt[ST_CH];          /* class hash: SI_N vtables (0 = free slot) ... */
    uint8_t  cix[ST_CH];          /* ... and their class index */
    uint32_t vt[ST_HASH];         /* census, open addressing on the vtable (0 = free slot) */
    uint16_t tot[ST_HASH], vis[ST_HASH];
};
_Static_assert(sizeof(struct si_tree) <= ST_BYTES, "tree walk state must fit its BSS part");
_Static_assert(SI_N < ST_CH && ST_VT_MAX < ST_HASH && !(ST_CH & (ST_CH - 1u)) && !(ST_HASH & (ST_HASH - 1u)),
               "hash tables never full, sizes powers of two");
#define ST ((volatile struct si_tree *)(__smod_bss + ST_OFF))
_Static_assert(ST_OFF + ST_BYTES == TM_OFF, "rec timer state right after the tree walk state");

/* bit 0: movie-view and playback getters hold the 4.04 bytes (tracking and hiding allowed); bit 1: getParent (log). */
static uint32_t si_check_fp(void)
{
    uint32_t ok = 0u;
    if (fp_match_n(hud_si_api[0], SI_MOVST_FP, 28) && fp_match_n(hud_si_api[1], SI_PBBASE_FP, 68)) ok |= 1u;
    if (fp_match_n(hud_si_api[2], SI_GP_FP, 8) && fp_match_n(hud_si_api[3], SI_GPH_FP, 62)) ok |= 2u;
    if ((ok & 2u) && fp_match_n(hud_si_api[4], SI_TW_FP, 80) && fp_match_n(hud_si_api[7], SI_TW2_FP, 44) &&
        fp_match_n(hud_si_api[8], SI_TW3_FP, 56) && fp_match_n(hud_si_api[9], SI_TW4_FP, 28) &&
        fp_match_n(hud_si_api[10], SI_TW5_FP, 50) && fp_match_n(hud_si_api[11], SI_TW6_FP, 14)) ok |= 4u;
    return ok;
}

static void si_on(void)
{
    volatile uint8_t *p = (volatile uint8_t *)SI;
    for (uint32_t i = 0; i < sizeof(struct si_state); i++) p[i] = 0u;
    p = (volatile uint8_t *)ST;
    for (uint32_t i = 0; i < sizeof(struct si_tree); i++) p[i] = 0u;
    volatile struct si_tree *st = ST;                            /* the class hash (hook and walk) */
    uint32_t lo = 0xffffffffu, hi = 0u;
    for (uint32_t i = 0; i < SI_N; i++) {
        uint32_t v = si_vt(i), h = (v >> 3) & (ST_CH - 1u);
        if (v < lo) lo = v;
        if (v > hi) hi = v;
        while (st->cvt[h]) h = (h + 1u) & (ST_CH - 1u);
        st->cvt[h] = v;
        st->cix[h] = (uint8_t)i;
    }
    st->vlo = lo;
    st->vhi = hi;
    st->lvt[0] = si_vt(0) - 0x8c75d8u + VU_LBL_VT;              /* viewUnified2's place + the labels' vtables */
    st->lvt[1] = si_vt(0) - 0x8c75d8u + VU_LBL2_VT;
}

/* The class index of a vtable, or SI_N (not one of ours). Before si_on (vlo = vhi = 0): SI_N for every vtable. */
static uint32_t si_class(uint32_t vp)
{
    volatile struct si_tree *st = ST;
    if (!vp || vp - st->vlo > st->vhi - st->vlo) return SI_N;
    uint32_t h = (vp >> 3) & (ST_CH - 1u);
    while (st->cvt[h] && st->cvt[h] != vp) h = (h + 1u) & (ST_CH - 1u);   /* never full: SI_N < ST_CH */
    return st->cvt[h] == vp ? st->cix[h] : SI_N;
}

static uint32_t si_vis(uint32_t w)            /* gfxeng::Element::isVisible(w + 0x30): bit 1 of its node flags */
{
    return (*(const volatile uint32_t *)(uintptr_t)(w + 0x38u) >> 1) & 1u;
}

static int si_alive(volatile struct si_trk *t)  /* still the object we recorded (C++ destruction rewrites the vptr) */
{
    uint32_t v = t->cls < SI_N ? si_vt(t->cls) : t->cls - SI_N < SI_NL ? ST->lvt[t->cls - SI_N] : 0u;
    return v && *(const volatile uint32_t *)(uintptr_t)t->w == v &&
           *(const volatile uint32_t *)(uintptr_t)(t->w + 0x24u) == t->wid;
}

static void si_drop(volatile struct si_state *si, volatile struct si_trk *t)
{
    t->st = 0u;
    t->w = 0u;
    if (si->trk_n) {
        si->trk_n--;
#if HUD_HDINFO
        si->ds_chg++;
#endif
    }
}

/* Hook 1 body (cinema_hud_trampoline.S hud_setmode_entry): r0 = Widget*, r1 = WidgetMode. Returns the mode Sony's
 * setMode continues with. Runs on Sony's UI thread for every widget of every screen: the cheap checks come first. */
__attribute__((used)) uint32_t hud_setmode(uint32_t w, uint32_t mode)
{
    mode &= 0xffu;
    if (!w) return mode;
    volatile struct hud_state *s = S;
    if (s->magic != HUD_MAGIC || !s->on || !(s->si_ok & 1u)) return mode;
    tm_kick(s);                                                  /* h7: our rec timer (cinema_expo.inc.h) */
    volatile struct si_state *si = SI;
    uint32_t vp = *(const volatile uint32_t *)(uintptr_t)w;
    uint32_t wid = *(const volatile uint32_t *)(uintptr_t)(w + 0x24u);
    ffc_ui_setmode(s, w, vp, wid);                               /* h13c: AF focus-frame widget + walk root fallback */
    uint32_t ci = si_class(vp), lbl = 0u;
    if (ci >= SI_N) {                                            /* h7/h8: a label the walk tracks stays hidden */
        volatile struct si_tree *st = ST;
        if (!vp) return mode;
        if (vp == st->lvt[0]) ci = SI_LBL;
        else if (vp == st->lvt[1]) ci = SI_LBL2;
        else return mode;
        lbl = 1u;
    }
    volatile struct si_trk *free_t = 0;
    for (uint32_t i = 0; i < SI_TRK_MAX; i++) {
        volatile struct si_trk *t = &si->trk[i];
        if (!t->st) { if (!free_t) free_t = t; continue; }
        if (t->w != w) continue;
        if (t->wid != wid || t->cls != ci) { si_drop(si, t); if (!free_t) free_t = t; break; }   /* reused memory */
        t->asked = (uint8_t)mode;
        if (t->st == SI_HIDDEN && mode != 3u) return 3u;         /* Sony updates an item we hid: it stays hidden */
        return mode;
    }
    if (mode == 3u || lbl) return mode;                          /* Sony hides it itself / labels: the walk adds them */
    if (!free_t) { si->full++; return mode; }
    free_t->w = w;
    free_t->wid = wid;
    free_t->cls = (uint8_t)ci;
    free_t->asked = (uint8_t)mode;
    free_t->st = SI_SHOWN;
    si->trk_n++;
#if HUD_HDINFO
    si->ds_chg++;
#endif
    si->seen[ci >> 5] |= 1u << (ci & 31u);
    si->fresh = 1u;                                              /* h9: hidden before Sony's next draw (si_pre) */
    return mode;                                                 /* the build is left as Sony made it */
}

/* Hook 2 body (hud_wdtor_entry): r0 = the widget Sony is destroying (every widget's destructor ends in
 * Widget::~Widget). Its entry leaves the list before the memory is freed. */
__attribute__((used)) void hud_wdtor(uint32_t w)
{
    if (!((volatile struct hud_state *)(__smod_bss + STATE_OFF))->on) return;
    ffc_ui_wdtor(w);
    volatile struct si_state *si = SI;
    if (!si->trk_n) return;
    for (uint32_t i = 0; i < SI_TRK_MAX; i++)
        if (si->trk[i].st && si->trk[i].w == w) { si_drop(si, &si->trk[i]); si->fresh = 1u; return; }
}

static int si_wanted(volatile struct hud_state *s)
{
    if (!HUD_HIDE() || CFG(CFG_EXPO) != 1u || (s->ex_fp & EX_NEED) != EX_NEED) return 0;
    if (!((uint32_t (*)(void))hud_si_api[0])()) return 0;        /* Sony's movie rec view not open */
    return ((uint32_t (*)(void))hud_si_api[1])() ? 0 : 1;        /* a playback view is open */
}


static void si_note(volatile struct hud_state *s, volatile struct si_state *si, volatile struct si_trk *t,
                    uint32_t mode_b, uint32_t vis)
{
    uint32_t n = si->n;
    if (n >= SI_EV_MAX) return;
    volatile struct si_ev *e = &si->ev[n];
    e->cls = t->cls;
    e->mode = (uint8_t)mode_b;
    e->vis = (uint8_t)vis;
    e->wid = t->wid;
    uint32_t k = 0u;
    if (s->si_ok & 2u) {
        uint32_t (*gp)(uint32_t) = (uint32_t (*)(uint32_t))hud_si_api[2];
        uint32_t p = gp(t->w);
        while (p && k < SI_ANC) {
            e->anc[k++] = *(const volatile uint32_t *)(uintptr_t)(p + 0x24u);
            p = gp(p);
        }
    }
    e->nanc = (uint8_t)k;
    si->n = n + 1u;
}

/* ---- h4: read-only walk of Sony's widget tree (hud_step, Sony's UI thread, only while Hide applies) ---- */

static void st_count(volatile struct si_tree *st, uint32_t vp, uint32_t vis)
{
    if (!vp) return;
    uint32_t i = ((vp >> 3) ^ (vp >> 10)) & (ST_HASH - 1u);
    while (st->vt[i] && st->vt[i] != vp) i = (i + 1u) & (ST_HASH - 1u);   /* never full: ST_VT_MAX < ST_HASH */
    if (!st->vt[i]) {
        if (st->nvt >= ST_VT_MAX) { st->bad |= 4u; return; }
        st->vt[i] = vp;
        st->tot[i] = 0u;
        st->vis[i] = 0u;
        st->nvt++;
    }
    if (st->tot[i] < 0xffffu) st->tot[i]++;
    if (vis && st->vis[i] < 0xffffu) st->vis[i]++;
}

/* Track item w as kind ci unless it is tracked already or Sony hides it itself. Returns 1 = newly tracked. */
static int st_track(volatile struct si_state *si, volatile struct si_tree *st, uint32_t w, uint32_t ci)
{
    uint32_t mode = *(const volatile uint8_t *)(uintptr_t)(w + 0x21u);
    if (mode == 3u) return 0;
    uint32_t wid = *(const volatile uint32_t *)(uintptr_t)(w + 0x24u);
    volatile struct si_trk *free_t = 0;
    for (uint32_t i = 0; i < SI_TRK_MAX; i++) {
        volatile struct si_trk *t = &si->trk[i];
        if (!t->st) { if (!free_t) free_t = t; continue; }
        if (t->w != w) continue;
        if (t->wid == wid && t->cls == ci) return 0;             /* already tracked */
        si_drop(si, t);                                          /* reused memory */
        if (!free_t) free_t = t;
        break;
    }
    if (!free_t) { si->full++; return 0; }
    free_t->w = w;
    free_t->wid = wid;
    free_t->cls = (uint8_t)ci;
    free_t->asked = (uint8_t)mode;
    free_t->st = SI_SHOWN;
    free_t->rv = 0u;
    si->trk_n++;
    si->seen[ci >> 5] |= 1u << (ci & 31u);
    st->added++;
    return 1;
}

/* One item met by the walk: counted, and tracked if it is one of the SI_N classes, not tracked yet and not hidden. */
static void st_visit(volatile struct si_state *si, volatile struct si_tree *st, uint32_t w, uint32_t vp, uint32_t eff,
                     int census)
{
    if (census) st_count(st, vp, eff);
    uint32_t ci = si_class(vp);
    if (ci < SI_N) st_track(si, st, w, ci);
}

/* A vtable as logged: its viewUnified2 offset, or as it is (another library). */
static uint32_t st_vtname(uint32_t vp, uint32_t vu)
{
    return vp - vu < 0x01000000u ? vp - vu : vp;
}

/* Containers left out of the items-on-screen list: ManageShootingInfo, PAS_ManageChild, PAS_Panel (viewUnified2);
 * LayoutMaster, AnimationNode, WidgetNode, GEN_Panel (libObj 4.04 vtables). */
static int st_container(uint32_t vp, uint32_t vu, uint32_t ob)
{
    uint32_t o = vp - vu;
    if (o == 0x8b7310u || o == 0x8dc570u || o == 0x8dd2b0u) return 1;
    o = vp - ob;
    return o == 0x1248268u || o == 0x1248178u || o == 0x121d200u || o == 0x12230d0u;
}

/* h8: an item's place on screen, for the log: the whole-number part of its Element's world position (floats at
 * Element +0x2c / +0x30 = widget +0x5c / +0x60, what Sony's calcWorldPos starts from), x << 16 | y, each clamped to
 * -32767..32767. Integer bit work only. */
static uint32_t st_f2i(uint32_t b)
{
    uint32_t e = (b >> 23) & 0xffu, v;
    if (e < 127u) v = 0u;
    else if (e > 127u + 14u) v = 0x7fffu;
    else v = ((b & 0x7fffffu) | 0x800000u) >> (23u - (e - 127u));
    return ((b >> 31) ? 0u - v : v) & 0xffffu;
}

static uint32_t st_pos(uint32_t w)
{
    return (st_f2i(*(const volatile uint32_t *)(uintptr_t)(w + 0x5cu)) << 16) |
           st_f2i(*(const volatile uint32_t *)(uintptr_t)(w + 0x60u));
}

/* h7: the 0:00 Sony leaves in standby (h6 census: the one item still drawn, a PAS_LabelFixedFont whose parent is a
 * libObj LayoutMaster and grandparent a WidgetNode). The Fn menu uses the same label kind, so it is tracked only when
 * it is the only such label on screen, has stayed SI_LBL_WALKS walks and SI_LBL_MS, and no Sony menu was on the plane
 * meanwhile (overlay_busy). Then si_apply hides it like the others and gives it back on Show / OFF.
 * h8: camera h7 hid that label (the TC/UB group's) and a 0:00 stayed; the one label then still drawn was a
 * PAS_LabelCustom in the same place (k = 1, kind SI_LBL2, same rules). Logged with its place and size (hud_si_lx /
 * _ls / _lt; kind 1: hud_si_m, hud_si_m2, hud_si_mp / _mq, hud_si_mx / _ms / _mt). */
static void st_label(volatile struct hud_state *s, volatile struct si_state *si, volatile struct si_tree *st,
                     uint32_t kd, uint32_t lw, uint32_t ln, uint32_t now)
{
    if (s->busy || ln != 1u) {
        st->lbl_w[kd] = 0u;
        if (ln > 1u && !st->lbl_multi[kd]) {
            st->lbl_multi[kd] = ln;
            cs_log(HUD_LOG, kd ? "hud_si_m2" : "hud_si_l2", ln);
        }
        return;
    }
    if (st->lbl_w[kd] != lw) { st->lbl_w[kd] = lw; st->lbl_ms[kd] = now ? now : 1u; st->lbl_walks[kd] = 1u; return; }
    uint32_t k = st->lbl_walks[kd] + 1u;
    st->lbl_walks[kd] = k;
    if (k < SI_LBL_WALKS || now - st->lbl_ms[kd] < SI_LBL_MS) return;
    st->lbl_w[kd] = 0u;
    if (!st_track(si, st, lw, SI_LBL + kd)) return;
    st->lbl_n[kd]++;
    uint32_t pos = st_pos(lw);
    if (pos) {                                                   /* h9: the same label on the next screen: at once */
        st->lbl_pos[kd] = pos;
        st->lbl_sw[kd] = *(const volatile uint32_t *)(uintptr_t)(lw + 0x88u);
        st->lbl_sh[kd] = *(const volatile uint32_t *)(uintptr_t)(lw + 0x8cu);
    }
    cs_log(HUD_LOG, kd ? "hud_si_m" : "hud_si_l",
           (k << 16) | (*(const volatile uint32_t *)(uintptr_t)(lw + 0x24u) & 0xffffu));
    cs_log(HUD_LOG, kd ? "hud_si_mx" : "hud_si_lx", st_pos(lw));
    cs_log(HUD_LOG, kd ? "hud_si_ms" : "hud_si_ls", *(const volatile uint32_t *)(uintptr_t)(lw + 0x88u));
    cs_log(HUD_LOG, kd ? "hud_si_mt" : "hud_si_lt", *(const volatile uint32_t *)(uintptr_t)(lw + 0x8cu));
    if (st->lbl_n[kd] != 1u) return;                             /* the first one: its parent's children, for later */
    uint32_t (*gp)(uint32_t) = (uint32_t (*)(uint32_t))hud_si_api[2];
    uint32_t (*ns)(uint32_t) = (uint32_t (*)(uint32_t))hud_si_api[5];
    uint32_t (*fc)(uint32_t) = (uint32_t (*)(uint32_t))hud_si_api[6];
    uint32_t vu = si_vt(0) - 0x8c75d8u, p = gp(lw), c = p ? fc(p) : 0u;
    for (uint32_t i = 0; c && i < SI_LBL_LOGP; i++, c = ns(c))
        cs_log(HUD_LOG, c == lw ? (kd ? "hud_si_mq" : "hud_si_lq") : (kd ? "hud_si_mp" : "hud_si_lp"),
               st_vtname(*(const volatile uint32_t *)(uintptr_t)c, vu));
}

/* h9: on a new screen (DISP), a label of kind kd at the very place and size of the last one the full rule hid
 * (st_label: 2 walks, 250 ms, no Sony menu) is that 0:00 again: tracked at once, so si_apply hides it before Sony
 * draws it. Still only the only candidate, with no Sony menu on the plane. 1 = tracked now. No log (render entry). */
static int st_lbl_fast(volatile struct hud_state *s, volatile struct si_state *si, volatile struct si_tree *st,
                       uint32_t kd, uint32_t lw, uint32_t ln)
{
    if (s->busy || ln != 1u || !st->lbl_pos[kd] || st_pos(lw) != st->lbl_pos[kd]) return 0;
    if (*(const volatile uint32_t *)(uintptr_t)(lw + 0x88u) != st->lbl_sw[kd] ||
        *(const volatile uint32_t *)(uintptr_t)(lw + 0x8cu) != st->lbl_sh[kd]) return 0;
    if (!st_track(si, st, lw, SI_LBL + kd)) return 0;
    st->lbl_fast[kd]++;
    return 1;
}

/* quiet (h9, si_pre at render entry): no census, no log line, labels only by st_lbl_fast. */
static void si_walk(volatile struct hud_state *s, uint32_t now, int quiet)
{
    volatile struct si_state *si = SI;
    volatile struct si_tree *st = ST;
    volatile struct ffc_ui_state *fu = FFC_UI;
    int si_w = si->trk_n && si_wanted(s);
    int fu_w = ffc_ui_wanted(s);
    if ((s->si_ok & 5u) != 5u || (!si_w && !fu_w)) return;
    if (s->rec && !quiet && !si->fresh && !fu->fresh && st->last_ms && now - st->last_ms < 1000u) return;
    if (st->last_ms && st->last_dt >= ST_SLOW_MS && now - st->last_ms < ST_BACK_MS) return;   /* a slow walk: wait */
    if (!si_w && !quiet && !fu->fresh && fu->walk_ms && now - fu->walk_ms < FFC_UI_WALK_MS) return;
    if (si_w) st->last_ms = now ? now : 1u;
    if (fu_w) fu->walk_ms = now ? now : 1u;
    int census = si_w && !quiet && !ex_hfr(s) && st->dumps < ST_DUMPS && !st->dump_i && !st->sv_i;     /* a census still being logged: don't count */
    uint32_t (*gp)(uint32_t) = (uint32_t (*)(uint32_t))hud_si_api[2];
    uint32_t (*ps)(uint32_t) = (uint32_t (*)(uint32_t))hud_si_api[4];
    uint32_t (*ns)(uint32_t) = (uint32_t (*)(uint32_t))hud_si_api[5];
    uint32_t (*fc)(uint32_t) = (uint32_t (*)(uint32_t))hud_si_api[6];
    uint32_t root[ST_ROOT_MAX], nroot = 0u;
    for (uint32_t i = 0; i < SI_TRK_MAX && nroot < ST_ROOT_MAX; i++) {   /* the tops of the tracked items */
        volatile struct si_trk *t = &si->trk[i];
        if (!t->st || !si_alive(t)) continue;
        uint32_t w = t->w, k = 0u;
        for (uint32_t p; k < 32u && (p = gp(w)) != 0u; k++) w = p;
        for (uint32_t p; k < 96u && (p = ps(w)) != 0u; k++) w = p;    /* the first sibling of that top */
        uint32_t j = 0u;
        while (j < nroot && root[j] != w) j++;
        if (j == nroot) root[nroot++] = w;
    }
    if (fu_w && nroot < ST_ROOT_MAX) {
        for (uint32_t i = 0; i < FFC_UI_MAX && nroot < ST_ROOT_MAX; i++) {
            volatile struct ffc_ui_trk *ft = &fu->trk[i];
            if (!ft->st || !ffc_ui_alive(ft)) continue;
            uint32_t w = ft->w, k = 0u;
            for (uint32_t p; k < 32u && (p = gp(w)) != 0u; k++) w = p;
            for (uint32_t p; k < 96u && (p = ps(w)) != 0u; k++) w = p;
            uint32_t j = 0u;
            while (j < nroot && root[j] != w) j++;
            if (j == nroot) root[nroot++] = w;
        }
        if (!nroot) {
            uint32_t aw = ffc_ui_alive_any(fu), k = 0u;
            if (aw) {
                for (uint32_t p; k < 32u && (p = gp(aw)) != 0u; k++) aw = p;
                for (uint32_t p; k < 96u && (p = ps(aw)) != 0u; k++) aw = p;
                root[nroot++] = aw;
            }
        }
    }
    if (!nroot) return;
    if (census) {
        st->nvt = 0u;
        for (uint32_t i = 0; i < ST_HASH; i++) st->vt[i] = 0u;
        st->nsv = 0u;
    }
    uint32_t vu = si_vt(0) - 0x8c75d8u, vu_rw = vu + VU_RW_LO;  /* viewUnified2's place / vtables this boot */
    uint32_t ob = hud_si_api[2] - 0x5e2809u;                     /* libObj's place (getParent is +0x5e2809) */
    uint32_t added0 = st->added;
    uint32_t lvt0 = st->lvt[0], lvt1 = st->lvt[1], lm = ob + OB_LM_VT, wn = ob + OB_WN_VT;
    uint32_t lw[SI_NL] = { 0u, 0u }, ln[SI_NL] = { 0u, 0u };
    uint32_t nodes = 0u, pruned = 0u, t0 = cs_now_ms();
    for (uint32_t r = 0; r < nroot; r++) {
        uint32_t stack[ST_DEPTH], sp = 0u, n = root[r];
        uint8_t effs[ST_DEPTH];                                  /* drawn: this level's item and all above it */
        while (n) {
            if (nodes >= ST_NODE_MAX) { st->bad |= 1u; break; }
            uint32_t vp = *(const volatile uint32_t *)(uintptr_t)n;
            uint32_t v = si_vis(n), e = v & (sp ? effs[sp - 1u] : 1u);
            if (fu_w) ffc_ui_visit(n, vp);
            if (si_w) {
                st_visit(si, st, n, vp, e, census);
                if ((vp == lvt0 || vp == lvt1) && e && sp >= 2u &&   /* h7/h8: the 0:00 = a label right on a layout */
                    *(const volatile uint32_t *)(uintptr_t)stack[sp - 1u] == lm &&
                    *(const volatile uint32_t *)(uintptr_t)stack[sp - 2u] == wn) {
                    uint32_t kd = vp == lvt0 ? 0u : 1u;
                    if (!lw[kd]) lw[kd] = n;
                    ln[kd]++;
                }
            }
            if (census && e && sp && st->nsv < ST_SV && !st_container(vp, vu, ob)) {   /* on screen, not a container */
                volatile uint32_t *q = st->sv[st->nsv++];
                uint32_t p1 = stack[sp - 1u], p1v = *(const volatile uint32_t *)(uintptr_t)p1;
                q[0] = st_vtname(vp, vu);
                q[1] = vp - vu_rw < VU_RW_LEN ? *(const volatile uint32_t *)(uintptr_t)(n + 0x24u) : 0u;
                q[2] = st_vtname(p1v, vu);
                q[3] = p1v - vu_rw < VU_RW_LEN ? *(const volatile uint32_t *)(uintptr_t)(p1 + 0x24u) : 0u;
                q[4] = sp > 1u ? st_vtname(*(const volatile uint32_t *)(uintptr_t)stack[sp - 2u], vu) : 0u;
                q[5] = st_pos(n);                                /* h8: where it is drawn, and its size */
                q[6] = *(const volatile uint32_t *)(uintptr_t)(n + 0x88u);
                q[7] = *(const volatile uint32_t *)(uintptr_t)(n + 0x8cu);
            }
            nodes++;
            uint32_t c = 0u;
            if (!v && vp - vu_rw < VU_RW_LEN) pruned++;          /* a Widget Sony doesn't draw: nor its children */
            else c = fc(n);
            if (c) {
                if (sp < ST_DEPTH) { effs[sp] = (uint8_t)e; stack[sp++] = n; n = c; continue; }
                st->bad |= 2u;                                   /* deeper than ST_DEPTH: that subtree skipped */
            }
            for (;;) {                                           /* next sibling, climbing back up as needed */
                uint32_t nx = ns(n);
                if (nx) { n = nx; break; }
                if (!sp) { n = 0u; break; }                      /* the tops' sibling list is done */
                n = stack[--sp];
            }
        }
    }
    uint32_t dt = cs_now_ms() - t0;
    if (si_w) {
        if (dt > st->ms_max) st->ms_max = dt;
        st->last_dt = dt;
        st->walks++;
        st->nodes = nodes;
        st->nroot = nroot;
        st->pruned = pruned;
        for (uint32_t kd = 0; kd < SI_NL; kd++) {
            if (lw[kd] && st_lbl_fast(s, si, st, kd, lw[kd], ln[kd])) st->lbl_w[kd] = 0u;
            else if (!quiet) st_label(s, si, st, kd, lw[kd], ln[kd], now);
        }
    }
    if (!census || st->added != added0) return;                  /* not counted, or the screen is still changing */
    if (st->dump_ms && now - st->dump_ms < ST_DUMP_GAP) return;
    uint32_t sig = nodes * 0x9e3779b1u ^ st->nvt;
    for (uint32_t i = 0; i < ST_HASH; i++)
        if (st->vt[i]) sig = (sig * 31u) ^ st->vt[i] ^ ((uint32_t)st->tot[i] << 8) ^ st->vis[i];
    st->sig = sig;
    if (sig != st->sig_logged && st->dumps < ST_DUMPS) {        /* a new census: log it over the next steps */
        st->sig_logged = sig;
        st->dumps++;
        st->dump_i = 1u;
        st->sv_i = st->nsv ? 1u : 0u;
        st->dump_ms = now ? now : 1u;
        cs_log(HUD_LOG, "hud_st_w", (st->walks << 16) | (nodes & 0xffffu));
        cs_log(HUD_LOG, "hud_st_r", nroot);
        cs_log(HUD_LOG, "hud_st_ms", dt);
        cs_log(HUD_LOG, "hud_st_p", pruned);
    }
}

/* Census lines, at most ST_DUMP_N per hud_step (si_flush). */
static void st_flush(void)
{
    volatile struct si_tree *st = ST;
    if (st->added != st->log_added) { st->log_added = st->added; cs_log(HUD_LOG, "hud_st_a", st->added); }
    if (st->bad != st->log_bad) { st->log_bad = st->bad; cs_log(HUD_LOG, "hud_st_b", st->bad); }
    if (st->ms_max != st->log_ms) { st->log_ms = st->ms_max; cs_log(HUD_LOG, "hud_st_mx", st->ms_max); }
    uint32_t base = si_vt(0) - 0x8c75d8u;                        /* viewUnified2's load address */
    for (uint32_t k = 0; k < ST_DUMP_N && st->dump_i; k++) {
        uint32_t i = st->dump_i - 1u;
        while (i < ST_HASH && !st->vt[i]) i++;                   /* the next used slot */
        if (i >= ST_HASH) { st->dump_i = 0u; break; }
        st->dump_i = i + 1u;
        uint32_t vp = st->vt[i], off = vp - base;
        uint32_t t = st->tot[i], v = st->vis[i];
        if (off < 0x01000000u) {
            cs_log(HUD_LOG, "hud_st", (off << 8) | ((t > 15u ? 15u : t) << 4) | (v > 15u ? 15u : v));
        } else {
            cs_log(HUD_LOG, "hud_stx", vp);
            cs_log(HUD_LOG, "hud_stn", (t << 16) | v);
        }
        st->dump_i++;
    }
    if (st->dump_i || !st->sv_i) return;
    for (uint32_t k = 0; k < 3u && st->sv_i; k++) {             /* then the items still on screen, 3 per step */
        uint32_t i = st->sv_i - 1u;
        if (i >= st->nsv) { st->sv_i = 0u; break; }
        volatile uint32_t *q = st->sv[i];
        cs_log(HUD_LOG, "hud_sv", q[0]);
        cs_log(HUD_LOG, "hud_svw", q[1]);
        cs_log(HUD_LOG, "hud_svp", q[2]);
        cs_log(HUD_LOG, "hud_svpw", q[3]);
        cs_log(HUD_LOG, "hud_svq", q[4]);
        cs_log(HUD_LOG, "hud_svx", q[5]);
        cs_log(HUD_LOG, "hud_svs", q[6]);
        cs_log(HUD_LOG, "hud_svt", q[7]);
        st->sv_i = i + 2u;
    }
}

/* Hide the tracked items when Hide applies, show them again when it doesn't. Sony's UI thread only, outside its
 * setMode: hud_step (after a render), hud_cfg and hud_life (menu). force_show: the HUD is going OFF. */
static void si_apply(volatile struct hud_state *s, int force_show)
{
    volatile struct si_state *si = SI;
    if (!(s->si_ok & 1u) || !si->trk_n) return;
    int want = force_show ? 0 : si_wanted(s);
    uint32_t hid = 0u, changed = 0u;
    for (uint32_t i = 0; i < SI_TRK_MAX; i++) {
        volatile struct si_trk *t = &si->trk[i];
        if (!t->st) continue;
        if (!si_alive(t)) { si_drop(si, t); continue; }
        if (t->st == SI_HIDDEN) {                                /* still hidden? */
            uint32_t m = *(const volatile uint8_t *)(uintptr_t)(t->w + 0x21u);
            if (m != 3u) { t->st = SI_SHOWN; t->asked = (uint8_t)m; si->remode++; }
            else if (si_vis(t->w) && !t->rv) {
                t->rv = 1u;
                si->revis++;
                if (si->rv_n < SI_RV_LOG) si->rv[si->rv_n++] = ((uint32_t)t->cls << 24) | (m << 16) | 1u;
                if (want && t->asked != 3u) {                    /* h9: Sony's mode, then 3 again (setMode skips 3 -> 3) */
                    hud_setmode_orig(t->w, t->asked);
                    hud_setmode_orig(t->w, 3u);
                    si->rehide++;
                    changed = 1u;
                }
            }
        }
        if (want && t->st == SI_SHOWN && t->asked != 3u && hid < SI_STEP_MAX) {
            uint32_t mb = *(const volatile uint8_t *)(uintptr_t)(t->w + 0x21u);
            uint32_t vb = si_vis(t->w);
            hud_setmode_orig(t->w, 3u);
            t->st = SI_HIDDEN;
            t->rv = 0u;
            si->hides++;
            si->hid[t->cls >> 5] |= 1u << (t->cls & 31u);
            hid++;
            changed = 1u;
            si_note(s, si, t, mb, (vb << 4) | si_vis(t->w));
        } else if (!want && t->st == SI_HIDDEN) {
            hud_setmode_orig(t->w, t->asked);
            t->st = SI_SHOWN;
            si->shows++;
            changed = 1u;
        }
    }
    if (changed && s->pend) {                                    /* the next render repaints the whole screen */
        volatile uint8_t *pend = (volatile uint8_t *)(uintptr_t)s->pend;
        if (*pend == 0u) *pend = 1u;
    }
}

/* h9: render entry (hud_render_hook, Sony's UI thread, before Sony reads its dirty area): when a hook saw a new item
 * (a new screen: DISP, a mode change) and Hide applies, walk quietly and hide now, so Sony never draws the new screen's
 * items (camera h8: they showed for a moment, until hud_step after that draw). Returns the items hidden. No log. */
static uint32_t si_pre(volatile struct hud_state *s)
{
    volatile struct si_state *si = SI;
    volatile struct ffc_ui_state *fu = FFC_UI;
    uint32_t si_f = si->fresh, fu_f = fu->fresh;
    if (!si_f && !fu_f) return 0u;
    si->fresh = 0u;
    fu->fresh = 0u;
    if (!(s->si_ok & 1u)) return 0u;
    uint32_t h0 = si->hides;
    int si_w = si_f && si->trk_n && si_wanted(s);
    int fu_w = fu_f && !fu->trk_n && ffc_ui_wanted(s);
    if (si_w || fu_w) {
        uint32_t now = cs_now_ms();
        si_walk(s, now, 1);
        if (si_w && ex_hfr(s)) HP->last_pre = now;
    }
    if (si_w) si_apply(s, 0);
    ffc_ui_apply(s, 0);
    return si->hides - h0;
}

/* Log what happened (hud_step, after si_apply). */
static void si_flush(uint32_t now)
{
    volatile struct si_state *si = SI;
    uint32_t n = si->n, k = 0u;
    while (si->logged < n && k < SI_FLUSH_N) {
        volatile struct si_ev *e = &si->ev[si->logged];
        cs_log(HUD_LOG, "hud_si", ((uint32_t)e->cls << 24) | ((uint32_t)e->mode << 16) | ((uint32_t)e->vis << 8) | e->nanc);
        cs_log(HUD_LOG, "hud_si_w", e->wid);
        for (uint32_t a = 0; a < e->nanc && a < SI_ANC; a++) cs_log(HUD_LOG, "hud_si_a", e->anc[a]);
        si->logged++;
        k++;
    }
    while (si->rv_logged < si->rv_n && si->rv_logged < SI_RV_LOG) cs_log(HUD_LOG, "hud_si_rv", si->rv[si->rv_logged++]);
    st_flush();
    if (si->log_ms && now - si->log_ms < 2000u) return;
    if (si->hides != si->log_hides || si->shows != si->log_shows) {
        si->log_hides = si->hides;
        si->log_shows = si->shows;
        si->log_ms = now ? now : 1u;
        cs_log(HUD_LOG, "hud_si_n", (si->hides << 16) | (si->shows & 0xffffu));
    }
    if (si->trk_n != si->log_trk || si->full != si->log_full) {
        si->log_trk = si->trk_n;
        si->log_full = si->full;
        si->log_ms = now ? now : 1u;
        cs_log(HUD_LOG, "hud_si_t", (si->trk_n << 16) | (si->full & 0xffffu));
    }
    for (uint32_t k2 = 0; k2 < 3u; k2++) {
        if (si->seen[k2] != si->log_seen[k2]) {
            si->log_seen[k2] = si->seen[k2];
            si->log_ms = now ? now : 1u;
            cs_log(HUD_LOG, k2 == 0u ? "hud_si_cs" : k2 == 1u ? "hud_si_cs2" : "hud_si_cs3", si->seen[k2]);
        }
        if (si->hid[k2] != si->log_hid[k2]) {
            si->log_hid[k2] = si->hid[k2];
            si->log_ms = now ? now : 1u;
            cs_log(HUD_LOG, k2 == 0u ? "hud_si_ch" : k2 == 1u ? "hud_si_ch2" : "hud_si_ch3", si->hid[k2]);
        }
    }
    if (si->rehide != si->log_rehide) {
        si->log_rehide = si->rehide;
        si->log_ms = now ? now : 1u;
        cs_log(HUD_LOG, "hud_si_rh", si->rehide);
    }
    {   /* h9: labels hidden at once at the 0:00's place, PAS_LabelCustom << 16 | PAS_LabelFixedFont */
        volatile struct si_tree *st = ST;
        uint32_t f = (st->lbl_fast[1] << 16) | (st->lbl_fast[0] & 0xffffu);
        if (f != st->log_fast) { st->log_fast = f; cs_log(HUD_LOG, "hud_si_lf", f); }
    }
    if (si->remode + si->revis != si->log_re) {
        si->log_re = si->remode + si->revis;
        si->log_ms = now ? now : 1u;
        cs_log(HUD_LOG, "hud_si_r", (si->remode << 16) | (si->revis & 0xffffu));
    }
}
