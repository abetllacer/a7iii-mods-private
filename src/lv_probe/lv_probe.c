/* lv_probe.c -> LvProbe.mod ("LV Probe"). Sony A7 III (ILCE-7M3 FW 4.04), SMOD v2 toggle, 0 hooks.
 * EXPERIMENTAL, READ-ONLY research probe for the False Color mod (HANDOFF_20261219.md §3, Path 2).
 * v2 (2026-12-19): also saves up to 3 raw frame snapshots (thumbnail + 3 full lines) to /tmp_bt/mods/lvtKP.bin.
 *
 * Question it answers: which display-input (VPH AIF) channel carries the live picture, at which address, in
 * which pixel format, and whether that buffer rotates. It draws nothing and writes nothing except its own log.
 *
 * What it reads (all /dev/mem O_RDONLY|O_SYNC, mmap PROT_READ, so no store can reach any mapped page):
 *   - 10 VPH registers that av-cam.bin 4.04 itself reads in its display error dump (0x63a55dc8..0x63a55f92):
 *       0xF3441004, 0xF3440048/050/068/070/460/464, 0xF3442004, 0xF3443004; plus 0xF3445358 (read-modify-written
 *       by av-cam 0x63a50c58).
 *   - +0x20/+0x24/+0x28/+0x2c of the 8 VPH AIF channels listed in av-cam's channel table at 0x63e33404
 *       (0xF3441200, 1280, 1300, 1380, 1400, 1480, 1500, 1580). av-cam reads +0x20..+0x28 of 0xF3441500 itself.
 *   - 256 words over 512 KiB at each channel's +0x20 value, only when that value lies inside RAM Sony itself maps
 *       through /dev/mem (0x01000000..0x30000000) or the proven display window 0xfe2a4000..0xfe466000; plus the two
 *       5 MiB buffers im.elf maps itself (0x1d200000, 0x27200000).
 *   - The movie OSD plane (read-only) to skip passes while a Sony menu is up, and isMovieRecording().
 *
 * When: inside Sony's GraphicsEngine::postRender via the shared PRH1 hub (slot 4), at most every 100 ms; a pass
 * runs 3 s after the movie live view (OSD plane) appears, then every 2 s while no menu is up, 60 passes max
 * (about 2 minutes). Zero threads, zero hooks, zero writes to Sony memory or hardware.
 */
#include <stdint.h>
#include "../cinema_common/cinema_sys.h"
#include "../cinema_common/cinema_pr_hub.h"

#define LVP_LOG        "/tmp_bt/mods/lv_probe.log"
#define LVP_LOG2       "/tmp_bt/mods/lv_probe2.log"
#define LVP_LOG3       "/tmp_bt/mods/lv_probe3.log"
#define LVP_PER_FILE   20u          /* passes per log file: keeps each file well under 16 KiB */
#define LVP_MAGIC      0x3150564cu  /* "LVP1" */
#define PR_HUB_SLOT_LVP 4u
#define CS_NR_MUNMAP   91

#define LVP_STEP_MS    100u
#define LVP_SCAN_MS    500u
#define LVP_SETTLE_MS  3000u
#define LVP_PASS_MS    2000u
#define LVP_MAX_PASS   60u
#define LVP_FULL_EVERY 10u

#define LVP_NPAGE      5
#define LVP_NREG       42
#define LVP_NCH        8
#define LVP_NFIX       2
#define LVP_WIN        0x80000u     /* 512 KiB sample window */
#define LVP_NSAMP      256u         /* one word every 2 KiB */

/* v2 frame snapshots (raw bytes for format analysis on the Mac): 3 snapshots x (3 thumbnail parts + 1 line part).
 * Thumbnail: 54 rows x 96 groups of 8 consecutive bytes (13,824 B per 18-row part). Lines: 3 full lines. */
#define LVP_NSNAP      3
#define LVP_TCOLS      96u
#define LVP_TROWS      54u
#define LVP_TPART_ROWS 18u
#define LVP_TGRP       8u
#define LVP_NLINES     3u
#define LVP_LINE_MAX   4096u
#define LVP_IDX_464    6            /* index of 0xF3440464 in LVP_REGS */
#define LVP_O_TRUNC    0x241        /* O_WRONLY|O_CREAT|O_TRUNC */

/* v2b: False Color Path 1 check. Read-only dumps of the VPH panel colour stages (page 0xF3445000) and of Sony's stored
 * per-mode tables in RTOS RAM (PA = av-cam VA - 0x60000000; addresses from the getters 0x63a68b60..0x63a69150). */
