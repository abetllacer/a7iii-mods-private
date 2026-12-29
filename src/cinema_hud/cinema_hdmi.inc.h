/* cinema_hdmi.inc.h: Cinema HUD "HDMI 4K Info+Face" (h12, 2026-12-24, EXPERIMENTAL, not camera-tested in Cinema HUD).
 * Included by cinema_hud.c. SPDX-License-Identifier: GPL-3.0
 *
 * From klauckter's Hdmi4K8.mod ("HDMI 4K Info+Face", private repo issue #13, GPL-3.0): the same three patches with
 * the same bytes. Its author camera-tested them on one A7 III 4.04 with a Feelworld F5 PROX in XAVC S 4K 24p (standby
 * and internal recording). Reviewed offline on 4.04 (docs/HDMI_4K_OVERLAY_RESEARCH.md):
 *   1. viewUnified2 +0x2d2b3c (76 B), CmnViewDisplayDeviceControl::enterConcurrentHdmiMode(bool): the value Sony
 *      passes to +0x2d1444 is computed inline (the same value), which makes room for one new branch: with argument
 *      false, XAVC S 4K (+0x46be64) and backup 0x1070ee6 == 0 (4K Output Sel. normal), the HDMI info layer param
 *      0x12006010 is set to 1 (+0x2d196c) instead of 0 (+0x2d1a0c).
 *   2. viewUnified2 +0x2d2b88 (10 B, one halfword changes): the face frame destination param 0x36f is set to 7
 *      (+0x2d1a5c) instead of 3 (+0x2d19bc). Both new values are what Sony's exitConcurrentHdmiMode (its normal
 *      state) sends.
 *   3. libObj +0xb49444 (32 B, one halfword changes): cmp r2,r1 -> cmp r1,#0 in Sony's exclusion-rule table, so the
 *      rule "0x23da with RECOGNITION_FACTOR_IN_4K (0xc0a1)" never matches (both branch targets mean no restriction).
 * Cinema HUD's own rules on top of the original (which logs a readback error but does not roll back, and leaves the
 * pages writable):
 *   - all 118 bytes are checked before anything is written: all stock -> patch, all patched -> nothing to do, anything
 *     else -> nothing is written (fail closed). Bytes already patched when this mod did not patch them belong to
 *     someone else: left alone, never restored by this mod;
 *   - every page is opened (RWX) before the first write; a refusal closes the pages opened so far and writes nothing;
 *   - only the halfwords that differ are written, then the I-cache is flushed for each site;
 *   - every site is read back; a mismatch writes the previous bytes back (rollback) and logs both readbacks;
 *   - the pages go back to R-X afterwards, as Face Track 120p does (no other mod of the pack writes these two pages);
 *   - Off in the menu, or Cinema HUD OFF, puts the stock bytes back, only if this mod patched them.
 * Sony uses the patched code the next time it enters its HDMI mode (HDMI plugged in, or a recording-format change),
 * so switch it with HDMI unplugged and not recording. The mod never runs Sony's code itself.
 * Log (cinema_hud.log): hud_hdmi_on / hud_hdmi_off <state>, hud_hdmi_bad <state> (unexpected bytes: nothing written),
 * hud_hdmi_other <state> (already patched by someone else), hud_hdmi_mprot <site>, hud_hdmi_rollback
 * <after write << 8 | after rollback>. <state>: bit 2i = site i stock, bit 2i+1 = site i patched (0x15 = all stock,
 * 0x2a = all patched).
 */

#define HDMI_NS          3u
#define HDMI_ALL_STOCK   0x15u
#define HDMI_ALL_PATCHED 0x2au
#define HDMI_NR_MPROTECT 125
#define HDMI_NR_CACHEFLUSH 0x0f0002
#define HDMI_PROT_RX     5
#define HDMI_PROT_RWX    7

/* Site addresses (RLC1, cinema_hud_trampoline.S): viewUnified2 +0x2d2b3c, +0x2d2b88, libObj +0xb49444. */
extern const uint32_t hud_hdmi_api[] __attribute__((visibility("hidden")));

