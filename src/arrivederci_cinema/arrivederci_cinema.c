/* Arrivederci Cinema — Native 3-Stage Volatile ISP Color Mod for Sony A7 III (ILCE-7M3 FW 4.04).
 *
 * Upstream attribution:
 *   - Arrivederci Live architecture & presets: AlphaPrism-dev/prism-mods (ivica00, MIT License).
 *   - A7 III LIRO 4-channel volatile color hook ABI (zvp_color_shm.h / a7m3_color_blob.h):
 *     ZVE10-Plugin / A7 III FW 4.04 port (GPL-3.0).
 *
 * Design guarantees:
 *   1. 100% VOLATILE (RAM-only): zero writes to settings-backed matrix tables, Backup.bin, /setting,
 *      /etc/ld.so.preload, /system, or /usr. Uses post-CC_MonLV transient output substitution via
 *      LIRO SHM (PA 0x04860000) + CODE (PA 0x04864000) + EC_DIR swap (VA 0x647293A0).
 *   2. UNIFIED COLOR-ENGINE OWNERSHIP: claims /tmp_bt/mods/color_engine_owner ("ARRIVEDERCI"),
 *      verifies EC Record 31 stock bytes (PA 0x03E7D90C), stock VTable A/B pointers, stock EC_DIR[0]/EC_DIR[63],
 *      and two-tier 0xAAAAAAAA DRAM-fill guard across 0x04850000..0x04878000 (<=15b/word, <=9b/word chunk avg).
 *   3. TRANSACTIONAL PING-PONG COMMIT: writes complete inactive bank (Matrix + EC Gamma + 405-word 3D LUT),
 *      issues full memory barrier, then atomically flips active_bank + gen + mode.
 *   4. ZERO-BLINK NATIVE GPU CAROUSEL UI: chains safely onto GraphicsEngine::postRender (+0x5e1426) using
 *      GraphicsContext3DOGL::fillRect (+0x812344) on Sony's UI thread (never clears [gfxeng+0x22c] to 0,
 *      preventing the BLX-to-NULL race; zero background threads).
 *   5. SAFE RECORDING GUARD: blocks preset changes while WrapperSettingUtil::isMovieRecording() is active.
 */
#include <stdint.h>
#include "../film_sims_3d/zvp_color_shm.h"
#include "../film_sims_3d/a7m3_color_blob.h"
#include "build/arrivederci_cinema_data.h"

#define LOG_PATH    "/tmp_bt/mods/arrivederci_cinema.log"
#define OWNER_PATH  "/tmp_bt/mods/color_engine_owner"
#define OWNER_SELF  "ARRIVEDERCI"
#define OWNER_STOCK "STOCK"

#define NR_READ       3
#define NR_WRITE      4
#define NR_OPEN       5
#define NR_CLOSE      6
#define NR_MUNMAP     91
#define NR_NANOSLEEP  162
#define NR_PREAD64    180
#define NR_PWRITE64   181
#define NR_MMAP2      192

/* ILCE-7M3 FW 4.04 EventManager::push key IDs (verified in libObj.so) */
#define KEY_ENTER_PRESS 0x15010062u
#define KEY_ENTER_REL   0x15010061u
#define KEY_UP_PRESS    0x15010072u
#define KEY_UP_REL      0x15010071u
#define KEY_DOWN_PRESS  0x15010082u
#define KEY_DOWN_REL    0x15010081u
#define KEY_RIGHT_PRESS 0x15010092u
#define KEY_RIGHT_REL   0x15010091u
#define KEY_LEFT_PRESS  0x150100A2u
#define KEY_LEFT_REL    0x150100A1u
#define KEY_MENU_PRESS  0x15010112u
#define KEY_MENU_POST   0x15010102u
#define KEY_REC_PRESS   0x150100C2u
#define KEY_S1_PRESS    0x15010012u
#define KEY_PLAY_PRESS  0x15010142u

/* Verified A7 III FW 4.04 RTOS PAs & signatures */
#define EC_REC31_PA       0x03E7D90Cu
#define EC_DIR0_STOCK_VA  0x63E7F708u
#define EC_DIR63_STOCK_VA 0x63E7D90Cu
#define VT_A0_STOCK_VA    0x63B0D455u
#define VT_B2_STOCK_VA    0x63D9A34Fu
#define RTOS_FILL         0xAAAAAAAAu
#define FILL_HARD_BITS    15u
#define FILL_CHUNK_MAX    576u  /* <= 9.0 bits/word avg across 64-word chunk */
#define KIT_GUARD         0x00010000u

/* GPU postRender offsets (verified libObj.so +0x5e1426) */
#define GFXENG_POST_CB_OFF  0x22Cu
#define GFXENG_POST_EN_OFF  0x231u
#define GFXENG_IN_SCENE_OFF 0x404u

/* viewUnified2.so WrapperSettingUtil::isMovieRecording (+0x2eddb3 Thumb) */
#define VIEW_IS_REC_OFF 0x2EDDB2u

#define AC_MAGIC 0x4143494Eu /* "ACIN" */

/* Error codes (fail-closed) */
#define AC_OK             0u
#define AC_ERR_MEM_OPEN   1u
#define AC_ERR_OWNER_BUSY 2u
#define AC_ERR_EC31_MOD   3u
#define AC_ERR_VT_FOREIGN 4u
#define AC_ERR_ECDIR_SIG  5u
#define AC_ERR_RAM_BUSY   25u
#define AC_ERR_BLOB_HDR   26u
#define AC_ERR_REC_ACTIVE 29u