#define LVP_PANEL_LOG  "/tmp_bt/mods/lvpanel.log"
#define LVP_STORE_LOG  "/tmp_bt/mods/lvstore.log"
#define LVP_PN_MAX     10u
#define LVP_ST_MAX     3u
#define LVP_ST_BASE    0x0462b000u  /* stored tables + flags span */
#define LVP_ST_LEN     0x00061000u
#define LVP_MD_PAGE    0x0439c000u  /* monitor-LUT mode word 0x6439c594 */
#define LVP_MD_OFF     0x594u

extern uint8_t __smod_bss[] __attribute__((visibility("hidden")));
/* viewUnified2.so API table (RLC1): [0] WrapperSettingUtil::isMovieRecording */
extern const uint32_t lvp_vu_api[] __attribute__((visibility("hidden")));
/* libObj.so API table (RLC1): [0] GraphicsEngine::sys_getInstance, [1] postRender (fingerprint only) */
extern const uint32_t lvp_obj_api[] __attribute__((visibility("hidden")));

/* Register pages (physical). Index = top nibble of each LVP_REGS entry. */
static const uint32_t LVP_PAGE[LVP_NPAGE] = { 0xF3440000u, 0xF3441000u, 0xF3442000u, 0xF3443000u, 0xF3445000u };

/* (page << 12) | offset. First 10: registers av-cam reads itself. Then 8 channels x (+0x20,+0x24,+0x28,+0x2c). */
static const uint16_t LVP_REGS[LVP_NREG] = {
    0x1004, 0x0048, 0x0050, 0x0068, 0x0070, 0x0460, 0x0464, 0x2004, 0x3004, 0x4358,
    0x1220, 0x1224, 0x1228, 0x122c,   0x12a0, 0x12a4, 0x12a8, 0x12ac,
    0x1320, 0x1324, 0x1328, 0x132c,   0x13a0, 0x13a4, 0x13a8, 0x13ac,
    0x1420, 0x1424, 0x1428, 0x142c,   0x14a0, 0x14a4, 0x14a8, 0x14ac,
    0x1520, 0x1524, 0x1528, 0x152c,   0x15a0, 0x15a4, 0x15a8, 0x15ac,
};
#define LVP_CH0 10   /* index of channel 0 +0x20 in LVP_REGS */

static const uint32_t LVP_FIXED[LVP_NFIX] = { 0x1d200000u, 0x27200000u };

struct lvp_state {
    uint32_t magic;
    uint32_t on;
    uint32_t pr_ok, q_ok;
    uint32_t gfxeng;
    uint32_t last_step_ms, last_scan_ms, last_pass_ms;
    uint32_t plane_pa, plane_va, plane_since;
    uint32_t osd_pa[2], osd_va[2];
    uint32_t busy;
    uint32_t pass;
    uint32_t pages_tried, pages_ok;
    uint32_t page_va[LVP_NPAGE];
    uint32_t prev[LVP_NREG];
    uint32_t calls;
    uint32_t snap_done;          /* bit k = snapshot k written */
    uint32_t snap_geo[LVP_NSNAP]; /* 0xF3440464 value when snapshot k was taken */
    uint32_t pn_hash, pn_dumps, st_dumps, st_mode, st_va, md_va, st_tried;
};
_Static_assert(sizeof(struct lvp_state) <= 448, "lvp_state must fit the BSS");
#define S ((volatile struct lvp_state *)(__smod_bss))

static const uint8_t ISREC_FP[16] = { 0x80, 0xb5, 0x16, 0x22, 0x00, 0xaf, 0x03, 0x23,
                                      0xbd, 0xe8, 0x80, 0x40, 0x71, 0xf6, 0x0d, 0xbb };
static const uint8_t POSTRENDER_FP[16] = { 0x90, 0xf8, 0x31, 0x32, 0xb0, 0xb5, 0x05, 0x46,
                                           0x00, 0xaf, 0x9b, 0xb1, 0xd0, 0xf8, 0x2c, 0x32 };

static uint32_t fp_match(uint32_t fn_addr, const uint8_t *expected)
{
    const volatile uint8_t *p = (const volatile uint8_t *)(uintptr_t)(fn_addr & ~1u);
    for (int i = 0; i < 16; i++)
        if (p[i] != expected[i]) return 0u;
    return 1u;
}

/* ---------------- buffered text log (one open/write/close per flush) ---------------- */

typedef struct { char b[1024]; int n; const char *path; } lvp_buf_t;

static void lb_flush(lvp_buf_t *o)
{
    if (o->n <= 0) return;
    int fd = (int)cs_sc3(CS_NR_OPEN, (long)o->path, CS_O_LOGAPPEND, 0644);
    if (fd >= 0) {
        cs_sc3(CS_NR_WRITE, fd, (long)o->b, o->n);
        cs_sc3(CS_NR_CLOSE, fd, 0, 0);
    }
    o->n = 0;
}

