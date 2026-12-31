/* updater_winhttp.h — Windows WinHTTP GitHub Releases updater, MLV2.TAR mod inspector & %LOCALAPPDATA% pack store. */
#ifndef UPDATER_WINHTTP_H
#define UPDATER_WINHTTP_H

#define WIN32_LEAN_AND_MEAN
#include <windows.h>
#include <winhttp.h>
#include <shlobj.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#define BUNDLED_VERSION "v0.9.8"
#define BUNDLED_CHANGELOG \
    "v0.9.8 - Pink photo fix\r\n" \
    "• Cine Clean NR removed (it could leave photos pink, even after a battery pull)\r\n" \
    "• New Photo Color Fix: repairs affected cameras automatically at the first MENU open\r\n" \
    "v0.9.7 - Cinema Pack & Windows Installer\r\n" \
    "• Centered anamorphic desqueeze (1.0x-2.0x) + anamorphic-aware CinemaHUD guides & Center Cross\r\n" \
    "• Zero-syscall 20 Hz guide sync & standby black-bar fix in OpenGate\r\n" \
    "• Permanent 30-min recording limit unlock on install\r\n" \
    "• 4:2:2 Advanced Pro, Full HD OpenGate, Oversampled 6K, S-Cinetone, False Color & FaceTrack 120p\r\n" \
    "• Native Windows & macOS installers with pre-install checklist & GitHub auto-update"

typedef enum {
    MOD_CAT_REC = 0,
    MOD_CAT_MON = 1,
    MOD_CAT_COL = 2,
    MOD_CAT_SYS = 3,
    MOD_CAT_NEW = 4
} mod_cat_t;

typedef struct {
    char file_name[64];
    char display_name[64];
    char description[160];
    mod_cat_t category;
} mod_entry_t;

typedef struct {
    char tag[64];
    char release_name[128];
    char changelog[8192];
    char tar_url[512];
    char jit_url[512];
    char sums_url[512];
    char manifest_url[512];
    int available;
} github_update_t;

static int compare_versions_w(const char *a, const char *b) {
    if (*a == 'v' || *a == 'V') a++;
    if (*b == 'v' || *b == 'V') b++;
    int pa[4] = {0}, pb[4] = {0};
    sscanf(a, "%d.%d.%d.%d", &pa[0], &pa[1], &pa[2], &pa[3]);
    sscanf(b, "%d.%d.%d.%d", &pb[0], &pb[1], &pb[2], &pb[3]);
    for (int i = 0; i < 4; i++) {
        if (pa[i] < pb[i]) return -1;
        if (pa[i] > pb[i]) return 1;
    }
    return 0;
}

static void get_app_pack_dir_w(wchar_t *out_dir, size_t max_chars) {
    wchar_t local_app[MAX_PATH] = { 0 };
    if (SUCCEEDED(SHGetFolderPathW(NULL, CSIDL_LOCAL_APPDATA, NULL, 0, local_app))) {
        _snwprintf(out_dir, max_chars, L"%s\\A7IIICinemaMods\\pack", local_app);
    } else {
        wcsncpy(out_dir, L".\\pack_cache", max_chars - 1);
    }
}

static void ensure_dir_tree_w(const wchar_t *dir) {
    wchar_t tmp[MAX_PATH];
    wcsncpy(tmp, dir, MAX_PATH - 1);
    tmp[MAX_PATH - 1] = 0;
    for (wchar_t *p = tmp + 3; *p; p++) {
        if (*p == L'\\' || *p == L'/') {
            wchar_t c = *p;
            *p = 0;
            CreateDirectoryW(tmp, NULL);
            *p = c;
        }
    }
    CreateDirectoryW(tmp, NULL);
}

