/* about_credits.c -> AboutCredits.mod ("About & Credits").
 * Sony A7 III (ILCE-7M3 FW 4.04) MLV2 SMOD v2 (--action, PRH1 slot 4).
 *
 * Opens a Sony Privacy-Notice-style full-screen text modal on Live View when selected from
 * MENU -> MODS -> About & Credits:
 *   - Closes MENU cleanly via core's ACTION post_menu_key() + 0x15010102 -> 0x15010112 retag.
 *   - Tracks mode_evt baseline (like RecipeLab) so Sony's initial 0x11012xxx shooting announcement
 *     after MENU closes does NOT prematurely dismiss the modal.
 *   - Sets Sony's "full redraws pending" byte (*pend = 1) inside about_ev_push on page change and
 *     dismissal so GraphicsEngine::render immediately calls about_post_render_cb for the new page.
 *   - Draws via Sony's GPU GraphicsEngine::postRender shared PRH1 slot 4 (0 threads, 0 /dev/mem writes).
 *   - LEFT / UP   (press & hold): previous page (wraps 1..5)
 *   - RIGHT / DOWN (press & hold): next page (wraps 1..5)
 *   - SET / ENTER : close modal cleanly back to Live View & trigger whole-screen repaint
 *   - MENU        : close modal & pass MENU through to open Sony MENU cleanly
 */
#include <stdint.h>
#include "../cinema_common/cinema_pr_hub.h"
#include "about_data.h"

#define ABOUT_MAGIC      0x41425433u /* "ABT3" */
#define ABOUT_LOG        "/tmp_bt/mods/about_credits.log"
#define CANVAS_IN_SCENE  0x404u
#define OSD_W            640u
#define OSD_H            480u
#define CLR_RENDERS      4u
#define RING_N           32u
#define LOG_CAP          120u

/* ILCE-7M3 FW 4.04 key event IDs */
#define KEY_ENTER_PRESS    0x15010062u
#define KEY_ENTER_REL      0x15010061u
#define KEY_UP_PRESS       0x15010072u
#define KEY_UP_HOLD        0x15010074u
#define KEY_UP_REL         0x15010071u
#define KEY_DOWN_PRESS     0x15010082u
#define KEY_DOWN_HOLD      0x15010084u
#define KEY_DOWN_REL       0x15010081u
#define KEY_RIGHT_PRESS    0x15010092u
#define KEY_RIGHT_HOLD     0x15010094u
#define KEY_RIGHT_REL      0x15010091u
#define KEY_LEFT_PRESS     0x150100a2u
#define KEY_LEFT_HOLD      0x150100a4u
#define KEY_LEFT_REL       0x150100a1u
#define KEY_MENU_EVENT     0x15010112u
#define KEY_CORE_MENU_POST 0x15010102u

typedef struct { uint8_t r, g, b, a; } ab_color_t;
typedef struct { int16_t x, y, w, h; } ab_rect_t;

struct about_state {
    uint32_t magic;
    uint32_t pend;
    uint32_t gfxeng;
    uint32_t mode_evt;
    uint8_t  pr_ok;
    uint8_t  redraw_ok;
    uint8_t  pr_in_chain;
    uint8_t  open;
    uint8_t  page;
    uint8_t  drawn_page;
    uint8_t  skip_first_menu;
    uint8_t  skip_frames;
    uint8_t  need_clear;
    uint8_t  clr_left;
    uint8_t  swallow_rel_mask;
    uint8_t  ring_w;
    uint8_t  ring_r;
    uint8_t  log_lines;
    uint8_t  pad[2];
    uint32_t ring_v[RING_N];
    uint8_t  ring_k[RING_N];
};

_Static_assert(sizeof(struct about_state) <= 320, "about_state must fit --bss 320");
extern uint8_t __smod_bss[] __attribute__((visibility("hidden")));
#define AS ((volatile struct about_state *)__smod_bss)

extern const uint32_t about_obj_api[] __attribute__((visibility("hidden")));

