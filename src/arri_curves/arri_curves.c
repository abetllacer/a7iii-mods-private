/* arri_curves.c - Arri Curves v2 for Sony A7 III (ILCE-7M3, FW 4.04): ARRI Classic or S-Cinetone on the
 * S-Log3 movie gamma. EXPERIMENTAL.
 *
 * Same RAM-only mechanism as the shipped Arri Curves (ivica00 / bionz-x-research "Arrivederci", A7 III
 * gamma-only build, E0868): the S-Log3 movie gamma is EC record 31, 96 u16 knots (10-bit code << 6) at
 * PA 0x03E7D90C inside av-cam's loaded image. We map that one /dev/mem page, and swap the 96 words.
 *
 * Guards (unchanged in spirit from the shipped mod, extended to a third curve):
 *   - the region is classified first; we only ever write over a table we recognise
 *     (stock, ARRI Classic, the older ARRI table, S-Cinetone). Anything else: no write, log 'x'.
 *   - every write is read back. On a mismatch the previous table is written back and read back ('r', or 'R'
 *     if even that failed).
 *   - OFF writes stock only over one of OUR tables; stock already there is 'a'.
 *   - nothing else is touched: one page mapped for the call, 192 bytes written, page unmapped.
 * No hooks, no threads, no persistent state; a battery pull returns the camera to stock.
 *
 * Submenu byte 0 (pack --submenu-bss-off 0): 0 ARRI Classic, 1 S-Cinetone.
 * Log: /tmp_bt/mods/arrivederci.log, one line per call: "<tag> 00WWPPRR"
 *   WW wanted table, PP table found before, RR result char (w written, a already, x unknown, v verify fail,
 *   r rolled back, R rollback failed, o open fail, m map fail). Table ids: 1 stock, 2 ARRI, 3 ARRI old,
 *   4 S-Cinetone, 0 unknown.
 */
#include <stdint.h>
#include "../cinema_common/cinema_sys.h"
#include "arri_curves_tables.h"

#define AC_PAGE_PA  0x03E7D000u
#define AC_OFF      0x90Cu
#define AC_N        96u
#define AC_LOG      "/tmp_bt/mods/arrivederci.log"
#define CS_NR_MUNMAP 91

enum { T_UNKNOWN = 0, T_STOCK = 1, T_ARRI = 2, T_ARRI_LEG = 3, T_SCINE = 4 };

extern uint8_t __smod_bss[] __attribute__((visibility("hidden")));
#define CFG_CURVE (__smod_bss[0])

static const uint16_t *ac_table(uint32_t id)
{
    switch (id) {
    case T_STOCK: return AC_STOCK;
    case T_ARRI: return AC_ARRI;
    case T_ARRI_LEG: return AC_ARRI_LEG;
    case T_SCINE: return AC_SCINE;
    default: return 0;
    }
}

static int ac_equal(volatile const uint16_t *r, const uint16_t *t)
{
    for (uint32_t i = 0; i < AC_N; i++)
        if (r[i] != t[i]) return 0;
    return 1;
}

static uint32_t ac_classify(volatile const uint16_t *r)
{
    for (uint32_t id = T_STOCK; id <= T_SCINE; id++)
        if (ac_equal(r, ac_table(id))) return id;
    return T_UNKNOWN;
}

static void ac_write(volatile uint16_t *r, const uint16_t *t)
{
    for (uint32_t i = 0; i < AC_N; i++) r[i] = t[i];
    __asm__ volatile("dsb sy" ::: "memory");
}

/* want: table id to end with. from_mask: bit per table id we may overwrite. */
static uint32_t ac_swap(uint32_t want, uint32_t from_mask, uint32_t *was)
{
    *was = T_UNKNOWN;
    int fd = (int)cs_sc3(CS_NR_OPEN, (long)"/dev/mem", CS_O_RDWR_SYNC, 0);
    if (fd < 0) return 'o';
    long m = cs_sc6(CS_NR_MMAP2, 0, 0x1000, 3 /* RW */, 1 /* MAP_SHARED */, fd, (long)(AC_PAGE_PA >> 12));
    if (cs_is_err(m) || !m) {
        cs_sc3(CS_NR_CLOSE, fd, 0, 0);
        return 'm';
    }
    volatile uint16_t *r = (volatile uint16_t *)((uint32_t)m + AC_OFF);
    uint32_t res;
    uint32_t cur = ac_classify(r);
    *was = cur;
    if (cur == want) {
        res = 'a';
    } else if (cur == T_UNKNOWN || !(from_mask & (1u << cur))) {
        res = 'x';
    } else {
        ac_write(r, ac_table(want));
        if (ac_equal(r, ac_table(want))) {
            res = 'w';
        } else {
            ac_write(r, ac_table(cur));
            res = ac_equal(r, ac_table(cur)) ? 'r' : 'R';
        }
    }
    cs_sc3(CS_NR_MUNMAP, m, 0x1000, 0);
    cs_sc3(CS_NR_CLOSE, fd, 0, 0);
    return res;
}

#define OURS ((1u << T_ARRI) | (1u << T_ARRI_LEG) | (1u << T_SCINE))

static uint32_t ac_wanted(void)
{
    return CFG_CURVE == 1u ? T_SCINE : T_ARRI;
}

static void ac_apply(const char *tag)
{
    uint32_t want = ac_wanted(), was;
    uint32_t res = ac_swap(want, (1u << T_STOCK) | OURS, &was);
    cs_log(AC_LOG, tag, (want << 16) | (was << 8) | res);
}

__attribute__((used)) void ac_life(int on)
{
    if (on) {
        ac_apply("ac_on");
    } else {
        uint32_t was;
        uint32_t res = ac_swap(T_STOCK, OURS, &was);
        cs_log(AC_LOG, "ac_off", ((uint32_t)T_STOCK << 16) | (was << 8) | res);
    }
}

/* Submenu value changed while ON (loader reason 2): swap to the newly chosen curve. */
__attribute__((used)) void ac_cfg(int reason)
{
    if (reason != 2) return;
    ac_apply("ac_cfg");
}
