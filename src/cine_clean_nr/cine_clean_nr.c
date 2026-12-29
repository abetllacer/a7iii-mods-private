/* cine_clean_nr.c -> CineCleanNR.mod ("Cine Clean NR"). Sony A7 III (ILCE-7M3 FW 4.04), SMOD v2 + RLC1 + SMNU.
 *
 * 100% Data-RAM GOT + LIRO Tail-RAM implementation (0 .text writes, 0 hooks, 0 threads):
 *   - Leaves Sony's live IQ .bss (0x6433f8e0 / 0x64341bf8) untouched in GOT so Sony's dynamic
 *     Standby/1080p/4K/HFR updates to CnrTap, GnrTap, YNR, and gnr_knot/cnr_knot work natively.
 *   - Stages T' (0x6470f934..0x64710468) + a 14-role x 12-knot u16 curve pool into 4 KiB of
 *     verified 0xAAAAAAAA-fill LIRO tail RAM (PA 0x04833000..0x04833FFF).
 *   - Atomically swaps the 41 NR table .got slots with readback & rollback, toggles DFENR
 *     (0x64340d14), and restores all 41 .got words + DFENR byte verbatim on OFF.
 *
 * Log: /tmp_bt/mods/cine_clean_nr.log
 */
#include <stdint.h>
#include "ccnr_table.h"

#define LOG_PATH   "/tmp_bt/mods/cine_clean_nr.log"
#define PHYS_DELTA 0x60000000u
#define AVCAM_PHYS 0x035c6000u
#define G3C_PHYS   (0x6433ccacu - PHYS_DELTA)

#define RTOS_FILL      0xAAAAAAAAu
#define FILL_SOFT_BITS 15u
#define FILL_HARD_BITS 20u
#define FILL_CHUNK_MAX 576u

typedef struct {
    uint32_t magic;
    uint32_t ver;
    uint32_t str_idx;
    uint32_t dfe_idx;
    uint8_t  saved_dfenr;
    uint8_t  pad[3];
} ccnr_hdr_t;

extern uint8_t __smod_bss[] __attribute__((visibility("hidden")));
extern const uint32_t ccnr_vu_api[] __attribute__((visibility("hidden")));

static const uint8_t LIRO_HDR[16] = {
    0x0a, 0x00, 0x00, 0xea, 0x4f, 0x52, 0x49, 0x4c,
    0x04, 0x00, 0x00, 0x00, 0x44, 0x60, 0x5c, 0x63
};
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

static int pread_all(int fd, uint32_t pa, void *out, uint32_t n)
{
    uint8_t *buf = (uint8_t *)out;
    uint32_t got = 0;
    while (got < n) {
        long r = sc6(180, fd, (long)(buf + got), (long)(n - got), 0, (long)(pa + got), 0);
        if (r <= 0) return -1;
        got += (uint32_t)r;
    }
    return 0;
}

static int pwrite_all(int fd, uint32_t pa, const void *in, uint32_t n)
{
    const uint8_t *buf = (const uint8_t *)in;
    uint32_t put = 0;
    while (put < n) {
        long r = sc6(181, fd, (long)(buf + put), (long)(n - put), 0, (long)(pa + put), 0);
        if (r <= 0) return -1;
        put += (uint32_t)r;
    }
    __asm__ volatile("dsb" ::: "memory");
    return 0;
}

static int mem_eq(const uint8_t *a, const uint8_t *b, uint32_t n)
{
    for (uint32_t i = 0; i < n; i++) if (a[i] != b[i]) return 0;
    return 1;
}

static void log_line(const char *tag, uint32_t v)
{
    char buf[48];
    int n = 0;
    while (tag[n] && n < 24) { buf[n] = tag[n]; n++; }
    buf[n++] = ' ';
    for (int sh = 28; sh >= 0; sh -= 4) {
        uint32_t d = (v >> sh) & 0xfu;
        buf[n++] = (char)(d < 10u ? '0' + d : 'a' + d - 10u);
    }
    buf[n++] = '\n';
    int fd = (int)sc3(5, (long)LOG_PATH, 0x441, 0644);
    if (fd >= 0) { sc3(4, fd, (long)buf, n); sc3(6, fd, 0, 0); }
}