/* Exact FW 4.04 libObj.so signatures */
static const uint8_t POSTRENDER_FP[16] = {
    0x90, 0xf8, 0x31, 0x32, 0xb0, 0xb5, 0x05, 0x46,
    0x00, 0xaf, 0x9b, 0xb1, 0xd0, 0xf8, 0x2c, 0x32
};
static const uint8_t REDRAW_FP[32] = {
    0x98, 0xb5, 0x00, 0xaf, 0x1e, 0xf7, 0x2c, 0xe5, 0x04, 0x46, 0x40, 0xb1, 0x00, 0xf1, 0x74, 0x00,
    0x24, 0xf2, 0x76, 0xfa, 0x48, 0xf2, 0x09, 0xfc, 0x01, 0x23, 0x84, 0xf8, 0x24, 0x32, 0x98, 0xbd
};
static const uint8_t PEND_FP[48] = {
    0x04, 0x4b, 0x80, 0xb5, 0x7b, 0x44, 0x00, 0xaf, 0x18, 0x78, 0x00, 0x38, 0x18, 0xbf, 0x01, 0x20,
    0x80, 0xbd, 0x00, 0xbf, 0x80, 0xe7, 0xcd, 0x00, 0x04, 0x4b, 0x80, 0xb5, 0x7b, 0x44, 0x00, 0xaf,
    0x1a, 0x78, 0x0a, 0xb1, 0x01, 0x3a, 0x1a, 0x70, 0x80, 0xbd, 0x00, 0xbf, 0x68, 0xe7, 0xcd, 0x00
};
static const uint8_t RENDER_FP[36] = {
    0x94, 0xf8, 0x32, 0x32, 0x73, 0xb9, 0x25, 0xf0, 0xe5, 0xfc, 0x40, 0xb1, 0x04, 0xf1, 0x74, 0x00,
    0x1d, 0xf2, 0xb6, 0xf9, 0x41, 0xf2, 0x49, 0xfb, 0x25, 0xf0, 0xe8, 0xfc, 0x02, 0xe0, 0x20, 0x46,
    0xf8, 0xf7, 0x47, 0xff
};
#define PEND_RENDER_BACK 0x2c808u
#define PEND_BYTE_FWD    0xcde788u

static void log_line_now(const char *tag, uint32_t v) {
    char buf[48];
    int n = 0;
    while (tag[n] && n < 24) { buf[n] = tag[n]; n++; }
    buf[n++] = ' ';
    for (int sh = 28; sh >= 0; sh -= 4) {
        unsigned d = (v >> sh) & 0xfu;
        buf[n++] = (char)(d < 10u ? '0' + d : 'a' + d - 10u);
    }
    buf[n++] = '\n';
    int fd = (int)pr_sc3(5L /* open */, (long)ABOUT_LOG, 0x441L /* O_WRONLY|O_CREAT|O_APPEND */, 0644L);
    if (fd >= 0) {
        pr_sc3(4L /* write */, (long)fd, (long)buf, (long)n);
        pr_sc3(6L /* close */, (long)fd, 0L, 0L);
    }
}

/* Lock-free ring push for EventManager::push (ZERO syscalls inside mutex). */
static void ring_push(volatile struct about_state *s, uint8_t kind, uint32_t val) {
    uint8_t w = s->ring_w;
    uint8_t next = (uint8_t)((w + 1u) & (RING_N - 1u));
    if (next == s->ring_r) return;
    s->ring_k[w] = kind;
    s->ring_v[w] = val;
    s->ring_w = next;
}

static void ring_flush(volatile struct about_state *s) {
    char tag[8];
    tag[0] = 'a'; tag[1] = 'b'; tag[2] = '_'; tag[3] = 'k'; tag[4] = '0'; tag[5] = 0;
    while (s->ring_r != s->ring_w && s->log_lines < LOG_CAP) {
        uint8_t r = s->ring_r;
        uint8_t k = s->ring_k[r];
        uint32_t v = s->ring_v[r];
        s->ring_r = (uint8_t)((r + 1u) & (RING_N - 1u));
        s->log_lines++;
        tag[4] = (char)('0' + (k & 0xfu));
        log_line_now(tag, v);
    }
}