static void lb_s(lvp_buf_t *o, const char *s)
{
    while (*s) {
        if (o->n >= (int)sizeof(o->b) - 1) lb_flush(o);
        o->b[o->n++] = *s++;
    }
}

static void lb_hex(lvp_buf_t *o, uint32_t v, int digits)
{
    char t[9];
    for (int i = digits - 1; i >= 0; i--) {
        unsigned d = v & 0xfu;
        t[i] = (char)(d < 10u ? '0' + d : 'a' + d - 10u);
        v >>= 4;
    }
    t[digits] = '\0';
    lb_s(o, t);
}

static void lb_nl(lvp_buf_t *o)
{
    lb_s(o, "\n");
    if (o->n > 900) lb_flush(o);
}

/* ---------------- Sony overlay heuristic (read-only, same rule as Cinema HUD) ---------------- */
#define CD_W 640
static int overlay_busy(volatile const uint16_t *fb)
{
    int n = 0;
    for (int j = 0; j < 6; j++) {
        int y = 37 + 21 + 67 * j;
        for (int i = 0; i < 8; i++) {
            int x = 47 + 79 * i;
            if ((fb[y * CD_W + x] & 0xfu) >= 8u) n++;
        }
    }
    return n >= 36;
}

static uint32_t own_osd_ro(volatile struct lvp_state *s, uint32_t pa)
{
    for (int i = 0; i < 2; i++)
        if (s->osd_va[i] && s->osd_pa[i] == pa) return s->osd_va[i];
    for (int i = 0; i < 2; i++) {
        if (s->osd_va[i]) continue;
        uint32_t va = cs_map_pa(pa, CS_OSD_BYTES, 1 /* PROT_READ */);
        if (!va) return 0u;
        s->osd_pa[i] = pa;
        s->osd_va[i] = va;
        return va;
    }
    return 0u;
}

/* ---------------- sampling ---------------- */

/* Sample memory only where Sony's own processes already read through /dev/mem (RAM 0x01000000..0x30000000) or
 * where the earlier osdbuf probe read safely on this camera (0xfe2a4000..0xfe466000). */
static uint32_t map_len(uint32_t pa) { return ((pa & 0xfffu) + LVP_WIN + 0xfffu) & ~0xfffu; }

static uint32_t range_ok(uint32_t pa, uint32_t bytes)
{
    if (pa & 0xfu) return 0u;
    uint32_t lo = pa & ~0xfffu, len = ((pa & 0xfffu) + bytes + 0xfffu) & ~0xfffu;
    if (lo >= 0x01000000u && lo <= 0x30000000u - len) return 1u;
    if (lo >= 0xfe2a4000u && lo <= 0xfe466000u - len) return 1u;
    return 0u;
}

__attribute__((used)) uint32_t lvp_addr_ok(uint32_t pa) { return range_ok(pa, LVP_WIN); }

static void sample(lvp_buf_t *o, const char *tag, uint32_t idx, uint32_t pa, int brief)
{
    lb_s(o, tag);
    lb_hex(o, idx, 1);
    lb_s(o, " ");
    lb_hex(o, pa, 8);
    if (!lvp_addr_ok(pa)) { lb_s(o, " skip"); lb_nl(o); return; }
    uint32_t page = pa & ~0xfffu, in = pa & 0xfffu;
    uint32_t va = cs_map_pa(page, map_len(pa), 1 /* PROT_READ */);
    if (!va) { lb_s(o, " maperr"); lb_nl(o); return; }
    const volatile uint32_t *w = (const volatile uint32_t *)(uintptr_t)(va + in);
    uint32_t mn = 0xffffffffu, mx = 0u, sum[4] = { 0u, 0u, 0u, 0u };
    for (uint32_t i = 0; i < LVP_NSAMP; i++) {
        uint32_t v = w[i * (LVP_WIN / LVP_NSAMP / 4u)];
        for (int b = 0; b < 4; b++) {
            uint32_t by = (v >> (8 * b)) & 0xffu, sh = 8u * (uint32_t)b;
            if (by < ((mn >> sh) & 0xffu)) mn = (mn & ~(0xffu << sh)) | (by << sh);
            if (by > ((mx >> sh) & 0xffu)) mx = (mx & ~(0xffu << sh)) | (by << sh);
            sum[b] += by;
        }
    }
    uint32_t mean = 0u;
    for (int b = 0; b < 4; b++) mean |= ((sum[b] >> 8) & 0xffu) << (8 * b);   /* / LVP_NSAMP (256) */
    uint32_t h = 0x811c9dc5u;                                                  /* FNV-1a of the first 64 words */
    for (uint32_t i = 0; i < 64u; i++) { h ^= w[i]; h *= 0x01000193u; }
    uint32_t first = w[0];
    cs_sc3(CS_NR_MUNMAP, (long)va, (long)map_len(pa), 0);
    if (!brief) {
        lb_s(o, " mn "); lb_hex(o, mn, 8);
        lb_s(o, " mx "); lb_hex(o, mx, 8);
        lb_s(o, " av "); lb_hex(o, mean, 8);
        lb_s(o, " w0 "); lb_hex(o, first, 8);
    }
    lb_s(o, " h "); lb_hex(o, h, 8);
    lb_nl(o);
}