/* Stock and patched bytes (no pointers: the mod has no absolute relocations to its own data). The 32-bit length keeps
 * both arrays 4-byte aligned, so every halfword is read with an aligned load. */
static const struct hdmi_site {
    uint32_t len;
    uint8_t stock[76];
    uint8_t target[76];
} HDMI_SITES[HDMI_NS] __attribute__((aligned(4))) = {
    { 76u, /* viewUnified2 +0x2d2b3c */
        {
          0x29, 0x46, 0x32, 0x46, 0x07, 0xf1, 0x14, 0x00, 0xb0, 0xf7, 0xcf, 0xfe, 0x38, 0x1d, 0x07, 0xf1,
          0x10, 0x01, 0x07, 0xf1, 0x14, 0x02, 0x3b, 0xf1, 0xe7, 0xfe, 0x20, 0x46, 0xb9, 0x68, 0xfe, 0xf7,
          0x73, 0xfc, 0x20, 0x46, 0xfe, 0xf7, 0xec, 0xfe, 0x98, 0xb9, 0x20, 0x46, 0xfe, 0xf7, 0xd0, 0xfe,
          0x78, 0xb1, 0x20, 0x46, 0xfe, 0xf7, 0x74, 0xfb, 0x10, 0xb1, 0x20, 0x46, 0xff, 0xf7, 0xa0, 0xfd,
          0xb8, 0xf1, 0x00, 0x0f, 0x02, 0xd1, 0x20, 0x46, 0xfe, 0xf7, 0x42, 0xff },
        {
          0x31, 0x46, 0x03, 0xb1, 0x00, 0x21, 0xfe, 0xf7, 0x7f, 0xfc, 0xfe, 0xf7, 0xf9, 0xfe, 0x00, 0xbb,
          0xfe, 0xf7, 0xde, 0xfe, 0xe8, 0xb1, 0xfe, 0xf7, 0x83, 0xfb, 0x10, 0xb1, 0x20, 0x46, 0xff, 0xf7,
          0xaf, 0xfd, 0x40, 0x46, 0x90, 0xb9, 0x99, 0xf1, 0x7f, 0xf9, 0x50, 0xb1, 0x78, 0x60, 0x39, 0x1d,
          0x05, 0x48, 0x87, 0xf6, 0x72, 0xe8, 0x79, 0x68, 0x01, 0x43, 0x02, 0xd1, 0xfe, 0xf7, 0xf8, 0xfe,
          0x04, 0xe0, 0xfe, 0xf7, 0x45, 0xff, 0x01, 0xe0, 0xe6, 0x0e, 0x07, 0x01 } },
    { 10u, /* viewUnified2 +0x2d2b88 */
        {
          0x20, 0x46, 0xfe, 0xf7, 0x17, 0xff, 0x07, 0xf1, 0x10, 0x00 },
        {
          0x20, 0x46, 0xfe, 0xf7, 0x67, 0xff, 0x07, 0xf1, 0x10, 0x00 } },
    { 32u, /* libObj +0xb49444 */
        {
          0x42, 0xf2, 0xda, 0x31, 0x8a, 0x42, 0x73, 0xf0, 0xf7, 0xa8, 0x4c, 0xf2, 0xa1, 0x02, 0x93, 0x42,
          0x73, 0xf0, 0xf5, 0xa8, 0x01, 0x23, 0x33, 0x60, 0x42, 0xf2, 0xdd, 0x33, 0x42, 0xf2, 0xde, 0x32 },
        {
          0x42, 0xf2, 0xda, 0x31, 0x00, 0x29, 0x73, 0xf0, 0xf7, 0xa8, 0x4c, 0xf2, 0xa1, 0x02, 0x93, 0x42,
          0x73, 0xf0, 0xf5, 0xa8, 0x01, 0x23, 0x33, 0x60, 0x42, 0xf2, 0xdd, 0x33, 0x42, 0xf2, 0xde, 0x32 } },
};