extern uint32_t ac_obj_api[7] __attribute__((visibility("hidden")));
extern uint8_t __smod_bss[] __attribute__((visibility("hidden")));

typedef struct {
    int16_t x, y, w, h;
} ac_rect16_t;

typedef struct {
    uint8_t r, g, b, a;
} ac_color_t;

struct ac_state {
    uint32_t magic;
    uint32_t active;        /* 1 = mod ON (kit installed & active) */
    uint32_t armed;         /* 1 = carousel dock visible & capturing Left/Right/Enter */
    uint32_t preset_idx;    /* 0..AC_NUM_PRESETS-1 */
    uint32_t last_err;      /* 0 or AC_ERR_* */
    uint32_t skip_first_menu;
    uint32_t pr_ok;
    uint32_t pr_in_chain;
    uint32_t prev_pr_cb;
    uint32_t gfxeng;
    uint32_t view_base;
    uint32_t kit_ready;
    uint32_t active_bank;
    uint32_t gen;
    uint32_t orig_vt_a[8];
    uint32_t orig_vt_b[23];
    uint32_t orig_ec_dir[ZVP_COLOR_EC_DIR_CNT];
};

#define S ((volatile struct ac_state *)__smod_bss)

/* Raw Linux ARM EABI syscalls */
static inline long sc3(long n, long a, long b, long c) {
    register long r0 __asm__("r0") = a, r1 __asm__("r1") = b, r2 __asm__("r2") = c;
    register long r7 __asm__("r7") = n;
    __asm__ volatile("svc #0" : "+r"(r0) : "r"(r1), "r"(r2), "r"(r7) : "memory");
    return r0;
}

static inline long sc6(long n, long a, long b, long c, long d, long e, long f) {
    register long r0 __asm__("r0") = a, r1 __asm__("r1") = b, r2 __asm__("r2") = c;
    register long r3 __asm__("r3") = d, r4 __asm__("r4") = e, r5 __asm__("r5") = f;
    register long r7 __asm__("r7") = n;
    __asm__ volatile("svc #0" : "+r"(r0)
                     : "r"(r1), "r"(r2), "r"(r3), "r"(r4), "r"(r5), "r"(r7) : "memory");
    return r0;
}

static void log_line(const char *tag, uint32_t v) {
    char buf[52];
    int n = 0;
    while (tag[n] && n < 34) { buf[n] = tag[n]; n++; }
    buf[n++] = ' ';
    for (int s = 28; s >= 0; s -= 4) {
        unsigned d = (v >> s) & 0xfu;
        buf[n++] = (char)(d < 10u ? '0' + d : 'a' + d - 10u);
    }
    buf[n++] = '\n';
    int fd = (int)sc3(NR_OPEN, (long)LOG_PATH, 0x441, 0644);
    if (fd >= 0) { sc3(NR_WRITE, fd, (long)buf, n); sc3(NR_CLOSE, fd, 0, 0); }
}

static void sleep_ms(uint32_t ms) {
    struct { long sec; long nsec; } ts;
    ts.sec = (long)(ms / 1000u);
    ts.nsec = (long)((ms % 1000u) * 1000000u);
    sc3(NR_NANOSLEEP, (long)&ts, 0, 0);
}

static int str_eq_n(const char *a, const char *b, int n) {
    for (int i = 0; i < n; i++) if (a[i] != b[i]) return 0;
    return 1;
}

static int mem_eq(const uint8_t *a, const uint8_t *b, uint32_t n) {
    for (uint32_t i = 0u; i < n; i++) if (a[i] != b[i]) return 0;
    return 1;
}

static int pread_mem(int fd, uint32_t phys, void *buf, uint32_t n) {
    uint8_t *dst = (uint8_t *)buf;
    uint32_t got = 0u;
    while (got < n) {
        long r = sc6(NR_PREAD64, fd, (long)(dst + got), (long)(n - got), 0, (long)(phys + got), 0);
        if (r <= 0) return -1;
        got += (uint32_t)r;
    }
    return 0;
}

static int pwrite_mem(int fd, uint32_t phys, const void *buf, uint32_t n) {
    const uint8_t *src = (const uint8_t *)buf;
    uint32_t put = 0u;
    while (put < n) {
        long r = sc6(NR_PWRITE64, fd, (long)(src + put), (long)(n - put), 0, (long)(phys + put), 0);
        if (r <= 0) return -1;
        put += (uint32_t)r;
    }
    return 0;
}

/* -------------------------------------------------------------------------
 * Unified Color-Engine Ownership (/tmp_bt/mods/color_engine_owner)
 * ------------------------------------------------------------------------- */
static int owner_claim(void) {
    int fd = (int)sc3(NR_OPEN, (long)OWNER_PATH, 0 /* O_RDONLY */, 0);
    if (fd >= 0) {
        char buf[24];
        long r = sc3(NR_READ, fd, (long)buf, (long)(sizeof(buf) - 1));
        sc3(NR_CLOSE, fd, 0, 0);
        if (r > 0) {
            buf[r] = '\0';
            if (!str_eq_n(buf, OWNER_STOCK, 5) && !str_eq_n(buf, OWNER_SELF, 11))
                return 0; /* Another color engine owns ISP */
        }
    }
    fd = (int)sc3(NR_OPEN, (long)OWNER_PATH, 0x241 /* O_WRONLY|O_CREAT|O_TRUNC */, 0644);
    if (fd >= 0) {
        sc3(NR_WRITE, fd, (long)OWNER_SELF, 11);
        sc3(NR_CLOSE, fd, 0, 0);
    }
    return 1;
}

