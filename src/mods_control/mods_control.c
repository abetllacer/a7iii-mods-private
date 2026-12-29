/* mods_control.c -> ModsControl.mod ("  MODS Control").
 * Sony A7 III (ILCE-7M3 FW 4.04) MLV2 SMOD v2 (--action + RLC1, 1 key hook, PRH1 slot 7).
 *
 * Opens a custom full-screen 640x480 Cinema MODS dashboard (Privacy-Notice / AboutCredits GPU modal style)
 * organized cleanly into Option 1's 4 workflow tabs:
 *   Tab 1 (REC):   Open Gate 3:2, 6K 24p/30p, XAVC S-I, Pro 422 Advanced, Cine Clean NR, Face Track 120p
 *   Tab 2 (MON):   Cinema HUD, False Color
 *   Tab 3 (COL):   Film Sims 3D, Recipe Lab, Arri Curves
 *   Tab 4 (SYS):   Full Touch Menu, Mods Tab Look, About & Credits (+ any extra mods)
 *
 * Talks cleanly to core.bin via MlModsApi in ShimState (+0x100): zero /dev/mem writes, zero background threads.
 * EventManager::push hook (+0x30) only enqueues D-pad/SET/MENU into a lock-free ring and sets *pend = 1;
 * all toggles, sub-option updates, action launches, and GPU draws run safely on GraphicsEngine's UI thread.
 */
#include <stdint.h>
#include "../cinema_common/cinema_pr_hub.h"
#include "mlv2_core/mlv2.h"
#include "mc_data.h"

#define MC_MAGIC          0x4D43544Cu /* "MCTL" */
#define MC_LOG            "/tmp_bt/mods/mods_control.log"
#define PR_HUB_SLOT_MC    7u          /* 0 HUD, 1 RL, 2 FS3D, 3 AC, 4 About, 5 FC, 6 OG, 7 MC */
#define CANVAS_IN_SCENE   0x404u
#define OSD_W             640u
#define OSD_H             480u
#define CLR_RENDERS       4u
#define RING_N            32u
#define LOG_CAP           160u
#define MC_MAX_MODS       16u
#define MC_MAX_PER_TAB    12u
#define MC_ITEM_ABOUT     0xfeu
#define MC_LEFT_ROWS      5u
#define MC_INS_ROWS       5u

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
#define KEY_S1_LOCK_PRESS  0x15010022u  /* Half-shutter (KEY_TACT_LOCK press on ILCE-7M3) */
#define KEY_S1_PRESS       0x15010042u  /* Half-shutter (KEY_TACT_FOCUS press) */
#define KEY_S1_ALT1_PRESS  0x15010252u  /* Half-shutter alias */
#define KEY_S1_ALT2_PRESS  0x150102b2u  /* Half-shutter alias */
#define KEY_S2_PRESS       0x15010032u  /* Full-shutter (KEY_TACT_CAP press) */

enum { EVK_NONE = 0, EVK_UP = 1, EVK_DOWN = 2, EVK_LEFT = 3, EVK_RIGHT = 4, EVK_SET = 5, EVK_BACK = 6 };

typedef struct { uint8_t r, g, b, a; } mc_color_t;
typedef struct { int16_t x, y, w, h; } mc_rect_t;

struct mc_state {
    uint32_t magic;
    uint32_t pend;
    uint32_t gfxeng;
    uint32_t mode_evt;
    uint8_t  pr_ok;
    uint8_t  redraw_ok;
    uint8_t  pr_in_chain;
    uint8_t  api_ok;
    uint8_t  open;
    uint8_t  focus;            /* 0 = Screen 1 Tab List, 1 = Screen 2 Mod Settings */
    uint8_t  about_open;
    uint8_t  about_page;
    uint8_t  tab;              /* 0..3 */
    uint8_t  ins_row;          /* 0 = Power, 1..sub_count = Option */
    int8_t   pending_action;   /* >= 0: core mod index to launch after closing */
    uint8_t  skip_first_menu;
    uint8_t  skip_frames;
    uint8_t  need_clear;
    uint8_t  clr_left;
    uint8_t  swallow_rel_mask;
    uint8_t  ring_w;
    uint8_t  ring_r;
    uint8_t  log_lines;
    uint8_t  ins_scroll;
    uint8_t  guide_open;
    uint8_t  max_draw_ms;
    uint8_t  perf_frames;
    uint8_t  open_clr;
    uint32_t last_render_ms;
    uint32_t max_gap_ms;
    uint8_t  tab_sel[4];
    uint8_t  tab_scroll[4];
    uint8_t  tab_n[4];
    uint8_t  tab_items[4][MC_MAX_PER_TAB];
    uint8_t  ring_k[RING_N];
    uint32_t ring_v[RING_N];
    uint32_t max_input_ms, max_action_ms;
    uint8_t peak_queue, dropped;
};

_Static_assert(sizeof(struct mc_state) <= 512, "mc_state must fit --bss 512");
extern uint8_t __smod_bss[] __attribute__((visibility("hidden")));
#define MS ((volatile struct mc_state *)__smod_bss)

extern const uint32_t mc_api[] __attribute__((visibility("hidden")));

/* Exact FW 4.04 libObj.so signatures (verified with AboutCredits / CinemaHUD) */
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
    int fd = (int)pr_sc3(5L /* open */, (long)MC_LOG, 0x441L /* O_WRONLY|O_CREAT|O_APPEND */, 0644L);
    if (fd >= 0) {
        pr_sc3(4L /* write */, (long)fd, (long)buf, (long)n);
        pr_sc3(6L /* close */, (long)fd, 0L, 0L);
    }
}

static uint32_t fp_match(uint32_t fn_addr, const uint8_t *exp, int len) {
    const volatile uint8_t *p = (const volatile uint8_t *)(uintptr_t)(fn_addr & ~1u);
    for (int i = 0; i < len; i++) {
        if (p[i] != exp[i]) return 0u;
    }
    return 1u;
}

static const MlModsApi *get_mapi(void) {
    uintptr_t slot_addr = (uintptr_t)mc_api[9];
    if (slot_addr < 0x00010000u) return (const MlModsApi *)0;
    const volatile ShimState *shim = *(const volatile ShimState *const volatile *)slot_addr;
    if (!shim || (uintptr_t)shim < 0x00010000u || shim->magic != MLV2_SHIM_MAGIC) return (const MlModsApi *)0;
    const MlModsApi *api = (const MlModsApi *)((const volatile uint8_t *)shim + MLV2_MAPI_OFF);
    if (api->magic != MLV2_MAPI_MAGIC || api->version != 1u) return (const MlModsApi *)0;
    if (!api->count || !api->info || !api->sub_info || !api->toggle || !api->set_sub || !api->action) {
        return (const MlModsApi *)0;
    }
    return api;
}

static int starts_with(const char *s, const char *pfx) {
    while (*pfx) {
        char a = *s++;
        char b = *pfx++;
        if (a >= 'a' && a <= 'z') a = (char)(a - 32);
        if (b >= 'a' && b <= 'z') b = (char)(b - 32);
        if (a != b) return 0;
    }
    return 1;
}

static uint32_t mc_now_ms(void) {
    long ts[2] = { 0L, 0L };
    if (pr_sc3(263L /* __NR_clock_gettime */, 1L /* CLOCK_MONOTONIC */, (long)ts, 0) < 0) return 0u;
    return (uint32_t)((uint32_t)ts[0] * 1000u + (uint32_t)ts[1] / 1000000u);
}

