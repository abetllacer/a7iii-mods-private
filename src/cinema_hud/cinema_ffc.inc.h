/* cinema_ffc.inc.h: Cinema HUD "Focus Frame" (2026-12-24, EXPERIMENTAL, h13b, not camera-tested). Included by
 * cinema_hud.c.
 *
 * Recolours Sony's own idle (grey) AF frame. Offline research: docs/FOCUS_FRAME_COLOR_RESEARCH.md.
 *   - av-cam's MapGen task draws the AF frames into a 16-bit RGBA4444 map. The idle frame is a 15x18 corner piece
 *     drawn from a run table in av-cam RAM (8-byte runs: row, first column, last column, colour). Sony's three corner
 *     drawers read the colour from the run on every draw, so a new colour shows at the next redraw of the frame.
 *   - Two tables (thick: OSD type 0x1e; thin: 0x1f, 0x24, 0x25), 14 grey runs each: 28 halfwords, all on one 4 KiB page
 *     inside the av-cam memory reservation. RAM data: not code (no I-cache), not hardware registers. No forbidden
 *     address and no other mod's footprint in it (tools/opengate/og_footprints.py).
 * Camera test h13 (2026-12-24, log hud_focus/camera_logs/20261224_160417): hud_ffc_on 0000000a three times (every
 * value written and read back), but the frame stayed grey. h13 wrote through the cacheable /dev/mem alias (Open
 * Gate's "wb" route): the readback only proves the Linux core sees its own write. Open Gate's units are read by
 * av-cam seconds later (at a mode change), Film Sims 3D's live hooks and look changes in the same av-cam data area
 * (0x64725618..0x647293a0) are written through the O_SYNC alias. h13b writes through the O_SYNC alias too (Normal
 * non-cacheable: each store goes to memory), behind Open Gate's mmap.debug gate, with a dsb after the stores.
 * Rules (as Open Gate's av-cam writer, which is camera-proven):
 *   - the four MapGen stubs that point at the tables must hold the 4.04 bytes (code page, read only), or nothing is
 *     written (hud_ffc_fw);
 *   - /dev/mem is opened O_RDWR|O_SYNC|O_CLOEXEC (Open Gate's OG_DEVMEM_OSYNC route, the Film Sims 3D route), only when
 *     /sys/module/mmap/parameters/debug reads "0" (read only; otherwise nothing is opened, hud_ffc_mmdbg); one 4 KiB
 *     mmap2 of that one page, fd closed at once, unmapped when done; no scan, no other page is ever written;
 *   - before the first store, every byte of both tables (outline included) must hold the 4.04 stock bytes. All stock
 *     -> write; all already this colour (someone else) -> leave it (hud_ffc_other); anything else -> write nothing
 *     (hud_ffc_bad);
 *   - aligned halfword stores, dsb, then a full readback (from memory, through the non-cacheable map); on a mismatch the halfwords that hold the new colour go back to
 *     grey (rollback, hud_ffc_rollback), no retry;
 *   - Stock in the menu, or Cinema HUD OFF: only halfwords holding this mod's colour go back to grey; anything else is
 *     left alone. While some stay coloured the frame stays recorded as ours and the next Stock / OFF tries again.
 *   - no hook, no thread: the menu / life calls only. A battery pull reloads av-cam from flash (stock again).
 * Log (cinema_hud.log): hud_ffc_on <state>, hud_ffc_off <state before << 8 | state after>, hud_ffc_fw <0 stubs differ,
 * 2 map failed>, hud_ffc_mmdbg <first byte read, ffffffff = unreadable>, hud_ffc_open,
 * hud_ffc_map, hud_ffc_bad <state>, hud_ffc_other <state>, hud_ffc_rollback <after write << 8 | after rollback>,
 * hud_ffc_left <colour left << 8 | foreign>. <state>: bit 2i = table i stock, bit 2i+1 = table i holds the colour
 * (5 = both stock, a = both coloured).
 */
#include "cinema_ffc_sites.h"

#define FFC_YELLOW         0xfe0fu    /* RGBA4444 of the HUD's own guide yellow (255, 232, 0) */
#define FFC_ALL_STOCK      0x5u
#define FFC_ALL_COLOUR     0xau
#define FFC_O_RDWR_SYNC_CLOEXEC 0x181002   /* O_RDWR|O_SYNC|O_CLOEXEC: Open Gate's OG_DEVMEM_OSYNC flags */