static uint32_t fp_match(uint32_t fn_addr, const uint8_t *exp, int len) {
    const volatile uint8_t *p = (const volatile uint8_t *)(uintptr_t)(fn_addr & ~1u);
    for (int i = 0; i < len; i++) {
        if (p[i] != exp[i]) return 0u;
    }
    return 1u;
}

/* Safe to call from both EventManager thread and UI thread: sets 1-byte .bss flag read by GraphicsEngine::render. */
static void set_pend(volatile struct about_state *s) {
    if (s->pend) {
        volatile uint8_t *pend = (volatile uint8_t *)(uintptr_t)s->pend;
        if (*pend == 0u) *pend = 1u;
    }
}

static void trigger_clear_ui(volatile struct about_state *s) {
    if (s->pend) {
        set_pend(s);
    } else if (s->redraw_ok) {
        s->clr_left = CLR_RENDERS;
    }
}

static void fill_rect(void *canvas, int x, int y, int w, int h, const ab_color_t *col) {
    if (w <= 0 || h <= 0) return;
    ab_rect_t r = { (int16_t)x, (int16_t)y, (int16_t)w, (int16_t)h };
    void (*fn)(void *, const ab_color_t *, const ab_rect_t *) =
        (void (*)(void *, const ab_color_t *, const ab_rect_t *))about_obj_api[6];
    fn(canvas, col, &r);
}

static void draw_str(void *canvas, int x, int y, const char *s, const ab_color_t *col, int sx, int sy, int adv) {
    int xx = x;
    while (*s) {
        uint8_t ch = (uint8_t)(*s++);
        if (ch >= 0x20u && ch < 0x60u) {
            ab_glyph_t g = about_glyph_meta[ch - 0x20u];
            for (uint8_t i = 0u; i < g.cnt; i++) {
                ab_rle_t r = about_glyph_rects[g.off + i];
                fill_rect(canvas, xx + (int)r.x * sx, y + (int)r.y * sy,
                          (int)r.w * sx, (int)r.h * sy, col);
            }
        }
        xx += adv;
    }
}

static ab_color_t get_pal(uint8_t idx) {
    if (idx == AB_COL_MUTED) return (ab_color_t){ 0xa8u, 0xb2u, 0xc2u, 0xffu };
    if (idx == AB_COL_AMBER) return (ab_color_t){ 0xf5u, 0x9eu, 0x1eu, 0xffu };
    if (idx == AB_COL_CYAN)  return (ab_color_t){ 0x58u, 0xc8u, 0xe8u, 0xffu };
    return (ab_color_t){ 0xf0u, 0xf2u, 0xf6u, 0xffu };
}