static void ring_push(volatile struct mc_state *s, uint8_t kind, uint32_t val) {
    uint8_t w = s->ring_w;
    uint8_t next = (uint8_t)((w + 1u) & (RING_N - 1u));
    if (next == s->ring_r) {
        if (s->dropped < 255u) s->dropped++;
        return;
    }
    uint8_t depth = (uint8_t)((next - s->ring_r) & (RING_N - 1u));
    if (depth > s->peak_queue) s->peak_queue = depth;
    s->ring_k[w] = kind;
    s->ring_v[w] = val;
    s->ring_w = next;
}

static void set_pend(volatile struct mc_state *s) {
    if (s->pend) {
        volatile uint8_t *pend = (volatile uint8_t *)(uintptr_t)s->pend;
        if (*pend == 0u) *pend = 1u;
    }
}

static void trigger_clear_ui(volatile struct mc_state *s) {
    if (s->pend || s->redraw_ok) {
        s->clr_left = CLR_RENDERS;
        set_pend(s);
    }
}

static int mc_is_shutter_ev(uint32_t id) {
    return id == KEY_S1_LOCK_PRESS || id == KEY_S1_PRESS || id == KEY_S2_PRESS
        || id == KEY_S1_ALT1_PRESS || id == KEY_S1_ALT2_PRESS;
}

__attribute__((used))
uint32_t mc_ws_should_skip(void) {
    volatile struct mc_state *s = MS;
    if (s->magic != MC_MAGIC) return 0u;
    return (s->open && !s->skip_first_menu && !s->need_clear && !s->clr_left) ? 1u : 0u;
}

/* Classify loaded core.bin mods into Option 1's 4 tabs cleanly. */
static void mc_sync_tabs(volatile struct mc_state *s, const MlModsApi *api) {
    uint32_t n = api->count();
    if (n > MC_MAX_MODS) n = MC_MAX_MODS;

    for (uint32_t t = 0u; t < 4u; t++) s->tab_n[t] = 0u;

    /* Exact Option 1 ordered rules: { tab_idx, name_prefix } (inline char array -> 0 ABS32 relocs) */
    static const struct { uint8_t tab; char pfx[14]; } RULES[13] = {
        { 0u, "Open Gate" },
        { 0u, "6K " },
        { 0u, "XAVC S-I" },
        { 0u, "Pro 422" },
        { 0u, "Cine Clean" },
        { 0u, "Face Track" },
        { 1u, "Cinema HUD" },
        { 1u, "False Color" },
        { 2u, "Film Sims" },
        { 2u, "Recipe Lab" },
        { 2u, "Arri Curves" },
        { 3u, "Full Touch" },
        { 3u, "Mods Tab" },
    };

    uint8_t used[MC_MAX_MODS];
    char names[MC_MAX_MODS][32];
    uint8_t flags[4];
    for (uint32_t i = 0u; i < n; i++) {
        used[i] = 0u;
        names[i][0] = 0;
        if (!api->info(i, names[i], flags)) {
            used[i] = 1u;
            continue;
        }
        /* Hide self & standalone About & Credits (embedded directly in Tab 4) */
        if (starts_with(names[i], "  MODS Control") || starts_with(names[i], "About & Credits")) {
            used[i] = 1u;
        }
    }

    for (uint32_t r = 0u; r < 13u; r++) {
        uint8_t t = RULES[r].tab;
        for (uint32_t i = 0u; i < n; i++) {
            if (used[i]) continue;
            if (starts_with(names[i], RULES[r].pfx)) {
                if (s->tab_n[t] < MC_MAX_PER_TAB) {
                    s->tab_items[t][s->tab_n[t]++] = (uint8_t)i;
                }
                used[i] = 1u;
                break;
            }
        }
    }

    /* Built-in About & Credits viewer in Tab 4 */
    if (s->tab_n[3] < MC_MAX_PER_TAB) {
        s->tab_items[3][s->tab_n[3]++] = MC_ITEM_ABOUT;
    }

    /* Any unrecognized mod goes at the end of Tab 4 so nothing is hidden */
    for (uint32_t i = 0u; i < n; i++) {
        if (!used[i] && s->tab_n[3] < MC_MAX_PER_TAB) {
            s->tab_items[3][s->tab_n[3]++] = (uint8_t)i;
        }
    }

    for (uint32_t t = 0u; t < 4u; t++) {
        if (s->tab_n[t] == 0u) {
            s->tab_sel[t] = 0u;
            s->tab_scroll[t] = 0u;
        } else {
            if (s->tab_sel[t] >= s->tab_n[t]) s->tab_sel[t] = (uint8_t)(s->tab_n[t] - 1u);
            if (s->tab_sel[t] < s->tab_scroll[t]) s->tab_scroll[t] = s->tab_sel[t];
            if (s->tab_sel[t] >= (uint8_t)(s->tab_scroll[t] + MC_LEFT_ROWS))
                s->tab_scroll[t] = (uint8_t)(s->tab_sel[t] - MC_LEFT_ROWS + 1u);
        }
    }
}

static void clamp_tab_scroll(volatile struct mc_state *s, uint8_t t) {
    uint8_t cnt = s->tab_n[t];
    if (cnt <= MC_LEFT_ROWS) { s->tab_scroll[t] = 0u; return; }
    if (s->tab_sel[t] < s->tab_scroll[t]) s->tab_scroll[t] = s->tab_sel[t];
    if (s->tab_sel[t] >= (uint8_t)(s->tab_scroll[t] + MC_LEFT_ROWS))
        s->tab_scroll[t] = (uint8_t)(s->tab_sel[t] - MC_LEFT_ROWS + 1u);
    if (s->tab_scroll[t] > (uint8_t)(cnt - MC_LEFT_ROWS))
        s->tab_scroll[t] = (uint8_t)(cnt - MC_LEFT_ROWS);
}

static void clamp_ins_scroll(volatile struct mc_state *s, uint8_t total_rows) {
    if (total_rows <= MC_INS_ROWS) { s->ins_scroll = 0u; return; }
    if (s->ins_row < s->ins_scroll) s->ins_scroll = s->ins_row;
    if (s->ins_row >= (uint8_t)(s->ins_scroll + MC_INS_ROWS))
        s->ins_scroll = (uint8_t)(s->ins_row - MC_INS_ROWS + 1u);
    if (s->ins_scroll > (uint8_t)(total_rows - MC_INS_ROWS))
        s->ins_scroll = (uint8_t)(total_rows - MC_INS_ROWS);
}

static uint8_t guide_index_for_name(const char *nm);

