/* cinema_geom.h — framing-guide geometry on the A7 III movie OSD plane (640x480 RGBA4444).
 * Pure integer C, no syscalls: compiled into the HUD mod and into the host tests.
 *
 * GEOMETRY (a13, 2026-12-22): the A7 III LCD is a 4:3 panel (640x480 dots; photo of the screen 2026-12-20: 1.32
 *   wide per tall) and the 640x480 plane covers it with square pixels. Sony shows the 16:9 movie picture as
 *   640 x 360 with 60-row bars (photo; av-cam bar calculator 0x63D7B338 in Unicorn: 16:9 picture on panel type 1
 *   -> vbar 60/60). Until a12 this file assumed a 3:2 panel (640 x 405 from row 37): guides were 12% too tall.
 *   A guide of aspect A (width/height) is 360*A pixels wide at full image height, or 640/A rows tall at full width.
 *   Open Gate LV Desqueeze (av-cam branch 0x63D7B33C 07d0) shows the R726 picture in Sony's 3:2 window instead:
 *   640 x 428 from row 26 (vbar 26/26, the bars of a 3:2 still).
 */
#ifndef CINEMA_GEOM_H
#define CINEMA_GEOM_H
#include <stdint.h>

#define CG_OSD_W   640
#define CG_OSD_H   480
#define CG_IMG_X   0
#define CG_IMG_Y   60
#define CG_IMG_W   640
#define CG_IMG_H   360
#define CG_K_W     360   /* guide width  = CG_K_W * num / den   (full image height) */
#define CG_K_H     640   /* guide height = CG_K_H * den / num   (full image width)  */
#define CG_DSQ_Y   26    /* Open Gate with LV Desqueeze: Sony's 3:2 window (centred, og 2) */
#define CG_DSQ_H   428
#define CG_TOP_Y   0     /* a19: the same window at the top, like photo mode (og 3) */

typedef struct { int16_t x, y, w, h; } cg_rect_t;

/* Guide ids (also the order of the HUD options). */
enum {
    CG_GUIDE_NONE = 0,
    CG_GUIDE_239,
    CG_GUIDE_235,
    CG_GUIDE_43,
    CG_GUIDE_11,
    CG_GUIDE_45,
    CG_GUIDE_916,
    CG_GUIDE_COUNT
};

static inline int cg_guide_ratio(int id, int *num, int *den)
{
    switch (id) {
    case CG_GUIDE_239: *num = 239; *den = 100; return 1;
    case CG_GUIDE_235: *num = 235; *den = 100; return 1;
    case CG_GUIDE_43:  *num = 4;   *den = 3;   return 1;
    case CG_GUIDE_11:  *num = 1;   *den = 1;   return 1;
    case CG_GUIDE_45:  *num = 4;   *den = 5;   return 1;
    case CG_GUIDE_916: *num = 9;   *den = 16;  return 1;
    default: return 0;
    }
}

/* Integer division rounded to nearest (positive operands only). */
static inline int cg_div_round(int a, int b) { return (a + b / 2) / b; }

/* Centred guide rectangle inside the image area. Returns 0 for "no guide". The rectangle never leaves the
 * image area: wider-than-16:9 ratios use the full width, narrower ones the full height. */
static inline int cg_guide_rect(int id, cg_rect_t *r)
{
    int num, den;
    if (!cg_guide_ratio(id, &num, &den)) return 0;
    if (num * 9 >= den * 16) {                 /* A >= 16:9 -> letterbox */
        int h = cg_div_round(CG_K_H * den, num);
        if (h > CG_IMG_H) h = CG_IMG_H;
        r->x = CG_IMG_X;
        r->w = CG_IMG_W;
        r->h = (int16_t)h;
        r->y = (int16_t)(CG_IMG_Y + (CG_IMG_H - h) / 2);
    } else {                                   /* A < 16:9 -> pillarbox */
        int w = cg_div_round(CG_K_W * num, den);
        if (w > CG_IMG_W) w = CG_IMG_W;
        r->y = CG_IMG_Y;
        r->h = CG_IMG_H;
        r->w = (int16_t)w;
        r->x = (int16_t)(CG_IMG_X + (CG_IMG_W - w) / 2);
    }
    return 1;
}

/* Crop of aspect an:ad on the screen picture, for og = 0 (normal video: 16:9 picture, 640 x 360), og = 1 (Open
 * Gate R726: the whole 3:2 sensor picture squeezed into the same 640 x 360), og = 2 (Open Gate with LV Desqueeze:
 * the 3:2 picture in Sony's 3:2 window, 640 x 428 from row 26) or og = 3 (the same window from row 0, a19). A crop wider than the picture uses the full width
 * (lines top and bottom), a narrower one the full height (lines left and right). For og = 0 the result equals
 * cg_guide_rect() for 1:1, 4:5 and 9:16. */
static inline int cg_pic_y(int og) { return og == 3 ? CG_TOP_Y : og == 2 ? CG_DSQ_Y : CG_IMG_Y; }
static inline int cg_pic_h(int og) { return og >= 2 ? CG_DSQ_H : CG_IMG_H; }

static inline int cg_crop_rect(int an, int ad, int og, cg_rect_t *r)
{
    int sn = og ? 3 : 16, sd = og ? 2 : 9;
    int iy = cg_pic_y(og), ih = cg_pic_h(og);
    if (an <= 0 || ad <= 0) return 0;
    if (an * sd >= sn * ad) {
        int h = cg_div_round(ih * sn * ad, sd * an);
        if (h > ih) h = ih;
        r->x = CG_IMG_X;
        r->w = CG_IMG_W;
        r->h = (int16_t)h;
        r->y = (int16_t)(iy + (ih - h) / 2);
    } else {
        int w = cg_div_round(CG_IMG_W * an * sd, ad * sn);
        if (w > CG_IMG_W) w = CG_IMG_W;
        r->y = (int16_t)iy;
        r->h = (int16_t)ih;
        r->w = (int16_t)w;
        r->x = (int16_t)(CG_IMG_X + (CG_IMG_W - w) / 2);
    }
    return 1;
}