static void owner_release(void) {
    int fd = (int)sc3(NR_OPEN, (long)OWNER_PATH, 0x241, 0644);
    if (fd >= 0) {
        sc3(NR_WRITE, fd, (long)OWNER_STOCK, 5);
        sc3(NR_CLOSE, fd, 0, 0);
    }
}

/* -------------------------------------------------------------------------
 * Two-Tier DRAM Boot-Fill Guard (never weakened: <=15b word, <=9b/word avg)
 * ------------------------------------------------------------------------- */
static uint32_t popcount32(uint32_t v) {
    uint32_t n = 0u;
    while (v) { v &= v - 1u; n++; }
    return n;
}

static uint32_t fill_bits(uint32_t w) {
    return (w == 0u) ? 0u : popcount32(w ^ RTOS_FILL);
}

static int region_is_free(int mfd, uint32_t *fail_pa) {
    uint32_t buf[64];
    uint32_t start = ZVP_COLOR_SHM_PA - KIT_GUARD;
    uint32_t end = ZVP_COLOR_CODE_PA + ZVP_COLOR_CODE_SIZE + KIT_GUARD;
    for (uint32_t pa = start; pa < end; pa += sizeof(buf)) {
        if (pread_mem(mfd, pa, buf, sizeof(buf)) != 0) {
            if (fail_pa) *fail_pa = pa;
            return 0;
        }
        uint32_t sum = 0u;
        for (uint32_t i = 0u; i < 64u; i++) {
            uint32_t b = fill_bits(buf[i]);
            if (b > FILL_HARD_BITS) {
                if (fail_pa) *fail_pa = pa + i * 4u;
                return 0;
            }
            sum += b;
        }
        if (sum > FILL_CHUNK_MAX) {
            if (fail_pa) *fail_pa = pa;
            return 0;
        }
    }
    return 1;
}

/* -------------------------------------------------------------------------
 * Recording State Check (viewUnified2.so WrapperSettingUtil::isMovieRecording)
 * ------------------------------------------------------------------------- */
static int hex_val(char c) {
    if (c >= '0' && c <= '9') return c - '0';
    if (c >= 'a' && c <= 'f') return c - 'a' + 10;
    if (c >= 'A' && c <= 'F') return c - 'A' + 10;
    return -1;
}

static int ends_with(const char *s, uint32_t len, const char *suf) {
    uint32_t sl = 0u;
    while (suf[sl]) sl++;
    if (len < sl) return 0;
    for (uint32_t i = 0u; i < sl; i++) if (s[len - sl + i] != suf[i]) return 0;
    return 1;
}

static uint32_t find_lib_base(const char *suffix) {
    int fd = (int)sc3(NR_OPEN, (long)"/proc/self/maps", 0, 0);
    if (fd < 0) return 0u;
    char buf[1024], line[256];
    uint32_t ll = 0u, found = 0u;
    for (;;) {
        long r = sc3(NR_READ, fd, (long)buf, (long)sizeof(buf));
        if (r <= 0) break;
        for (long i = 0; i < r; i++) {
            char c = buf[i];
            if (c == '\n') {
                uint32_t start = 0u, p = 0u;
                int d;
                while (p < ll && (d = hex_val(line[p])) >= 0) { start = (start << 4) | (uint32_t)d; p++; }
                if (p < ll && line[p] == '-') {
                    while (p < ll && line[p] != ' ') p++;
                    while (p < ll && line[p] == ' ') p++;
                    int is_rx = (p + 4 <= ll && line[p] == 'r' && line[p + 2] == 'x');
                    while (p < ll && line[p] != ' ') p++;
                    while (p < ll && line[p] == ' ') p++;
                    uint32_t foff = 0u;
                    while (p < ll && (d = hex_val(line[p])) >= 0) { foff = (foff << 4) | (uint32_t)d; p++; }
                    if (is_rx && foff == 0u && ends_with(line, ll, suffix)) { found = start; break; }
                }
                ll = 0u;
            } else if (ll + 1u < sizeof(line)) {
                line[ll++] = c;
            }
        }
        if (found) break;
    }
    sc3(NR_CLOSE, fd, 0, 0);
    return found;
}

static int is_movie_recording(volatile struct ac_state *s) {
    if (!s->view_base) s->view_base = find_lib_base("/viewUnified2.so");
    if (!s->view_base) return 0;
    const volatile uint8_t *sig = (const volatile uint8_t *)(uintptr_t)(s->view_base + VIEW_IS_REC_OFF);
    /* Verified FW 4.04 prologue: 80 b5 16 22 */
    if (sig[0] != 0x80u || sig[1] != 0xb5u || sig[2] != 0x16u || sig[3] != 0x22u) return 0;
    int (*fn)(void) = (int (*)(void))(uintptr_t)(s->view_base + VIEW_IS_REC_OFF + 1u);
    return fn() != 0;
}

/* -------------------------------------------------------------------------
 * 3-Stage Volatile LIRO Kit Install, Transactional Commit, and Clean Teardown
 * ------------------------------------------------------------------------- */