/* Process queued button events safely on GraphicsEngine's UI thread. */
static void mc_process_inputs(volatile struct mc_state *s, const MlModsApi *api) {
    /* Drain navigation together, but only one lifecycle/config call per
     * render. Snapshot the write cursor so input cannot starve drawing. */
    uint8_t stop = s->ring_w;
    while (s->ring_r != stop) {
        uint8_t r = s->ring_r;
        uint8_t k = s->ring_k[r];
        s->ring_r = (uint8_t)((r + 1u) & (RING_N - 1u));

        if (!s->open) continue;

        if (s->about_open) {
            if (k == EVK_LEFT || k == EVK_UP) {
                s->about_page = (uint8_t)(s->about_page == 0u ? (MC_ABOUT_PAGES - 1u) : (s->about_page - 1u));
            } else if (k == EVK_RIGHT || k == EVK_DOWN) {
                s->about_page = (uint8_t)((s->about_page + 1u >= MC_ABOUT_PAGES) ? 0u : (s->about_page + 1u));
            } else if (k == EVK_SET || k == EVK_BACK) {
                s->about_open = 0u;
            }
            continue;
        }

        if (s->guide_open) {
            if (k == EVK_SET || k == EVK_BACK) {
                s->guide_open = 0u;
            }
            continue;
        }

        uint8_t t = s->tab < 4u ? s->tab : 0u;
        uint8_t cnt = s->tab_n[t];
        uint8_t item = (cnt > 0u && s->tab_sel[t] < cnt) ? s->tab_items[t][s->tab_sel[t]] : 0xffu;

        if (s->focus == 0u) {
            if (k == EVK_LEFT) {
                s->tab = (uint8_t)(t == 0u ? 3u : (t - 1u));
                s->ins_row = 0u;
                s->ins_scroll = 0u;
            } else if (k == EVK_RIGHT) {
                s->tab = (uint8_t)((t + 1u) & 3u);
                s->ins_row = 0u;
                s->ins_scroll = 0u;
            } else if (k == EVK_UP && cnt > 0u) {
                s->tab_sel[t] = (uint8_t)(s->tab_sel[t] == 0u ? (cnt - 1u) : (s->tab_sel[t] - 1u));
                clamp_tab_scroll(s, t);
                s->ins_row = 0u;
                s->ins_scroll = 0u;
            } else if (k == EVK_DOWN && cnt > 0u) {
                s->tab_sel[t] = (uint8_t)((s->tab_sel[t] + 1u >= cnt) ? 0u : (s->tab_sel[t] + 1u));
                clamp_tab_scroll(s, t);
                s->ins_row = 0u;
                s->ins_scroll = 0u;
            } else if (k == EVK_SET && item != 0xffu) {
                if (item == MC_ITEM_ABOUT) {
                    s->about_open = 1u;
                    s->about_page = 0u;
                } else {
                    char nm[32];
                    uint8_t fl[4];
                    if (api->info(item, nm, fl)) {
                        uint8_t is_act = (fl[2] & 16u) ? 1u : 0u;
                        if (is_act) {
                            /* Interactive pickers (Film Sims 3D, Recipe Lab) launch immediately */
                            s->pending_action = (int8_t)item;
                            s->open = 0u;
                            s->need_clear = 1u;
                        } else {
                            /* Single-switch & multi-option mods open Screen 2 (Power + Guide/Options) */
                            s->focus = 1u;
                            s->ins_row = 0u;
                            s->ins_scroll = 0u;
                            s->guide_open = 0u;
                        }
                    }
                }
            }
            continue;
        }

        /* Screen 2 (focus == 1): Dedicated Full-Screen Mod Settings */
        if (k == EVK_BACK) {
            s->focus = 0u;
            s->ins_row = 0u;
            s->ins_scroll = 0u;
            s->guide_open = 0u;
            continue;
        }
        if (item == 0xffu || item == MC_ITEM_ABOUT) {
            s->focus = 0u;
            continue;
        }
        char nm[32];
        uint8_t fl[4];
        if (!api->info(item, nm, fl)) {
            s->focus = 0u;
            continue;
        }
        uint8_t sc = fl[3];
        if (sc == 0u) {
            /* Single-switch mod: Power [ON/OFF] + inline guide card; SET/L/R toggles Power cleanly */
            s->ins_row = 0u;
            s->ins_scroll = 0u;
            if ((k == EVK_LEFT || k == EVK_RIGHT || k == EVK_SET) && !fl[1]) {
                (void)api->toggle(item);
                return;
            }
            continue;
        }
        uint8_t has_guide = (guide_index_for_name(nm) != 0xffu) ? 1u : 0u;
        uint8_t max_row = (uint8_t)(sc + (has_guide ? 1u : 0u));
        if (s->ins_row > max_row) s->ins_row = max_row;
        if (k == EVK_UP) {
            s->ins_row = (uint8_t)(s->ins_row == 0u ? max_row : (s->ins_row - 1u));
            clamp_ins_scroll(s, (uint8_t)(max_row + 1u));
        } else if (k == EVK_DOWN) {
            s->ins_row = (uint8_t)(s->ins_row >= max_row ? 0u : (s->ins_row + 1u));
            clamp_ins_scroll(s, (uint8_t)(max_row + 1u));
        } else if (k == EVK_LEFT || k == EVK_RIGHT || k == EVK_SET) {
            if (has_guide && s->ins_row == max_row) {
                if (k == EVK_SET || k == EVK_RIGHT) s->guide_open = 1u;
            } else if (s->ins_row == 0u) {
                if (!fl[1]) {
                    (void)api->toggle(item);
                    return;
                }
            } else {
                uint8_t si = (uint8_t)(s->ins_row - 1u);
                char lbl[24], val[18];
                uint8_t cur_cnt[2];
                if (api->sub_info(item, si, lbl, cur_cnt, val) && cur_cnt[1] > 0u) {
                    uint8_t cur = cur_cnt[0], oc = cur_cnt[1];
                    uint8_t nxt = (k == EVK_LEFT)
                        ? (uint8_t)(cur == 0u ? (oc - 1u) : (cur - 1u))
                        : (uint8_t)((cur + 1u >= oc) ? 0u : (cur + 1u));
                    (void)api->set_sub(item, si, nxt);
                    return;
                }
            }
        }
    }
}

/* ---------------- GPU drawing primitives ---------------- */
static void fill_rect(void *canvas, int x, int y, int w, int h, const mc_color_t *col) {
    if (w <= 0 || h <= 0) return;
    mc_rect_t r = { (int16_t)x, (int16_t)y, (int16_t)w, (int16_t)h };
    void (*fn)(void *, const mc_color_t *, const mc_rect_t *) =
        (void (*)(void *, const mc_color_t *, const mc_rect_t *))mc_api[6];
    fn(canvas, col, &r);
}

static void draw_str_n(void *canvas, int x, int y, const char *s, const mc_color_t *col, int sx, int sy, int track, int max_ch) {
    int xx = x, n = 0;
    while (*s && n < max_ch) {
        uint8_t ch = (uint8_t)(*s++);
        if (ch >= 0x20u && ch < 0x7fu) {
            mc_glyph_t g = mc_glyph_meta[ch - 0x20u];
            for (uint8_t i = 0u; i < g.cnt; i++) {
                mc_rle_t r = mc_glyph_rects[g.off + i];
                fill_rect(canvas, xx + (int)r.x * sx, y + (int)r.y * sy, (int)r.w * sx, (int)r.h * sy, col);
            }
            xx += ((int)g.adv + track) * sx;
        } else {
            xx += (5 + track) * sx;
        }
        n++;
    }
}

static int u32_div_int(uint32_t num, uint32_t den) {
    int q = 0;
    if (den == 0u) return 0;
    while (num >= den) { num -= den; q++; }
    return q;
}

static int str_px_w(const char *s, int sx, int track, int max_ch) {
    int w = 0, n = 0;
    while (*s && n < max_ch) {
        uint8_t ch = (uint8_t)(*s++);
        if (ch >= 0x20u && ch < 0x7fu) {
            w += ((int)mc_glyph_meta[ch - 0x20u].adv + track) * sx;
        } else {
            w += (5 + track) * sx;
        }
        n++;
    }
    if (n > 0) w -= track * sx;
    return w;
}

static int tok_is(const char *p, int len, const char *w) {
    int i = 0;
    while (i < len && w[i] && p[i] == w[i]) i++;
    return i == len && w[i] == 0;
}