static uint8_t *read_file_bytes_w(const wchar_t *path, uint32_t *out_len) {
    HANDLE hf = CreateFileW(path, GENERIC_READ, FILE_SHARE_READ, NULL, OPEN_EXISTING, FILE_ATTRIBUTE_NORMAL, NULL);
    if (hf == INVALID_HANDLE_VALUE) return NULL;
    LARGE_INTEGER sz;
    if (!GetFileSizeEx(hf, &sz) || sz.QuadPart <= 0 || sz.QuadPart > 64 * 1024 * 1024) {
        CloseHandle(hf);
        return NULL;
    }
    uint8_t *buf = (uint8_t *)malloc((size_t)sz.QuadPart + 1);
    if (!buf) { CloseHandle(hf); return NULL; }
    DWORD rd = 0;
    if (!ReadFile(hf, buf, (DWORD)sz.QuadPart, &rd, NULL) || rd != (DWORD)sz.QuadPart) {
        free(buf);
        CloseHandle(hf);
        return NULL;
    }
    buf[rd] = 0;
    CloseHandle(hf);
    if (out_len) *out_len = rd;
    return buf;
}

static int write_file_bytes_w(const wchar_t *path, const uint8_t *data, uint32_t len) {
    HANDLE hf = CreateFileW(path, GENERIC_WRITE, 0, NULL, CREATE_ALWAYS, FILE_ATTRIBUTE_NORMAL, NULL);
    if (hf == INVALID_HANDLE_VALUE) return -1;
    DWORD wr = 0;
    BOOL ok = WriteFile(hf, data, len, &wr, NULL);
    CloseHandle(hf);
    return (ok && wr == len) ? 0 : -1;
}

/* ---------------- Dynamic MLV2.TAR + manifest.json Mod Inspector ---------------- */
static void lookup_known_mod(const char *base, mod_entry_t *e) {
    static const struct { const char *file; const char *name; const char *desc; mod_cat_t cat; } CAT[] = {
        { "OpenGate7M3.mod",   "Open Gate 3:2",    "Full 3:2 open-gate + 1.0x-2.0x anamorphic", MOD_CAT_REC },
        { "Sixk2430.mod",      "6K 24p/30p",       "Oversampled 1080p 4:2:2",                    MOD_CAT_REC },
        { "XavcSI.mod",        "XAVC S-I",         "All-I / Short GOP 200-300M 4:2:2",           MOD_CAT_REC },
        { "Pro422Advanced.mod","Pro 422 Advanced", "4K/HD 4:2:2 Long GOP bitrates",              MOD_CAT_REC },
        { "PhotoColorFix.mod", "Photo Color Fix", "Repairs pink photos left by Cine Clean NR", MOD_CAT_SYS },
        { "CinemaHUD.mod",     "Cinema HUD",       "Cine View, guides, center cross, audio, SD", MOD_CAT_MON },
        { "FalseColor.mod",    "False Color",      "IRE exposure false color overlay",           MOD_CAT_MON },
        { "Face120p.mod",      "Face Track 120p",  "Enables face tracking at 120fps",            MOD_CAT_MON },
        { "FilmSims3D.mod",    "Film Sims 3D",     "56 3D LUT film simulations",                 MOD_CAT_COL },
        { "RecipeLab.mod",     "Recipe Lab",       "77 film recipes + WB shift",                 MOD_CAT_COL },
        { "ArriCurves.mod",    "Arri Curves",      "LogC / S-Gamut.Cine curves",                 MOD_CAT_COL },
        { "ModsControl.mod",   "MODS Control",     "Custom full-screen Cinema MODS UI",          MOD_CAT_SYS },
        { "MenuTouchFull.mod", "Full Touch Menu",  "Touch navigation across Sony menus",         MOD_CAT_SYS },
        { "ModsTabLook.mod",   "Mods Tab Look",    "Custom MODS tab icon & styling",             MOD_CAT_SYS },
        { "AboutCredits.mod",  "About & Credits",  "In-camera credits viewer",                   MOD_CAT_SYS }
    };
    strncpy(e->file_name, base, sizeof(e->file_name) - 1);
    for (size_t i = 0; i < sizeof(CAT) / sizeof(CAT[0]); i++) {
        if (strcmp(base, CAT[i].file) == 0) {
            strncpy(e->display_name, CAT[i].name, sizeof(e->display_name) - 1);
            strncpy(e->description, CAT[i].desc, sizeof(e->description) - 1);
            e->category = CAT[i].cat;
            return;
        }
    }
    strncpy(e->display_name, base, sizeof(e->display_name) - 1);
    char *dot = strstr(e->display_name, ".mod");
    if (dot) *dot = 0;
    snprintf(e->description, sizeof(e->description), "Included in %s", base);
    e->category = MOD_CAT_NEW;
}