static void fill_bank_from_preset(zvp_color_bank_t *b, uint32_t idx, uint32_t gen) {
    static const uint16_t SLOG3_EXPS[9] = { 3u, 3u, 4u, 4u, 3u, 3u, 3u, 4u, 3u };
    const ac_preset_t *p = &AC_PRESETS[idx];
    uint8_t *z = (uint8_t *)b;
    for (uint32_t i = 0u; i < sizeof(*b); i++) z[i] = 0u;

    b->generation = gen;
    if (p->is_stock) {
        b->ch_mask = 0u;
        b->flags = 0u;
        return;
    }
    b->ch_mask = ZVP_COLOR_CH_MATRIX | ZVP_COLOR_CH_GAMMA96 | ZVP_COLOR_CH_LUT3D;
    b->flags = ZVP_COLOR_FLAG_FORCE_LUT_WRITE; /* Direct non-persistent replace on coord_out+0x50 & aux+0xAE */
    b->lut_blend_y = 0x20u;
    b->lut_blend_c = 0x20u;
    b->lut_mode_flag = 1u;

    for (uint32_t i = 0u; i < 9u; i++) {
        b->live_mat3x3[i] = p->mat_q10[i];
        b->photo_mat3x3[i] = p->mat_q10[i];
    }

    /* Exact A7 III FW 4.04 S-Log3 109 x uint16_t EC Gamma records (sub0 & sub1) */
    for (uint32_t i = 0u; i < 96u; i++) {
        b->ec_rec_sub0.y[i] = p->gamma_y[i];
        b->ec_rec_sub1.y[i] = p->gamma_y[i];
    }
    for (uint32_t i = 0u; i < 9u; i++) {
        b->ec_rec_sub0.exps[i] = SLOG3_EXPS[i];
        b->ec_rec_sub1.exps[i] = SLOG3_EXPS[i];
    }
    b->ec_rec_sub0.bit_depth = 7u;  b->ec_rec_sub1.bit_depth = 7u;
    b->ec_rec_sub0.flag0     = 31u; b->ec_rec_sub1.flag0     = 31u; /* gamma_id = 31 (S-Log3) */
    b->ec_rec_sub0.flag1     = 1u;  b->ec_rec_sub1.flag1     = 0u;
    b->ec_rec_sub0.flag2     = 1u;  b->ec_rec_sub1.flag2     = 1u;

    for (uint32_t i = 0u; i < 405u; i++) b->lut3d_hw[i] = p->lut3d_hw[i];
}

