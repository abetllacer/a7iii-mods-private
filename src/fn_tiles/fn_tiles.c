/* FnTiles (SMOD v2, 2 hooks) for Sony A7 III (ILCE-7M3 FW 4.04) - EXPERIMENTAL, RAM only.
 *
 * In movie mode the Fn menu's Drive Mode tile becomes "False Color" (Off / Rec709 / S-Log3 / Atomos / Skin) and the
 * Flash Mode tile becomes "Guides" (Off / 1:1 / 4:5 / 9:16 / 16:9+9:16 / 16:9+4:5 / 16:9+1:1; a12 added the
 * last three; a15 added Sony's aspect markers 4:3 / 13:9 / 14:9 / 15:9 / 1.66:1 / 1.85:1 / 2.35:1), and the Wireless
 * Flash tile becomes "Grid" (Off / Thirds, a15), with Sony's own tile look, title text and icons. In every other mode
 * the tiles are Sony's, unchanged. The MODS menu stays the master switch: a tile is grey while its mod (False Color,
 * Cinema HUD) is OFF there.
 *
 * How (docs/FN_MENU_RESEARCH.md sections 8-10):
 *  - Sony's Fn menu (viewUnified4, loaded by Sony's view manager and never unloaded) reads its tiles from a static
 *    root node whose child list is plain data. Each time the menu opens it calls root->initSettingNode(0, 0).
 *  - ON swaps two data words: the Fn root's vtable pointer (to a copy whose initSettingNode slot puts our item or
 *    Sony's into list positions 0 and 18 for the current mode, then runs Sony's) and the settings manager's vtable
 *    pointer (to a copy answering getValue / isGrayedOut / isValueGrayedOut / setValue for our two ProcIds, which
 *    Sony's own lookup never knows). OFF writes back every word that is still ours.
 *  - Our items, options, property lists, vtable copies, text and the stubs live in one permanent 8 KiB page (never
 *    unmapped); icons in one permanent mapping. Hooks: GEN_Label::setText (our text IDs) and the image record lookup
 *    (our icons, in free slots of image block 0x66).
 *  - The tiles talk to False Color and Cinema HUD through the PRH1 hub mailbox (cinema_common/fnt_mbox.h).
 * Every firmware function and data word is checked before use; anything unexpected = refuse with a log line. */
#include <stdint.h>
#include "../cinema_common/cinema_sys.h"
#include "../cinema_common/cinema_pr_hub.h"
#include "../cinema_common/fnt_mbox.h"
#include "fnt_page.h"
#include "fnt_fw.h"
#define FNT_ICONS_DATA
#include "fnt_icons.h"
#include "fnt_blob.h"

#define FNT_LOG        "/tmp_bt/mods/fn_tiles.log"
#define TEXT_BLOCK     0x02fe0000u             /* image/text block 0x7f0 does not exist: only our hook knows it */
#define ICON_BLOCK     0x66u                   /* image_DSLR_Only_43 */
#define ICON_RESID(k)  (0x020cc000u | (k))
#define ICON_PIX_OFF   32u
#define ICON_STRIDE    (ICON_PIX_OFF + FNT_ICON_W * FNT_ICON_H * 2u)
#define ICON_MAP_LEN   ((FNT_NICON * ICON_STRIDE + 0xfffu) & ~0xfffu)
#define NODE_SIZE      40u
#define CC_VT_LEN      0x10cu                  /* _ZTV18CmnViewSettingNode: 2 + 65 words */
#define MGR_VT_LEN     0x70u                   /* _ZTV21CmnViewProcessDataMgr: 2 + 26 words */
#define RTLD_LAZY_GLOBAL 0x101                 /* the flags Sony's view manager uses (libObj +0x867884) */

enum { A_GE, A_ISMOVIE, A_DLOPEN, A_DLSYM, A_TEXTDIRECT, A_IDX, A_TBASE, A_CC_VT, A_CC_INIT, A_PROPS_DRIVE,
       A_PROPS_FLASH, A_ITEM_DRIVE, A_ITEM_FLASH, A_MGR_OBJ, A_MGR_VT, A_MGR_GET, A_SETTEXT, A_ICONFN, A_VT_DRIVE,
       A_VT_FLASH, A_PROPS_WFL, A_ITEM_WFL, A_N };
extern const uint32_t fnt_api[A_N] __attribute__((visibility("hidden")));
extern uint8_t __smod_bss[] __attribute__((visibility("hidden")));