/* ---------------- v2: raw frame snapshot files ---------------- */

static void put32(uint8_t *b, uint32_t v) { b[0] = (uint8_t)v; b[1] = (uint8_t)(v >> 8); b[2] = (uint8_t)(v >> 16); b[3] = (uint8_t)(v >> 24); }

static const char LVP_SNAP_PATH[] = "/tmp_bt/mods/lvt00.bin";

/* Returns 0 if written, else a small error code (logged). Reads the live buffer read-only, writes only our files. */
__attribute__((used)) uint32_t lvp_snapshot(uint32_t k, const uint32_t *cur, uint32_t rec, uint32_t now, uint8_t *buf)
{
    uint32_t base = cur[LVP_CH0], lb = cur[LVP_CH0 + 1], skip = cur[LVP_CH0 + 2], lines = cur[LVP_CH0 + 3] + 1u;
    uint32_t stride = lb + skip;
    if (stride < 256u || stride > 8192u || (stride & 7u) || lines < 16u || lines > 2160u) return 1u;
    uint32_t bytes = stride * lines;
    if (bytes > 0x400000u || !range_ok(base, bytes)) return 2u;
    uint32_t page = base & ~0xfffu, mlen = ((base & 0xfffu) + bytes + 0xfffu) & ~0xfffu;
    uint32_t va = cs_map_pa(page, mlen, 1 /* PROT_READ */);
    if (!va) return 3u;
    const volatile uint8_t *img = (const volatile uint8_t *)(uintptr_t)(va + (base & 0xfffu));
    char path[sizeof(LVP_SNAP_PATH)];
    for (uint32_t i = 0; i < sizeof(LVP_SNAP_PATH); i++) path[i] = LVP_SNAP_PATH[i];
    uint32_t err = 0u;
    for (uint32_t part = 0; part <= LVP_TROWS / LVP_TPART_ROWS && !err; part++) {
        int last = part == LVP_TROWS / LVP_TPART_ROWS;          /* part 3 = full lines */
        path[16] = (char)('0' + k);
        path[17] = (char)('0' + part);
        int fd = (int)cs_sc3(CS_NR_OPEN, (long)path, LVP_O_TRUNC, 0644);
        if (fd < 0) { err = 4u; break; }
        uint8_t h[64];
        for (int i = 0; i < 64; i++) h[i] = 0u;
        put32(h + 0, 0x3254564cu);   /* "LVT2" */
        put32(h + 4, k); put32(h + 8, part); put32(h + 12, base); put32(h + 16, lb); put32(h + 20, skip);
        put32(h + 24, lines); put32(h + 28, cur[LVP_CH0 + 24]); put32(h + 32, cur[LVP_IDX_464]); put32(h + 36, now);
        put32(h + 40, rec); put32(h + 44, stride);
        if (!last) {
            put32(h + 48, LVP_TCOLS); put32(h + 52, LVP_TPART_ROWS); put32(h + 56, LVP_TGRP); put32(h + 60, part * LVP_TPART_ROWS);
        } else {
            uint32_t ll = stride > LVP_LINE_MAX ? LVP_LINE_MAX : stride;
            put32(h + 48, ll); put32(h + 52, LVP_NLINES); put32(h + 56, 1u); put32(h + 60, 0u);
        }
        cs_sc3(CS_NR_WRITE, fd, (long)h, 64);
        if (!last) {
            for (uint32_t r = 0; r < LVP_TPART_ROWS; r++) {
                uint32_t row = part * LVP_TPART_ROWS + r;
                uint32_t y = (row * lines) / LVP_TROWS;
                const volatile uint8_t *line = img + y * stride;
                for (uint32_t c = 0; c < LVP_TCOLS; c++) {
                    uint32_t x = ((c * (stride - LVP_TGRP)) / (LVP_TCOLS - 1u)) & ~7u;
                    const volatile uint32_t *g = (const volatile uint32_t *)(line + x);
                    put32(buf + c * LVP_TGRP, g[0]);
                    put32(buf + c * LVP_TGRP + 4, g[1]);
                }
                cs_sc3(CS_NR_WRITE, fd, (long)buf, (long)(LVP_TCOLS * LVP_TGRP));
            }
        } else {
            uint32_t ll = stride > LVP_LINE_MAX ? LVP_LINE_MAX : stride;
            for (uint32_t n = 0; n < LVP_NLINES; n++) {
                uint32_t y = ((n + 1u) * lines) / (LVP_NLINES + 1u);
                const volatile uint32_t *src = (const volatile uint32_t *)(img + y * stride);
                for (uint32_t off = 0; off < ll; off += 1024u) {
                    uint32_t chunk = ll - off > 1024u ? 1024u : ll - off;
                    for (uint32_t i = 0; i < chunk / 4u; i++) put32(buf + 4u * i, src[(off / 4u) + i]);
                    cs_sc3(CS_NR_WRITE, fd, (long)buf, (long)chunk);
                }
            }
        }
        cs_sc3(CS_NR_CLOSE, fd, 0, 0);
    }
    cs_sc3(CS_NR_MUNMAP, (long)va, (long)mlen, 0);
    return err;
}