static uint32_t kit_install(volatile struct ac_state *s) {
    static const uint8_t EC31_STOCK_16[16] = {
        0x00, 0x15, 0x00, 0x21, 0xc0, 0x29, 0x40, 0x30,
        0xc0, 0x35, 0x40, 0x3a, 0x40, 0x3e, 0x80, 0x41
    };
    if (!owner_claim()) {
        log_line("ac_owner_busy", 0u);
        return AC_ERR_OWNER_BUSY;
    }
    int mfd = (int)sc3(NR_OPEN, (long)"/dev/mem", 2 /* O_RDWR */, 0);
    if (mfd < 0) {
        owner_release();
        log_line("ac_mem_err", (uint32_t)(-mfd));
        return AC_ERR_MEM_OPEN;
    }

    /* 1. Verify EC Record 31 is stock (ensures legacy ArriCurves.mod is not mutating it) */
    uint8_t ec31_cur[16];
    if (pread_mem(mfd, EC_REC31_PA, ec31_cur, 16u) != 0 || !mem_eq(ec31_cur, EC31_STOCK_16, 16u)) {
        sc3(NR_CLOSE, mfd, 0, 0);
        owner_release();
        log_line("ac_ec31_mod", 0u);
        return AC_ERR_EC31_MOD;
    }

    /* 2. Verify stock VTable A/B & EC_DIR[0]/EC_DIR[63] */
    uint32_t vt_a[8], vt_b[23], ec_dir[ZVP_COLOR_EC_DIR_CNT];
    if (pread_mem(mfd, ZVP_COLOR_VMA_TO_PA(ZVP_COLOR_CC_VTABLE_A_VA), vt_a, sizeof(vt_a)) != 0 ||
        pread_mem(mfd, ZVP_COLOR_VMA_TO_PA(ZVP_COLOR_CC_VTABLE_B_VA), vt_b, sizeof(vt_b)) != 0 ||
        pread_mem(mfd, ZVP_COLOR_VMA_TO_PA(ZVP_COLOR_EC_DIR_VA), ec_dir, sizeof(ec_dir)) != 0) {
        sc3(NR_CLOSE, mfd, 0, 0);
        owner_release();
        return AC_ERR_VT_FOREIGN;
    }
    if (vt_a[0] != VT_A0_STOCK_VA || vt_b[2] != VT_B2_STOCK_VA) {
        sc3(NR_CLOSE, mfd, 0, 0);
        owner_release();
        log_line("ac_vt_foreign", vt_b[2]);
        return AC_ERR_VT_FOREIGN;
    }
    if (ec_dir[0] != EC_DIR0_STOCK_VA || ec_dir[63] != EC_DIR63_STOCK_VA) {
        sc3(NR_CLOSE, mfd, 0, 0);
        owner_release();
        log_line("ac_ecdir_sig", ec_dir[63]);
        return AC_ERR_ECDIR_SIG;
    }

    /* 3. Verify 0x04850000..0x04878000 is unused boot-fill DRAM */
    uint32_t fail_pa = 0u;
    if (!region_is_free(mfd, &fail_pa)) {
        sc3(NR_CLOSE, mfd, 0, 0);
        owner_release();
        log_line("ac_ram_busy", fail_pa);
        return AC_ERR_RAM_BUSY;
    }

    /* 4. Validate embedded A7M3_COLOR_BLOB LIRO hook header */
    const zvp_color_header_t *hdr = (const zvp_color_header_t *)A7M3_COLOR_BLOB;
    if (hdr->hdr_magic != ZVP_COLOR_HDR_MAGIC || hdr->proto_ver != ZVP_COLOR_PROTO_VER) {
        sc3(NR_CLOSE, mfd, 0, 0);
        owner_release();
        log_line("ac_blob_bad", hdr->hdr_magic);
        return AC_ERR_BLOB_HDR;
    }

    /* 5. Save originals, zero SHM, populate header + orig vtables + orig_ec_dir, write LIRO code */
    for (uint32_t i = 0u; i < 8u; i++) s->orig_vt_a[i] = vt_a[i];
    for (uint32_t i = 0u; i < 23u; i++) s->orig_vt_b[i] = vt_b[i];
    for (uint32_t i = 0u; i < ZVP_COLOR_EC_DIR_CNT; i++) s->orig_ec_dir[i] = ec_dir[i];

    uint8_t zero[256];
    for (uint32_t i = 0u; i < sizeof(zero); i++) zero[i] = 0u;
    for (uint32_t off = 0u; off < ZVP_COLOR_SHM_SIZE; off += sizeof(zero))
        pwrite_mem(mfd, ZVP_COLOR_SHM_PA + off, zero, sizeof(zero));

    /* Write LIRO thunk code to PA 0x04864000 */
    pwrite_mem(mfd, ZVP_COLOR_CODE_PA, A7M3_COLOR_BLOB, (uint32_t)sizeof(A7M3_COLOR_BLOB));

    /* Populate zvp_color_shm_t in PA 0x04860000 (initially BYPASS mode) */
    uint32_t init_hdr[5] = {
        ZVP_COLOR_MAGIC, ZVP_COLOR_PROTO_VER, ZVP_COLOR_MODE_BYPASS, 0u, 1u
    };
    static const uint8_t CAP_SLOTS[7] = { 0, 1, 2, 3, 5, 6, 7 };
    static const uint8_t LIVE_SLOTS[11] = { 2, 3, 4, 6, 8, 10, 11, 16, 17, 22, 1 };
    uint32_t orig_cap[7], orig_live[11];
    for (uint32_t i = 0u; i < 7u; i++) orig_cap[i] = vt_a[CAP_SLOTS[i]];
    for (uint32_t i = 0u; i < 11u; i++) orig_live[i] = vt_b[LIVE_SLOTS[i]];

    pwrite_mem(mfd, ZVP_COLOR_SHM_PA + (uint32_t)__builtin_offsetof(zvp_color_shm_t, orig_cap_fn), orig_cap, sizeof(orig_cap));
    pwrite_mem(mfd, ZVP_COLOR_SHM_PA + (uint32_t)__builtin_offsetof(zvp_color_shm_t, orig_live_fn), orig_live, sizeof(orig_live));
    pwrite_mem(mfd, ZVP_COLOR_SHM_PA + (uint32_t)__builtin_offsetof(zvp_color_shm_t, orig_ec_dir), ec_dir, sizeof(ec_dir));
    pwrite_mem(mfd, ZVP_COLOR_SHM_PA, init_hdr, sizeof(init_hdr));

    /* Patch VTable A & VTable B atomically to LIRO thunks */
    uint32_t new_a[8], new_b[23];
    for (uint32_t i = 0u; i < 8u; i++) new_a[i] = vt_a[i];
    for (uint32_t i = 0u; i < 23u; i++) new_b[i] = vt_b[i];
    for (uint32_t i = 0u; i < 7u; i++) new_a[CAP_SLOTS[i]] = hdr->cap_thunks[i];
    static const struct { uint8_t slot; uint8_t thunk; } B_MAP[17] = {
        {1,10}, {2,0}, {3,1}, {4,2}, {5,2}, {6,3}, {7,2}, {8,4}, {9,4},
        {10,5}, {11,6}, {16,7}, {17,8}, {18,5}, {19,1}, {21,2}, {22,9}
    };
    for (uint32_t i = 0u; i < 17u; i++) new_b[B_MAP[i].slot] = hdr->live_thunks[B_MAP[i].thunk];

    pwrite_mem(mfd, ZVP_COLOR_VMA_TO_PA(ZVP_COLOR_CC_VTABLE_A_VA), new_a, sizeof(new_a));
    pwrite_mem(mfd, ZVP_COLOR_VMA_TO_PA(ZVP_COLOR_CC_VTABLE_B_VA), new_b, sizeof(new_b));

    sc3(NR_CLOSE, mfd, 0, 0);
    s->kit_ready = 1u;
    s->active_bank = 0u;
    s->gen = 1u;
    log_line("ac_kit_ok", hdr->live_thunks[0]);
    return AC_OK;
}