/* Format legacy ALL-CAPS .mod strings into clean mixed-case UI text, keeping acronyms intact. */
static void format_ui_str(const char *src, char *dst, int cap) {
    static const char CC[] = "Cine Clean";
    int is_cc = 1;
    for (int i = 0; i < 10; i++) { if (src[i] != CC[i]) { is_cc = 0; break; } }
    if (is_cc && cap >= 18) {
        static const char BETA[] = "Cine Clean (BETA)";
        for (int i = 0; i < 18; i++) dst[i] = BETA[i];
        return;
    }
    int di = 0, si = 0;
    while (src[si] && di + 1 < cap) {
        char c = src[si];
        if (!((c >= 'A' && c <= 'Z') || (c >= 'a' && c <= 'z') || (c >= '0' && c <= '9'))) {
            dst[di++] = c;
            si++;
            continue;
        }
        int ws = si;
        while (src[si] && ((src[si] >= 'A' && src[si] <= 'Z') ||
                           (src[si] >= 'a' && src[si] <= 'z') ||
                           (src[si] >= '0' && src[si] <= '9'))) {
            si++;
        }
        int wl = si - ws;
        int all_upper_or_dig = 1, has_alpha = 0, all_dig_then_p = 0;
        for (int k = 0; k < wl; k++) {
            char ch = src[ws + k];
            if (ch >= 'a' && ch <= 'z') all_upper_or_dig = 0;
            if ((ch >= 'A' && ch <= 'Z') || (ch >= 'a' && ch <= 'z')) has_alpha = 1;
        }
        if (wl >= 2 && src[ws + wl - 1] == 'P' && src[ws] >= '0' && src[ws] <= '9') {
            all_dig_then_p = 1;
            for (int k = 0; k < wl - 1; k++) {
                if (src[ws + k] < '0' || src[ws + k] > '9') all_dig_then_p = 0;
            }
        }
        int keep_upper = (wl <= 1) ||
            tok_is(&src[ws], wl, "NR") || tok_is(&src[ws], wl, "LV") ||
            tok_is(&src[ws], wl, "HD") || tok_is(&src[ws], wl, "AF") ||
            tok_is(&src[ws], wl, "HUD") || tok_is(&src[ws], wl, "LUT") ||
            tok_is(&src[ws], wl, "HDMI") || tok_is(&src[ws], wl, "XAVC") ||
            tok_is(&src[ws], wl, "ARRI") || tok_is(&src[ws], wl, "USB") ||
            tok_is(&src[ws], wl, "OG") || tok_is(&src[ws], wl, "ISO") ||
            tok_is(&src[ws], wl, "SD") || tok_is(&src[ws], wl, "WB") ||
            tok_is(&src[ws], wl, "R726") || tok_is(&src[ws], wl, "FPS") ||
            tok_is(&src[ws], wl, "II") || tok_is(&src[ws], wl, "III") ||
            (wl == 2 && src[ws] >= '0' && src[ws] <= '9' && src[ws + 1] == 'K') ||
            (wl >= 2 && src[ws] >= '0' && src[ws] <= '9' && src[ws + wl - 1] == 'M');

        for (int k = 0; k < wl && di + 1 < cap; k++) {
            char ch = src[ws + k];
            if (all_dig_then_p && k == wl - 1) {
                ch = 'p';
            } else if (all_upper_or_dig && has_alpha && !keep_upper && k > 0 && ch >= 'A' && ch <= 'Z') {
                ch = (char)(ch + 32);
            }
            dst[di++] = ch;
        }
    }
    dst[di] = 0;
}

static mc_color_t tab_accent(uint32_t t) {
    if (t == 0u) return (mc_color_t){ 0xf5u, 0x9eu, 0x0bu, 0xffu }; /* amber */
    if (t == 1u) return (mc_color_t){ 0x22u, 0xd3u, 0xeeu, 0xffu }; /* cyan */
    if (t == 2u) return (mc_color_t){ 0xc0u, 0x84u, 0xfcu, 0xffu }; /* violet */
    return (mc_color_t){ 0x94u, 0xa3u, 0xb8u, 0xffu };              /* slate */
}

static uint8_t guide_index_for_name(const char *nm) {
    static const char PREFIXES[MC_GUIDE_COUNT][12] = {
        "Open Gate",
        "6K ",
        "XAVC S-I",
        "Pro 422",
        "Cine Clean",
        "Face Track",
        "Cinema HUD",
        "False Color",
        "Arri Curves",
        "Full Touch",
        "Mods Tab",
    };
    for (uint8_t i = 0u; i < MC_GUIDE_COUNT; i++) {
        if (starts_with(nm, PREFIXES[i])) return i;
    }
    return 0xffu;
}

static mc_color_t about_pal(uint8_t idx) {
    if (idx == MC_COL_MUTED) return (mc_color_t){ 0xa8u, 0xb2u, 0xc2u, 0xffu };
    if (idx == MC_COL_AMBER) return (mc_color_t){ 0xf5u, 0x9eu, 0x1eu, 0xffu };
    if (idx == MC_COL_CYAN)  return (mc_color_t){ 0x58u, 0xc8u, 0xe8u, 0xffu };
    if (idx == MC_COL_RED)   return (mc_color_t){ 0xf8u, 0x71u, 0x71u, 0xffu };
    return (mc_color_t){ 0xf0u, 0xf2u, 0xf6u, 0xffu };
}

static void draw_box_border(void *canvas, int x, int y, int w, int h, const mc_color_t *bg, const mc_color_t *bd) {
    fill_rect(canvas, x, y, w, h, bd);
    if (w > 2 && h > 2) fill_rect(canvas, x + 1, y + 1, w - 2, h - 2, bg);
}

static void draw_switch_pill(void *canvas, int x, int y, int on, int err, int is_act) {
    const mc_color_t on_bg   = { 0x10u, 0x4eu, 0x38u, 0xffu };
    const mc_color_t on_fg   = { 0x4au, 0xdeu, 0x80u, 0xffu };
    const mc_color_t off_bg  = { 0x2cu, 0x30u, 0x3au, 0xffu };
    const mc_color_t off_fg  = { 0x88u, 0x92u, 0xa4u, 0xffu };
    const mc_color_t act_bg  = { 0x42u, 0x2eu, 0x10u, 0xffu };
    const mc_color_t act_fg  = { 0xf5u, 0x9eu, 0x0bu, 0xffu };
    const mc_color_t err_bg  = { 0x50u, 0x16u, 0x16u, 0xffu };
    const mc_color_t err_fg  = { 0xf8u, 0x71u, 0x71u, 0xffu };

    if (err) {
        fill_rect(canvas, x, y, 36, 16, &err_bg);
        fill_rect(canvas, x + 6, y + 6, 24, 4, &err_fg);
        return;
    }
    if (is_act) {
        fill_rect(canvas, x, y, 36, 18, &act_bg);
        draw_str_n(canvas, x + 15, y - 2, ">", &act_fg, 1, 1, 0, 1);
        return;
    }
    if (on) {
        fill_rect(canvas, x, y, 36, 18, &on_bg);
        fill_rect(canvas, x + 19, y + 3, 13, 12, &on_fg);
    } else {
        fill_rect(canvas, x, y, 36, 18, &off_bg);
        fill_rect(canvas, x + 4, y + 3, 13, 12, &off_fg);
    }
}

