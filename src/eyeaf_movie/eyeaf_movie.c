/* eyeaf_movie.c -> EyeAFMovie.mod ("Eye AF Movie test"). Sony A7 III (ILCE-7M3 FW 4.04), SMOD v2, 0 hooks.
 * EXPERIMENTAL TEST (2026-12-29), private. Test d: test c + read-only dumps of the eye-detector enable block.
 * Test b on the camera (12-29): movie stock ea_last 1, with the patch 0 (ON sent in movie), still face box only.
 * Test a on the camera (12-29): patch on/off clean, no eye box in movie mode; unknown whether Sony re-ran the decision. RAM only inside the camera process: no /dev/mem, no flash, no camera-core
 * (av-cam) change.
 *
 * What it changes (offline trace, docs/EYE_AF_MOVIE_RESEARCH.md):
 *   libObj +0xa83f18 is the step where Sony decides the internal eye-AF setting it sends to the camera core
 *   (PARAMID_INTERNAL_EYE_AF_MODE 0xc17d, message 0xa0a9, converter +0xab3530 -> RTOS message 0x4134):
 *     movw r0,#0x4e1 ; bl +0xc5dd7c (MWF::InhInfo::GetInhInfo(feature 0x4e1) -> "inhibited")
 *     inhibited == 0 -> sends ON (0x2c17), inhibited == 1 -> sends OFF (0x2c16), only when it differs from the last.
 *   The patch replaces the 4-byte call with `movs r0,#0 ; nop`, so this step always answers "not inhibited" and Sony
 *   sends ON. It runs when Sony re-evaluates its settings (mode dial, Face/Eye Prty change, format change), not at once.
 *   Only this one decision changes: menus, display and every other inhibit check are untouched.
 * Safety: the 12 bytes around the site must be exactly stock or exactly patched, else nothing is written (fail closed);
 *   the page is opened RWX only for the write, the I-cache is flushed, the bytes are read back, a mismatch puts the
 *   stock bytes back; skipped while recording; Off puts the stock bytes back only if this mod patched them.
 *   Battery pull = stock.
 * Read-only (test b), logged at every switch before anything changes: ea_last <v>, the value Sony stored after it last
 *   sent the eye-AF setting (status object libObj +0x13294c4, field +0x18a4, written by +0xb10b8e right after the
 *   send at +0xa83fca): 0 = last sent ON (or never sent since power-on), 1 = last sent OFF; ea_c13f <v> = the same
 *   object's +0x1530 (the 0xc13f decision just before); ea_guard <v> = the object's init guard (bit 0 = built).
 * Read-only (test c), camera core, at every switch: maps /dev/mem pages PROT_READ (no O_SYNC: the coherent cached
 *   type Open Gate uses; one page at a time, unmapped; every PA inside the av-cam memrsv). First checks the ORIL header
 *   and three code fingerprints (eye-AF setter, detector lock, eye-detector start); any mismatch -> ea_core_bad, no
 *   more reads. Then logs: ea_ceye = the core's stored PID_SET_EYE_AF_MODE (+0x878 of the settings block 0x645ff774),
 *   ea_ctgt = SET_DETECTION_TARGET_MODE (+0x870), ea_cown20 = who last took the eye-detector lock (fc_lib_resource,
 *   bit 0x20; 0x63dad781 / 0x63dad89b / 0x63dadd45 = the eye detector, 0 = never since power-on), ea_cown10, ea_cmask.
 * Read-only (test d), same rules, after a 4th fingerprint (the copier at 0x63b2c122; mismatch -> ea_core_bad 6):
 *   ea_gotblk = GOT slot 0x6475c4a4 (expect 645cc630); ea_bA / ea_bB <off> <32 bytes> = the two 0x100-byte blocks
 *   0x645cc530 / 0x645cc630 (+0xa1 = eye-detector enable, copied to the face sequence +0x201); ea_s544 = AF mode;
 *   ea_set <off> = settings 0x645ff774 +0x830..+0x87f (+0x834 face detect, +0x838 face frame display, +0x850/+0x851
 *   face detection mode, +0x870/+0x874/+0x878 subject / animal eye display / eye AF); ea_dbg = 0x64623ca6, 32 bytes.
 * Log /tmp_bt/mods/eyeaf_movie.log: ea_on / ea_off <state>, ea_nolib, ea_bad <first 4 bytes at the call>,
 *   ea_other (patched by someone else: left alone), ea_mprot, ea_rollback <after write << 8 | after rollback>,
 *   ea_rec_skip <on>. <state>: 1 = stock, 2 = patched.
 */