static uint32_t kit_commit_preset(volatile struct ac_state *s, uint32_t idx) {
    if (!s->kit_ready || idx >= AC_NUM_PRESETS) return AC_ERR_BLOB_HDR;
    if (is_movie_recording(s)) {
        log_line("ac_rec_blk", idx);
        return AC_ERR_REC_ACTIVE;
    }
    int mfd = (int)sc3(NR_OPEN, (long)"/dev/mem", 2, 0);
    if (mfd < 0) return AC_ERR_MEM_OPEN;

    uint32_t next_bank = s->active_bank ^ 1u;
    uint32_t new_gen = s->gen + 1u;
    zvp_color_bank_t bank;
    fill_bank_from_preset(&bank, idx, new_gen);

    /* 1. Write complete inactive bank BEFORE publishing active_bank/gen/mode */
    uint32_t bank_off = (uint32_t)__builtin_offsetof(zvp_color_shm_t, banks) + next_bank * (uint32_t)sizeof(zvp_color_bank_t);
    pwrite_mem(mfd, ZVP_COLOR_SHM_PA + bank_off, &bank, sizeof(bank));
    __sync_synchronize();

    /* 2. Publish active_bank, gen++, mode atomically */
    uint32_t mode = AC_PRESETS[idx].is_stock ? ZVP_COLOR_MODE_BYPASS : ZVP_COLOR_MODE_ACTIVE;
    uint32_t pub[3] = { mode, next_bank, new_gen };
    pwrite_mem(mfd, ZVP_COLOR_SHM_PA + (uint32_t)__builtin_offsetof(zvp_color_shm_t, mode), pub, sizeof(pub));
    sc3(NR_CLOSE, mfd, 0, 0);

    s->active_bank = next_bank;
    s->gen = new_gen;
    s->preset_idx = idx;
    log_line("ac_commit", (idx << 16) | (mode & 0xffffu));
    return AC_OK;
}

static void kit_uninstall(volatile struct ac_state *s) {
    if (!s->kit_ready) {
        owner_release();
        return;
    }
    int mfd = (int)sc3(NR_OPEN, (long)"/dev/mem", 2, 0);
    if (mfd >= 0) {
        /* 1. Switch SHM to BYPASS so LIRO thunk restores stock coord_out + EC_DIR for 3 frames */
        uint32_t mode = ZVP_COLOR_MODE_BYPASS;
        pwrite_mem(mfd, ZVP_COLOR_SHM_PA + (uint32_t)__builtin_offsetof(zvp_color_shm_t, mode), &mode, sizeof(mode));
        sleep_ms(120u);

        /* 2. Restore exact stock VTable A, VTable B, and EC_DIR[0..71] */
        uint32_t vt_a[8], vt_b[23], ec_dir[ZVP_COLOR_EC_DIR_CNT];
        for (uint32_t i = 0u; i < 8u; i++) vt_a[i] = s->orig_vt_a[i];
        for (uint32_t i = 0u; i < 23u; i++) vt_b[i] = s->orig_vt_b[i];
        for (uint32_t i = 0u; i < ZVP_COLOR_EC_DIR_CNT; i++) ec_dir[i] = s->orig_ec_dir[i];
        pwrite_mem(mfd, ZVP_COLOR_VMA_TO_PA(ZVP_COLOR_CC_VTABLE_A_VA), vt_a, sizeof(vt_a));
        pwrite_mem(mfd, ZVP_COLOR_VMA_TO_PA(ZVP_COLOR_CC_VTABLE_B_VA), vt_b, sizeof(vt_b));
        pwrite_mem(mfd, ZVP_COLOR_VMA_TO_PA(ZVP_COLOR_EC_DIR_VA), ec_dir, sizeof(ec_dir));
        sleep_ms(60u);

        /* 3. Clean 32 KiB RAM zero-wipe (SHM + CODE) */
        uint8_t zero[256];
        for (uint32_t i = 0u; i < sizeof(zero); i++) zero[i] = 0u;
        for (uint32_t off = 0u; off < ZVP_COLOR_SHM_SIZE + ZVP_COLOR_CODE_SIZE; off += sizeof(zero))
            pwrite_mem(mfd, ZVP_COLOR_SHM_PA + off, zero, sizeof(zero));
        sc3(NR_CLOSE, mfd, 0, 0);
    }
    s->kit_ready = 0u;
    owner_release();
    log_line("ac_kit_off", 0u);
}

/* -------------------------------------------------------------------------
 * Minimal 5x7 Bitmap Font + Zero-Blink GPU Bottom Carousel Dock (postRender)
 * ------------------------------------------------------------------------- */
static const uint8_t FONT5X7[38][5] = {
    {0x3E,0x51,0x49,0x45,0x3E}, /* 0 */ {0x00,0x42,0x7F,0x40,0x00}, /* 1 */
    {0x42,0x61,0x51,0x49,0x46}, /* 2 */ {0x21,0x41,0x45,0x4B,0x31}, /* 3 */
    {0x18,0x14,0x12,0x7F,0x10}, /* 4 */ {0x27,0x45,0x45,0x45,0x39}, /* 5 */
    {0x3C,0x4A,0x49,0x49,0x30}, /* 6 */ {0x01,0x71,0x09,0x05,0x03}, /* 7 */
    {0x36,0x49,0x49,0x49,0x36}, /* 8 */ {0x06,0x49,0x49,0x29,0x1E}, /* 9 */
    {0x7E,0x11,0x11,0x11,0x7E}, /* A */ {0x7F,0x49,0x49,0x49,0x36}, /* B */
    {0x3E,0x41,0x41,0x41,0x22}, /* C */ {0x7F,0x41,0x41,0x22,0x1C}, /* D */
    {0x7F,0x49,0x49,0x49,0x41}, /* E */ {0x7F,0x09,0x09,0x09,0x01}, /* F */
    {0x3E,0x41,0x49,0x49,0x7A}, /* G */ {0x7F,0x08,0x08,0x08,0x7F}, /* H */
    {0x00,0x41,0x7F,0x41,0x00}, /* I */ {0x20,0x40,0x41,0x3F,0x01}, /* J */
    {0x7F,0x08,0x14,0x22,0x41}, /* K */ {0x7F,0x40,0x40,0x40,0x40}, /* L */
    {0x7F,0x02,0x0C,0x02,0x7F}, /* M */ {0x7F,0x04,0x08,0x10,0x7F}, /* N */
    {0x3E,0x41,0x41,0x41,0x3E}, /* O */ {0x7F,0x09,0x09,0x09,0x06}, /* P */
    {0x3E,0x41,0x51,0x21,0x5E}, /* Q */ {0x7F,0x09,0x19,0x29,0x46}, /* R */
    {0x46,0x49,0x49,0x49,0x31}, /* S */ {0x01,0x01,0x7F,0x01,0x01}, /* T */
    {0x3F,0x40,0x40,0x40,0x3F}, /* U */ {0x1F,0x20,0x40,0x20,0x1F}, /* V */
    {0x3F,0x40,0x38,0x40,0x3F}, /* W */ {0x63,0x14,0x08,0x14,0x63}, /* X */
    {0x07,0x08,0x70,0x08,0x07}, /* Y */ {0x61,0x51,0x49,0x45,0x43}, /* Z */
    {0x08,0x08,0x08,0x08,0x08}, /* - */ {0x00,0x00,0x00,0x00,0x00}, /* space */
};