static int inspect_tar_mods(const uint8_t *tar, uint32_t tar_len, mod_entry_t *out, int max_out) {
    int count = 0;
    uint32_t off = 0;
    while (off + 512 <= tar_len && count < max_out - 1) {
        const uint8_t *hdr = tar + off;
        int all_zero = 1;
        for (int i = 0; i < 512; i++) { if (hdr[i] != 0) { all_zero = 0; break; } }
        if (all_zero) break;

        char name[101];
        memcpy(name, hdr, 100);
        name[100] = 0;

        uint32_t fsize = 0;
        for (int i = 124; i < 136 && hdr[i]; i++) {
            if (hdr[i] >= '0' && hdr[i] <= '7') fsize = (fsize << 3) | (uint32_t)(hdr[i] - '0');
        }

        size_t nlen = strlen(name);
        if (nlen > 4 && strcmp(name + nlen - 4, ".mod") == 0) {
            const char *base = strrchr(name, '/');
            base = base ? (base + 1) : name;
            memset(&out[count], 0, sizeof(mod_entry_t));
            lookup_known_mod(base, &out[count]);
            count++;
        }

        uint32_t blocks = (fsize + 511u) / 512u;
        off += 512u + blocks * 512u;
    }

    memset(&out[count], 0, sizeof(mod_entry_t));
    strncpy(out[count].file_name, "NVRAM", sizeof(out[count].file_name) - 1);
    strncpy(out[count].display_name, "30-Min Limit Unlock", sizeof(out[count].display_name) - 1);
    strncpy(out[count].description, "Permanent NVRAM recording limit removal", sizeof(out[count].description) - 1);
    out[count].category = MOD_CAT_SYS;
    count++;
    return count;
}

/* ---------------- Minimal WinHTTP GET & JSON string extractor ---------------- */
static uint8_t *winhttp_get_url(const char *url_utf8, uint32_t *out_len) {
    wchar_t wurl[1024];
    MultiByteToWideChar(CP_UTF8, 0, url_utf8, -1, wurl, 1024);

    URL_COMPONENTS uc;
    ZeroMemory(&uc, sizeof(uc));
    uc.dwStructSize = sizeof(uc);
    wchar_t host[256] = {0}, path[1024] = {0};
    uc.lpszHostName = host; uc.dwHostNameLength = 256;
    uc.lpszUrlPath = path; uc.dwUrlPathLength = 1024;
    if (!WinHttpCrackUrl(wurl, 0, 0, &uc)) return NULL;

    HINTERNET hSess = WinHttpOpen(L"A7IIICinemaMods/0.9.8", WINHTTP_ACCESS_TYPE_DEFAULT_PROXY, NULL, NULL, 0);
    if (!hSess) return NULL;
    WinHttpSetTimeouts(hSess, 8000, 8000, 15000, 30000);

    HINTERNET hConn = WinHttpConnect(hSess, host, uc.nPort, 0);
    if (!hConn) { WinHttpCloseHandle(hSess); return NULL; }

    DWORD flags = (uc.nScheme == INTERNET_SCHEME_HTTPS) ? WINHTTP_FLAG_SECURE : 0;
    HINTERNET hReq = WinHttpOpenRequest(hConn, L"GET", path, NULL, WINHTTP_NO_REFERER, WINHTTP_DEFAULT_ACCEPT_TYPES, flags);
    if (!hReq) { WinHttpCloseHandle(hConn); WinHttpCloseHandle(hSess); return NULL; }

    WinHttpAddRequestHeaders(hReq, L"Accept: application/vnd.github+json\r\n", -1L, WINHTTP_ADDREQ_FLAG_ADD);
    if (!WinHttpSendRequest(hReq, WINHTTP_NO_ADDITIONAL_HEADERS, 0, NULL, 0, 0, 0) ||
        !WinHttpReceiveResponse(hReq, NULL)) {
        WinHttpCloseHandle(hReq); WinHttpCloseHandle(hConn); WinHttpCloseHandle(hSess);
        return NULL;
    }

    DWORD status = 0, st_sz = sizeof(status);
    WinHttpQueryHeaders(hReq, WINHTTP_QUERY_STATUS_CODE | WINHTTP_QUERY_FLAG_NUMBER, NULL, &status, &st_sz, NULL);
    if (status != 200) {
        WinHttpCloseHandle(hReq); WinHttpCloseHandle(hConn); WinHttpCloseHandle(hSess);
        return NULL;
    }

    uint8_t *acc = NULL;
    uint32_t total = 0;
    for (;;) {
        DWORD avail = 0;
        if (!WinHttpQueryDataAvailable(hReq, &avail) || avail == 0) break;
        uint8_t *nacc = (uint8_t *)realloc(acc, total + avail + 1);
        if (!nacc) { free(acc); acc = NULL; break; }
        acc = nacc;
        DWORD rd = 0;
        if (!WinHttpReadData(hReq, acc + total, avail, &rd) || rd == 0) break;
        total += rd;
    }
    if (acc) acc[total] = 0;
    if (out_len) *out_len = total;

    WinHttpCloseHandle(hReq); WinHttpCloseHandle(hConn); WinHttpCloseHandle(hSess);
    return acc;
}