#include <stdint.h>

#define LOG_PATH "/tmp_bt/mods/eyeaf_movie.log"

#define NR_READ          3
#define NR_WRITE         4
#define NR_OPEN          5
#define NR_CLOSE         6
#define NR_MPROTECT      125
#define NR_CACHEFLUSH    0x0f0002
#define PROT_RX          5
#define PROT_RWX         7

#define SITE_OFF  0xa83f18u    /* libObj (4.04 sha256 1117453a...): movw r0,#0x4e1 ; bl ; mov r5,r0 ; mov r0,sl */
#define SITE_LEN  12u
#define CHG_OFF   4u           /* only bytes 4..7 (the bl) change */
#define CHG_LEN   4u
#define OBJ_GUARD 0x13294c0u   /* libObj .bss: init guard of the status object (GOT +0x126e524) */
#define OBJ_STAT  0x13294c4u   /* libObj .bss: the status object (GOT +0x1272838), returned by +0x9fc92c */
#define F_EYE     0x18a4u      /* last eye-AF value sent (getter +0xb10b70, setter +0xb10b8e) */
#define F_C13F    0x1530u      /* last 0xc13f value sent (getter +0xb0ee90, setter +0xb0eeae) */
#define NR_MMAP2  192
#define NR_MUNMAP 91
#define AV_LO     0x02e68000u  /* av-cam memrsv (Open Gate og_avcam_sites_up.h) */
#define AV_HI     0x048c6000u
#define AV_ORIL   0x035c6000u  /* PA = av-cam VA - 0x60000000 */
#define C_SETTER  0x03be05d0u  /* PID_SET_EYE_AF_MODE setter: str.w r1,[r2,#0x878] */
#define C_LOCK    0x03b2df10u  /* fc_lib_resource acquire (bitmask) */
#define C_EDT     0x03dad77au  /* movs r0,#0x20 ; bl lock ; ... -> ProcessEdt::StartEdt */
#define C_EYE     0x045fffecu  /* settings block 0x645ff774 + 0x878 */
#define C_TGT     0x045fffe4u  /* + 0x870 */
#define C_MASK    0x043b6e74u  /* lock: held bits */
#define C_OWN10   0x043b6e68u  /* lock: lr of the last bit-0x10 taker */
#define C_OWN20   0x043b6e6cu  /* lock: lr of the last bit-0x20 taker */
/* Test d (read-only): the eye detector's enable byte. fc_seq 0x63b2beb4 copies halfword +0xa0 of the block that GOT
 * slot 0x6475c4a4 points to (0x645cc630; twin 0x645cc530 in the IDT table 0x64727278) to sequence +0x200; the per-frame
 * 0x63dad74a runs the eye detector only if sequence +0x201 is set. */
#define C_COPY    0x03b2c122u  /* ldrh.w r3,[r7,#0xa0] ; strh.w r3,[r4,#0x200] */
#define C_GOTBLK  0x0475c4a4u  /* GOT slot -> 0x645cc630 */
#define C_BLK_A   0x045cc530u  /* 0x100 bytes each, same page */
#define C_BLK_B   0x045cc630u
#define C_SET     0x045ff774u  /* settings block 0x645ff774 */
#define C_DBG     0x04623ca6u  /* debug override bytes (+0x11, +0x1e) */

struct ea_site { uint8_t stock[SITE_LEN]; uint8_t patch[SITE_LEN]; };
static const struct ea_site EA_SITE __attribute__((aligned(4))) = {
    { 0x40, 0xf2, 0xe1, 0x40, 0xd9, 0xf1, 0x2e, 0xff, 0x05, 0x46, 0x50, 0x46 },
    { 0x40, 0xf2, 0xe1, 0x40, 0x00, 0x20, 0x00, 0xbf, 0x05, 0x46, 0x50, 0x46 },
};

struct ea_state {
    uint32_t obj_base;
    uint32_t ours;            /* 1 = this mod wrote the patch */
};
extern uint8_t __smod_bss[] __attribute__((visibility("hidden")));
extern const uint32_t ea_api[] __attribute__((visibility("hidden")));
#define S ((volatile struct ea_state *)__smod_bss)