/* ---------------- v2b: panel colour stages + stored tables (read-only) ---------------- */
/* Offsets in page 0xF3445000. Only the documented words are read; the gaps between the blocks are never touched. */
static const uint16_t LVP_PN_OFF[] = {
    0x12c, 0x130, 0x134, 0x138,                                  /* y: Y/C gain/hue matrix (0x63d7ee50) */
    0x200, 0x204, 0x208, 0x20c,                                  /* y: monitor-LUT control */
    0x300, 0x304, 0x308, 0x30c, 0x310,                           /* m: Mat1 (0x63d7f358) */
    0x340, 0x344, 0x348, 0x34c, 0x350, 0x354,                    /* m: Mat2 + offsets (0x63d7ef4a) */
};
#define LVP_PN_N  ((int)(sizeof(LVP_PN_OFF) / sizeof(LVP_PN_OFF[0])))
static const uint16_t LVP_LUT_BASE[3] = { 0x400, 0x450, 0x4a0 };  /* R, G, B: 17 words each (0x63d7f3f0) */

/* stored per-mode tables: RGB 3x33 u16 (0xc6 B) and the 0x70-B matrix struct, modes 0 (Off) .. 4 */
static const uint32_t LVP_ST_RGB[5] = { 0x04632af4u, 0x0462e046u, 0x046329f4u, 0x0462fa1au, 0x0462bacau };
static const uint32_t LVP_ST_MAT[5] = { 0x046303b0u, 0x04630d50u, 0x046302ceu, 0x04631890u, 0x046309e6u };
#define LVP_ST_FLAG1 0x0468bc88u
#define LVP_ST_FLAG2 0x0468b586u

static void map_store(volatile struct lvp_state *s)
{
    s->st_tried = 1u;
    s->st_va = cs_map_pa(LVP_ST_BASE, LVP_ST_LEN, 1 /* PROT_READ */);
    s->md_va = cs_map_pa(LVP_MD_PAGE, 0x1000u, 1 /* PROT_READ */);
}

static uint32_t st_word(volatile struct lvp_state *s, uint32_t pa)   /* pa 4-aligned, inside the span */
{
    return s->st_va ? *(const volatile uint32_t *)(uintptr_t)(s->st_va + (pa - LVP_ST_BASE)) : 0xdeadbeefu;
}

static void st_block(volatile struct lvp_state *s, lvp_buf_t *o, const char *tag, uint32_t i, uint32_t pa, uint32_t bytes)
{
    uint32_t a = pa & ~3u, end = pa + bytes;
    lb_s(o, tag); lb_hex(o, i, 1); lb_s(o, " "); lb_hex(o, pa, 8);
    for (uint32_t q = a; q < end; q += 4u) { lb_s(o, " "); lb_hex(o, st_word(s, q), 8); }
    lb_nl(o);
}

/* noinline: keeps the compiler from merging this select into an IT block right before the cbz below,
 * a pattern Unicorn mis-executes (real Cortex-A5 is fine; this keeps the offline test meaningful). */
static __attribute__((noinline)) uint32_t rd32(uint32_t addr) { return *(const volatile uint32_t *)(uintptr_t)addr; }
static __attribute__((noinline)) uint32_t read_mode(volatile struct lvp_state *s)
{
    uint32_t va = s->md_va;
    if (!va) return 0xffffffffu;
    return rd32(va + LVP_MD_OFF);
}