static uint32_t hdmi_state(void)
{
    uint32_t st = 0u;
    for (uint32_t i = 0; i < HDMI_NS; i++) {
        const volatile uint8_t *p = (const volatile uint8_t *)(uintptr_t)hud_hdmi_api[i];
        uint32_t s_ok = 1u, t_ok = 1u;
        for (uint32_t k = 0; k < HDMI_SITES[i].len; k++) {
            uint8_t b = p[k];
            if (b != HDMI_SITES[i].stock[k]) s_ok = 0u;
            if (b != HDMI_SITES[i].target[k]) t_ok = 0u;
        }
        st |= s_ok << (2u * i) | t_ok << (2u * i + 1u);
    }
    return st;
}

static void hdmi_pages(uint32_t i, uint32_t *lo, uint32_t *len)
{
    uint32_t a = hud_hdmi_api[i];
    *lo = a & ~0xfffu;
    *len = ((a + HDMI_SITES[i].len + 0xfffu) & ~0xfffu) - *lo;
}

/* Write one set of bytes (patched or stock) into every site: aligned halfwords, only those that differ. */
static void hdmi_write(int target)
{
    for (uint32_t i = 0; i < HDMI_NS; i++) {
        uint32_t a = hud_hdmi_api[i];
        const uint8_t *src = target ? HDMI_SITES[i].target : HDMI_SITES[i].stock;
        for (uint32_t k = 0; k < HDMI_SITES[i].len; k += 2u) {
            volatile uint16_t *p = (volatile uint16_t *)(uintptr_t)(a + k);
            uint16_t v = (uint16_t)(src[k] | (uint16_t)src[k + 1u] << 8);
            if (*p != v) *p = v;
        }
        cs_sc3(HDMI_NR_CACHEFLUSH, (long)a, (long)(a + HDMI_SITES[i].len), 0);
    }
}

/* on = 1: patch, on = 0: put the stock bytes back. UI thread only (hud_cfg / hud_life). */
static void hdmi_set(volatile struct hud_state *s, int on)
{
    if (!on && s->hdmi != 1u) return;                     /* restore only what this mod patched */
    uint32_t st = hdmi_state();
    uint32_t want = on ? HDMI_ALL_PATCHED : HDMI_ALL_STOCK, from = on ? HDMI_ALL_STOCK : HDMI_ALL_PATCHED;
    if (st == want) {
        if (on && s->hdmi != 1u) cs_log(HUD_LOG, "hud_hdmi_other", st);   /* not ours: never restored by us */
        if (!on) s->hdmi = 0u;
        return;
    }
    if (st != from) {
        s->hdmi = 2u;
        cs_log(HUD_LOG, "hud_hdmi_bad", st);
        return;
    }
    uint32_t opened = 0u, lo, len;
    for (uint32_t i = 0; i < HDMI_NS; i++) {
        hdmi_pages(i, &lo, &len);
        if (cs_sc3(HDMI_NR_MPROTECT, (long)lo, (long)len, HDMI_PROT_RWX) != 0) {
            for (uint32_t j = 0; j < i; j++) {
                hdmi_pages(j, &lo, &len);
                cs_sc3(HDMI_NR_MPROTECT, (long)lo, (long)len, HDMI_PROT_RX);
            }
            s->hdmi = 2u;
            cs_log(HUD_LOG, "hud_hdmi_mprot", i);
            return;
        }
        opened |= 1u << i;
    }
    hdmi_write(on);
    uint32_t got = hdmi_state(), ok = got == want;
    if (!ok) {
        hdmi_write(!on);                                  /* rollback: the bytes that were there before */
        uint32_t back = hdmi_state();
        cs_log(HUD_LOG, "hud_hdmi_rollback", got << 8 | back);
        s->hdmi = back == from ? (on ? 0u : 1u) : 2u;
    }
    for (uint32_t i = 0; i < HDMI_NS; i++) {
        if (!(opened >> i & 1u)) continue;
        hdmi_pages(i, &lo, &len);
        cs_sc3(HDMI_NR_MPROTECT, (long)lo, (long)len, HDMI_PROT_RX);
    }
    if (ok) {
        s->hdmi = on ? 1u : 0u;
        cs_log(HUD_LOG, on ? "hud_hdmi_on" : "hud_hdmi_off", got);
    }
}