#ifndef FNT_BSS_OFF
#define FNT_BSS_OFF 0u
#endif
struct fnt_bss { uint32_t page; uint32_t texts; uint32_t icons; uint32_t err; uint32_t icon_seen; };
_Static_assert(sizeof(struct fnt_bss) <= 32u, "fnt_bss must fit merged Cinema HUD BSS slot");
#define BS ((volatile struct fnt_bss *)(uintptr_t)(__smod_bss + FNT_BSS_OFF))
#define DATA(page) ((volatile struct fnt_data *)(uintptr_t)((page) + FNT_DATA_OFF))

/* Text, '\0'-separated (no pointer tables: they would need absolute relocations). */
static const char STRTAB[] = "False Color\0Guides\0False Color display (MODS)\0Frame guides (MODS)\0"
                             "Off\0Rec709\0S-Log3\0Atomos\0Skin\0" "1:1\0" "4:5\0" "9:16\0"
                             "16:9+9:16\0" "16:9+4:5\0" "16:9+1:1\0"
                             "4:3\0" "13:9\0" "14:9\0" "15:9\0" "1.66:1\0" "1.85:1\0" "2.35:1\0"
                             "Desqueeze\0Anamorphic / 3:2 desqueeze (MODS)\0"
                             "1.0x\0" "1.33x\0" "1.5x\0" "1.8x\0" "2.0x";
enum { S_FC, S_GUIDES, S_FC_HELP, S_GUIDES_HELP, S_OFF, S_709, S_SL3, S_ATM, S_SKIN, S_11, S_45, S_916,
       S_C916, S_C45, S_C11, S_43, S_139, S_149, S_159, S_166, S_185, S_235,
       S_DSQ, S_DSQ_HELP, S_10X, S_133X, S_15X, S_18X, S_20X, S_N };
_Static_assert(S_N <= FNT_NSTR, "strings");

#define FNT_MAXOPT 14u  /* options per tile, Off included (Cinema HUD's CG_SOCIAL_N) */
#define NTILES     3u
struct tile_def {
    uint8_t mbox_tile, pos, api_props, api_item, api_vt, str_title, str_help, nopt;
    uint8_t opt_str[FNT_MAXOPT], opt_icon[FNT_MAXOPT];
};
/* Wireless Flash's item is a plain CmnViewSettingNode (CautionConfig .init 0x7bb84c calls the base constructor), so
 * its class table is _ZTV18CmnViewSettingNode itself. */
static const struct tile_def TILES[NTILES] = {
    { FNT_TILE_FC, FNT_POS_DRIVE, A_PROPS_DRIVE, A_ITEM_DRIVE, A_VT_DRIVE, S_FC, S_FC_HELP, 5u,
      { S_OFF, S_709, S_SL3, S_ATM, S_SKIN }, { 0u, 1u, 2u, 3u, 4u } },
    { FNT_TILE_GUIDES, FNT_POS_FLASH, A_PROPS_FLASH, A_ITEM_FLASH, A_VT_FLASH, S_GUIDES, S_GUIDES_HELP, 14u,
      { S_OFF, S_11, S_45, S_916, S_C916, S_C45, S_C11, S_43, S_139, S_149, S_159, S_166, S_185, S_235 },
      { 5u, 6u, 7u, 8u, 9u, 10u, 11u, 12u, 13u, 14u, 15u, 16u, 17u, 18u } },
    { FNT_TILE_GRID, FNT_POS_WFLASH, A_PROPS_WFL, A_ITEM_WFL, A_CC_VT, S_DSQ, S_DSQ_HELP, 6u,
      { S_OFF, S_10X, S_133X, S_15X, S_18X, S_20X }, { 19u, 20u, 21u, 22u, 23u, 24u } },
};
_Static_assert(NTILES <= FNT_NSLOT && NTILES <= FNT_NTILE, "tiles");
_Static_assert(FNT_NICON == 25u, "icons: 5 False Color + 14 Guides + 6 Desqueeze");

static inline uint32_t rd32(uint32_t a) { return *(const volatile uint32_t *)(uintptr_t)a; }
static inline void wr32(uint32_t a, uint32_t v) { *(volatile uint32_t *)(uintptr_t)a = v; }

static int fp_eq(uint32_t addr, const uint8_t *want, uint32_t n)
{
    const volatile uint8_t *p = (const volatile uint8_t *)(uintptr_t)(addr & ~1u);
    for (uint32_t i = 0u; i < n; i++)
        if (p[i] != want[i]) return 0;
    return 1;
}