static int json_extract_str_after(const char *hay, const char *key, char *out, size_t max_len) {
    char pat[128];
    snprintf(pat, sizeof(pat), "\"%s\"", key);
    const char *p = strstr(hay, pat);
    if (!p) return 0;
    p += strlen(pat);
    while (*p == ' ' || *p == ':' || *p == '\t' || *p == '\r' || *p == '\n') p++;
    if (*p != '"') return 0;
    p++;
    size_t i = 0;
    while (*p && *p != '"' && i + 2 < max_len) {
        if (*p == '\\' && p[1]) {
            p++;
            if (*p == 'n') { out[i++] = '\r'; out[i++] = '\n'; }
            else if (*p == 'r') { /* skip, handled by \n */ }
            else if (*p == 't') { out[i++] = ' '; out[i++] = ' '; }
            else out[i++] = *p;
            p++;
        } else {
            out[i++] = *p++;
        }
    }
    out[i] = 0;
    return 1;
}

static int check_github_update_win(const char *active_ver, github_update_t *out) {
    memset(out, 0, sizeof(*out));
    uint32_t jlen = 0;
    uint8_t *jdata = winhttp_get_url("https://api.github.com/repos/abetllacer/a7iii-mods-releases/releases/latest", &jlen);
    if (!jdata) return -1;
    const char *js = (const char *)jdata;

    if (!json_extract_str_after(js, "tag_name", out->tag, sizeof(out->tag)) || out->tag[0] == 0) {
        free(jdata);
        return 0;
    }
    if (strcmp(out->tag, active_ver) == 0 || compare_versions_w(out->tag, active_ver) < 0) {
        free(jdata);
        return 0;
    }
    json_extract_str_after(js, "name", out->release_name, sizeof(out->release_name));
    if (!json_extract_str_after(js, "body", out->changelog, sizeof(out->changelog)) || out->changelog[0] == 0) {
        snprintf(out->changelog, sizeof(out->changelog), "Release %s available on GitHub.", out->tag);
    }

    const char *cur = js;
    while ((cur = strstr(cur, "\"browser_download_url\"")) != NULL) {
        char url[512] = {0};
        if (json_extract_str_after(cur, "browser_download_url", url, sizeof(url))) {
            if (strstr(url, "/MLV2.TAR")) strncpy(out->tar_url, url, sizeof(out->tar_url) - 1);
            else if (strstr(url, "/libJit.so")) strncpy(out->jit_url, url, sizeof(out->jit_url) - 1);
            else if (strstr(url, "/SHA256SUMS")) strncpy(out->sums_url, url, sizeof(out->sums_url) - 1);
            else if (strstr(url, "/manifest.json")) strncpy(out->manifest_url, url, sizeof(out->manifest_url) - 1);
        }
        cur += 22;
    }
    free(jdata);
    if (out->tar_url[0] && out->jit_url[0]) {
        out->available = 1;
        return 1;
    }
    return 0;
}

#endif
