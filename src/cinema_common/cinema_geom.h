/* cinema_geom.h — framing-guide geometry on the A7 III movie OSD plane (640x480 RGBA4444).
 * Pure integer C, no syscalls: compiled into the HUD mod and into the host tests.
 *
 * CALIBRATION ASSUMPTION (not camera-measured yet, see docs/CINEMA_UPDATE_RESEARCH.md §4):
 *   the 640x480 plane covers the whole 3:2 panel, so one OSD pixel is 9/8 as wide as it is tall, and the
 *   16:9 movie image fills the width: 640 x 405 rows starting at row 37 (centred, 37.5 rounded down).
 *   In these units a guide of aspect A (width/height) is 360*A pixels wide at full image height, or
 *   720/A rows tall at full image width. Change CG_IMG_* / CG_K_* if the camera test shows an offset.
 */
#ifndef CINEMA_GEOM_H
#define CINEMA_GEOM_H
#include <stdint.h>

#define CG_OSD_W   640
#define CG_OSD_H   480
#define CG_IMG_X   0
#define CG_IMG_Y   37
#define CG_IMG_W   640
#define CG_IMG_H   405
#define CG_K_W     360   /* guide width  = CG_K_W * num / den   (full image height) */
#define CG_K_H     720   /* guide height = CG_K_H * den / num   (full image width)  */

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

/* Crop of aspect an:ad on the screen image area, for a picture of aspect 16:9 (og = 0, normal video) or 3:2
 * (og = 1, Open Gate R726: the whole 3:2 sensor picture is squeezed into the same 16:9 screen area and the file is
 * tagged 3:2). A crop wider than the picture uses the full width (lines top and bottom), a narrower one the full
 * height (lines left and right). For og = 0 the result equals cg_guide_rect() for 1:1, 4:5 and 9:16. */
static inline int cg_crop_rect(int an, int ad, int og, cg_rect_t *r)
{
    int sn = og ? 3 : 16, sd = og ? 2 : 9;
    if (an <= 0 || ad <= 0) return 0;
    if (an * sd >= sn * ad) {
        int h = cg_div_round(CG_IMG_H * sn * ad, sd * an);
        if (h > CG_IMG_H) h = CG_IMG_H;
        r->x = CG_IMG_X;
        r->w = CG_IMG_W;
        r->h = (int16_t)h;
        r->y = (int16_t)(CG_IMG_Y + (CG_IMG_H - h) / 2);
    } else {
        int w = cg_div_round(CG_IMG_W * an * sd, ad * sn);
        if (w > CG_IMG_W) w = CG_IMG_W;
        r->y = CG_IMG_Y;
        r->h = CG_IMG_H;
        r->w = (int16_t)w;
        r->x = (int16_t)(CG_IMG_X + (CG_IMG_W - w) / 2);
    }
    return 1;
}

/* Social guide sets (Fn tile / MODS value): 0 Off, 1 1:1, 2 4:5, 3 9:16, 4 16:9 + 9:16, 5 16:9 + 4:5, 6 16:9 + 1:1.
 * Returns a mask: bit 0 = *frame holds the 16:9 frame, bit 1 = *crop holds the social crop. */
#define CG_SOCIAL_N 7
static inline int cg_social_rects(int set, int og, cg_rect_t *frame, cg_rect_t *crop)
{
    static const uint8_t num[CG_SOCIAL_N] = { 0, 1, 4, 9, 9, 4, 1 };
    static const uint8_t den[CG_SOCIAL_N] = { 0, 1, 5, 16, 16, 5, 1 };
    int m = 0;
    if (set <= 0 || set >= CG_SOCIAL_N) return 0;
    if (set >= 4 && cg_crop_rect(16, 9, og, frame)) m |= 1;
    if (cg_crop_rect(num[set], den[set], og, crop)) m |= 2;
    return m;
}

static inline void cg_image_rect(cg_rect_t *r)
{
    r->x = CG_IMG_X; r->y = CG_IMG_Y; r->w = CG_IMG_W; r->h = CG_IMG_H;
}

#endif