static void draw_about_view(void *canvas, volatile struct mc_state *s) {
    const mc_color_t hdr   = { 0x1cu, 0x1cu, 0x1cu, 0xffu };
    const mc_color_t bdr   = { 0x44u, 0x44u, 0x44u, 0xffu };
    const mc_color_t fbdr  = { 0x34u, 0x34u, 0x34u, 0xffu };
    const mc_color_t amb   = { 0xe8u, 0x7au, 0x18u, 0xffu };
    const mc_color_t trk   = { 0x2au, 0x2au, 0x2au, 0xffu };
    const mc_color_t thm   = { 0x88u, 0x88u, 0x88u, 0xffu };
    const mc_color_t white = about_pal(MC_COL_WHITE);
    const mc_color_t muted = about_pal(MC_COL_MUTED);
    const mc_color_t amber = about_pal(MC_COL_AMBER);
    const mc_color_t bg    = { 0x14u, 0x14u, 0x14u, 0xf2u };

    draw_box_border(canvas, 20, 18, 600, 444, &bg, &bdr);
    fill_rect(canvas, 21, 19, 598, 42, &hdr);
    fill_rect(canvas, 21, 61, 598, 2,  &amb);

    uint32_t pg = s->about_page < MC_ABOUT_PAGES ? s->about_page : 0u;
    draw_str_n(canvas, 36, 26, "About & Credits", &white, 1, 1, 1, 20);
    char pg_lbl[6];
    pg_lbl[0] = (char)('1' + pg);
    pg_lbl[1] = '/';
    pg_lbl[2] = (char)('0' + MC_ABOUT_PAGES);
    pg_lbl[3] = 0;
    int pw = str_px_w(pg_lbl, 1, 1, 6);
    draw_str_n(canvas, 600 - pw, 26, pg_lbl, &amber, 1, 1, 1, 6);

    mc_page_t pm = mc_about_pages[pg];
    int y = (int)pm.y0;
    for (uint8_t i = 0u; i < pm.count; i++) {
        mc_line_t ln = mc_about_lines[pm.start_line + i];
        mc_color_t cl = about_pal(ln.col & 3u);
        draw_str_n(canvas, 40, y, &mc_text_pool[ln.text_off], &cl, 1, 1, 0, 44);
        y += (int)pm.dy;
    }

    int trk_h = 322;
    int thm_h = u32_div_int((uint32_t)trk_h, MC_ABOUT_PAGES);
    int thm_y = 76 + u32_div_int((uint32_t)(trk_h - thm_h) * pg, MC_ABOUT_PAGES > 1u ? (MC_ABOUT_PAGES - 1u) : 1u);
    fill_rect(canvas, 604, 76, 4, trk_h, &trk);
    fill_rect(canvas, 604, thm_y, 4, thm_h, &thm);
    fill_rect(canvas, 21, 422, 598, 39, &hdr);
    fill_rect(canvas, 21, 422, 598, 1, &fbdr);
    const char *fmsg = "L/R: Page   MENU: Back";
    int fw = str_px_w(fmsg, 1, 0, 32);
    draw_str_n(canvas, 320 - fw / 2, 429, fmsg, &muted, 1, 1, 0, 32);
}

static void draw_guide_lines(void *canvas, uint8_t gi, int x) {
    if (gi >= MC_GUIDE_COUNT) return;
    mc_page_t pm = mc_guide_pages[gi];
    int y = (int)pm.y0;
    for (uint8_t i = 0u; i < pm.count; i++) {
        mc_line_t ln = mc_about_lines[pm.start_line + i];
        mc_color_t cl = about_pal(ln.col & 7u);
        draw_str_n(canvas, x, y, &mc_text_pool[ln.text_off], &cl, 1, 1, 0, 48);
        y += (int)pm.dy;
    }
}

static void draw_mod_settings(void *canvas, volatile struct mc_state *s, const MlModsApi *api,
                              uint8_t item, mc_color_t acc) {
    const mc_color_t bg      = { 0x12u, 0x12u, 0x12u, 0xf2u };
    const mc_color_t hdr     = { 0x1au, 0x1au, 0x1au, 0xffu };
    const mc_color_t bdr     = { 0x40u, 0x40u, 0x40u, 0xffu };
    const mc_color_t row_bg  = { 0x19u, 0x19u, 0x19u, 0xffu };
    const mc_color_t row_sel = { 0x26u, 0x26u, 0x26u, 0xffu };
    const mc_color_t info_bg = { 0x16u, 0x16u, 0x16u, 0xffu };
    const mc_color_t trk     = { 0x28u, 0x28u, 0x28u, 0xffu };
    const mc_color_t white   = { 0xf0u, 0xf3u, 0xf8u, 0xffu };
    const mc_color_t muted   = { 0x94u, 0xa3u, 0xb8u, 0xffu };
    const mc_color_t gold    = { 0xfau, 0xccu, 0x15u, 0xffu };
    const mc_color_t cyan    = { 0x22u, 0xd3u, 0xeeu, 0xffu };

    char nm[32], fnm[32];
    uint8_t fl[4];
    if (!api->info(item, nm, fl)) return;
    format_ui_str(nm, fnm, 32);
    uint8_t sc = fl[3];
    uint8_t gi = guide_index_for_name(nm);
    uint8_t has_guide = (gi != 0xffu) ? 1u : 0u;

    draw_box_border(canvas, 12, 10, 616, 460, &bg, &bdr);
    fill_rect(canvas, 13, 11, 614, 42, &hdr);
    fill_rect(canvas, 13, 53, 614, 2, s->guide_open ? &cyan : &acc);

    /* Header: "< Mod Name" + badge */
    char hbuf[36];
    hbuf[0] = '<'; hbuf[1] = ' '; hbuf[2] = ' ';
    int hi = 3;
    for (int k = 0; fnm[k] && hi < 35; k++) hbuf[hi++] = fnm[k];
    hbuf[hi] = 0;
    draw_str_n(canvas, 24, 19, hbuf, s->guide_open ? &cyan : &acc, 1, 1, 1, 28);
    const char *rbadge = s->guide_open ? "Guide" : (sc == 0u ? "Switch" : "Settings");
    int sw = str_px_w(rbadge, 1, 0, 10);
    draw_str_n(canvas, 612 - sw, 19, rbadge, &muted, 1, 1, 0, 10);

    /* Screen 3: Dedicated Mod Guide Page */
    if (s->guide_open && has_guide) {
        draw_box_border(canvas, 24, 72, 592, 336, &info_bg, &bdr);
        draw_guide_lines(canvas, gi, 40);
        fill_rect(canvas, 13, 427, 614, 1, &bdr);
        const char *ghint = "ENTER or MENU: Back";
        int ghw = str_px_w(ghint, 1, 0, 28);
        draw_str_n(canvas, 320 - ghw / 2, 436, ghint, &muted, 1, 1, 0, 28);
        return;
    }

    /* Single-switch mod: Power [ON/OFF] + inline guide card directly below */
    if (sc == 0u) {
        draw_box_border(canvas, 24, 70, 592, 58, &row_sel, &gold);
        fill_rect(canvas, 24, 78, 4, 42, &gold);
        draw_str_n(canvas, 42, 86, "Power", &white, 1, 1, 0, 8);
        draw_switch_pill(canvas, 562, 90, fl[0], fl[1], 0);

        draw_box_border(canvas, 24, 142, 592, 266, &info_bg, &bdr);
        if (has_guide) {
            draw_guide_lines(canvas, gi, 40);
        } else {
            draw_str_n(canvas, 40, 166, "Press ENTER to toggle ON/OFF.", &muted, 1, 1, 0, 32);
        }

        fill_rect(canvas, 13, 427, 614, 1, &bdr);
        const char *shint = "ENTER: Toggle   MENU: Back";
        int shw = str_px_w(shint, 1, 0, 32);
        draw_str_n(canvas, 320 - shw / 2, 436, shint, &muted, 1, 1, 0, 32);
        return;
    }

    /* Multi-option mod: Power + Options + Mod Guide > row */
    uint8_t total_rows = (uint8_t)(1u + sc + has_guide);
    uint8_t scroll = s->ins_scroll;
    if (total_rows <= MC_INS_ROWS) scroll = 0u;
    else if (scroll > (uint8_t)(total_rows - MC_INS_ROWS)) scroll = (uint8_t)(total_rows - MC_INS_ROWS);
    uint8_t vis = total_rows < MC_INS_ROWS ? total_rows : MC_INS_ROWS;
    int card_w = (total_rows > MC_INS_ROWS) ? 578 : 592;

    for (uint8_t r = 0u; r < vis; r++) {
        uint8_t idx = (uint8_t)(scroll + r);
        int ry = 70 + (int)r * 68;
        int is_sel = (s->ins_row == idx);
        int is_guide_row = (has_guide && idx == (uint8_t)(sc + 1u));
        const mc_color_t *bd_col = is_guide_row ? &cyan : &gold;

        if (is_sel) {
            draw_box_border(canvas, 24, ry, card_w, 58, &row_sel, bd_col);
            fill_rect(canvas, 24, ry + 8, 4, 42, bd_col);
        } else {
            fill_rect(canvas, 24, ry, card_w, 58, &row_bg);
        }

        if (idx == 0u) {
            draw_str_n(canvas, 42, ry + 16, "Power", is_sel ? &white : &muted, 1, 1, 0, 8);
            draw_switch_pill(canvas, 24 + card_w - 54, ry + 20, fl[0], fl[1], 0);
        } else if (is_guide_row) {
            draw_str_n(canvas, 42, ry + 16, "Mod Guide, Restart & Conflicts", is_sel ? &white : &cyan, 1, 1, 0, 34);
            draw_str_n(canvas, 24 + card_w - 28, ry + 16, ">", is_sel ? &cyan : &muted, 1, 1, 0, 1);
        } else {
            uint8_t si = (uint8_t)(idx - 1u);
            char lbl[24], flbl[24], val[18], fval[18], disp[24];
            uint8_t oc[2];
            if (api->sub_info(item, si, lbl, oc, val)) {
                format_ui_str(lbl, flbl, 24);
                format_ui_str(val, fval, 18);
                draw_str_n(canvas, 42, ry + 16, flbl, is_sel ? &white : &muted, 1, 1, 0, 22);
                if (is_sel) {
                    int di = 0;
                    disp[di++] = '<'; disp[di++] = ' ';
                    for (int k = 0; fval[k] && di + 3 < 24; k++) disp[di++] = fval[k];
                    disp[di++] = ' '; disp[di++] = '>'; disp[di] = 0;
                } else {
                    int di = 0;
                    for (int k = 0; fval[k] && di + 1 < 24; k++) disp[di++] = fval[k];
                    disp[di] = 0;
                }
                int vw = str_px_w(disp, 1, 0, 24);
                draw_str_n(canvas, 24 + card_w - 18 - vw, ry + 16, disp, is_sel ? &gold : &white, 1, 1, 0, 24);
            }
        }
    }

    if (total_rows > MC_INS_ROWS) {
        int track_h = 330;
        int th = u32_div_int((uint32_t)track_h * MC_INS_ROWS, (uint32_t)total_rows);
        if (th < 32) th = 32;
        int ty = 70 + u32_div_int((uint32_t)(track_h - th) * (uint32_t)scroll, (uint32_t)(total_rows - MC_INS_ROWS));
        fill_rect(canvas, 610, 70, 4, track_h, &trk);
        fill_rect(canvas, 610, ty, 4, th, &acc);
    }

    fill_rect(canvas, 13, 427, 614, 1, &bdr);
    const char *hint = "U/D: Row   ENTER or L/R: Set   MENU: Back";
    int hw = str_px_w(hint, 1, 0, 44);
    draw_str_n(canvas, 320 - hw / 2, 436, hint, &muted, 1, 1, 0, 44);
}