static void fnt_fail(uint32_t code, uint32_t v)
{
    BS->err = code;
    cs_log(FNT_LOG, "fnt_fail", (code << 24) | (v & 0xffffffu));
}

/* ---------------- hooks (installed by the loader only while ON) ---------------- */

/* GEN_Label::setText(label, resid): 1 = ours, served with setTextDirect; 0 = Sony's original runs. */
__attribute__((used)) int fnt_settext(uint32_t label, uint32_t resid)
{
    if ((resid & 0xffffff00u) != TEXT_BLOCK) return 0;
    uint32_t page = BS->page;
    if (!page) return 0;
    volatile struct fnt_data *d = DATA(page);
    uint32_t i = resid & 0xffu;
    if (d->magic != FNT_PAGE_MAGIC || i >= FNT_NSTR || !d->str_off[i]) return 0;
    ((void (*)(uint32_t, const char *))(uintptr_t)fnt_api[A_TEXTDIRECT])(label,
                                                                       (const char *)(uintptr_t)(page + d->str_off[i]));
    BS->texts++;
    return 1;
}

/* Replaces libObj +0x815a7c (image record by index): our icons first, otherwise exactly Sony's two calls. */
__attribute__((used)) uint32_t fnt_icon_entry(uint32_t db, uint32_t k)
{
    uint32_t page = BS->page;
    if (page && k < 0x100u) {
        volatile struct fnt_data *d = DATA(page);
        if (d->magic == FNT_PAGE_MAGIC && d->icons && *(const volatile uint16_t *)(uintptr_t)(db + 2u) == ICON_BLOCK)
            for (uint32_t i = 0u; i < FNT_NICON; i++)
                if (FNT_ICON_IDX[i] == k) {
                    BS->icons++;
                    if (!(BS->icon_seen & (1u << i))) {   /* a8: once per icon and ON, proof Sony draws our picture */
                        BS->icon_seen |= 1u << i;
                        cs_log(FNT_LOG, "fnt_icon", (k << 16) | (BS->icons & 0xffffu));
                    }
                    return d->icons + i * ICON_STRIDE;
                }
    }
    int (*idx)(uint32_t, uint32_t) = (int (*)(uint32_t, uint32_t))(uintptr_t)fnt_api[A_IDX];
    uint32_t (*tbase)(uint32_t) = (uint32_t (*)(uint32_t))(uintptr_t)fnt_api[A_TBASE];
    int off = idx(db, k);
    if (off == -1) return 0u;
    return tbase(db) + (uint32_t)off;
}

/* ---------------- page building ---------------- */

struct heap { uint32_t page, top; };

static uint32_t halloc(struct heap *h, uint32_t n)
{
    uint32_t a = (h->top + 3u) & ~3u;
    if (a + n > FNT_PAGE_SIZE) return 0u;
    h->top = a + n;
    return h->page + a;
}

static uint32_t put_props(struct heap *h, const int32_t *e, uint32_t n)
{
    /* n entries {id, type, value} sorted by id, then a sentinel; the object stores the last index (Sony's binary
     * search at CautionConfig +0x6835b2 treats it as inclusive). */
    uint32_t arr = halloc(h, (n + 1u) * 12u), obj = halloc(h, 8u);
    if (!arr || !obj) return 0u;
    for (uint32_t i = 0u; i < 3u * n; i++) wr32(arr + 4u * i, (uint32_t)e[i]);
    wr32(arr + 12u * n, 0x7fffffffu);
    wr32(arr + 12u * n + 4u, 1u);
    wr32(arr + 12u * n + 8u, 0u);
    wr32(obj, arr);
    wr32(obj + 4u, n - 1u);
    return obj;
}

static uint32_t put_node(struct heap *h, uint32_t vptr, uint32_t kids, uint32_t nkids, uint32_t props)
{
    uint32_t n = halloc(h, NODE_SIZE);
    if (!n) return 0u;
    for (uint32_t i = 0u; i < NODE_SIZE; i += 4u) wr32(n + i, 0u);
    wr32(n + 0x00u, vptr);
    wr32(n + 0x04u, kids);
    wr32(n + 0x08u, nkids);
    wr32(n + 0x0cu, props);
    return n;
}

static uint32_t put_copy(struct heap *h, uint32_t src, uint32_t len)
{
    uint32_t dst = halloc(h, len);
    if (!dst) return 0u;
    for (uint32_t i = 0u; i < len; i += 4u) wr32(dst + i, rd32(src + i));
    return dst;
}