static void lvp_panel(uint32_t now, uint32_t rec, lvp_buf_t *ob)
{  /* reuses the caller's (already flushed) log buffer to keep the render-thread stack small */
    volatile struct lvp_state *s = S;
    if (!s->st_tried) map_store(s);
    uint32_t va = s->page_va[4];                         /* 0xF3445000 */
    uint32_t mode = read_mode(s);
    uint32_t w[LVP_PN_N + 51];
    if (va) {
        for (int i = 0; i < LVP_PN_N; i++) w[i] = *(const volatile uint32_t *)(uintptr_t)(va + LVP_PN_OFF[i]);
        for (int c = 0; c < 3; c++)
            for (int j = 0; j < 17; j++)
                w[LVP_PN_N + 17 * c + j] = *(const volatile uint32_t *)(uintptr_t)(va + LVP_LUT_BASE[c] + 4u * (uint32_t)j);
    } else {
        for (int i = 0; i < LVP_PN_N + 51; i++) w[i] = 0xdeadbeefu;
    }
    uint32_t h = 2166136261u ^ mode;
    for (int i = 0; i < LVP_PN_N + 51; i++) { h ^= w[i]; h *= 16777619u; }
    if (h == 0u) h = 1u;

#define o (*ob)
    o.n = 0;
    if (h != s->pn_hash && s->pn_dumps < LVP_PN_MAX) {
        s->pn_hash = h;
        s->pn_dumps++;
        o.path = LVP_PANEL_LOG;
        lb_s(&o, "P "); lb_hex(&o, s->pn_dumps, 1);
        lb_s(&o, " p "); lb_hex(&o, s->pass, 2);
        lb_s(&o, " t "); lb_hex(&o, now, 8);
        lb_s(&o, " rec "); lb_hex(&o, rec, 1);
        lb_s(&o, " mode "); lb_hex(&o, mode, 8);
        lb_nl(&o);
        for (int i = 0; i < LVP_PN_N; i++) {
            if (i == 0) lb_s(&o, "y"); else if (i == 8) { lb_nl(&o); lb_s(&o, "m"); }
            lb_s(&o, " "); lb_hex(&o, w[i], 8);
        }
        lb_nl(&o);
        static const char RGB[3] = { 'r', 'g', 'b' };
        for (int c = 0; c < 3; c++) {
            char t[2] = { RGB[c], 0 };
            lb_s(&o, t);
            for (int j = 0; j < 17; j++) { lb_s(&o, " "); lb_hex(&o, w[LVP_PN_N + 17 * c + j], 8); }
            lb_nl(&o);
        }
        lb_flush(&o);
    }
    if ((mode != s->st_mode || s->st_dumps == 0u) && s->st_dumps < LVP_ST_MAX) {
        s->st_mode = mode;
        s->st_dumps++;
        o.path = LVP_STORE_LOG;
        lb_s(&o, "S "); lb_hex(&o, s->st_dumps, 1);
        lb_s(&o, " p "); lb_hex(&o, s->pass, 2);
        lb_s(&o, " mode "); lb_hex(&o, mode, 8);
        lb_s(&o, " map "); lb_hex(&o, s->st_va ? 1u : 0u, 1); lb_hex(&o, s->md_va ? 1u : 0u, 1);
        lb_s(&o, " f1 "); lb_hex(&o, st_word(s, LVP_ST_FLAG1), 8);
        lb_s(&o, " f2 "); lb_hex(&o, st_word(s, LVP_ST_FLAG2 & ~3u), 8);
        lb_nl(&o);
        if (s->st_va)
            for (uint32_t i = 0; i < 5u; i++) {
                st_block(s, &o, "t", i, LVP_ST_RGB[i], 0xc6u);
                st_block(s, &o, "x", i, LVP_ST_MAT[i], 0x70u);
            }
        lb_flush(&o);
    }
#undef o
}

static void map_pages(volatile struct lvp_state *s, lvp_buf_t *o)
{
    s->pages_tried = 1u;
    uint32_t ok = 1u;
    for (int i = 0; i < LVP_NPAGE; i++) {
        uint32_t va = cs_map_pa(LVP_PAGE[i], 0x1000u, 1 /* PROT_READ only */);
        s->page_va[i] = va;
        if (!va) ok = 0u;
    }
    s->pages_ok = ok;
    lb_s(o, "pages "); lb_hex(o, ok, 1);
    for (int i = 0; i < LVP_NPAGE; i++) { lb_s(o, " "); lb_hex(o, s->page_va[i] ? 1u : 0u, 1); }
    lb_nl(o);
}

