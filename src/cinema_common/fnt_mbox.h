/* fnt_mbox.h — Fn Tiles mailbox in the permanent PRH1 hub page (see cinema_pr_hub.h).
 *
 * The loader has no way for one mod to switch another (core.bin source is in src/mods_control/mlv2_core/core.c). Every GPU mod
 * already shares one permanent 4 KiB hub page (never unmapped, never zeroed by the loader); bytes 0x00..0x5b hold the
 * PRH1 dispatcher. This mailbox sits at hub + 0x100.
 *
 * A mod that owns a Fn tile (False Color, Cinema HUD) publishes two Thumb function pointers while it is ON in MODS:
 *   get(void) -> current tile value (0 = Off, 1.. = options), set(int v) -> 1 if applied.
 * It clears them on OFF before tearing down. FnTiles' stubs (in its own permanent page) call them from Sony's Fn
 * menu. Publish, unpublish and every call run on Sony's UI thread (MODS menu and Fn menu), so they never overlap.
 * get == 0 means "owning mod is OFF": the tile shows greyed out. */
#ifndef FNT_MBOX_H
#define FNT_MBOX_H

#include <stdint.h>
#include "cinema_pr_hub.h"

#define FNT_MBOX_OFF     0x100u
#define FNT_MBOX_MAGIC   0x31544e46u   /* "FNT1" */
#define FNT_TILE_FC      0u            /* Drive Mode tile in movie mode */
#define FNT_TILE_GUIDES  1u            /* Flash Mode tile in movie mode */
#define FNT_TILE_GRID    2u            /* Wireless Flash tile in movie mode (Cinema HUD rule of thirds) */
#define FNT_NTILE        4u            /* 3 used */

struct fnt_tile_fns {
    uint32_t get;   /* int (*)(void), Thumb bit set; 0 = owning mod is OFF */
    uint32_t set;   /* int (*)(int) */
};

struct fnt_mbox {
    uint32_t magic;
    uint32_t page;                       /* FnTiles permanent page (informational) */
    struct fnt_tile_fns tile[FNT_NTILE];
};

_Static_assert(FNT_MBOX_OFF >= PR_HUB_CODE_OFF + 0x20u, "mailbox must not overlap the PRH1 dispatcher");
_Static_assert(FNT_MBOX_OFF + sizeof(struct fnt_mbox) <= 0x200u, "mailbox must stay inside hub + 0x100..0x1ff");

static inline volatile struct fnt_mbox *fnt_mbox_of(volatile struct pr_hub *h)
{
    if (!h) return (volatile struct fnt_mbox *)0;
    volatile struct fnt_mbox *m = (volatile struct fnt_mbox *)(uintptr_t)((uint32_t)(uintptr_t)h + FNT_MBOX_OFF);
    if (m->magic != FNT_MBOX_MAGIC) {
        m->page = 0u;
        for (uint32_t i = 0u; i < FNT_NTILE; i++) { m->tile[i].get = 0u; m->tile[i].set = 0u; }
        __sync_synchronize();
        m->magic = FNT_MBOX_MAGIC;
        __sync_synchronize();
    }
    return m;
}

/* ON side of a tile owner: set first, get last (get != 0 is the "alive" flag). */
static inline int fnt_publish(uint8_t *ge, uint32_t tile, uint32_t get_fn, uint32_t set_fn)
{
    if (!ge || tile >= FNT_NTILE) return 0;
    volatile struct fnt_mbox *m = fnt_mbox_of(pr_hub_get_or_create(ge));
    if (!m) return 0;
    m->tile[tile].set = set_fn;
    __sync_synchronize();
    m->tile[tile].get = get_fn;
    __sync_synchronize();
    return 1;
}

/* OFF side: get first (the tile greys out at once), then set. Only the hub's existing page is used. */
static inline void fnt_unpublish(uint8_t *ge, uint32_t tile)
{
    if (!ge || tile >= FNT_NTILE) return;
    volatile struct pr_hub *h = pr_hub_find(ge);
    if (!h) return;
    volatile struct fnt_mbox *m = (volatile struct fnt_mbox *)(uintptr_t)((uint32_t)(uintptr_t)h + FNT_MBOX_OFF);
    if (m->magic != FNT_MBOX_MAGIC) return;
    m->tile[tile].get = 0u;
    __sync_synchronize();
    m->tile[tile].set = 0u;
    __sync_synchronize();
}

#endif /* FNT_MBOX_H */