static int put_strings(struct heap *h, volatile struct fnt_data *d)
{
    const char *p = STRTAB;
    for (uint32_t i = 0u; i < S_N; i++) {
        uint32_t n = 0u;
        while (p[n]) n++;
        uint32_t dst = halloc(h, n + 1u);
        if (!dst) return 0;
        for (uint32_t j = 0u; j <= n; j++) *(volatile char *)(uintptr_t)(dst + j) = p[j];
        d->str_off[i] = (uint16_t)(dst - h->page);
        p += n + 1u;
    }
    return 1;
}

/* Our item for tile t: Sony-like properties, options with prop 16 (= ProcValId) 0..n-1, icons and text IDs. */
static uint32_t put_tile(struct heap *h, uint32_t t, uint32_t base_vptr)
{
    const struct tile_def *td = &TILES[t];
    uint32_t kids = halloc(h, 4u * td->nopt);
    if (!kids) return 0u;
    for (uint32_t i = 0u; i < td->nopt; i++) {
        uint32_t title = TEXT_BLOCK | td->opt_str[i];
        int32_t e[] = { 0, 0, (int32_t)title, 1, 0, (int32_t)ICON_RESID(FNT_ICON_IDX[td->opt_icon[i]]),
                        6, 0, (int32_t)title, 11, 1, 0, 12, 1, 1, 15, 1, (int32_t)i, 16, 1, (int32_t)i };
        uint32_t props = put_props(h, e, 7u);
        uint32_t opt = props ? put_node(h, base_vptr, 0u, 0u, props) : 0u;
        if (!opt) return 0u;
        wr32(kids + 4u * i, opt);
    }
    /* Item properties as Sony's Flash Mode / Drive Mode roots (CautionConfig +0x81bdb4 / +0x8246ac), our ProcId. */
    int32_t e[] = { 0, 0, (int32_t)(TEXT_BLOCK | td->str_title), 6, 0, (int32_t)(TEXT_BLOCK | td->str_help),
                    11, 1, 2, 12, 1, 4, 14, 1, (int32_t)(FNT_PROC_BASE + td->mbox_tile), 32, 1, 0 };
    uint32_t props = put_props(h, e, 6u);
    return props ? put_node(h, base_vptr, kids, td->nopt, props) : 0u;
}

static uint32_t icons_build(void)
{
    long m = cs_sc6(CS_NR_MMAP2, 0, (long)ICON_MAP_LEN, 3 /* PROT_READ|WRITE */, 0x22, -1, 0);
    if (cs_is_err(m) || !m) return 0u;
    uint32_t base = (uint32_t)m;
    for (uint32_t i = 0u; i < FNT_NICON; i++) {
        uint32_t rec = base + i * ICON_STRIDE;
        const uint8_t *p = fnt_icon_rle + FNT_ICON_OFF[i];
        uint32_t npal = p[0] | ((uint32_t)p[1] << 8), nruns = p[2] | ((uint32_t)p[3] << 8);
        const uint8_t *pal = p + 4u, *runs = p + 4u + 2u * npal;
        volatile uint16_t *px = (volatile uint16_t *)(uintptr_t)(rec + ICON_PIX_OFF);
        uint32_t n = 0u;
        for (uint32_t r = 0u; r < nruns; r++) {
            uint32_t cnt = runs[2u * r] + 1u, ci = runs[2u * r + 1u];
            if (ci >= npal) break;
            uint16_t c = (uint16_t)(pal[2u * ci] | (pal[2u * ci + 1u] << 8));
            while (cnt-- && n < FNT_ICON_W * FNT_ICON_H) px[n++] = c;
        }
        /* Record as Mods Tab Look's (E0522): {id, format raw RGBA4444, w | h << 16, size, offset}; data = rec+4+off */
        wr32(rec + 0u, 0x1a000000u | (ICON_BLOCK << 13) | FNT_ICON_IDX[i]);
        wr32(rec + 4u, 0x80000000u);
        wr32(rec + 8u, FNT_ICON_W | (FNT_ICON_H << 16));
        wr32(rec + 12u, FNT_ICON_W * FNT_ICON_H * 2u);
        wr32(rec + 16u, ICON_PIX_OFF - 4u);
    }
    return base;
}

/* Sony's node for a list entry: its item, or the copy its init makes (same class vptr, same property object). */
static int is_sony(uint32_t n, uint32_t vptr, uint32_t props)
{
    return n && !(n & 3u) && rd32(n) == vptr && rd32(n + 0x0cu) == props;
}