static void draw_dashboard(void *canvas, volatile struct mc_state *s, const MlModsApi *api) {
    const mc_color_t bg      = { 0x12u, 0x12u, 0x12u, 0xf2u };
    const mc_color_t hdr     = { 0x1au, 0x1au, 0x1au, 0xffu };
    const mc_color_t bdr     = { 0x40u, 0x40u, 0x40u, 0xffu };
    const mc_color_t row_bg  = { 0x19u, 0x19u, 0x19u, 0xffu };
    const mc_color_t row_sel = { 0x24u, 0x24u, 0x24u, 0xffu };
    const mc_color_t trk     = { 0x28u, 0x28u, 0x28u, 0xffu };
    const mc_color_t white   = { 0xf0u, 0xf3u, 0xf8u, 0xffu };
    const mc_color_t muted   = { 0x94u, 0xa3u, 0xb8u, 0xffu };

    uint8_t cur_t = s->tab < 4u ? s->tab : 0u;
    mc_color_t acc = tab_accent(cur_t);
    uint8_t n_rows = s->tab_n[cur_t];
    uint8_t sel_r = s->tab_sel[cur_t] < n_rows ? s->tab_sel[cur_t] : 0u;
    uint8_t sel_item = n_rows > 0u ? s->tab_items[cur_t][sel_r] : 0xffu;

    /* Screen 2: Dedicated Mod Settings */
    if (s->focus == 1u && sel_item != 0xffu && sel_item != MC_ITEM_ABOUT) {
        draw_mod_settings(canvas, s, api, sel_item, acc);
        return;
    }

    /* Screen 1: Full-Width Tab Browser */
    draw_box_border(canvas, 12, 10, 616, 460, &bg, &bdr);
    fill_rect(canvas, 13, 11, 614, 38, &hdr);
    fill_rect(canvas, 13, 49, 614, 1, &bdr);

    draw_str_n(canvas, 24, 17, "Cinema Mods", &white, 1, 1, 1, 14);
    uint32_t total = api->count();
    char cnt_buf[8];
    cnt_buf[0] = (char)(total >= 10u ? '1' : ' ');
    cnt_buf[1] = (char)('0' + (total % 10u));
    cnt_buf[2] = '/'; cnt_buf[3] = '1'; cnt_buf[4] = '6'; cnt_buf[5] = 0;
    const char *cstr = cnt_buf[0] == ' ' ? &cnt_buf[1] : cnt_buf;
    int cw = str_px_w(cstr, 1, 0, 6);
    draw_str_n(canvas, 612 - cw, 17, cstr, &muted, 1, 1, 0, 6);

    static const char TAB_NAMES[4][8] = { "1 REC", "2 MON", "3 COL", "4 SYS" };
    for (uint32_t t = 0u; t < 4u; t++) {
        int tx = 24 + (int)t * 150;
        mc_color_t tc = tab_accent(t);
        int act = (t == cur_t);
        if (act) {
            draw_box_border(canvas, tx, 56, 142, 32, &row_sel, &tc);
            fill_rect(canvas, tx, 86, 142, 2, &tc);
        } else {
            fill_rect(canvas, tx, 56, 142, 32, &row_bg);
        }
        int tw = str_px_w(TAB_NAMES[t], 1, 1, 8);
        draw_str_n(canvas, tx + (142 - tw) / 2, 59, TAB_NAMES[t], act ? &tc : &muted, 1, 1, 1, 8);
    }

    uint8_t scroll = s->tab_scroll[cur_t];
    if (n_rows <= MC_LEFT_ROWS) scroll = 0u;
    else if (scroll > (uint8_t)(n_rows - MC_LEFT_ROWS)) scroll = (uint8_t)(n_rows - MC_LEFT_ROWS);
    uint8_t vis = n_rows < MC_LEFT_ROWS ? n_rows : MC_LEFT_ROWS;
    int card_w = (n_rows > MC_LEFT_ROWS) ? 578 : 592;

    for (uint8_t r = 0u; r < vis; r++) {
        uint8_t idx = (uint8_t)(scroll + r);
        int ry = 96 + (int)r * 64;
        int is_sel = (idx == sel_r);
        if (is_sel) {
            draw_box_border(canvas, 24, ry, card_w, 56, &row_sel, &acc);
            fill_rect(canvas, 24, ry + 8, 4, 40, &acc);
        } else {
            fill_rect(canvas, 24, ry, card_w, 56, &row_bg);
        }

        uint8_t item = s->tab_items[cur_t][idx];
        if (item == MC_ITEM_ABOUT) {
            draw_str_n(canvas, 42, ry + 15, "About & Credits", &white, 1, 1, 0, 22);
            draw_switch_pill(canvas, 24 + card_w - 54, ry + 19, 0, 0, 1);
        } else {
            char nm[32], fnm[32];
            uint8_t fl[4];
            if (api->info(item, nm, fl)) {
                format_ui_str(nm, fnm, 32);
                draw_str_n(canvas, 42, ry + 15, fnm, &white, 1, 1, 0, 28);
                draw_switch_pill(canvas, 24 + card_w - 86, ry + 19, fl[0], fl[1], 0);
                draw_str_n(canvas, 24 + card_w - 30, ry + 15, ">", is_sel ? &acc : &muted, 1, 1, 0, 1);
            }
        }
    }

    if (n_rows > MC_LEFT_ROWS) {
        int track_h = 312;
        int th = u32_div_int((uint32_t)track_h * MC_LEFT_ROWS, (uint32_t)n_rows);
        if (th < 32) th = 32;
        int ty = 96 + u32_div_int((uint32_t)(track_h - th) * (uint32_t)scroll, (uint32_t)(n_rows - MC_LEFT_ROWS));
        fill_rect(canvas, 610, 96, 4, track_h, &trk);
        fill_rect(canvas, 610, ty, 4, th, &acc);
    }

    if (cur_t == 3u) {
        const mc_color_t ok_col = { 0x34u, 0xd3u, 0x99u, 0xffu };
        draw_box_border(canvas, 24, 300, card_w, 44, &row_bg, &bdr);
        draw_str_n(canvas, 42, 310, "30min Limit Removed", &ok_col, 1, 1, 0, 22);
        const char *perm = "Permanent";
        int pw = str_px_w(perm, 1, 0, 10);
        draw_str_n(canvas, 24 + card_w - 18 - pw, 310, perm, &muted, 1, 1, 0, 10);
    }

    fill_rect(canvas, 13, 427, 614, 1, &bdr);
    const char *hint = "Nav   Tab   ENTER: Open   MENU: Exit";
    int hw = str_px_w(hint, 1, 0, 40);
    draw_str_n(canvas, 320 - hw / 2, 436, hint, &muted, 1, 1, 0, 40);
}

