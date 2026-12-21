/* fnt_blob.c — position-independent stubs copied into FnTiles' permanent page (see fnt_page.h).
 *
 * Built on its own (build_fn_tiles.py) into a flat binary at page offset FNT_BLOB_OFF: no globals, no read-only data,
 * no calls outside the blob except through pointers in struct fnt_data. Each entry in fnt_blob.S passes the page base
 * (pc & ~0xfff) as the fourth argument. Sony calls these on its UI thread only. */
#include <stdint.h>
#include "fnt_page.h"
#include "../cinema_common/fnt_mbox.h"

typedef int (*fn2_t)(uint32_t, uint32_t);
typedef int (*fn3_t)(uint32_t, uint32_t, uint32_t);

#define DATA(page) ((volatile struct fnt_data *)(uintptr_t)((page) + FNT_DATA_OFF))

int fnt_c_root_init(uint32_t root, uint32_t a1, uint32_t a2, uint32_t page);
int fnt_c_get(uint32_t mgr, uint32_t proc, uint32_t out, uint32_t page);
int fnt_c_gray(uint32_t mgr, uint32_t proc, uint32_t unused, uint32_t page);
int fnt_c_vgray(uint32_t mgr, uint32_t proc, uint32_t v, uint32_t page);
int fnt_c_set(uint32_t mgr, uint32_t proc, uint32_t v, uint32_t page);

/* Sony's node for this slot: its item, or the copy Sony's own init makes when the item already has another parent
 * (same vtable, same property object). Anything else in the list entry is foreign and never touched. */
static int is_sony(volatile struct fnt_data *d, uint32_t n, uint32_t props)
{
    if (!n || (n & 3u)) return 0;
    const volatile uint32_t *p = (const volatile uint32_t *)(uintptr_t)n;
    return p[0] == d->base_vptr && p[3] == props;
}

/* Fn root vtable slot +0x08 (initSettingNode), called by ViewFnMenu each time the Fn menu opens. Puts our item into
 * the list entry in movie mode and Sony's node in every other mode, then runs Sony's initSettingNode. */
int fnt_c_root_init(uint32_t root, uint32_t a1, uint32_t a2, uint32_t page)
{
    volatile struct fnt_data *d = DATA(page);
    fn3_t base = (fn3_t)(uintptr_t)d->base_init;
    if (d->magic != FNT_PAGE_MAGIC || d->state != FNT_STATE_PATCHED) return base(root, a1, a2);
    d->n_init++;
    uint32_t movie = d->is_movie ? (((fn2_t)(uintptr_t)d->is_movie)(0u, 0u) != 0) : 0u;
    d->last_movie = movie;
    if (movie) d->n_movie++;
    uint32_t n = d->nslot < FNT_NSLOT ? d->nslot : FNT_NSLOT;
    for (uint32_t i = 0u; i < n; i++) {
        volatile struct fnt_slot *s = &d->slot[i];
        volatile uint32_t *w = (volatile uint32_t *)(uintptr_t)s->word;
        uint32_t cur = *w;
        if (cur != s->ours) {
            if (!is_sony(d, cur, s->props)) { d->n_skip++; continue; }
            if (cur != s->sony) { s->sony = cur; d->n_track++; }
        }
        uint32_t want = movie ? s->ours : s->sony;
        if (cur != want) { *w = want; d->n_swap++; }
    }
    int r = base(root, a1, a2);
    /* Sony's init may have replaced its own item with a copy: remember the copy so OFF restores what Sony uses. */
    for (uint32_t i = 0u; i < n; i++) {
        volatile struct fnt_slot *s = &d->slot[i];
        uint32_t cur = *(volatile uint32_t *)(uintptr_t)s->word;
        if (cur != s->ours && cur != s->sony && is_sony(d, cur, s->props)) { s->sony = cur; d->n_track++; }
    }
    return r;
}

static int tile_of(volatile struct fnt_data *d, uint32_t proc)
{
    if (d->magic != FNT_PAGE_MAGIC || d->state != FNT_STATE_PATCHED) return -1;
    uint32_t k = proc - d->proc_base;
    return k < d->ntile && k < FNT_NTILE ? (int)k : -1;
}

static volatile struct fnt_tile_fns *fns_of(volatile struct fnt_data *d, int k)
{
    volatile struct fnt_mbox *m = (volatile struct fnt_mbox *)(uintptr_t)d->mbox;
    if (!m || m->magic != FNT_MBOX_MAGIC) return (volatile struct fnt_tile_fns *)0;
    return &m->tile[k];
}

/* Settings manager +0x0c getValue(procId, int &out). */
int fnt_c_get(uint32_t mgr, uint32_t proc, uint32_t out, uint32_t page)
{
    volatile struct fnt_data *d = DATA(page);
    int k = tile_of(d, proc);
    if (k < 0) { d->n_pass++; return ((fn3_t)(uintptr_t)d->mgr_orig[0])(mgr, proc, out); }
    volatile struct fnt_tile_fns *f = fns_of(d, k);
    uint32_t g = f ? f->get : 0u;
    int v = g ? ((int (*)(void))(uintptr_t)g)() : 0;
    d->n_get++;
    if (out) *(volatile int *)(uintptr_t)out = v;
    return 1;
}

/* +0x24 isGrayedOut(procId): our tile is grey while its mod is OFF in MODS. */
int fnt_c_gray(uint32_t mgr, uint32_t proc, uint32_t unused, uint32_t page)
{
    volatile struct fnt_data *d = DATA(page);
    int k = tile_of(d, proc);
    if (k < 0) { d->n_pass++; return ((fn3_t)(uintptr_t)d->mgr_orig[1])(mgr, proc, unused); }
    volatile struct fnt_tile_fns *f = fns_of(d, k);
    return !(f && f->get);
}

/* +0x2c isValueGrayedOut(procId, value). */
int fnt_c_vgray(uint32_t mgr, uint32_t proc, uint32_t v, uint32_t page)
{
    volatile struct fnt_data *d = DATA(page);
    int k = tile_of(d, proc);
    if (k < 0) { d->n_pass++; return ((fn3_t)(uintptr_t)d->mgr_orig[2])(mgr, proc, v); }
    volatile struct fnt_tile_fns *f = fns_of(d, k);
    return !(f && f->get);
}

/* +0x44 setValue(procId, value): hand the choice to the owning mod (runs its own ON/OFF/option code). */
int fnt_c_set(uint32_t mgr, uint32_t proc, uint32_t v, uint32_t page)
{
    volatile struct fnt_data *d = DATA(page);
    int k = tile_of(d, proc);
    if (k < 0) { d->n_pass++; return ((fn3_t)(uintptr_t)d->mgr_orig[3])(mgr, proc, v); }
    volatile struct fnt_tile_fns *f = fns_of(d, k);
    if (!f || !f->get || !f->set) return 0;
    d->n_set++;
    ((int (*)(int))(uintptr_t)f->set)((int)v);
    return 1;
}