/* ---------------- ON / OFF ---------------- */

_Static_assert(FNT_VU4_PRESS_RET == FNT_VU4_PRESS + 0x43u, "press stub return address inside the checked bytes");
_Static_assert(FNT_VU4_REDRAW == (FNT_VU4_REDRAW_FN | 1u), "redraw entry = checked bytes");

static uint32_t vu4_base(void)
{
    void *(*dl_open)(const char *, int) = (void *(*)(const char *, int))(uintptr_t)fnt_api[A_DLOPEN];
    void *(*dl_sym)(void *, const char *) = (void *(*)(void *, const char *))(uintptr_t)fnt_api[A_DLSYM];
    /* The same call Sony's view manager makes the first time a viewUnified4 screen opens; Sony never closes it. */
    void *hd = dl_open("viewUnified4.so", RTLD_LAZY_GLOBAL);
    if (!hd) { fnt_fail(0x10u, 0u); return 0u; }
    uint32_t sym = (uint32_t)(uintptr_t)dl_sym(hd, "ViewFnMenuToInstance");
    uint32_t base = sym - FNT_VU4_TOINST;
    cs_log(FNT_LOG, "fnt_vu4", base);
    if (!sym || (base & 0xfffu)) { fnt_fail(0x11u, sym); return 0u; }
    if (!fp_eq(base + FNT_VU4_GETTER, FNT_FP_VU4_GETTER, sizeof(FNT_FP_VU4_GETTER)) ||
        !fp_eq(base + FNT_VU4_OPEN, FNT_FP_VU4_OPEN, sizeof(FNT_FP_VU4_OPEN))) { fnt_fail(0x12u, base); return 0u; }
    /* press stub (a3): the call site it trusts, Sony's tile redraw it calls, and the view class table it compares */
    if (!fp_eq(base + FNT_VU4_PRESS, FNT_FP_VU4_PRESS, sizeof(FNT_FP_VU4_PRESS)) ||
        !fp_eq(base + FNT_VU4_REDRAW_FN, FNT_FP_VU4_REDRAW, sizeof(FNT_FP_VU4_REDRAW)) ||
        rd32(base + FNT_VU4_GOT_VIEW) != base + FNT_VU4_VIEW_VPTR - 8u) { fnt_fail(0x15u, base); return 0u; }
    /* a4: the Fn view's settings manager is viewUnified4's own instance (static local in .bss), not vu2's */
    if (!fp_eq(base + FNT_VU4_MGRGET, FNT_FP_VU4_MGRGET, sizeof(FNT_FP_VU4_MGRGET)) ||
        !fp_eq(base + FNT_VU4_MGRUSE, FNT_FP_VU4_MGRUSE, sizeof(FNT_FP_VU4_MGRUSE)) ||
        rd32(base + FNT_VU4_GOT_MGR) != base + FNT_VU4_MGR_OBJ ||
        rd32(base + FNT_VU4_GOT_GUARD) != base + FNT_VU4_MGR_GUARD) { fnt_fail(0x16u, base); return 0u; }
    return base;
}

static int fw_ok(void)
{
    /* explicit calls: a table of pointers to the fingerprints would need absolute relocations */
    uint32_t bad = 0u;
    if (!fp_eq(fnt_api[A_ISMOVIE], FNT_FP_ISMOVIE, 16u)) bad |= 1u << 0;
    if (!fp_eq(fnt_api[A_MGR_GET], FNT_FP_MGRGET, 16u)) bad |= 1u << 1;
    if (!fp_eq(fnt_api[A_TEXTDIRECT], FNT_FP_TEXTDIRECT, 16u)) bad |= 1u << 2;
    if (!fp_eq(fnt_api[A_TBASE], FNT_FP_TBASE, 16u)) bad |= 1u << 3;
    if (!fp_eq(fnt_api[A_DLOPEN], FNT_FP_DLOPEN, 16u)) bad |= 1u << 4;
    if (!fp_eq(fnt_api[A_DLSYM], FNT_FP_DLSYM, 16u)) bad |= 1u << 5;
    if (!fp_eq(fnt_api[A_CC_INIT], FNT_FP_CCINIT, 16u)) bad |= 1u << 6;
    /* the index lookup's bytes 12..27 (Mods Tab Look may own bytes 0..11) */
    if (!fp_eq((fnt_api[A_IDX] & ~1u) + 12u, FNT_FP_IDX, 16u)) bad |= 1u << 7;
    if (bad) { fnt_fail(0x01u, bad); return 0; }
    return 1;
}