/* Registered in shared PRH1 slot 7 (0 background threads). */
__attribute__((used))
void mc_post_render_cb(void) {
    volatile struct mc_state *s = MS;
    if (s->magic != MC_MAGIC) return;

    if (!s->open && !s->need_clear && !s->clr_left && s->pending_action < 0) return;
    const MlModsApi *api = s->api_ok ? get_mapi() : (const MlModsApi *)0;
    if (api && s->ring_r != s->ring_w) {
        uint32_t t = mc_now_ms();
        mc_process_inputs(s, api);
        uint32_t elapsed = mc_now_ms() - t;
        if (elapsed > s->max_input_ms) s->max_input_ms = elapsed;
        if (s->open && s->ring_r != s->ring_w) set_pend(s);
    }

    if (s->pending_action >= 0) {
        uint8_t act_i = (uint8_t)s->pending_action;
        s->pending_action = -1;
        if (api) {
            uint32_t t = mc_now_ms();
            (void)api->action(act_i);
            uint32_t elapsed = mc_now_ms() - t;
            if (elapsed > s->max_action_ms) s->max_action_ms = elapsed;
        }
    }

    if (!s->open) {
        if (s->need_clear) {
            s->need_clear = 0u;
            s->open_clr = 0u;
            if (s->perf_frames) {
                uint32_t gd = s->max_gap_ms > 255u ? 255u : s->max_gap_ms;
                log_line_now("mc_perf", ((uint32_t)s->perf_frames << 16) | (gd << 8) | (uint32_t)s->max_draw_ms);
                log_line_now("mc_work", ((s->max_input_ms > 65535u ? 65535u : s->max_input_ms) << 16) |
                             (s->max_action_ms > 65535u ? 65535u : s->max_action_ms));
                log_line_now("mc_queue", ((uint32_t)s->peak_queue << 16) | s->dropped);
                s->perf_frames = 0u;
                s->max_draw_ms = 0u;
                s->max_gap_ms = 0u;
                s->last_render_ms = 0u;
            }
            trigger_clear_ui(s);
        }
        if (s->clr_left) {
            s->clr_left--;
            if (s->pend) {
                set_pend(s);
            } else if (s->redraw_ok) {
                ((void (*)(void))mc_api[7])();
            }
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

    uint32_t t0 = mc_now_ms();
    if (s->last_render_ms && t0 >= s->last_render_ms) {
        uint32_t gap = t0 - s->last_render_ms;
        if (gap > s->max_gap_ms) s->max_gap_ms = gap;
    }

    void *(*get_canvas)(void) = (void *(*)(void))mc_api[2];
    void *canvas = get_canvas();
    if (!canvas) return;

    uint8_t in_scene = (*(const volatile uint8_t *)((const uint8_t *)canvas + CANVAS_IN_SCENE)) & 1u;
    void (*set_scissor)(int16_t, int16_t, uint16_t, uint16_t) =
        (void (*)(int16_t, int16_t, uint16_t, uint16_t))mc_api[3];
    void (*begin_scene)(const void *) = (void (*)(const void *))mc_api[4];
    void (*end_scene)(void) = (void (*)(void))mc_api[5];

    set_scissor(0, 0, (uint16_t)OSD_W, (uint16_t)OSD_H);
    if (!in_scene) begin_scene((const void *)0);

    const mc_color_t outer_bg = { 0x0au, 0x0au, 0x0au, 0xe0u };
    fill_rect(canvas, 0, 0, OSD_W, OSD_H, &outer_bg);

    if (!api || s->about_open) {
        draw_about_view(canvas, s);
    } else {
        draw_dashboard(canvas, s, api);
    }

    if (!in_scene) end_scene();

    if (s->open_clr) {
        s->open_clr--;
        set_pend(s);
    }

    uint32_t t1 = mc_now_ms();
    s->last_render_ms = t1;
    uint32_t dt = (t1 >= t0) ? (t1 - t0) : 0u;
    if (dt > 255u) dt = 255u;
    if ((uint8_t)dt > s->max_draw_ms) s->max_draw_ms = (uint8_t)dt;
    if (s->perf_frames < 255u) s->perf_frames++;
}

static uint32_t match_rel_swallow(volatile struct mc_state *s, uint32_t id) {
    uint8_t bit = 0u;
    if (id == KEY_LEFT_REL)       bit = 1u;
    else if (id == KEY_RIGHT_REL) bit = 2u;
    else if (id == KEY_UP_REL)    bit = 4u;
    else if (id == KEY_DOWN_REL)  bit = 8u;
    else if (id == KEY_ENTER_REL) bit = 16u;
    if (!bit || !(s->swallow_rel_mask & bit)) return 0u;
    s->swallow_rel_mask &= (uint8_t)~bit;
    return 2u;
}

static uint32_t push_nav_key(volatile struct mc_state *s, uint8_t kind, uint8_t mask_bit, uint32_t id) {
    s->skip_first_menu = 0u;
    s->swallow_rel_mask |= mask_bit;
    set_pend(s);
    /* Coalesce auto-repeat HOLD ticks while an unrendered nav event is still queued to prevent overshoot. */
    if ((id & 0xfu) == 4u && s->ring_r != s->ring_w) {
        return 2u;
    }
    ring_push(s, kind, id);
    return 1u;
}

static void mc_close_clean(volatile struct mc_state *s) {
    s->skip_first_menu = 0u;
    s->open = 0u;
    s->open_clr = 0u;
    s->focus = 0u;
    s->about_open = 0u;
    s->guide_open = 0u;
    s->swallow_rel_mask = 0u;
    s->ring_w = 0u;
    s->ring_r = 0u;
    s->need_clear = 1u;
    set_pend(s);
}

/* Hook handler at libObj.so +0x863fb8 (EventManager::push + 0x30): ZERO syscalls inside mutex! */
__attribute__((used))
uint32_t mc_ev_push(void *mgr, void *ev, uint32_t notify) {
    (void)mgr;
    (void)notify;
    volatile struct mc_state *s = MS;
    if (s->magic != MC_MAGIC || !s->pr_in_chain || !ev) return 0u;

    uint32_t id = *(const volatile uint32_t *)((uintptr_t)ev + 4u);

    if (s->skip_first_menu && (id == KEY_CORE_MENU_POST || id == KEY_MENU_EVENT)) {
        if (id == KEY_CORE_MENU_POST) {
            *(volatile uint32_t *)((uintptr_t)ev + 4u) = KEY_MENU_EVENT;
        }
        s->skip_first_menu = 0u;
        set_pend(s);
        return 0u;
    }

    if (!s->open) {
        return match_rel_swallow(s, id);
    }

    if ((id & 0xfffff000u) == 0x11012000u) {
        if (!s->mode_evt) {
            s->mode_evt = id;
            return 0u;
        }
        if (id != s->mode_evt) {
            mc_close_clean(s);
            return 0u;
        }
        return 0u;
    }
    if (id == 0x15070050u || mc_is_shutter_ev(id)) {
        mc_close_clean(s);
        return 0u;
    }

    if (id == KEY_LEFT_PRESS  || id == KEY_LEFT_HOLD)  return push_nav_key(s, EVK_LEFT,  1u, id);
    if (id == KEY_RIGHT_PRESS || id == KEY_RIGHT_HOLD) return push_nav_key(s, EVK_RIGHT, 2u, id);
    if (id == KEY_UP_PRESS    || id == KEY_UP_HOLD)    return push_nav_key(s, EVK_UP,    4u, id);
    if (id == KEY_DOWN_PRESS  || id == KEY_DOWN_HOLD)  return push_nav_key(s, EVK_DOWN,  8u, id);
    if (id == KEY_LEFT_REL || id == KEY_RIGHT_REL || id == KEY_UP_REL || id == KEY_DOWN_REL) {
        (void)match_rel_swallow(s, id);
        return 2u;
    }
    if (id == KEY_ENTER_PRESS) {
        s->skip_first_menu = 0u;
        s->swallow_rel_mask |= 16u;
        ring_push(s, EVK_SET, id);
        set_pend(s);
        return 1u;
    }
    if (id == KEY_ENTER_REL) {
        (void)match_rel_swallow(s, id);
        return 2u;
    }
    if (id == KEY_MENU_EVENT) {
        s->skip_first_menu = 0u;
        if (s->about_open || s->guide_open || s->focus != 0u) {
            ring_push(s, EVK_BACK, id);
            set_pend(s);
            return 1u;
        }
        mc_close_clean(s);
        return 0u;
    }
    /* Close cleanly on unhandled button presses (MOVIE/REC, PB, DISP, Fn, etc.) so Sony UI isn't hidden */
    if ((id & 0xffff0000u) == 0x15010000u && (id & 0xfu) != 0x1u) {
        mc_close_clean(s);
    }
    return 0u;
}

__attribute__((used))
void mc_life(int on) {
    volatile struct mc_state *s = MS;
    if (!on) {
        if (s->magic == MC_MAGIC) {
            if (s->open) set_pend(s);
            s->open = 0u;
            s->skip_first_menu = 0u;
            s->need_clear = 0u;
            s->pending_action = -1;
            if (s->pr_in_chain && s->gfxeng) {
                pr_hub_unregister((uint8_t *)(uintptr_t)s->gfxeng, PR_HUB_SLOT_MC);
            }
            s->pr_in_chain = 0u;
        }
        return;
    }

    if (s->magic != MC_MAGIC) {
        for (uint32_t i = 0u; i < sizeof(struct mc_state); i++) {
            ((volatile uint8_t *)s)[i] = 0u;
        }
        s->magic = MC_MAGIC;
        s->pending_action = -1;
        s->pr_ok = (uint8_t)fp_match(mc_api[1], POSTRENDER_FP, 16);
        s->redraw_ok = (uint8_t)fp_match(mc_api[7], REDRAW_FP, 32);
        if (fp_match(mc_api[8], PEND_FP, 48)) {
            uint32_t rva = (mc_api[8] & ~1u) - PEND_RENDER_BACK;
            if (fp_match(rva, RENDER_FP, 36)) {
                s->pend = (mc_api[8] & ~1u) + PEND_BYTE_FWD;
            }
        }
        s->api_ok = get_mapi() ? 1u : 0u;
        log_line_now("mc_fp", ((uint32_t)s->pr_ok << 12) | ((uint32_t)s->redraw_ok << 8)
                              | ((uint32_t)s->api_ok << 4) | (s->pend ? 1u : 0u));
    } else {
        s->api_ok = get_mapi() ? 1u : 0u;
    }

    if (!s->pr_ok || !s->api_ok) return;

    const MlModsApi *api = get_mapi();
    if (!api) return;

    if (!s->pr_in_chain) {
        void *(*get_inst)(void) = (void *(*)(void))mc_api[0];
        uint8_t *ge = (uint8_t *)get_inst();
        if (!ge) return;
        s->gfxeng = (uint32_t)(uintptr_t)ge;
        if (!pr_hub_register(ge, PR_HUB_SLOT_MC, (uint32_t)(uintptr_t)&mc_post_render_cb)) {
            return;
        }
        s->pr_in_chain = 1u;
    }

    mc_sync_tabs(s, api);
    s->max_input_ms = s->max_action_ms = s->peak_queue = s->dropped = 0u;
    s->tab = 0u;
    s->focus = 0u;
    s->ins_row = 0u;
    s->about_open = 0u;
    s->about_page = 0u;
    s->pending_action = -1;
    s->mode_evt = 0u;
    s->skip_first_menu = 1u;
    s->skip_frames = 0u;
    s->swallow_rel_mask = 0u;
    s->need_clear = 0u;
    s->clr_left = 0u;
    s->open_clr = 2u;
    s->ring_w = 0u;
    s->ring_r = 0u;
    __sync_synchronize();
    s->open = 1u;
    __sync_synchronize();
    if (s->pend) {
        set_pend(s);
    } else if (s->redraw_ok) {
        ((void (*)(void))mc_api[7])();
    }
    log_line_now("mc_open", api->count());
}
