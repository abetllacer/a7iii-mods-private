/* xavc_si.c -> XavcSI.mod ("XAVC S-I"). Sony A7 III (ILCE-7M3 FW 4.04), SMOD v2 + RLC1 + SMNU, 0 hooks.
 *
 * Self-contained XAVC S-I preset across all 6 NTSC XAVC S rows:
 *   - Mode (+0x1c M, +0x1e N, +0x20 IDR):
 *       0 = All-I (M=1, N=1, IDR=1, default)
 *       1 = Short GOP (M=1, N=4, IDR=4)
 *   - Automatic High 4:2:2 10-bit coding (+0x25 avc, ch descriptor)
 *   - Bitrate (200-300 Mbps only):
 *       0 = 4K300M / HD200M (default: 4K 300M @ 400M NAL, HD 200M @ 200M NAL)
 *       1 = 200M (Safe)     (all 6 modes 200M @ 200M NAL)
 *       2 = 300M (All V90)  (all 6 modes 300M @ 400M NAL)
 *
 * Coordination:
 *   - Mutual exclusion with Pro422Advanced / Pro422Bitrate (when 6K is off and external 4:2:2 bytes are present).
 *   - Full bidirectional coexistence with Sixk2430.mod ("6K 24p/30p", signature 0x63957624):
 *       * If 6K is active, XavcSI leaves 6K's shared HD (24/30/60p) 4:2:2 194M bytes intact and patches GOP + 4K/120p.
 *       * If XavcSI turns OFF while 6K is active, XavcSI leaves/sets HD 24/30/60p to 6K's 4:2:2 194M so 6K OFF
 *         subsequently restores exact stock firmware.
 *       * __smod_bss[2] ownership mask: bit 0 = non-6K 4:2:2/rate (role 1), bit 1 = HD 4:2:2/rate (role 2).
 *
 * Safety: LIRO 4.04 check, G+0x3c read-only == 0, standby gate via WrapperSettingUtil::isMovieRecording,
 * classify all blocks before write, readback + rollback on error, exact stock restore on OFF.
 * Log: /tmp_bt/mods/xavc_si.log
 */
#include <stdint.h>
#include "xavc_si_table.h"

#define LOG_PATH   "/tmp_bt/mods/xavc_si.log"
#define PHYS_DELTA 0x60000000u
#define AVCAM_PHYS 0x035c6000u
#define G3C_PHYS   (0x6433ccacu - PHYS_DELTA)
#define SIXK_SIG   (0x63957624u - PHYS_DELTA)

extern uint8_t __smod_bss[] __attribute__((visibility("hidden")));
extern const uint32_t xsi_vu_api[] __attribute__((visibility("hidden")));

static const uint8_t LIRO_HDR[16] = {
    0x0a, 0x00, 0x00, 0xea, 0x4f, 0x52, 0x49, 0x4c,
    0x04, 0x00, 0x00, 0x00, 0x44, 0x60, 0x5c, 0x63
};
static const uint8_t SIXK_STOCK[4] = { 0x01, 0x4b, 0x7b, 0x44 };
static const uint8_t ISREC_FP[16] = {
    0x80, 0xb5, 0x16, 0x22, 0x00, 0xaf, 0x03, 0x23,
    0xbd, 0xe8, 0x80, 0x40, 0x71, 0xf6, 0x0d, 0xbb
};

static inline long sc3(long n, long a, long b, long c)
{
    register long r0 __asm__("r0") = a, r1 __asm__("r1") = b, r2 __asm__("r2") = c;
    register long r7 __asm__("r7") = n;
    __asm__ volatile("svc #0" : "+r"(r0) : "r"(r1), "r"(r2), "r"(r7) : "memory");
    return r0;
}

static inline long sc6(long n, long a, long b, long c, long d, long e, long f)
{
    register long r0 __asm__("r0") = a, r1 __asm__("r1") = b, r2 __asm__("r2") = c,
                  r3 __asm__("r3") = d, r4 __asm__("r4") = e, r5 __asm__("r5") = f;
    register long r7 __asm__("r7") = n;
    __asm__ volatile("svc #0" : "+r"(r0) : "r"(r1), "r"(r2), "r"(r3), "r"(r4), "r"(r5), "r"(r7) : "memory");
    return r0;
}

static int pread_all(int fd, uint32_t pa, uint8_t *buf, uint32_t n)
{
    uint32_t got = 0;
    while (got < n) {
        int r = (int)sc6(180, fd, (long)(buf + got), (long)(n - got), 0, (long)(pa + got), 0);
        if (r <= 0) return -1;
        got += (uint32_t)r;
    }
    return 0;
}