static int glyph_idx(char c) {
    if (c >= '0' && c <= '9') return c - '0';
    if (c >= 'A' && c <= 'Z') return 10 + (c - 'A');
    if (c >= 'a' && c <= 'z') return 10 + (c - 'a');
    if (c == '-') return 36;
    return 37;
}

static void gpu_rect(void *canvas, int16_t x, int16_t y, int16_t w, int16_t h, const ac_color_t *col) {
    void (*fill_rect)(void *, const ac_color_t *, const ac_rect16_t *) =
        (void (*)(void *, const ac_color_t *, const ac_rect16_t *))ac_obj_api[6];
    ac_rect16_t rc = { x, y, w, h };
    fill_rect(canvas, col, &rc);
}

static void gpu_text(void *canvas, int16_t x, int16_t y, const char *txt, int16_t scale, const ac_color_t *col) {
    for (int i = 0; txt[i] && i < 32; i++) {
        const uint8_t *g = FONT5X7[glyph_idx(txt[i])];
        for (int cx = 0; cx < 5; cx++) {
            uint8_t colbits = g[cx];
            for (int cy = 0; cy < 7; cy++) {
                if ((colbits >> cy) & 1u)
                    gpu_rect(canvas, (int16_t)(x + cx * scale), (int16_t)(y + cy * scale), scale, scale, col);
            }
        }
        x = (int16_t)(x + 6 * scale);
    }
}

static int pr_fingerprint_ok(void) {
    static const uint8_t PR_SIG[16] = {
        0x90, 0xf8, 0x31, 0x32, 0xb0, 0xb5, 0x05, 0x46,
        0x00, 0xaf, 0x9b, 0xb1, 0xd0, 0xf8, 0x2c, 0x32
    };
    const uint8_t *p = (const uint8_t *)(uintptr_t)(ac_obj_api[1] & ~1u);
    return mem_eq(p, PR_SIG, 16u);
}

static void ac_post_render_cb(void) {
    volatile struct ac_state *s = S;
    if (s->prev_pr_cb) {
        void (*prev)(void) = (void (*)(void))(uintptr_t)s->prev_pr_cb;
        prev();
    }
    if (!s->armed || !s->pr_ok) return;

    void *(*get_canvas)(void) = (void *(*)(void))ac_obj_api[2];
    void (*set_scissor)(int16_t, int16_t, uint16_t, uint16_t) =
        (void (*)(int16_t, int16_t, uint16_t, uint16_t))ac_obj_api[3];
    void (*begin_scene)(const void *) = (void (*)(const void *))ac_obj_api[4];
    void (*end_scene)(void) = (void (*)(void))ac_obj_api[5];

    void *canvas = get_canvas();
    if (!canvas) return;
    int in_scene = (*((const volatile uint8_t *)canvas + GFXENG_IN_SCENE_OFF) & 1u) != 0u;
    if (!in_scene) begin_scene(0);
    set_scissor(0, 0, 640, 480);

    /* Bottom cinema carousel dock (y = 382..474, x = 20..620) */
    static const ac_color_t bg     = { 14, 16, 22, 224 };
    static const ac_color_t border = { 215, 165, 70, 255 };
    static const ac_color_t dim    = { 150, 155, 168, 255 };
    static const ac_color_t white  = { 248, 248, 252, 255 };
    static const ac_color_t card   = { 34, 38, 50, 240 };
    static const ac_color_t err_c  = { 240, 72, 72, 255 };

    gpu_rect(canvas, 20, 382, 600, 92, &bg);
    gpu_rect(canvas, 20, 382, 600, 2, &border);
    gpu_text(canvas, 34, 390, "ARRIVEDERCI CINEMA  3-STAGE ISP", 1, &border);

    uint32_t cur = s->preset_idx < AC_NUM_PRESETS ? s->preset_idx : 0u;
    uint32_t prev_i = (cur + AC_NUM_PRESETS - 1u) % AC_NUM_PRESETS;
    uint32_t next_i = (cur + 1u) % AC_NUM_PRESETS;

    /* Prev / Active / Next cards */
    gpu_text(canvas, 34, 418, AC_PRESETS[prev_i].name, 1, &dim);
    gpu_rect(canvas, 200, 404, 240, 42, &card);
    gpu_rect(canvas, 200, 404, 240, 2, &border);
    uint32_t sw = AC_PRESETS[cur].swatch_abgr;
    ac_color_t dot = { (uint8_t)(sw & 0xffu), (uint8_t)((sw >> 8) & 0xffu), (uint8_t)((sw >> 16) & 0xffu), 255 };
    gpu_rect(canvas, 210, 418, 12, 12, &dot);
    gpu_text(canvas, 230, 416, AC_PRESETS[cur].name, 2, &white);
    gpu_text(canvas, 456, 418, AC_PRESETS[next_i].name, 1, &dim);

    /* 8 preset progress dots */
    for (uint32_t i = 0u; i < AC_NUM_PRESETS; i++) {
        int16_t dx = (int16_t)(256 + (int16_t)i * 16);
        gpu_rect(canvas, dx, 456, (i == cur) ? 10 : 6, 6, (i == cur) ? &border : &dim);
    }

    if (s->last_err) gpu_text(canvas, 460, 390, "ERR", 1, &err_c);
    if (!in_scene) end_scene();
}