/* Registered in shared PRH1 slot 4 (0 background threads). */
__attribute__((used))
void about_post_render_cb(void) {
    volatile struct about_state *s = AS;
    if (s->magic != ABOUT_MAGIC) return;

    if (s->ring_r != s->ring_w) ring_flush(s);

    if (!s->open) {
        if (s->need_clear) {
            s->need_clear = 0u;
            trigger_clear_ui(s);
        }
        if (s->clr_left) {
            s->clr_left--;
            if (s->redraw_ok) ((void (*)(void))about_obj_api[7])();
        }
        return;
    }

    if (s->skip_first_menu) {
        if (s->skip_frames < 4u) {
            s->skip_frames++;
            return;
        }
        s->skip_first_menu = 0u;
    }

    void *(*get_canvas)(void) = (void *(*)(void))about_obj_api[2];
    void *canvas = get_canvas();
    if (!canvas) return;

    uint8_t in_scene = (*(const volatile uint8_t *)((const uint8_t *)canvas + CANVAS_IN_SCENE)) & 1u;
    void (*set_scissor)(int16_t, int16_t, uint16_t, uint16_t) =
        (void (*)(int16_t, int16_t, uint16_t, uint16_t))about_obj_api[3];
    void (*begin_scene)(const void *) = (void (*)(const void *))about_obj_api[4];
    void (*end_scene)(void) = (void (*)(void))about_obj_api[5];

    set_scissor(0, 0, (uint16_t)OSD_W, (uint16_t)OSD_H);
    if (!in_scene) begin_scene((const void *)0);

    const ab_color_t bg     = { 0x14u, 0x17u, 0x1eu, 0xffu };
    const ab_color_t hdr    = { 0x1eu, 0x23u, 0x2eu, 0xffu };
    const ab_color_t bdr    = { 0x5cu, 0x65u, 0x76u, 0xffu };
    const ab_color_t fbdr   = { 0x34u, 0x3bu, 0x4au, 0xffu };
    const ab_color_t orange = { 0xe8u, 0x7au, 0x18u, 0xffu };
    const ab_color_t trk    = { 0x2au, 0x30u, 0x3du, 0xffu };
    const ab_color_t thm    = { 0x88u, 0x92u, 0xa4u, 0xffu };
    const ab_color_t c_white = get_pal(AB_COL_WHITE);
    const ab_color_t c_muted = get_pal(AB_COL_MUTED);
    const ab_color_t c_amber = get_pal(AB_COL_AMBER);

    /* Opaque Sony Privacy-Notice panel + 1px border */
    fill_rect(canvas, 20, 18, 600, 444, &bg);
    fill_rect(canvas, 20, 18, 600, 1,   &bdr);
    fill_rect(canvas, 20, 461, 600, 1,  &bdr);
    fill_rect(canvas, 20, 18, 1, 444,   &bdr);
    fill_rect(canvas, 619, 18, 1, 444,  &bdr);

    /* Header bar + Sony orange accent rule */
    fill_rect(canvas, 21, 19, 598, 40, &hdr);
    fill_rect(canvas, 21, 59, 598, 2,  &orange);

    uint32_t pg = s->page;
    if (pg >= ABOUT_NUM_PAGES) pg = 0u;

    draw_str(canvas, 36, 32, "ABOUT & CREDITS", &c_white, 2, 2, 12);
    char pg_lbl[10];
    pg_lbl[0] = 'P'; pg_lbl[1] = 'A'; pg_lbl[2] = 'G'; pg_lbl[3] = 'E';
    pg_lbl[4] = ' '; pg_lbl[5] = (char)('1' + pg); pg_lbl[6] = '/'; pg_lbl[7] = '5'; pg_lbl[8] = 0;
    draw_str(canvas, 492, 32, pg_lbl, &c_amber, 2, 2, 12);

    /* Body lines */
    ab_page_t pmeta = about_pages[pg];
    int y = (int)pmeta.y0;
    for (uint8_t i = 0u; i < pmeta.count; i++) {
        ab_line_t ln = about_lines[pmeta.start_line + i];
        ab_color_t c_line = get_pal(ln.col & 3u);
        draw_str(canvas, 42, y, &about_text_pool[ln.text_off], &c_line, 1, 2, 10);
        y += (int)pmeta.dy;
    }

    /* Right scrollbar track + 1/5 thumb */
    fill_rect(canvas, 602, 74, 4, 325, &trk);
    fill_rect(canvas, 602, 74 + (int)pg * 65, 4, 65, &thm);

    /* Footer bar */
    fill_rect(canvas, 21, 422, 598, 39, &hdr);
    fill_rect(canvas, 21, 422, 598, 1, &fbdr);
    draw_str(canvas, 152, 434, "L/R: PAGE   SET/MENU: CLOSE", &c_muted, 1, 2, 10);

    if (!in_scene) end_scene();

    if (s->drawn_page != (uint8_t)(pg + 1u) && s->log_lines < LOG_CAP) {
        s->drawn_page = (uint8_t)(pg + 1u);
        s->log_lines++;
        log_line_now("ab_draw", pg + 1u);
    }
}