static uint32_t ffc_state(const volatile uint8_t *pg, uint32_t colour)
{
    uint32_t st = 0u;
    for (uint32_t i = 0; i < FFC_NT; i++) {
        const volatile uint8_t *t = pg + FFC_TABS[i].off;
        uint32_t s_ok = 1u, c_ok = 1u, ci = 0u;
        for (uint32_t k = 0; k < FFC_TAB_LEN; k++) {
            if (ci < FFC_NCOL && k == FFC_TABS[i].col[ci]) {
                uint32_t v = *(const volatile uint16_t *)(const volatile void *)(t + k);
                if (v != FFC_STOCK_COL) s_ok = 0u;
                if (v != colour) c_ok = 0u;
                k++;
                ci++;
                continue;
            }
            if (t[k] != FFC_TABS[i].stock[k]) s_ok = c_ok = 0u;
        }
        st |= s_ok << (2u * i) | c_ok << (2u * i + 1u);
    }
    return st;
}

/* Every grey halfword that holds `from` gets `to`. Returns how many were written. */
static uint32_t ffc_put(volatile uint8_t *pg, uint32_t from, uint32_t to)
{
    uint32_t n = 0u;
    for (uint32_t i = 0; i < FFC_NT; i++)
        for (uint32_t c = 0; c < FFC_NCOL; c++) {
            volatile uint16_t *p = (volatile uint16_t *)(volatile void *)(pg + FFC_TABS[i].off + FFC_TABS[i].col[c]);
            if (*p == from) {
                *p = (uint16_t)to;
                n++;
            }
        }
    __asm__ volatile("dsb" ::: "memory");             /* the stores have reached memory */
    return n;
}

/* Grey halfwords still holding `colour` (<< 8) and holding neither grey nor `colour` (foreign). */
static uint32_t ffc_left(const volatile uint8_t *pg, uint32_t colour)
{
    uint32_t left = 0u, foreign = 0u;
    for (uint32_t i = 0; i < FFC_NT; i++)
        for (uint32_t c = 0; c < FFC_NCOL; c++) {
            uint32_t v = *(const volatile uint16_t *)(const volatile void *)(pg + FFC_TABS[i].off + FFC_TABS[i].col[c]);
            if (v == colour) left++;
            else if (v != FFC_STOCK_COL) foreign++;
        }
    return left << 8 | foreign;
}

/* 1 = the four stubs hold the 4.04 bytes, 0 = they differ, 2 = the code page could not be mapped. Read only. */
static uint32_t ffc_code_ok(void)
{
    long fd = cs_sc3(CS_NR_OPEN, (long)"/dev/mem", CS_O_RDONLY_CLOEXEC, 0);
    if (fd < 0) return 2u;
    long m = cs_sc6(CS_NR_MMAP2, 0, 4096, 1 /* PROT_READ */, 1 /* MAP_SHARED */, fd, (long)(FFC_CODE_PAGE >> 12));
    cs_sc3(CS_NR_CLOSE, fd, 0, 0);
    if (cs_is_err(m) || !m) return 2u;
    uint32_t ok = 1u;
    for (uint32_t i = 0; i < FFC_NSTUB; i++) {
        const volatile uint8_t *p = (const volatile uint8_t *)(uintptr_t)((uint32_t)m + FFC_STUBS[i].off);
        for (uint32_t k = 0; k < 12u; k++)
            if (p[k] != FFC_STUBS[i].b[k]) ok = 0u;
    }
    cs_sc3(CS_NR_MUNMAP, m, 4096, 0);
    return ok;
}

/* Open Gate's gate for the O_SYNC route (opengate_7m3.c open_devmem): /sys/module/mmap/parameters/debug must read
 * "0" or "0\n". Returns 0 when it does, else the first byte read (0xffffffff: not readable). Read only. */