static int recording_now(void)
{
    const volatile uint8_t *p = (const volatile uint8_t *)(uintptr_t)(ccnr_vu_api[0] & ~1u);
    for (int i = 0; i < 16; i++)
        if (p[i] != ISREC_FP[i]) { log_line("ccn_qfp_bad", (uint32_t)i); return 1; }
    uint32_t (*is_rec)(uint32_t, uint32_t) = (uint32_t (*)(uint32_t, uint32_t))ccnr_vu_api[0];
    return is_rec(0u, 0u) ? 1 : 0;
}

static uint32_t popcount32(uint32_t v)
{
    uint32_t n = 0u;
    while (v) { v &= v - 1u; n++; }
    return n;
}

static int region_is_free(int fd, uint32_t *first_nz, uint32_t *max_bits_out)
{
    uint32_t words[256];
    uint32_t prev_soft = 0u, max_b = 0u;
    for (uint32_t off = 0u; off < CCNR_SHM_SIZE; off += sizeof(words)) {
        if (pread_all(fd, CCNR_SHM_PA + off, words, sizeof(words)) < 0) return -1;
        uint32_t chunk_sum = 0u, chunk_n = 0u;
        for (uint32_t i = 0u; i < 256u; i++) {
            uint32_t w = words[i];
            uint32_t b = (w == 0u) ? 0u : popcount32(w ^ RTOS_FILL);
            if (b > max_b) max_b = b;
            if (b > FILL_HARD_BITS || (b > FILL_SOFT_BITS && prev_soft)) {
                *first_nz = CCNR_SHM_PA + off + i * 4u;
                *max_bits_out = b;
                return 0;
            }
            prev_soft = (b > FILL_SOFT_BITS) ? 1u : 0u;
            chunk_sum += b;
            if (++chunk_n == 64u) {
                if (chunk_sum > FILL_CHUNK_MAX) {
                    *first_nz = CCNR_SHM_PA + off + (i - 63u) * 4u;
                    *max_bits_out = chunk_sum;
                    return 0;
                }
                chunk_sum = 0u;
                chunk_n = 0u;
            }
        }
    }
    *max_bits_out = max_b;
    return 1;
}

static int build_shadow_t(int fd)
{
    uint32_t words[256];
    uint32_t n = CCNR_T_WORDS;
    uint32_t idx = 0u;
    while (idx < n) {
        uint32_t cnt = n - idx;
        if (cnt > 256u) cnt = 256u;
        if (pread_all(fd, (CCNR_T_SRC_VA - PHYS_DELTA) + idx * 4u, words, cnt * 4u) < 0) return -1;
        for (uint32_t i = 0u; i < cnt; i++) {
            uint8_t role = CCNR_T_ROLE[idx + i];
            if (role < CCNR_N_ROLES) {
                words[i] = CCNR_POOL_VA + (uint32_t)role * 24u;
            }
        }
        if (pwrite_all(fd, (CCNR_T_VA - PHYS_DELTA) + idx * 4u, words, cnt * 4u) < 0) return -1;
        idx += cnt;
    }
    return 0;
}

static int write_presets(int fd, uint32_t str_idx, uint32_t dfe_idx)
{
    uint32_t preset = str_idx * CCNR_N_DFE_MENU + dfe_idx;

    /* 1. Write 14 x 12-knot u16 ISO curves into POOL (4 active knots + 8-knot clamped tail) */
    uint16_t pool[CCNR_N_ROLES * 12u];
    for (uint32_t r = 0u; r < CCNR_N_ROLES; r++) {
        for (uint32_t k = 0u; k < CCNR_N_KNOTS; k++) {
            pool[r * 12u + k] = CCNR_ROLE_VAL[r][preset][k];
        }
        uint16_t v3 = CCNR_ROLE_VAL[r][preset][CCNR_N_KNOTS - 1u];
        for (uint32_t k = CCNR_N_KNOTS; k < 12u; k++) {
            pool[r * 12u + k] = v3;
        }
    }
    if (pwrite_all(fd, CCNR_POOL_VA - PHYS_DELTA, pool, sizeof(pool)) < 0) return -1;

    /* 2. Write DFENR override byte (0x64340d14): Smooth = 0x20, Sharp = 0x10 */
    uint8_t dfe = (dfe_idx == 0u) ? 0x20u : 0x10u;
    if (pwrite_all(fd, CCNR_DFENR_VA - PHYS_DELTA, &dfe, 1u) < 0) return -1;
    return 0;
}