/* Guide sets (Fn tile / MODS value): 0 Off, 1 1:1, 2 4:5, 3 9:16, 4 16:9 + 9:16, 5 16:9 + 4:5, 6 16:9 + 1:1, then
 * Sony's aspect markers 7 4:3, 8 13:9, 9 14:9, 10 15:9, 11 1.66:1, 12 1.85:1, 13 2.35:1 (crops of the recorded
 * picture, like the social ones). Returns a mask: bit 0 = *frame holds the 16:9 frame, bit 1 = *crop holds the crop. */
#define CG_SOCIAL_N 14
static inline int cg_social_rects(int set, int og, cg_rect_t *frame, cg_rect_t *crop)
{
    static const uint16_t num[CG_SOCIAL_N] = { 0, 1, 4, 9, 9, 4, 1, 4, 13, 14, 15, 166, 185, 235 };
    static const uint16_t den[CG_SOCIAL_N] = { 0, 1, 5, 16, 16, 5, 1, 3, 9, 9, 9, 100, 100, 100 };
    int m = 0;
    if (set <= 0 || set >= CG_SOCIAL_N) return 0;
    if (set >= 4 && set <= 6 && cg_crop_rect(16, 9, og, frame)) m |= 1;
    if (cg_crop_rect(num[set], den[set], og, crop)) m |= 2;
    return m;
}

/* The recorded picture on the screen (rule of thirds): og 0 / 1 the 640 x 360 picture from row 60, og 2 Sony's 3:2
 * window (LV Desqueeze). */
static inline void cg_picture_rect(int og, cg_rect_t *r)
{
    r->x = CG_IMG_X; r->w = CG_IMG_W;
    r->y = (int16_t)cg_pic_y(og);
    r->h = (int16_t)cg_pic_h(og);
}

/* Anamorphic-aware picture rectangle: uses the active desqueeze margins (anam_top, anam_bot) when valid,
 * otherwise falls back to cg_picture_rect(og, r). */
static inline void cg_anam_pic_rect(int og, uint16_t anam_top, uint16_t anam_bot, cg_rect_t *r)
{
    if (anam_top + anam_bot > 0u && anam_top + anam_bot < (uint16_t)CG_OSD_H) {
        r->x = CG_IMG_X;
        r->w = CG_IMG_W;
        r->y = (int16_t)anam_top;
        r->h = (int16_t)(CG_OSD_H - (int)anam_top - (int)anam_bot);
    } else {
        cg_picture_rect(og, r);
    }
}

/* Anamorphic-aware crop rectangle: scales sensor aspect (3:2 or 16:9) by anam (0=1.0x, 1=1.33x, 2=1.5x,
 * 3=1.8x, 4=2.0x) inside the active desqueezed picture rectangle. */
static inline int cg_anam_crop_rect(int an, int ad, int og, uint8_t anam, uint16_t anam_top, uint16_t anam_bot,
                                      cg_rect_t *r)
{
    static const uint8_t ANAM_NUM[5] = { 1, 4, 3, 9, 2 };
    static const uint8_t ANAM_DEN[5] = { 1, 3, 2, 5, 1 };
    if (an <= 0 || ad <= 0) return 0;
    uint32_t ai = anam <= 4u ? (uint32_t)anam : 0u;
    int sn = (og ? 3 : 16) * (int)ANAM_NUM[ai];
    int sd = (og ? 2 : 9)  * (int)ANAM_DEN[ai];
    cg_rect_t pr;
    cg_anam_pic_rect(og, anam_top, anam_bot, &pr);
    int iy = pr.y, ih = pr.h;
    if (an * sd >= sn * ad) {
        int h = cg_div_round(ih * sn * ad, sd * an);
        if (h > ih) h = ih;
        r->x = CG_IMG_X;
        r->w = CG_IMG_W;
        r->h = (int16_t)h;
        r->y = (int16_t)(iy + (ih - h) / 2);
    } else {
        int w = cg_div_round(CG_IMG_W * an * sd, ad * sn);
        if (w > CG_IMG_W) w = CG_IMG_W;
        r->y = (int16_t)iy;
        r->h = (int16_t)ih;
        r->w = (int16_t)w;
        r->x = (int16_t)(CG_IMG_X + (CG_IMG_W - w) / 2);
    }
    return 1;
}

static inline int cg_anam_social_rects(int set, int og, uint8_t anam, uint16_t anam_top, uint16_t anam_bot,
                                         cg_rect_t *frame, cg_rect_t *crop)
{
    static const uint16_t num[CG_SOCIAL_N] = { 0, 1, 4, 9, 9, 4, 1, 4, 13, 14, 15, 166, 185, 235 };
    static const uint16_t den[CG_SOCIAL_N] = { 0, 1, 5, 16, 16, 5, 1, 3, 9, 9, 9, 100, 100, 100 };
    int m = 0;
    if (set <= 0 || set >= CG_SOCIAL_N) return 0;
    if (set >= 4 && set <= 6 && cg_anam_crop_rect(16, 9, og, anam, anam_top, anam_bot, frame)) m |= 1;
    if (cg_anam_crop_rect(num[set], den[set], og, anam, anam_top, anam_bot, crop)) m |= 2;
    return m;
}

static inline void cg_image_rect(cg_rect_t *r)
{
    r->x = CG_IMG_X; r->y = CG_IMG_Y; r->w = CG_IMG_W; r->h = CG_IMG_H;
}

#endif