__attribute__((used)) void lvp_pass(uint32_t now)
{
    volatile struct lvp_state *s = S;
    lvp_buf_t o;
    o.n = 0;
    o.path = s->pass < LVP_PER_FILE ? LVP_LOG : s->pass < 2u * LVP_PER_FILE ? LVP_LOG2 : LVP_LOG3;
    if (!s->pages_tried) map_pages(s, &o);

    uint32_t cur[LVP_NREG];
    for (int i = 0; i < LVP_NREG; i++) {
        uint32_t e = LVP_REGS[i], pg = e >> 12, off = e & 0xfffu;
        uint32_t va = s->page_va[pg];
        cur[i] = va ? *(const volatile uint32_t *)(uintptr_t)(va + off) : 0xdeadbeefu;
    }
    uint32_t rec = 0xfu;
    if (s->q_ok) {
        uint32_t (*is_rec)(uint32_t, uint32_t) = (uint32_t (*)(uint32_t, uint32_t))lvp_vu_api[0];
        rec = is_rec(0u, 0u) ? 1u : 0u;
    }
    /* "full" = first pass, every 10th, or any register other than a channel address changed.
     * "addr" = only channel addresses (+0x20) changed: buffer rotation, printed compactly. */
    int other = 0, addr = 0;
    for (int i = 0; i < LVP_NREG; i++) {
        if (cur[i] == s->prev[i]) continue;
        if (i >= LVP_CH0 && ((i - LVP_CH0) & 3) == 0) addr = 1; else other = 1;
    }
    int full = s->pass == 0u || other || (s->pass % LVP_FULL_EVERY) == 0u;

    lb_s(&o, "p "); lb_hex(&o, s->pass, 2);
    lb_s(&o, " t "); lb_hex(&o, now, 8);
    lb_s(&o, " rec "); lb_hex(&o, rec, 1);
    lb_s(&o, " plane "); lb_hex(&o, s->plane_pa, 8);
    lb_s(&o, full ? " full" : addr ? " addr" : " same");
    lb_nl(&o);
    if (full) {
        for (int i = 0; i < LVP_NREG; i++) {
            if (i == 0) lb_s(&o, "r");
            else if (i >= LVP_CH0 && ((i - LVP_CH0) & 3) == 0) { lb_nl(&o); lb_s(&o, "c"); lb_hex(&o, (uint32_t)(i - LVP_CH0) >> 2, 1); }
            lb_s(&o, " ");
            lb_hex(&o, cur[i], 8);
        }
        lb_nl(&o);
    } else if (addr) {
        lb_s(&o, "a");
        for (int c = 0; c < LVP_NCH; c++) { lb_s(&o, " "); lb_hex(&o, cur[LVP_CH0 + 4 * c], 8); }
        lb_nl(&o);
    }
    /* Pixel statistics: full stats on full passes, content hash only otherwise (rotation and motion show here). */
    for (int c = 0; c < LVP_NCH; c++) {
        uint32_t pa = cur[LVP_CH0 + 4 * c];
        if (lvp_addr_ok(pa) || full) sample(&o, "s", (uint32_t)c, pa, !full);
    }
    for (int f = 0; f < LVP_NFIX; f++) sample(&o, "f", (uint32_t)f, LVP_FIXED[f], !full);
    lb_flush(&o);
    lvp_panel(now, rec, &o);
    o.path = LVP_LOG;
    /* v2: at most one frame snapshot per pass: 0 = first pass, 1 = first pass while recording,
     * 2 = first pass whose display geometry (0xF3440464) differs from snapshots 0 and 1 (e.g. after a 4K->HD change). */
    {
        int k = -1;
        uint32_t geo = cur[LVP_IDX_464];
        if (!(s->snap_done & 1u)) k = 0;
        else if (rec == 1u && !(s->snap_done & 2u)) k = 1;
        else if (!(s->snap_done & 4u) && geo != s->snap_geo[0] && (!(s->snap_done & 2u) || geo != s->snap_geo[1])) k = 2;
        if (k >= 0) {
            uint32_t e = lvp_snapshot((uint32_t)k, cur, rec, now, (uint8_t *)o.b);
            s->snap_done |= 1u << k;
            s->snap_geo[k] = geo;
            cs_log(LVP_LOG, "lvp_snap", ((uint32_t)k << 8) | e);
        }
    }
    for (int i = 0; i < LVP_NREG; i++) s->prev[i] = cur[i];
    s->pass++;
    if (s->pass == LVP_MAX_PASS) cs_log(LVP_LOG, "lvp_done", s->pass);
}

/* ---------------- one scheduler step (Sony UI thread; also called directly by the Unicorn test) ---------------- */