static int apply(int on, int from_cfg)
{
    volatile uint8_t *bss = __smod_bss;
    int fd = (int)sc3(5, (long)"/dev/mem", 2 /* O_RDWR */, 0);
    if (fd < 0) { log_line("ccn_open_err", (uint32_t)(-fd)); return -1; }

    uint8_t hdr[16];
    if (pread_all(fd, AVCAM_PHYS, hdr, 16) < 0 || !mem_eq(hdr, LIRO_HDR, 16)) {
        log_line("ccn_liro_bad", 0); sc3(6, fd, 0, 0); return -2;
    }
    uint8_t g3c = 0xff;
    if (pread_all(fd, G3C_PHYS, &g3c, 1) < 0) { log_line("ccn_g3c_err", 0); sc3(6, fd, 0, 0); return -3; }
    if (on && g3c != 0u) { log_line("ccn_g3c_nonzero", g3c); sc3(6, fd, 0, 0); return -4; }

    uint32_t str_idx = bss[0] < CCNR_N_STR_MENU ? bss[0] : CCNR_DFLT_STR;
    uint32_t dfe_idx = bss[1] < CCNR_N_DFE_MENU ? bss[1] : CCNR_DFLT_DFE;

    /* Validate all 41 table .got words currently match exact stock or exact shadow VA */
    uint32_t cur[CCNR_N_GOT];
    int all_want = 1;
    for (uint32_t i = 0u; i < CCNR_N_GOT; i++) {
        uint32_t v = 0u;
        if (pread_all(fd, CCNR_GOT[i].got_va - PHYS_DELTA, &v, 4u) < 0) {
            log_line("ccn_pread_err", i); sc3(6, fd, 0, 0); return -5;
        }
        if (v != CCNR_GOT[i].stock_va && v != CCNR_GOT[i].shm_va) {
            log_line("ccn_unexpected", CCNR_GOT[i].got_va);
            log_line("ccn_unexp_w0", v);
            sc3(6, fd, 0, 0);
            return -6;
        }
        cur[i] = v;
        uint32_t target = on ? CCNR_GOT[i].shm_va : CCNR_GOT[i].stock_va;
        if (v != target) all_want = 0;
    }

    ccnr_hdr_t shdr;
    if (pread_all(fd, CCNR_SHM_PA + CCNR_HDR_OFF, &shdr, sizeof(shdr)) < 0) {
        log_line("ccn_shdr_err", 0); sc3(6, fd, 0, 0); return -5;
    }
    int shm_ours = (shdr.magic == CCNR_MAGIC && shdr.ver == 2u);
    uint8_t orig_dfenr = shdr.saved_dfenr;

    if (on) {
        uint8_t cur_dfe = 0u;
        if (pread_all(fd, CCNR_DFENR_VA - PHYS_DELTA, &cur_dfe, 1u) < 0) {
            log_line("ccn_dfe_rd_err", 0); sc3(6, fd, 0, 0); return -5;
        }
        uint8_t want_dfe = (dfe_idx == 0u) ? 0x20u : 0x10u;
        if (all_want && shm_ours && shdr.str_idx == str_idx && shdr.dfe_idx == dfe_idx && cur_dfe == want_dfe) {
            sc3(6, fd, 0, 0);
            log_line("ccn_on", ((str_idx & 0xfu) << 8) | (dfe_idx & 0xfu));
            return 0;
        }
        if (!shm_ours) {
            uint32_t first_nz = 0u, max_b = 0u;
            int free_ok = region_is_free(fd, &first_nz, &max_b);
            if (free_ok < 0) { log_line("ccn_fill_err", 0); sc3(6, fd, 0, 0); return -5; }
            if (!free_ok) {
                log_line("ccn_region_busy", first_nz);
                log_line("ccn_busy_bits", max_b);
                sc3(6, fd, 0, 0);
                return -25;
            }
            orig_dfenr = cur_dfe;
            log_line("ccn_fill_ok", max_b);
            uint32_t d = 0u;
            if (pread_all(fd, (CCNR_A_VA - PHYS_DELTA) + 0x1434u, &d, 4u) == 0) log_line("ccn_la1434", d);
            if (pread_all(fd, (CCNR_B_VA - PHYS_DELTA) + 0x1cu, &d, 4u) == 0) log_line("ccn_lb1c", d);
            if (pread_all(fd, 0x6435bddcu - PHYS_DELTA, &d, 4u) == 0) log_line("ccn_mstat", d);
        }
        if (!from_cfg || !shm_ours) {
            if (build_shadow_t(fd) < 0) {
                log_line("ccn_stage_err", 0); sc3(6, fd, 0, 0); return -7;
            }
        }
        if (write_presets(fd, str_idx, dfe_idx) < 0) {
            log_line("ccn_preset_err", 0); sc3(6, fd, 0, 0); return -7;
        }
        ccnr_hdr_t nhdr;
        nhdr.magic = CCNR_MAGIC;
        nhdr.ver = 2u;
        nhdr.str_idx = str_idx;
        nhdr.dfe_idx = dfe_idx;
        nhdr.saved_dfenr = orig_dfenr;
        nhdr.pad[0] = 0u;
        nhdr.pad[1] = 0u;
        nhdr.pad[2] = 0u;
        ccnr_hdr_t rhdr;
        rhdr.magic = 0u;
        if (pwrite_all(fd, CCNR_SHM_PA + CCNR_HDR_OFF, &nhdr, sizeof(nhdr)) < 0 ||
            pread_all(fd, CCNR_SHM_PA + CCNR_HDR_OFF, &rhdr, sizeof(rhdr)) < 0 ||
            rhdr.magic != CCNR_MAGIC) {
            log_line("ccn_hdr_fail", rhdr.magic); sc3(6, fd, 0, 0); return -7;
        }
    } else {
        if (shm_ours) {
            pwrite_all(fd, CCNR_DFENR_VA - PHYS_DELTA, &orig_dfenr, 1u);
        }
        if (all_want) {
            sc3(6, fd, 0, 0);
            log_line("ccn_off", 0u);
            return 0;
        }
    }

    uint32_t written = 0u;
    int fail = -1;
    for (uint32_t i = 0u; i < CCNR_N_GOT; i++) {
        uint32_t w = on ? CCNR_GOT[i].shm_va : CCNR_GOT[i].stock_va;
        if (cur[i] == w) continue;
        uint32_t rb = 0u;
        if (pwrite_all(fd, CCNR_GOT[i].got_va - PHYS_DELTA, &w, 4u) < 0 ||
            pread_all(fd, CCNR_GOT[i].got_va - PHYS_DELTA, &rb, 4u) < 0 ||
            rb != w) {
            fail = (int)i;
            break;
        }
        written++;
    }
    if (fail >= 0) {
        for (int i = 0; i <= fail; i++) {
            pwrite_all(fd, CCNR_GOT[i].got_va - PHYS_DELTA, &cur[i], 4u);
        }
        if (on && !shm_ours) {
            pwrite_all(fd, CCNR_DFENR_VA - PHYS_DELTA, &orig_dfenr, 1u);
        }
        log_line("ccn_write_fail", (uint32_t)fail);
        sc3(6, fd, 0, 0);
        return -7;
    }

    uint8_t g3c2 = 0xff;
    if (pread_all(fd, G3C_PHYS, &g3c2, 1) < 0 || (on && g3c2 != 0u)) {
        log_line("ccn_g3c_after", g3c2); sc3(6, fd, 0, 0); return -9;
    }
    sc3(6, fd, 0, 0);
    uint32_t meta = (written << 24) | ((str_idx & 0xfu) << 8) | (dfe_idx & 0xfu);
    log_line(on ? "ccn_on" : "ccn_off", meta);
    return 0;
}

__attribute__((used)) int ccnr_life(int on)
{
    if (on && recording_now()) { log_line("ccn_rec_refused", 1); return -10; }
    return apply(on, 0);
}

__attribute__((used)) void ccnr_cfg(int reason)
{
    if (reason != 2) return;
    if (recording_now()) { log_line("ccn_rec_deferred", 1); return; }
    apply(1, 1);
}