static void fnt_on(void)
{
    BS->page = 0u;
    BS->err = 0u;
    BS->icon_seen = 0u;
    if (!fw_ok()) return;
    uint32_t cc_vt = fnt_api[A_CC_VT], base_vptr = cc_vt + 8u;
    uint32_t mgr = fnt_api[A_MGR_OBJ], mgr_vt = fnt_api[A_MGR_VT];
    if (rd32(base_vptr + 8u) != fnt_api[A_CC_INIT]) { fnt_fail(0x02u, rd32(base_vptr + 8u)); return; }
    if (rd32(mgr) != mgr_vt + 8u) { fnt_fail(0x03u, rd32(mgr)); return; }
    /* Drive Mode and Flash Mode are subclasses (CmnViewSettingNodeDriveMode / ...FlashMode) that only replace the
     * destructors and clone(); every other slot is the base class's, so initSettingNode (+8) must be Sony's. */
    uint32_t item_vptr[NTILES];
    for (uint32_t t = 0u; t < NTILES; t++) {
        uint32_t item = fnt_api[TILES[t].api_item], props = fnt_api[TILES[t].api_props];
        item_vptr[t] = fnt_api[TILES[t].api_vt] + 8u;
        if (rd32(item_vptr[t] + 8u) != fnt_api[A_CC_INIT] || rd32(item_vptr[t] + 0x0cu) != rd32(base_vptr + 0x0cu)) {
            cs_log(FNT_LOG, "fnt_item_cls", rd32(item_vptr[t] + 8u));
            fnt_fail(0x06u, t);
            return;
        }
        if (!is_sony(item, item_vptr[t], props)) {
            cs_log(FNT_LOG, "fnt_item_vt", rd32(item) - fnt_api[A_CC_VT]);
            cs_log(FNT_LOG, "fnt_item_pr", rd32(item + 0x0cu) - props);
            fnt_fail(0x04u, t);
            return;
        }
    }
    void *(*get_ge)(void) = (void *(*)(void))(uintptr_t)fnt_api[A_GE];
    uint8_t *ge = (uint8_t *)get_ge();
    volatile struct fnt_mbox *mb = ge ? fnt_mbox_of(pr_hub_get_or_create(ge)) : (volatile struct fnt_mbox *)0;
    if (!mb) { fnt_fail(0x05u, (uint32_t)(uintptr_t)ge); return; }

    uint32_t vu4 = vu4_base();
    if (!vu4) return;
    uint32_t root = vu4 + FNT_VU4_ROOT_A, list = vu4 + FNT_VU4_LIST_A;
    if (rd32(root) != base_vptr || rd32(root + 4u) != list || rd32(root + 8u) != FNT_VU4_NCHILD_A) {
        cs_log(FNT_LOG, "fnt_root_vt", rd32(root) - fnt_api[A_CC_VT]);
        cs_log(FNT_LOG, "fnt_root_list", rd32(root + 4u) - vu4);
        fnt_fail(0x13u, rd32(root + 8u));
        return;
    }
    uint32_t word[NTILES], cur[NTILES];
    for (uint32_t t = 0u; t < NTILES; t++) {
        word[t] = list + 4u * TILES[t].pos;
        cur[t] = rd32(word[t]);
        if (!is_sony(cur[t], item_vptr[t], fnt_api[TILES[t].api_props])) {
            cs_log(FNT_LOG, "fnt_slot_word", cur[t] - fnt_api[TILES[t].api_item]);
            fnt_fail(0x14u, t);
            return;
        }
    }
    /* viewUnified4's manager: built (Sony's vptr) -> patched below; not built yet (zero, guard clear) -> the root
     * stub patches it at the first Fn open, right after Sony builds it; anything else -> refuse. */
    uint32_t mgr4 = vu4 + FNT_VU4_MGR_OBJ, m4 = rd32(mgr4), g4 = rd32(vu4 + FNT_VU4_MGR_GUARD);
    cs_log(FNT_LOG, "fnt_mgr4", m4 ? m4 - mgr_vt : 0u);
    int m4_built = (m4 == mgr_vt + 8u && (g4 & 1u));
    if (!m4_built && !(m4 == 0u && !(g4 & 1u))) { fnt_fail(0x07u, g4); return; }

    /* Permanent page: reuse ours (only when the last OFF finished), else map one. Never unmapped. */
    uint32_t page = mb->page;
    if (page && DATA(page)->magic == FNT_PAGE_MAGIC && DATA(page)->state != FNT_STATE_IDLE) {
        fnt_fail(0x20u, page);   /* an earlier OFF did not finish: refuse rather than rebuild under Sony */
        return;
    }
    if (page && DATA(page)->magic != FNT_PAGE_MAGIC) page = 0u;
    if (!page) {
        long m = cs_sc6(CS_NR_MMAP2, 0, (long)FNT_PAGE_SIZE, 7 /* RWX */, 0x22, -1, 0);
        if (cs_is_err(m) || !m || ((uint32_t)m & 0xfffu)) { fnt_fail(0x21u, (uint32_t)m); return; }
        page = (uint32_t)m;
        DATA(page)->icons = 0u;
        DATA(page)->icon_len = 0u;
    }
    volatile struct fnt_data *d = DATA(page);
    /* a15: icons from an earlier ON are reused only if they are this build's set (same version and size) */
    uint32_t icons = (d->magic == FNT_PAGE_MAGIC && d->version == FNT_VERSION && d->icon_len == ICON_MAP_LEN) ?
                     d->icons : 0u;
    for (uint32_t i = 0u; i < FNT_PAGE_SIZE; i += 4u) wr32(page + i, 0u);
    for (uint32_t i = 0u; i < FNT_BLOB_LEN; i++) *(volatile uint8_t *)(uintptr_t)(page + FNT_BLOB_OFF + i) = FNT_BLOB_BIN[i];
    if (!icons) icons = icons_build();
    d->icons = icons;
    d->icon_len = icons ? ICON_MAP_LEN : 0u;
    if (!icons) cs_log(FNT_LOG, "fnt_icons_err", 0u);   /* tiles still work, without pictures */

    struct heap h = { page, FNT_HEAP_OFF };
    uint32_t root_vt = put_copy(&h, cc_vt, CC_VT_LEN), mgr_vtc = put_copy(&h, mgr_vt, MGR_VT_LEN);
    uint32_t item[NTILES] = { 0u };
    int ok = root_vt && mgr_vtc && put_strings(&h, d);
    for (uint32_t t = 0u; ok && t < NTILES; t++) ok = (item[t] = put_tile(&h, t, base_vptr)) != 0u;
    if (!ok) { fnt_fail(0x22u, h.top); return; }
    wr32(root_vt + 8u + 0x08u, (page + FNT_E_ROOT_INIT) | 1u);
    wr32(mgr_vtc + 8u + 0x0cu, (page + FNT_E_GET) | 1u);
    wr32(mgr_vtc + 8u + 0x24u, (page + FNT_E_GRAY) | 1u);
    wr32(mgr_vtc + 8u + 0x2cu, (page + FNT_E_VGRAY) | 1u);
    wr32(mgr_vtc + 8u + 0x44u, (page + FNT_E_SET) | 1u);
    wr32(mgr_vtc + 8u + 0x58u, (page + FNT_E_PRESS) | 1u);

    d->version = FNT_VERSION;
    d->mbox = (uint32_t)(uintptr_t)mb;
    d->is_movie = fnt_api[A_ISMOVIE];
    d->base_init = fnt_api[A_CC_INIT];
    d->base_vptr = base_vptr;
    d->proc_base = FNT_PROC_BASE;
    d->ntile = NTILES;
    d->mgr_orig[0] = rd32(mgr_vt + 8u + 0x0cu);
    d->mgr_orig[1] = rd32(mgr_vt + 8u + 0x24u);
    d->mgr_orig[2] = rd32(mgr_vt + 8u + 0x2cu);
    d->mgr_orig[3] = rd32(mgr_vt + 8u + 0x44u);
    d->mgr_orig[4] = rd32(mgr_vt + 8u + 0x58u);
    d->vu4 = vu4;
    d->mgr4 = mgr4;
    d->root = root;
    d->root_vptr_ours = root_vt + 8u;
    d->mgr = mgr;
    d->mgr_vptr_orig = mgr_vt + 8u;
    d->mgr_vptr_ours = mgr_vtc + 8u;
    for (uint32_t t = 0u; t < NTILES; t++) {
        d->slot[t].word = word[t];
        d->slot[t].ours = item[t];
        d->slot[t].sony = cur[t];
        d->slot[t].props = fnt_api[TILES[t].api_props];
        d->slot[t].vptr = item_vptr[t];
        d->nopt[t] = TILES[t].nopt;
    }
    d->nslot = NTILES;
    d->state = FNT_STATE_IDLE;
    __sync_synchronize();
    d->magic = FNT_PAGE_MAGIC;
    __sync_synchronize();
    pr_cacheflush(page, page + FNT_PAGE_SIZE);
    mb->page = page;

    /* Two data words in Sony's memory. The list entries change only inside the root stub, at the next Fn open. */
    d->state = FNT_STATE_PATCHED;
    __sync_synchronize();
    wr32(mgr, d->mgr_vptr_ours);
    if (m4_built) wr32(mgr4, d->mgr_vptr_ours);
    wr32(root, d->root_vptr_ours);
    __sync_synchronize();
    if (rd32(mgr) != d->mgr_vptr_ours || rd32(root) != d->root_vptr_ours ||
        (m4_built && rd32(mgr4) != d->mgr_vptr_ours)) {
        if (rd32(root) == d->root_vptr_ours) wr32(root, base_vptr);
        if (rd32(mgr4) == d->mgr_vptr_ours) wr32(mgr4, d->mgr_vptr_orig);
        if (rd32(mgr) == d->mgr_vptr_ours) wr32(mgr, d->mgr_vptr_orig);
        d->state = FNT_STATE_IDLE;
        fnt_fail(0x30u, rd32(mgr));
        return;
    }
    BS->page = page;
    cs_log(FNT_LOG, "fnt_on", page);
    cs_log(FNT_LOG, "fnt_heap", (h.top << 16) | (icons ? 1u : 0u));
}

