/* fnt_page.h — layout of FnTiles' permanent page (8 KiB RWX, mmap'd once, never unmapped).
 *
 * Everything Sony may reach through a pointer lives here, never in mod memory (the loader re-reads a mod's code and
 * zeros its BSS on every ON): our two tile items, their options and property lists, the copied Fn-root and settings-
 * manager vtables, the tile text, and the small stubs those vtables point to. The stubs are position-independent
 * (built from fnt_blob.c / fnt_blob.S) and find this page from their own pc (pc & ~0xfff), so they must sit in the
 * first 4 KiB. ON writes two data words in Sony's memory (Fn root vptr, settings-manager vptr); the root stub swaps
 * the Fn list entries per mode each time Sony opens the Fn menu. OFF puts all of them back. */
#ifndef FNT_PAGE_H
#define FNT_PAGE_H

#include <stdint.h>

#define FNT_PAGE_SIZE   0x2000u
#define FNT_PAGE_MAGIC  0x50544e46u    /* "FNTP" */
#define FNT_VERSION     2u
#define FNT_BLOB_OFF    0x040u         /* stub code */
#define FNT_BLOB_MAX    0x3c0u         /* ... ends at 0x400, inside the first 4 KiB */
#define FNT_DATA_OFF    0x400u         /* struct fnt_data */
#define FNT_HEAP_OFF    0x600u         /* items, options, properties, vtable copies, strings */
#define FNT_PROC_BASE   0x7f0u         /* our ProcIds; Sony's manager lookup returns nothing above 0x269 */
#define FNT_NSLOT       4u
#define FNT_NSTR        16u

#define FNT_STATE_IDLE    0u
#define FNT_STATE_PATCHED 1u

struct fnt_slot {
    uint32_t word;    /* address of the Fn list entry (viewUnified4 .data) */
    uint32_t ours;    /* our item node (this page) */
    uint32_t sony;    /* Sony's node last seen there (its item, or the copy Sony's init made of it) */
    uint32_t props;   /* Sony item's CmnViewSettingProperties object: identifies its node and copies */
    uint32_t vptr;    /* Sony item's class vptr (CmnViewSettingNodeDriveMode / ...FlashMode); its copies keep it */
};

struct fnt_data {
    uint32_t magic, version, state;
    uint32_t mbox;            /* struct fnt_mbox in the PRH1 hub page */
    uint32_t is_movie;        /* WrapperSettingUtil::isMovieMode, called (0, 0) */
    uint32_t base_init;       /* CmnViewSettingNode::initSettingNode (Sony) */
    uint32_t base_vptr;       /* _ZTV18CmnViewSettingNode + 8 */
    uint32_t proc_base, ntile;
    uint32_t mgr_orig[4];     /* settings manager getValue, isGrayedOut, isValueGrayedOut, setValue (Sony) */
    uint32_t root, root_vptr_ours;       /* Fn root A node and our vtable copy (+8) */
    uint32_t mgr, mgr_vptr_orig, mgr_vptr_ours;
    uint32_t nslot;
    struct fnt_slot slot[FNT_NSLOT];
    uint32_t n_init, n_movie, n_swap, n_track, n_skip, n_get, n_set, n_pass;
    uint32_t last_movie;
    uint32_t icons, icon_len; /* permanent icon records (separate mapping, never unmapped) */
    uint16_t str_off[FNT_NSTR];
};

_Static_assert(FNT_DATA_OFF + sizeof(struct fnt_data) <= FNT_HEAP_OFF, "fnt_data must fit before the heap");

#endif /* FNT_PAGE_H */
