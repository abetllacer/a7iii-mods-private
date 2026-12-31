/* photo_color_fix.c -> PhotoColorFix.mod ("Photo Color Fix"). Sony A7 III (ILCE-7M3 FW 4.04), SMOD v2, auto-on.
 *
 * Repairs the pink / green-crushed photos (JPG and ARW) left by Cine Clean NR (v0.9.7 and earlier).
 *
 * Cause (camera-confirmed 2027-01-01): Cine Clean NR wrote its Shadow Detail byte (0x20 Smooth,
 * 0x10 Sharp) to av-cam 0x64340d14. That byte is saved camera setting 0x0003002d +0x1434, which
 * Sony stores to flash at power-off, so the pink survived battery pulls. Stock value: 0 (the firmware
 * image holds 0 there and healthy cameras read 0).
 *
 * What this mod does, once, when it is switched ON (the core switches it ON the first time it lists it):
 *   - checks av-cam is the 4.04 LIRO image;
 *   - reads that byte; only if it is 0x10 or 0x20 writes 0 and reads it back;
 *     any other value is left alone and logged;
 *   - if an old Cine Clean NR is still in RAM (its "CCNR" header), its saved original byte is set to 0
 *     too when it holds 0x10/0x20, so switching that old mod off cannot put the bad value back.
 * Sony saves the stock value at the next power-off. OFF does nothing. 0 hooks, 0 threads.
 *
 * Log: /tmp_bt/mods/photo_color_fix.log
 */
#include <stdint.h>

#define LOG_PATH    "/tmp_bt/mods/photo_color_fix.log"
#define PHYS_DELTA  0x60000000u
#define AVCAM_PHYS  0x035c6000u
#define DFENR_PA    (0x64340d14u - PHYS_DELTA)   /* saved setting 0x0003002d +0x1434 */
#define CCNR_HDR_PA (0x04833000u + 0x0f00u)      /* old Cine Clean NR header (LIRO tail RAM) */
#define CCNR_MAGIC  0x524e4343u                  /* "CCNR" */
#define CCNR_SAVED_OFF 16u                       /* ccnr_hdr_t.saved_dfenr */

static const uint8_t LIRO_HDR[16] = {
    0x0a, 0x00, 0x00, 0xea, 0x4f, 0x52, 0x49, 0x4c,
    0x04, 0x00, 0x00, 0x00, 0x44, 0x60, 0x5c, 0x63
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

static int is_ccnr_value(uint8_t v) { return v == 0x10u || v == 0x20u; }

/* Fix one byte: only 0x10/0x20 -> 0, read back. Returns 1 fixed, 0 untouched, <0 error. */
static int fix_byte(int fd, uint32_t pa, uint8_t *seen)
{
    uint8_t v = 0xffu;
    if (pread_all(fd, pa, &v, 1u) < 0) return -1;
    *seen = v;
    if (!is_ccnr_value(v)) return 0;
    uint8_t zero = 0u, rb = 0xffu;
    if (pwrite_all(fd, pa, &zero, 1u) < 0 || pread_all(fd, pa, &rb, 1u) < 0) return -2;
    if (rb != 0u) {
        pwrite_all(fd, pa, &v, 1u);   /* put back what was there */
        return -3;
    }
    return 1;
}

static int repair(void)
{
    int fd = (int)sc3(5, (long)"/dev/mem", 2 /* O_RDWR */, 0);
    if (fd < 0) { log_line("pcf_open_err", (uint32_t)(-fd)); return -1; }

    uint8_t hdr[16];
    int ok = pread_all(fd, AVCAM_PHYS, hdr, 16) == 0;
    for (int i = 0; ok && i < 16; i++) if (hdr[i] != LIRO_HDR[i]) ok = 0;
    if (!ok) { log_line("pcf_liro_bad", 0u); sc3(6, fd, 0, 0); return -2; }

    uint8_t seen = 0xffu;
    int r = fix_byte(fd, DFENR_PA, &seen);
    if (r == 1) log_line("pcf_fixed", seen);            /* was 0x10/0x20, now 0 */
    else if (r == 0 && seen == 0u) log_line("pcf_ok", 0u);
    else if (r == 0) log_line("pcf_other", seen);       /* unknown value: not touched */
    else log_line("pcf_err", (uint32_t)(-r));

    /* An old Cine Clean NR still in RAM keeps the value it found at ON; clear it if it is a CCNR value. */
    uint32_t magic = 0u, ver = 0u;
    if (pread_all(fd, CCNR_HDR_PA, &magic, 4u) == 0 && pread_all(fd, CCNR_HDR_PA + 4u, &ver, 4u) == 0 &&
        magic == CCNR_MAGIC && ver == 2u) {
        uint8_t s = 0xffu;
        int r2 = fix_byte(fd, CCNR_HDR_PA + CCNR_SAVED_OFF, &s);
        log_line(r2 == 1 ? "pcf_ccnr_fixed" : (r2 == 0 ? "pcf_ccnr_seen" : "pcf_ccnr_err"), s);
    }
    sc3(6, fd, 0, 0);
    return r < 0 ? r : 0;
}

__attribute__((used)) int pcf_life(int on)
{
    if (!on) return 0;
    return repair();
}