static uint32_t match_rel_swallow(volatile struct about_state *s, uint32_t id) {
    uint8_t bit = 0u;
    if (id == KEY_LEFT_REL)       bit = 1u;
    else if (id == KEY_RIGHT_REL) bit = 2u;
    else if (id == KEY_UP_REL)    bit = 4u;
    else if (id == KEY_DOWN_REL)  bit = 8u;
    else if (id == KEY_ENTER_REL) bit = 16u;
    if (!bit || !(s->swallow_rel_mask & bit)) return 0u;
    s->swallow_rel_mask &= (uint8_t)~bit;
    return 1u;
}

/* Hook handler at libObj.so +0x863fac (EventManager::push + 0x24): ZERO syscalls inside mutex! */
__attribute__((used))
uint32_t about_ev_push(void *mgr, void *ev, uint32_t notify) {
    (void)mgr;
    (void)notify;
    volatile struct about_state *s = AS;
    if (s->magic != ABOUT_MAGIC || !s->pr_in_chain || !ev) return 0u;

    uint32_t id = *(const volatile uint32_t *)((uintptr_t)ev + 4u);

    if (s->skip_first_menu && (id == KEY_CORE_MENU_POST || id == KEY_MENU_EVENT)) {
        if (id == KEY_CORE_MENU_POST) {
            *(volatile uint32_t *)((uintptr_t)ev + 4u) = KEY_MENU_EVENT;
        }
        s->skip_first_menu = 0u;
        set_pend(s);
        ring_push(s, 1u, id);
        return 0u;
    }

    if (!s->open) {
        return match_rel_swallow(s, id);
    }

    /* Sony posts one 0x11012xxx dial-position event when returning from MENU -> Live View (mode_evt
     * stores it cleanly just like RecipeLab); only a different one or 0x15070050 means dial moved. */
    if ((id & 0xfffff000u) == 0x11012000u) {
        if (!s->mode_evt) {
            s->mode_evt = id;
            ring_push(s, 5u, id);
            return 0u;
        }
        if (id != s->mode_evt) {
            s->skip_first_menu = 0u;
            s->open = 0u;
            s->need_clear = 1u;
            set_pend(s);
            ring_push(s, 6u, id);
            return 0u;
        }
        return 0u;
    }
    if (id == 0x15070050u) {
        s->skip_first_menu = 0u;
        s->open = 0u;
        s->need_clear = 1u;
        set_pend(s);
        ring_push(s, 7u, id);
        return 0u;
    }

    if (id == KEY_LEFT_PRESS || id == KEY_LEFT_HOLD || id == KEY_UP_PRESS || id == KEY_UP_HOLD) {
        s->skip_first_menu = 0u;
        s->swallow_rel_mask |= (uint8_t)((id == KEY_LEFT_PRESS || id == KEY_LEFT_HOLD) ? 1u : 4u);
        s->page = (uint8_t)(s->page == 0u ? (ABOUT_NUM_PAGES - 1u) : (s->page - 1u));
        set_pend(s);
        ring_push(s, 2u, ((uint32_t)s->page << 24) | (id & 0xffffu));
        return 1u;
    }
    if (id == KEY_RIGHT_PRESS || id == KEY_RIGHT_HOLD || id == KEY_DOWN_PRESS || id == KEY_DOWN_HOLD) {
        s->skip_first_menu = 0u;
        s->swallow_rel_mask |= (uint8_t)((id == KEY_RIGHT_PRESS || id == KEY_RIGHT_HOLD) ? 2u : 8u);
        s->page = (uint8_t)((s->page + 1u >= ABOUT_NUM_PAGES) ? 0u : (s->page + 1u));
        set_pend(s);
        ring_push(s, 2u, ((uint32_t)s->page << 24) | (id & 0xffffu));
        return 1u;
    }
    if (id == KEY_LEFT_REL || id == KEY_RIGHT_REL || id == KEY_UP_REL || id == KEY_DOWN_REL) {
        (void)match_rel_swallow(s, id);
        return 1u;
    }
    if (id == KEY_ENTER_PRESS) {
        s->skip_first_menu = 0u;
        s->swallow_rel_mask |= 16u;
        s->open = 0u;
        s->need_clear = 1u;
        set_pend(s);
        ring_push(s, 3u, id);
        return 1u;
    }
    if (id == KEY_ENTER_REL) {
        (void)match_rel_swallow(s, id);
        return 1u;
    }
    if (id == KEY_MENU_EVENT) {
        s->skip_first_menu = 0u;
        s->open = 0u;
        s->need_clear = 1u;
        set_pend(s);
        ring_push(s, 4u, id);
        return 0u;
    }
    if ((id & 0xffff0000u) == 0x15010000u) {
        ring_push(s, 8u, id);
        /* Close cleanly on S1/S2 shutter or unhandled button presses (MOVIE, PB, DISP, Fn, etc.) */
        if ((id & 0xfu) != 0x1u) {
            s->skip_first_menu = 0u;
            s->open = 0u;
            s->need_clear = 1u;
            set_pend(s);
        }
    }
    return 0u;
}