static int pwrite_all(int fd, uint32_t pa, const uint8_t *buf, uint32_t n)
{
    uint32_t put = 0;
    while (put < n) {
        int r = (int)sc6(181, fd, (long)(buf + put), (long)(n - put), 0, (long)(pa + put), 0);
        if (r <= 0) return -1;
        put += (uint32_t)r;
    }
    return 0;
}

static int mem_eq(const uint8_t *a, const uint8_t *b, uint32_t n)
{
    for (uint32_t i = 0; i < n; i++)
        if (a[i] != b[i]) return 0;
    return 1;
}

static void log_line(const char *tag, uint32_t v)
{
    char buf[48];
    int n = 0;
    while (tag[n] && n < 30) { buf[n] = tag[n]; n++; }
    buf[n++] = ' ';
    for (int s = 28; s >= 0; s -= 4) {
        unsigned d = (v >> s) & 0xfu;
        buf[n++] = (char)(d < 10u ? '0' + d : 'a' + d - 10u);
    }
    buf[n++] = '\n';
    int fd = (int)sc3(5, (long)LOG_PATH, 0x441, 0644);
    if (fd >= 0) { sc3(4, fd, (long)buf, n); sc3(6, fd, 0, 0); }
}

static int recording_now(void)
{
    const volatile uint8_t *p = (const volatile uint8_t *)(uintptr_t)(xsi_vu_api[0] & ~1u);
    for (int i = 0; i < 16; i++)
        if (p[i] != ISREC_FP[i]) { log_line("xsi_qfp_bad", (uint32_t)i); return 1; }
    uint32_t (*is_rec)(uint32_t, uint32_t) = (uint32_t (*)(uint32_t, uint32_t))xsi_vu_api[0];
    return is_rec(0u, 0u) ? 1 : 0;
}

/* rate_o: 0 = 4K300M / HD200M, 1 = 200M (Safe), 2 = 300M (All V90) */
static uint8_t rate_var_for(int b, uint8_t rate_o)
{
    int sub = (b - XSI_ROLE1_FIRST) % 5; /* 0:avc, 1:br, 2:c1, 3:c2, 4:ch */
    if (sub == 0 || sub == 4) return 1u;
    int is_4k = (b < 16); /* role1: 6..10 = 4k30, 11..15 = 4k24, 16..20 = hd120 */
    int use_300 = is_4k ? (rate_o == 0u || rate_o == 2u) : (rate_o == 2u);
    return use_300 ? 2u : 1u;
}

static uint8_t sixk_hd_var(int b)
{
    int sub = (b - XSI_ROLE2_FIRST) % 5;
    return (sub == 0 || sub == 4) ? 1u : 3u; /* 4:2:2 194M */
}

static void plan(int on, int sixk_on, const volatile uint8_t *opt, uint8_t *want, uint8_t *own_next)
{
    uint8_t gop_menu = opt[0] < XSI_N_GOP_MENU ? opt[0] : XSI_DFLT_GOP;
    uint8_t rate_o = opt[1] < XSI_N_RATE_OPTS ? opt[1] : XSI_DFLT_RATE;
    uint8_t own = opt[2];

    for (int b = 0; b < XSI_N_BLOCKS; b++) want[b] = 0u;
    if (!on) {
        if (sixk_on) {
            /* Preserve 6K's HD 24/30/60p 4:2:2 194M bytes so 6K OFF later restores exact stock. */
            for (int b = XSI_ROLE2_FIRST; b < XSI_N_BLOCKS; b++)
                want[b] = sixk_hd_var(b);
        }
        *own_next = 0u;
        return;
    }

    for (int b = 0; b < XSI_GOP_COUNT; b++) want[b] = (uint8_t)(gop_menu + 1u);
    for (int b = XSI_ROLE1_FIRST; b < XSI_ROLE2_FIRST; b++) want[b] = rate_var_for(b, rate_o);

    if (sixk_on) {
        /* 6K owns role 2 (hd60/30/24); keep 6K's 4:2:2 194M intact while setting GOP above. */
        for (int b = XSI_ROLE2_FIRST; b < XSI_N_BLOCKS; b++)
            want[b] = (own & 2u) ? rate_var_for(b, rate_o) : sixk_hd_var(b);
        *own_next = (uint8_t)(1u | (own & 2u));
    } else {
        for (int b = XSI_ROLE2_FIRST; b < XSI_N_BLOCKS; b++) want[b] = rate_var_for(b, rate_o);
        *own_next = 3u;
    }
}