static void pr_register(volatile struct ac_state *s) {
    if (!s->pr_ok) return;
    void *(*get_inst)(void) = (void *(*)(void))ac_obj_api[0];
    uint8_t *ge = (uint8_t *)get_inst();
    if (!ge) return;
    volatile uint32_t *cb_slot = (volatile uint32_t *)(ge + GFXENG_POST_CB_OFF);
    volatile uint8_t  *en_slot = (volatile uint8_t  *)(ge + GFXENG_POST_EN_OFF);
    uint32_t my_cb = (uint32_t)(uintptr_t)&ac_post_render_cb;
    s->gfxeng = (uint32_t)(uintptr_t)ge;
    if (!s->pr_in_chain) {
        uint32_t cur = *cb_slot;
        if (cur != my_cb) {
            s->prev_pr_cb = cur;
            __sync_synchronize();
            *cb_slot = my_cb;
        }
        s->pr_in_chain = 1u;
    }
    __sync_synchronize();
    *en_slot = 1u;
}
/* Note: NEVER clear [gfxeng+0x22c] back to 0 on OFF (Sony postRender reloads it twice without null check). */

/* -------------------------------------------------------------------------
 * EventManager::push Key Filter (called from ac_hook_entry)
 * ------------------------------------------------------------------------- */
__attribute__((used)) int ac_event_filter(const void *ev) {
    volatile struct ac_state *s = S;
    if (!s->armed || !ev) return 0;
    uint32_t id = *(const volatile uint32_t *)ev;

    if (s->skip_first_menu && (id == KEY_MENU_PRESS || id == KEY_MENU_POST)) {
        s->skip_first_menu = 0u;
        return 0;
    }
    if (id == KEY_RIGHT_PRESS || id == KEY_DOWN_PRESS) {
        uint32_t nxt = (s->preset_idx + 1u) % AC_NUM_PRESETS;
        s->last_err = kit_commit_preset(s, nxt);
        return 1;
    }
    if (id == KEY_LEFT_PRESS || id == KEY_UP_PRESS) {
        uint32_t prv = (s->preset_idx + AC_NUM_PRESETS - 1u) % AC_NUM_PRESETS;
        s->last_err = kit_commit_preset(s, prv);
        return 1;
    }
    if (id == KEY_RIGHT_REL || id == KEY_LEFT_REL || id == KEY_UP_REL || id == KEY_DOWN_REL) {
        return 1;
    }
    if (id == KEY_ENTER_PRESS || id == KEY_ENTER_REL) {
        s->armed = 0u;
        log_line("ac_lock", s->preset_idx);
        return 1;
    }
    if (id == KEY_MENU_PRESS || id == KEY_REC_PRESS || id == KEY_S1_PRESS || id == KEY_PLAY_PRESS) {
        s->armed = 0u;
        log_line("ac_disarm", id);
        return 0; /* Pass through so MENU / REC / S1 / PLAY executes normally */
    }
    return 0;
}

/* -------------------------------------------------------------------------
 * SMOD v2 Lifecycle Entry Point (ON / OFF)
 * ------------------------------------------------------------------------- */
__attribute__((used)) void ac_life(int on) {
    volatile struct ac_state *s = S;
    if (!on) {
        s->armed = 0u;
        s->active = 0u;
        __sync_synchronize();
        kit_uninstall(s);
        log_line("ac_off", s->preset_idx);
        return;
    }
    uint32_t init_idx = (s->magic == AC_MAGIC && s->preset_idx < AC_NUM_PRESETS) ? s->preset_idx : 1u;
    s->armed = 0u;
    s->last_err = AC_OK;
    if (!s->pr_ok) s->pr_ok = pr_fingerprint_ok();
    pr_register(s);

    if (!s->kit_ready) {
        uint32_t err = kit_install(s);
        if (err != AC_OK) {
            s->last_err = err;
            s->active = 0u;
            log_line("ac_on_fail", err);
            return;
        }
    }
    s->last_err = kit_commit_preset(s, init_idx);
    s->active = 1u;
    s->skip_first_menu = 1u;
    s->armed = 1u;
    s->magic = AC_MAGIC;
    __sync_synchronize();
    log_line("ac_on", (init_idx << 16) | (s->last_err & 0xffffu));
}