__attribute__((used))
void about_life(int on) {
    volatile struct about_state *s = AS;
    if (!on) {
        if (s->magic == ABOUT_MAGIC) {
            if (s->open) set_pend(s);
            s->open = 0u;
            s->skip_first_menu = 0u;
            s->need_clear = 0u;
            if (s->pr_in_chain && s->gfxeng) {
                pr_hub_unregister((uint8_t *)(uintptr_t)s->gfxeng, PR_HUB_SLOT_ABOUT);
            }
            s->pr_in_chain = 0u;
        }
        return;
    }

    if (s->magic != ABOUT_MAGIC) {
        for (uint32_t i = 0u; i < sizeof(struct about_state); i++) {
            ((volatile uint8_t *)s)[i] = 0u;
        }
        s->magic = ABOUT_MAGIC;
        s->pr_ok = (uint8_t)fp_match(about_obj_api[1], POSTRENDER_FP, 16);
        s->redraw_ok = (uint8_t)fp_match(about_obj_api[7], REDRAW_FP, 32);
        if (fp_match(about_obj_api[8], PEND_FP, 48)) {
            uint32_t rva = (about_obj_api[8] & ~1u) - PEND_RENDER_BACK;
            if (fp_match(rva, RENDER_FP, 36)) {
                s->pend = (about_obj_api[8] & ~1u) + PEND_BYTE_FWD;
            }
        }
        log_line_now("ab_fp", ((uint32_t)s->pr_ok << 8) | ((uint32_t)s->redraw_ok << 4) | (s->pend ? 1u : 0u));
    }

    if (!s->pr_ok) return;

    if (!s->pr_in_chain) {
        void *(*get_inst)(void) = (void *(*)(void))about_obj_api[0];
        uint8_t *ge = (uint8_t *)get_inst();
        if (!ge) return;
        s->gfxeng = (uint32_t)(uintptr_t)ge;
        if (!pr_hub_register(ge, PR_HUB_SLOT_ABOUT, (uint32_t)(uintptr_t)&about_post_render_cb)) {
            return;
        }
        s->pr_in_chain = 1u;
    }

    s->page = 0u;
    s->drawn_page = 0u;
    s->mode_evt = 0u;
    s->skip_first_menu = 1u;
    s->skip_frames = 0u;
    s->swallow_rel_mask = 0u;
    s->need_clear = 0u;
    s->clr_left = 0u;
    __sync_synchronize();
    s->open = 1u;
    __sync_synchronize();
    trigger_clear_ui(s);
    log_line_now("ab_open", s->pend);
}
