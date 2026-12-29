/* eyeaf_movie.c -> EyeAFMovie.mod ("Eye AF Movie test"). Sony A7 III (ILCE-7M3 FW 4.04), SMOD v2, 0 hooks.
 * EXPERIMENTAL TEST (2026-12-29), private. Test b: test a + a read-only log of what Sony last sent.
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