static uint32_t ffc_mmdbg(void)
{
    char d[4] = {0, 0, 0, 0};
    long fd = cs_sc3(CS_NR_OPEN, (long)"/sys/module/mmap/parameters/debug", CS_O_RDONLY_CLOEXEC, 0);
    if (fd < 0) return 0xffffffffu;
    long n = cs_sc3(CS_NR_READ, fd, (long)d, 3);
    cs_sc3(CS_NR_CLOSE, fd, 0, 0);
    if (n > 0 && d[0] == '0' && (n == 1 || d[1] == '\n')) return 0u;
    return n > 0 ? (uint32_t)(uint8_t)d[0] : 0xffffffffu;
}

/* on = 1: the idle frame becomes yellow; on = 0: Sony's grey back, only where this mod put yellow.
 * s->ffc: 0 = not ours, 1 = ours (some halfwords may hold yellow), 2 = refused. Menu / life calls only. */
static void ffc_set(volatile struct hud_state *s, int on)
{
    if (!on && s->ffc != 1u) {
        if (s->ffc == 2u) s->ffc = 0u;                    /* a refused apply wrote nothing: nothing to restore */
        return;
    }
    uint32_t code = ffc_code_ok();
    if (code != 1u) {
        if (on) s->ffc = 2u;                              /* a restore stays held: the next Stock / OFF tries again */
        cs_log(HUD_LOG, "hud_ffc_fw", code);
        return;
    }
    uint32_t mmdbg = ffc_mmdbg();
    if (mmdbg) {
        if (on) s->ffc = 2u;                              /* a restore stays held, as for hud_ffc_fw */
        cs_log(HUD_LOG, "hud_ffc_mmdbg", mmdbg);
        return;
    }
    long fd = cs_sc3(CS_NR_OPEN, (long)"/dev/mem", FFC_O_RDWR_SYNC_CLOEXEC, 0);
    if (fd < 0) {
        if (on) s->ffc = 2u;
        cs_log(HUD_LOG, "hud_ffc_open", (uint32_t)fd);
        return;
    }
    long m = cs_sc6(CS_NR_MMAP2, 0, 4096, 3 /* PROT_READ|PROT_WRITE */, 1 /* MAP_SHARED */, fd, (long)(FFC_PAGE >> 12));
    cs_sc3(CS_NR_CLOSE, fd, 0, 0);
    if (cs_is_err(m) || !m) {
        if (on) s->ffc = 2u;
        cs_log(HUD_LOG, "hud_ffc_map", (uint32_t)m);
        return;
    }
    volatile uint8_t *pg = (volatile uint8_t *)(uintptr_t)(uint32_t)m;
    uint32_t st = ffc_state(pg, FFC_YELLOW);
    if (on) {
        if (st == FFC_ALL_COLOUR) {
            if (s->ffc != 1u) cs_log(HUD_LOG, "hud_ffc_other", st);   /* not ours: never restored by us */
        } else if (st != FFC_ALL_STOCK) {
            s->ffc = 2u;
            cs_log(HUD_LOG, "hud_ffc_bad", st);
        } else {
            ffc_put(pg, FFC_STOCK_COL, FFC_YELLOW);
            uint32_t got = ffc_state(pg, FFC_YELLOW);
            if (got == FFC_ALL_COLOUR) {
                s->ffc = 1u;
                cs_log(HUD_LOG, "hud_ffc_on", got);
            } else {
                ffc_put(pg, FFC_YELLOW, FFC_STOCK_COL);   /* rollback: grey where this mod put yellow */
                uint32_t back = ffc_state(pg, FFC_YELLOW);
                s->ffc = (ffc_left(pg, FFC_YELLOW) >> 8) ? 1u : 2u;
                cs_log(HUD_LOG, "hud_ffc_rollback", got << 8 | back);
            }
        }
    } else {
        ffc_put(pg, FFC_YELLOW, FFC_STOCK_COL);
        uint32_t left = ffc_left(pg, FFC_YELLOW), got = ffc_state(pg, FFC_YELLOW);
        if (left >> 8) {
            cs_log(HUD_LOG, "hud_ffc_left", left);        /* still ours: the next Stock / OFF tries again */
        } else {
            s->ffc = 0u;
            if (left) cs_log(HUD_LOG, "hud_ffc_left", left);
            cs_log(HUD_LOG, "hud_ffc_off", st << 8 | got);   /* before: a = still yellow in memory */
        }
    }
    __sync_synchronize();
    cs_sc3(CS_NR_MUNMAP, m, 4096, 0);
}