__attribute__((used)) void lvp_step(uint32_t now)
{
    volatile struct lvp_state *s = S;
    s->last_step_ms = now ? now : 1u;
    if (!s->last_scan_ms || now - s->last_scan_ms >= LVP_SCAN_MS) {
        s->last_scan_ms = now ? now : 1u;
        uint32_t pa = cs_find_movie_plane();
        if (pa != s->plane_pa) {
            s->plane_pa = pa;
            s->plane_va = pa ? own_osd_ro(s, pa) : 0u;
            s->plane_since = now;   /* no 0 sentinel here: now - plane_since must never wrap */
            cs_log(LVP_LOG, "lvp_plane", pa);
        }
    }
    if (!s->plane_va) return;
    uint32_t busy = (uint32_t)overlay_busy((volatile const uint16_t *)(uintptr_t)s->plane_va);
    if (busy != s->busy) { s->busy = busy; cs_log(LVP_LOG, "lvp_busy", busy); }
    if (busy || s->pass >= LVP_MAX_PASS) return;
    if (now - s->plane_since < LVP_SETTLE_MS) return;
    if (s->pass && now - s->last_pass_ms < LVP_PASS_MS) return;
    s->last_pass_ms = now ? now : 1u;
    lvp_pass(now);
}

__attribute__((used)) void lvp_post_render_cb(void)
{
    volatile struct lvp_state *s = S;
    if (!s->on) return;
    s->calls++;
    uint32_t now = cs_now_ms();
    if (s->last_step_ms && now - s->last_step_ms < LVP_STEP_MS) return;
    lvp_step(now);
}

/* ---------------- lifecycle ---------------- */

static void unmap_all(volatile struct lvp_state *s)
{
    for (int i = 0; i < LVP_NPAGE; i++)
        if (s->page_va[i]) { cs_sc3(CS_NR_MUNMAP, (long)s->page_va[i], 0x1000, 0); s->page_va[i] = 0u; }
    for (int i = 0; i < 2; i++)
        if (s->osd_va[i]) { cs_sc3(CS_NR_MUNMAP, (long)s->osd_va[i], (long)CS_OSD_BYTES, 0); s->osd_va[i] = 0u; s->osd_pa[i] = 0u; }
    s->plane_va = 0u;
    s->pages_tried = 0u;
    if (s->st_va) { cs_sc3(CS_NR_MUNMAP, (long)s->st_va, (long)LVP_ST_LEN, 0); s->st_va = 0u; }
    if (s->md_va) { cs_sc3(CS_NR_MUNMAP, (long)s->md_va, 0x1000, 0); s->md_va = 0u; }
    s->st_tried = 0u;
}

__attribute__((used)) void lvp_life(int on)
{
    volatile struct lvp_state *s = S;
    if (!on) {
        s->on = 0u;
        __sync_synchronize();
        if (s->gfxeng) pr_hub_unregister((uint8_t *)(uintptr_t)s->gfxeng, PR_HUB_SLOT_LVP);
        cs_log(LVP_LOG, "lvp_off", (s->pass << 16) | (s->calls > 0xffffu ? 0xffffu : s->calls));
        unmap_all(s);
        return;
    }
    if (s->magic != LVP_MAGIC) {
        for (uint32_t i = 0; i < sizeof(struct lvp_state); i++) ((volatile uint8_t *)s)[i] = 0u;
        s->magic = LVP_MAGIC;
    }
    s->pr_ok = fp_match(lvp_obj_api[1], POSTRENDER_FP);
    s->q_ok = fp_match(lvp_vu_api[0], ISREC_FP);
    s->pass = 0u;
    s->calls = 0u;
    s->snap_done = 0u;
    s->pn_hash = s->pn_dumps = s->st_dumps = s->st_mode = 0u;
    s->busy = 0u;
    s->plane_pa = 0u;
    s->last_step_ms = s->last_scan_ms = s->last_pass_ms = 0u;
    cs_log(LVP_LOG, "lvp_on", (s->pr_ok << 4) | s->q_ok);
    if (!s->pr_ok) return;   /* fail closed: unknown firmware, never register */
    void *(*get_inst)(void) = (void *(*)(void))lvp_obj_api[0];
    uint8_t *ge = (uint8_t *)get_inst();
    if (!ge) { cs_log(LVP_LOG, "lvp_ge_null", 0u); return; }
    s->gfxeng = (uint32_t)(uintptr_t)ge;
    s->on = 1u;
    __sync_synchronize();
    if (!pr_hub_register(ge, PR_HUB_SLOT_LVP, (uint32_t)(uintptr_t)&lvp_post_render_cb)) {
        s->on = 0u;
        cs_log(LVP_LOG, "lvp_reg_err", 0u);
        return;
    }
    cs_log(LVP_LOG, "lvp_reg", s->gfxeng);
}