static void fnt_off(void)
{
    uint32_t page = BS->page;
    if (!page) {
        void *(*get_ge)(void) = (void *(*)(void))(uintptr_t)fnt_api[A_GE];
        volatile struct pr_hub *hub = pr_hub_find((uint8_t *)get_ge());
        if (hub) page = fnt_mbox_of(hub)->page;
    }
    volatile struct fnt_data *d = page ? DATA(page) : (volatile struct fnt_data *)0;
    if (!d || d->magic != FNT_PAGE_MAGIC || d->state != FNT_STATE_PATCHED) {
        cs_log(FNT_LOG, "fnt_off_idle", BS->err);
        return;
    }
    uint32_t left = 0u, back = 0u;
    if (rd32(d->root) == d->root_vptr_ours) {
        wr32(d->root, d->base_vptr);
        if (rd32(d->root) != d->base_vptr) left |= 1u;
    }
    for (uint32_t i = 0u; i < d->nslot && i < FNT_NSLOT; i++) {
        uint32_t w = d->slot[i].word;
        if (rd32(w) != d->slot[i].ours) continue;
        wr32(w, d->slot[i].sony);
        if (rd32(w) != d->slot[i].sony) left |= 2u; else back++;
    }
    if (rd32(d->mgr) == d->mgr_vptr_ours) {
        wr32(d->mgr, d->mgr_vptr_orig);
        if (rd32(d->mgr) != d->mgr_vptr_orig) left |= 4u;
    }
    if (d->mgr4 && rd32(d->mgr4) == d->mgr_vptr_ours) {
        wr32(d->mgr4, d->mgr_vptr_orig);
        if (rd32(d->mgr4) != d->mgr_vptr_orig) left |= 8u;
    }
    __sync_synchronize();
    cs_log(FNT_LOG, "fnt_off", (left << 24) | (back << 16) | (d->n_init & 0xffffu));
    cs_log(FNT_LOG, "fnt_stats", (d->n_movie << 16) | (d->n_swap & 0xffffu));
    cs_log(FNT_LOG, "fnt_stats2", (d->n_track << 24) | ((d->n_skip & 0xffu) << 16) | (d->n_set & 0xffffu));
    cs_log(FNT_LOG, "fnt_hooks", (BS->texts << 16) | (BS->icons & 0xffffu));
    cs_log(FNT_LOG, "fnt_press", ((d->n_press & 0xffu) << 24) | ((d->n_redraw & 0xffu) << 16) |
                                 ((d->n_press_skip & 0xffu) << 8) | (d->n_get > 0xffu ? 0xffu : d->n_get));
    cs_log(FNT_LOG, "fnt_mgr4n", d->n_mgr4);
    if (left) return;   /* stays PATCHED: the next OFF retries, ON refuses */
    d->state = FNT_STATE_IDLE;
    BS->page = 0u;
}

__attribute__((used)) void fnt_life(int on)
{
    if (on) fnt_on();
    else fnt_off();
}