static inline long sc3(long n, long a, long b, long c)
{
    register long r0 __asm__("r0") = a, r1 __asm__("r1") = b, r2 __asm__("r2") = c;
    register long r7 __asm__("r7") = n;
    __asm__ volatile("svc #0" : "+r"(r0) : "r"(r1), "r"(r2), "r"(r7) : "memory");
    return r0;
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
    int fd = (int)sc3(NR_OPEN, (long)LOG_PATH, 0x441, 0644);
    if (fd >= 0) { sc3(NR_WRITE, fd, (long)buf, n); sc3(NR_CLOSE, fd, 0, 0); }
}

static int hex_val(char c)
{
    if (c >= '0' && c <= '9') return c - '0';
    if (c >= 'a' && c <= 'f') return c - 'a' + 10;
    if (c >= 'A' && c <= 'F') return c - 'A' + 10;
    return -1;
}

static int ends_with(const char *s, uint32_t len, const char *suf)
{
    uint32_t sl = 0;
    while (suf[sl]) sl++;
    if (len < sl) return 0;
    for (uint32_t i = 0; i < sl; i++)
        if (s[len - sl + i] != suf[i]) return 0;
    return 1;
}

/* Find the load base (r-xp segment with file offset 0) of a shared library in /proc/self/maps (from Face Track 120p). */
static uint32_t find_lib_base(const char *suffix)
{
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
                /* Format: <start>-<end> <perms> <off> ... <path> */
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
                    if (is_rx && foff == 0u && ends_with(line, ll, suffix)) {
                        found = start;
                        break;
                    }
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


static int same(const volatile uint8_t *p, const uint8_t *q, uint32_t n)
{
    for (uint32_t i = 0; i < n; i++)
        if (p[i] != q[i]) return 0;
    return 1;
}

/* 1 = stock, 2 = patched, 0 = anything else */
static uint32_t site_state(uint32_t base)
{
    const volatile uint8_t *p = (const volatile uint8_t *)(uintptr_t)(base + SITE_OFF);
    if (same(p, EA_SITE.stock, SITE_LEN)) return 1u;
    if (same(p, EA_SITE.patch, SITE_LEN)) return 2u;
    return 0u;
}

static void put4(uint32_t base, const uint8_t *src)
{
    volatile uint8_t *p = (volatile uint8_t *)(uintptr_t)(base + SITE_OFF + CHG_OFF);
    for (uint32_t i = 0; i < CHG_LEN; i++) p[i] = src[CHG_OFF + i];
}

/* Write the 4 changing bytes from want (stock or patch); read back; on mismatch put prev back. 1 = done. */
static int write_site(uint32_t base, const uint8_t *want, const uint8_t *prev, uint32_t want_state)
{
    uint32_t a = base + SITE_OFF + CHG_OFF;
    uint32_t pg = a & ~0xfffu;
    uint32_t len = ((a + CHG_LEN + 0xfffu) & ~0xfffu) - pg;
    if (sc3(NR_MPROTECT, (long)pg, (long)len, PROT_RWX) != 0) {
        log_line("ea_mprot", pg);
        return 0;
    }
    put4(base, want);
    sc3(NR_CACHEFLUSH, (long)a, (long)(a + CHG_LEN), 0);
    uint32_t got = site_state(base);
    int ok = (got == want_state);
    if (!ok) {
        put4(base, prev);
        sc3(NR_CACHEFLUSH, (long)a, (long)(a + CHG_LEN), 0);
        log_line("ea_rollback", (got << 8) | site_state(base));
    }
    sc3(NR_MPROTECT, (long)pg, (long)len, PROT_RX);
    return ok;
}

static int recording_now(void)
{
    if (ea_api[0] < 0x00010000u) return 0;
    uint32_t (*is_rec)(uint32_t, uint32_t) = (uint32_t (*)(uint32_t, uint32_t))ea_api[0];
    return is_rec(0u, 0u) ? 1 : 0;
}

static const uint8_t FP_COPY[8] = { 0xb7, 0xf8, 0xa0, 0x30, 0xa4, 0xf8, 0x00, 0x32 };
static const uint8_t AV_ORIL_HDR[16] = { 0x0a, 0x00, 0x00, 0xea, 0x4f, 0x52, 0x49, 0x4c,
                                         0x04, 0x00, 0x00, 0x00, 0x44, 0x60, 0x5c, 0x63 };
static const uint8_t FP_SETTER[16] = { 0x09, 0x4a, 0x08, 0xb5, 0x7a, 0x44, 0x01, 0x7a,
                                       0x08, 0x4b, 0xc2, 0xf8, 0x78, 0x18, 0x7b, 0x44 };
static const uint8_t FP_LOCK[16] = { 0x2d, 0xe9, 0xf0, 0x41, 0x00, 0xf0, 0x10, 0x03,
                                     0x43, 0x4e, 0x8c, 0xb0, 0x75, 0x46, 0x04, 0x46 };
static const uint8_t FP_EDT[8] = { 0x20, 0x20, 0x80, 0xf5, 0xc8, 0xfb, 0x04, 0xf5 };

static inline long sc6(long n, long a, long b, long c, long d, long e, long f)
{
    register long r0 __asm__("r0") = a, r1 __asm__("r1") = b, r2 __asm__("r2") = c;
    register long r3 __asm__("r3") = d, r4 __asm__("r4") = e, r5 __asm__("r5") = f;
    register long r7 __asm__("r7") = n;
    __asm__ volatile("svc #0" : "+r"(r0) : "r"(r1), "r"(r2), "r"(r3), "r"(r4), "r"(r5), "r"(r7) : "memory");
    return r0;
}

/* Copy n bytes at physical address pa (inside the av-cam memrsv, within one page) through a PROT_READ page. */
static int core_rd(long fd, uint32_t pa, uint8_t *out, uint32_t n)
{
    uint32_t page = pa & ~0xfffu;
    if (pa < AV_LO || pa + n > AV_HI || ((pa & 0xfffu) + n) > 0x1000u) return -1;
    long r = sc6(NR_MMAP2, 0, 4096, 1 /* PROT_READ */, 1 /* MAP_SHARED */, fd, (long)(page >> 12));
    if ((unsigned long)r >= (unsigned long)-4096L) return -2;
    const volatile uint8_t *v = (const volatile uint8_t *)(uintptr_t)r + (pa & 0xfffu);
    for (uint32_t i = 0; i < n; i++) out[i] = v[i];
    sc3(NR_MUNMAP, r, 4096, 0);
    return 0;
}

static int bsame(const uint8_t *a, const uint8_t *b, uint32_t n)
{
    for (uint32_t i = 0; i < n; i++) if (a[i] != b[i]) return 0;
    return 1;
}

static uint32_t w32(const uint8_t *b)
{
    return (uint32_t)b[0] | ((uint32_t)b[1] << 8) | ((uint32_t)b[2] << 16) | ((uint32_t)b[3] << 24);
}

/* One log line: tag, offset, n (<= 32) bytes as hex. */
static void log_hex(const char *tag, uint32_t off, const uint8_t *p, uint32_t n)
{
    char buf[112];
    int k = 0;
    static const char hx[] = "0123456789abcdef";
    while (tag[k] && k < 16) { buf[k] = tag[k]; k++; }
    buf[k++] = ' ';
    for (int s = 8; s >= 0; s -= 4) buf[k++] = hx[(off >> s) & 0xfu];
    buf[k++] = ' ';
    for (uint32_t i = 0; i < n && i < 32u; i++) { buf[k++] = hx[p[i] >> 4]; buf[k++] = hx[p[i] & 0xfu]; }
    buf[k++] = '\n';
    int fd = (int)sc3(NR_OPEN, (long)LOG_PATH, 0x441, 0644);
    if (fd >= 0) { sc3(NR_WRITE, fd, (long)buf, k); sc3(NR_CLOSE, fd, 0, 0); }
}

/* Test d: dump n bytes at pa (one page) as rows of 32, offsets relative to rel. */
static void dump_rows(long fd, const char *tag, uint32_t pa, uint32_t n, uint32_t rel)
{
    uint8_t b[256];
    if (n > sizeof b || core_rd(fd, pa, b, n)) { log_line("ea_rd_err", pa); return; }
    for (uint32_t o = 0; o < n; o += 32u) log_hex(tag, pa - rel + o, b + o, (n - o) < 32u ? (n - o) : 32u);
}

/* Read-only look into the camera core (see header). */
static void log_core(void)
{
    long fd = sc3(NR_OPEN, (long)"/dev/mem", 0x80000 /* O_RDONLY|O_CLOEXEC, no O_SYNC */, 0);
    if (fd < 0) { log_line("ea_core_open", (uint32_t)(-fd)); return; }
    uint8_t b[16];
    uint32_t bad = 0;
    if (core_rd(fd, AV_ORIL, b, 16) || !bsame(b, AV_ORIL_HDR, 16)) bad = 1;
    else if (core_rd(fd, AV_ORIL + 0xb8, b, 8) || w32(b) != 0x64696c80u || w32(b + 4) != 0x000bcc34u) bad = 2;
    else if (core_rd(fd, C_SETTER, b, 16) || !bsame(b, FP_SETTER, 16)) bad = 3;
    else if (core_rd(fd, C_LOCK, b, 16) || !bsame(b, FP_LOCK, 16)) bad = 4;
    else if (core_rd(fd, C_EDT, b, 8) || !bsame(b, FP_EDT, 8)) bad = 5;
    if (bad) {
        log_line("ea_core_bad", bad);
    } else {
        if (!core_rd(fd, C_EYE, b, 4)) log_line("ea_ceye", w32(b));
        if (!core_rd(fd, C_TGT, b, 4)) log_line("ea_ctgt", w32(b));
        if (!core_rd(fd, C_OWN10, b, 12)) {        /* own10, own20, (0x043b6e70), mask follows at +0xc */
            log_line("ea_cown20", w32(b + 4));
            log_line("ea_cown10", w32(b));
        }
        if (!core_rd(fd, C_MASK, b, 4)) log_line("ea_cmask", w32(b));
        /* test d: eye-detector enable block, settings, debug bytes (all fixed addresses, no pointers chased) */
        if (core_rd(fd, C_COPY, b, 8) || !bsame(b, FP_COPY, 8)) {
            log_line("ea_core_bad", 6u);
        } else {
            if (!core_rd(fd, C_GOTBLK, b, 4)) log_line("ea_gotblk", w32(b));
            dump_rows(fd, "ea_bA", C_BLK_A, 256u, C_BLK_A);
            dump_rows(fd, "ea_bB", C_BLK_B, 256u, C_BLK_B);
            if (!core_rd(fd, C_SET + 0x544u, b, 4)) log_line("ea_s544", w32(b));
            dump_rows(fd, "ea_set", C_SET + 0x830u, 0x50u, C_SET);
            dump_rows(fd, "ea_dbg", C_DBG, 0x20u, C_DBG);
        }
    }
    sc3(NR_CLOSE, fd, 0, 0);
}

static uint32_t rd32(uint32_t a)
{
    return *(const volatile uint32_t *)(uintptr_t)a;
}

/* Read-only: what Sony last sent (see header). Only plain word reads of libObj's own .bss. */
static void log_sent(uint32_t base)
{
    uint32_t g = rd32(base + OBJ_GUARD);
    log_line("ea_guard", g);
    if (g & 1u) {
        log_line("ea_last", rd32(base + OBJ_STAT + F_EYE));
        log_line("ea_c13f", rd32(base + OBJ_STAT + F_C13F));
    }
}

__attribute__((used)) void ea_life(int on)
{
    volatile struct ea_state *s = S;
    if (recording_now()) {
        log_line("ea_rec_skip", on ? 1u : 0u);
        return;
    }
    if (!s->obj_base) s->obj_base = find_lib_base("/libObj.so");
    if (!s->obj_base) {
        log_line("ea_nolib", 0u);
        return;
    }
    uint32_t base = s->obj_base;
    log_sent(base);
    log_core();
    uint32_t st = site_state(base);
    if (st == 0u) {
        const volatile uint8_t *p = (const volatile uint8_t *)(uintptr_t)(base + SITE_OFF + CHG_OFF);
        log_line("ea_bad", ((uint32_t)p[0] << 24) | ((uint32_t)p[1] << 16) | ((uint32_t)p[2] << 8) | p[3]);
        return;
    }
    if (on) {
        if (st == 2u) {
            if (!s->ours) log_line("ea_other", 2u);
        } else if (write_site(base, EA_SITE.patch, EA_SITE.stock, 2u)) {
            s->ours = 1u;
        }
    } else {
        if (st == 2u && s->ours) {
            if (write_site(base, EA_SITE.stock, EA_SITE.patch, 1u)) s->ours = 0u;
        } else if (st == 2u) {
            log_line("ea_other", 2u);
        }
    }
    log_line(on ? "ea_on" : "ea_off", site_state(base));
}