static int apply(int on)
{
    volatile uint8_t *opt = __smod_bss;
    int fd = (int)sc3(5, (long)"/dev/mem", 2 /* O_RDWR */, 0);
    if (fd < 0) { log_line("xsi_open_err", (uint32_t)(-fd)); return -1; }

    uint8_t hdr[16];
    if (pread_all(fd, AVCAM_PHYS, hdr, 16) < 0 || !mem_eq(hdr, LIRO_HDR, 16)) {
        log_line("xsi_liro_bad", 0); sc3(6, fd, 0, 0); return -2;
    }
    uint8_t g3c = 0xff;
    if (pread_all(fd, G3C_PHYS, &g3c, 1) < 0) { log_line("xsi_g3c_err", 0); sc3(6, fd, 0, 0); return -3; }
    if (on && g3c != 0u) { log_line("xsi_g3c_nonzero", g3c); sc3(6, fd, 0, 0); return -4; }

    uint8_t ssig[4];
    if (pread_all(fd, SIXK_SIG, ssig, 4) < 0) { log_line("xsi_6k_err", 0); sc3(6, fd, 0, 0); return -5; }
    int sixk_on = !mem_eq(ssig, SIXK_STOCK, 4);

    uint8_t want[XSI_N_BLOCKS], cur[XSI_N_BLOCKS];
    uint8_t own = opt[2], own_next = 0u;
    plan(on, sixk_on, opt, want, &own_next);

    uint8_t buf[XSI_MAX_LEN];
    for (int b = 0; b < XSI_N_BLOCKS; b++) {
        const xsi_blk_t *k = &XSI_BLK[b];
        if (pread_all(fd, k->va - PHYS_DELTA, buf, k->len) < 0) {
            log_line("xsi_pread_err", (uint32_t)b); sc3(6, fd, 0, 0); return -5;
        }
        cur[b] = 0xff;
        for (int v = 0; v < k->nvar; v++) {
            if (mem_eq(buf, XSI_POOLB + k->off + v * k->len, k->len)) { cur[b] = (uint8_t)v; break; }
        }
        if (cur[b] == 0xff) {
            log_line(k->role ? "xsi_p422_on" : "xsi_unexpected", k->va);
            sc3(6, fd, 0, 0);
            return -8;
        }
        /* Refuse if Pro422Advanced/Bitrate already owns non-stock bytes while XavcSI doesn't own that role. */
        if (on && k->role != 0u) {
            uint8_t mask = (uint8_t)(1u << (k->role - 1u));
            if (!(own & mask) && !(k->role == 2u && sixk_on) && cur[b] != 0u) {
                log_line("xsi_p422_on", k->va);
                sc3(6, fd, 0, 0);
                return -8;
            }
        }
    }

    int written = 0, fail = -1;
    for (int b = 0; b < XSI_N_BLOCKS; b++) {
        if (cur[b] == want[b]) continue;
        const xsi_blk_t *k = &XSI_BLK[b];
        const uint8_t *w = XSI_POOLB + k->off + want[b] * k->len;
        if (pwrite_all(fd, k->va - PHYS_DELTA, w, k->len) < 0 ||
            pread_all(fd, k->va - PHYS_DELTA, buf, k->len) < 0 ||
            !mem_eq(buf, w, k->len)) {
            fail = b;
            break;
        }
        written++;
    }
    if (fail >= 0) {
        for (int b = 0; b <= fail; b++) {
            if (cur[b] == want[b]) continue;
            const xsi_blk_t *k = &XSI_BLK[b];
            pwrite_all(fd, k->va - PHYS_DELTA, XSI_POOLB + k->off + cur[b] * k->len, k->len);
        }
        log_line("xsi_write_fail", (uint32_t)fail);
        sc3(6, fd, 0, 0);
        return -7;
    }

    uint8_t g3c2 = 0xff;
    if (pread_all(fd, G3C_PHYS, &g3c2, 1) < 0 || (on && g3c2 != 0u)) {
        log_line("xsi_g3c_after", g3c2); sc3(6, fd, 0, 0); return -9;
    }
    sc3(6, fd, 0, 0);
    opt[2] = own_next;
    uint32_t meta = ((uint32_t)written << 24) | ((uint32_t)(sixk_on ? 1u : 0u) << 16) |
                    ((uint32_t)(opt[0] & 0xfu) << 8) | (opt[1] & 0xfu);
    log_line(on ? "xsi_on" : "xsi_off", meta);
    return 0;
}

__attribute__((used)) int xsi_life(int on)
{
    if (on && recording_now()) { log_line("xsi_rec_refused", 1); return -10; }
    return apply(on);
}

__attribute__((used)) void xsi_cfg(int reason)
{
    if (reason != 2) return;
    if (recording_now()) { log_line("xsi_rec_deferred", 1); return; }
    apply(1);
}
