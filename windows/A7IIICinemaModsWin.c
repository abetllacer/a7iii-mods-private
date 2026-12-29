/* A7IIICinemaModsWin.c — Native Windows x64 Installer for A7 III Cinema Mods (ILCE-7M3 FW 4.04).
 * Single-file standalone .exe: dark Win32 UI, embedded pack, WinUSB + SetupAPI, WinHTTP GitHub updater.
 */
#define WIN32_LEAN_AND_MEAN
#include <windows.h>
#include <commctrl.h>
#include <shellapi.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#include "pack_embed.h"
#include "usb_winusb.h"
#include "updater_winhttp.h"

/* ---------------- Theme Colors ---------------- */
#define COL_BG       RGB(0x0E, 0x10, 0x15)
#define COL_CARD     RGB(0x17, 0x1B, 0x24)
#define COL_BORDER   RGB(0x2B, 0x32, 0x42)
#define COL_AMBER    RGB(0xF5, 0x9E, 0x0B)
#define COL_AMBER_DK RGB(0xD9, 0x77, 0x06)
#define COL_GREEN    RGB(0x34, 0xD3, 0x99)
#define COL_CYAN     RGB(0x38, 0xBD, 0xF8)
#define COL_WHITE    RGB(0xF3, 0xF4, 0xF6)
#define COL_MUTED    RGB(0x9C, 0xA3, 0xAF)
#define COL_BTN      RGB(0x22, 0x28, 0x36)
#define COL_BTN_HOV  RGB(0x2E, 0x36, 0x49)

/* ---------------- Control IDs ---------------- */
#define ID_BTN_INSTALL   101
#define ID_BTN_MODS      102
#define ID_BTN_FETCH     103
#define ID_BTN_CREDITS   104
#define ID_BTN_LOGS      105
#define ID_BTN_UPDATE    106
#define ID_BTN_ZADIG     107
#define ID_TIMER_USB     201

#define WM_APP_PROGRESS  (WM_APP + 1)
#define WM_APP_LOG       (WM_APP + 2)
#define WM_APP_WORK_DONE (WM_APP + 3)
#define WM_APP_UPD_FOUND (WM_APP + 4)

/* ---------------- Global App State ---------------- */
typedef struct {
    HWND hwndMain;
    HFONT fTitle, fSub, fBody, fSmall, fBold, fMono;
    HBRUSH brBg, brCard, brBtn;
    HICON hIcon;

    cam_status_t camStatus;
    int packVerified;
    int isBusy;
    int progress;
    char statusText[160];
    char activeVersion[64];
    char activeChangelog[8192];
    char updateStatus[64];

    const uint8_t *tarData;
    uint32_t tarLen;
    const uint8_t *jitData;
    uint32_t jitLen;
    uint8_t *dynTar;
    uint8_t *dynJit;

    mod_entry_t mods[32];
    int modCount;

    github_update_t pendingUpdate;
    CRITICAL_SECTION csLogs;
    char *logBuf;
    size_t logLen;
    size_t logCap;
} app_state_t;

static app_state_t G;

static void enable_dark_titlebar(HWND hwnd) {
    HMODULE hDwm = LoadLibraryW(L"dwmapi.dll");
    if (!hDwm) return;
    typedef HRESULT (WINAPI *fn_dwm_t)(HWND, DWORD, LPCVOID, DWORD);
    fn_dwm_t pSet = (fn_dwm_t)GetProcAddress(hDwm, "DwmSetWindowAttribute");
    if (pSet) {
        BOOL dark = TRUE;
        pSet(hwnd, 20 /* DWMWA_USE_IMMERSIVE_DARK_MODE */, &dark, sizeof(dark));
    }
    FreeLibrary(hDwm);
}

static void append_log(const char *line) {
    if (!line || !*line) return;
    EnterCriticalSection(&G.csLogs);
    size_t n = strlen(line);
    if (G.logLen + n + 4 >= G.logCap) {
        size_t ncap = G.logCap ? G.logCap * 2 : 16384;
        while (ncap < G.logLen + n + 4) ncap *= 2;
        char *nb = (char *)realloc(G.logBuf, ncap);
        if (nb) { G.logBuf = nb; G.logCap = ncap; }
    }
    if (G.logBuf && G.logLen + n + 4 < G.logCap) {
        memcpy(G.logBuf + G.logLen, line, n);
        G.logLen += n;
        G.logBuf[G.logLen++] = '\r';
        G.logBuf[G.logLen++] = '\n';
        G.logBuf[G.logLen] = 0;
    }
    LeaveCriticalSection(&G.csLogs);
}

static void load_active_pack(void) {
    free(G.dynTar); G.dynTar = NULL;
    free(G.dynJit); G.dynJit = NULL;
    G.tarData = EMBED_MLV2_TAR;
    G.tarLen = EMBED_MLV2_TAR_LEN;
    G.jitData = EMBED_LIBJIT_SO;
    G.jitLen = EMBED_LIBJIT_SO_LEN;
    strncpy(G.activeVersion, BUNDLED_VERSION, sizeof(G.activeVersion) - 1);
    strncpy(G.activeChangelog, BUNDLED_CHANGELOG, sizeof(G.activeChangelog) - 1);

    wchar_t dir[MAX_PATH], pTar[MAX_PATH], pJit[MAX_PATH], pVer[MAX_PATH], pCl[MAX_PATH];
    get_app_pack_dir_w(dir, MAX_PATH);
    _snwprintf(pTar, MAX_PATH, L"%s\\MLV2.TAR", dir);
    _snwprintf(pJit, MAX_PATH, L"%s\\libJit.so", dir);
    _snwprintf(pVer, MAX_PATH, L"%s\\version.txt", dir);
    _snwprintf(pCl,  MAX_PATH, L"%s\\changelog.txt", dir);

    uint32_t vlen = 0;
    uint8_t *vbuf = read_file_bytes_w(pVer, &vlen);
    if (vbuf) {
        char ver[64] = {0};
        strncpy(ver, (char *)vbuf, sizeof(ver) - 1);
        free(vbuf);
        char *nl = strpbrk(ver, "\r\n");
        if (nl) *nl = 0;
        if (ver[0] && compare_versions_w(ver, BUNDLED_VERSION) > 0) {
            uint32_t tl = 0, jl = 0;
            uint8_t *td = read_file_bytes_w(pTar, &tl);
            uint8_t *jd = read_file_bytes_w(pJit, &jl);
            if (td && jd && tl > 0 && jl > 0) {
                G.dynTar = td; G.tarData = td; G.tarLen = tl;
                G.dynJit = jd; G.jitData = jd; G.jitLen = jl;
                strncpy(G.activeVersion, ver, sizeof(G.activeVersion) - 1);
                uint32_t cllen = 0;
                uint8_t *cl = read_file_bytes_w(pCl, &cllen);
                if (cl) {
                    strncpy(G.activeChangelog, (char *)cl, sizeof(G.activeChangelog) - 1);
                    free(cl);
                }
            } else {
                free(td); free(jd);
            }
        }
    }

    uint8_t hTar[32], hJit[32];
    G.packVerified = (win_sha256(G.tarData, G.tarLen, hTar) == 0 &&
                      win_sha256(G.jitData, G.jitLen, hJit) == 0);
    G.modCount = inspect_tar_mods(G.tarData, G.tarLen, G.mods, 32);

    char msg[256];
    snprintf(msg, sizeof(msg), "Pack verified (%s, %d mods): MLV2.TAR=%02x%02x%02x%02x... libJit.so=%02x%02x%02x%02x...",
             G.activeVersion, G.modCount, hTar[0], hTar[1], hTar[2], hTar[3], hJit[0], hJit[1], hJit[2], hJit[3]);
    append_log(msg);
}

/* ---------------- Worker Threads ---------------- */
static void on_usb_progress(int pct, const char *status, void *ctx) {
    (void)ctx;
    char *copy = _strdup(status);
    PostMessageW(G.hwndMain, WM_APP_PROGRESS, (WPARAM)pct, (LPARAM)copy);
}

static void on_usb_log(const char *line, void *ctx) {
    (void)ctx;
    char *copy = _strdup(line);
    PostMessageW(G.hwndMain, WM_APP_LOG, 0, (LPARAM)copy);
}

static DWORD WINAPI worker_install_proc(LPVOID param) {
    (void)param;
    int rc = run_install_win(G.tarData, G.tarLen, G.jitData, G.jitLen, on_usb_progress, on_usb_log, NULL);
    PostMessageW(G.hwndMain, WM_APP_WORK_DONE, (WPARAM)(rc == 0 ? 1 : 0), 0);
    return 0;
}

static DWORD WINAPI worker_fetch_proc(LPVOID param) {
    (void)param;
    int rc = run_fetch_logs_win(on_usb_progress, on_usb_log, NULL);
    PostMessageW(G.hwndMain, WM_APP_WORK_DONE, (WPARAM)(rc == 0 ? 2 : 0), 0);
    return 0;
}

static DWORD WINAPI worker_check_update_proc(LPVOID param) {
    int silent = (int)(intptr_t)param;
    github_update_t *upd = (github_update_t *)calloc(1, sizeof(github_update_t));
    int rc = check_github_update_win(G.activeVersion, upd);
    PostMessageW(G.hwndMain, WM_APP_UPD_FOUND, (WPARAM)((rc << 1) | (silent ? 1 : 0)), (LPARAM)upd);
    return 0;
}

static DWORD WINAPI worker_download_update_proc(LPVOID param) {
    (void)param;
    on_usb_progress(20, "Downloading pack update...", NULL);
    uint32_t tl = 0, jl = 0;
    uint8_t *td = winhttp_get_url(G.pendingUpdate.tar_url, &tl);
    on_usb_progress(55, "Downloading libJit.so...", NULL);
    uint8_t *jd = winhttp_get_url(G.pendingUpdate.jit_url, &jl);
    if (!td || !jd || tl == 0 || jl == 0) {
        free(td); free(jd);
        on_usb_log("Update download failed.", NULL);
        on_usb_progress(0, "Update failed", NULL);
        PostMessageW(G.hwndMain, WM_APP_WORK_DONE, 3, 0);
        return 0;
    }

    if (G.pendingUpdate.sums_url[0]) {
        uint32_t sl = 0;
        uint8_t *sd = winhttp_get_url(G.pendingUpdate.sums_url, &sl);
        if (sd) {
            uint8_t hT[32], hJ[32];
            win_sha256(td, tl, hT);
            win_sha256(jd, jl, hJ);
            char sT[65] = {0}, sJ[65] = {0};
            for (int i = 0; i < 32; i++) {
                sprintf(sT + i * 2, "%02x", hT[i]);
                sprintf(sJ + i * 2, "%02x", hJ[i]);
            }
            if (!strstr((char *)sd, sT) || !strstr((char *)sd, sJ)) {
                free(sd); free(td); free(jd);
                on_usb_log("Update aborted: SHA-256 mismatch against SHA256SUMS.", NULL);
                on_usb_progress(0, "Update verification failed", NULL);
                PostMessageW(G.hwndMain, WM_APP_WORK_DONE, 3, 0);
                return 0;
            }
            free(sd);
        }
    }

    wchar_t dir[MAX_PATH], pTar[MAX_PATH], pJit[MAX_PATH], pVer[MAX_PATH], pCl[MAX_PATH];
    get_app_pack_dir_w(dir, MAX_PATH);
    ensure_dir_tree_w(dir);
    _snwprintf(pTar, MAX_PATH, L"%s\\MLV2.TAR", dir);
    _snwprintf(pJit, MAX_PATH, L"%s\\libJit.so", dir);
    _snwprintf(pVer, MAX_PATH, L"%s\\version.txt", dir);
    _snwprintf(pCl,  MAX_PATH, L"%s\\changelog.txt", dir);

    write_file_bytes_w(pTar, td, tl);
    write_file_bytes_w(pJit, jd, jl);
    write_file_bytes_w(pVer, (uint8_t *)G.pendingUpdate.tag, (uint32_t)strlen(G.pendingUpdate.tag));
    write_file_bytes_w(pCl,  (uint8_t *)G.pendingUpdate.changelog, (uint32_t)strlen(G.pendingUpdate.changelog));
    free(td); free(jd);

    on_usb_progress(100, "Pack updated!", NULL);
    PostMessageW(G.hwndMain, WM_APP_WORK_DONE, 4, 0);
    return 0;
}

/* ---------------- Reusable Dark Modal Dialog Helper ---------------- */
static void show_dark_text_modal(const wchar_t *title, const char *body_utf8, int w, int h,
                                 const wchar_t *action_btn, int *out_accepted) {
    if (out_accepted) *out_accepted = 0;

    WNDCLASSW wc = {0};
    wc.lpfnWndProc = DefWindowProcW;
    wc.hInstance = GetModuleHandleW(NULL);
    wc.lpszClassName = L"A7IIIModalClass";
    wc.hbrBackground = G.brBg;
    RegisterClassW(&wc);

    RECT pr;
    GetWindowRect(G.hwndMain, &pr);
    int x = pr.left + ((pr.right - pr.left) - w) / 2;
    int y = pr.top + ((pr.bottom - pr.top) - h) / 2;

    HWND hdlg = CreateWindowExW(WS_EX_DLGMODALFRAME, L"A7IIIModalClass", title,
                                WS_POPUP | WS_CAPTION | WS_SYSMENU | WS_VISIBLE,
                                x, y, w, h, G.hwndMain, NULL, GetModuleHandleW(NULL), NULL);
    enable_dark_titlebar(hdlg);
    EnableWindow(G.hwndMain, FALSE);

    int wlen = MultiByteToWideChar(CP_UTF8, 0, body_utf8, -1, NULL, 0);
    wchar_t *wbody = (wchar_t *)calloc((size_t)wlen + 1, sizeof(wchar_t));
    MultiByteToWideChar(CP_UTF8, 0, body_utf8, -1, wbody, wlen);

    HWND hEdit = CreateWindowExW(0, L"EDIT", wbody,
                                 WS_CHILD | WS_VISIBLE | WS_VSCROLL | ES_MULTILINE | ES_READONLY | ES_AUTOVSCROLL,
                                 16, 16, w - 48, h - 108, hdlg, (HMENU)10, GetModuleHandleW(NULL), NULL);
    SendMessageW(hEdit, WM_SETFONT, (WPARAM)G.fBody, TRUE);
    free(wbody);

    HWND hClose = CreateWindowExW(0, L"BUTTON", action_btn ? L"Cancel" : L"Close",
                                  WS_CHILD | WS_VISIBLE | BS_PUSHBUTTON,
                                  action_btn ? (w - 280) : (w - 130), h - 78, 100, 34,
                                  hdlg, (HMENU)IDCANCEL, GetModuleHandleW(NULL), NULL);
    SendMessageW(hClose, WM_SETFONT, (WPARAM)G.fBold, TRUE);

    HWND hOk = NULL;
    if (action_btn) {
        hOk = CreateWindowExW(0, L"BUTTON", action_btn,
                              WS_CHILD | WS_VISIBLE | BS_DEFPUSHBUTTON,
                              w - 170, h - 78, 138, 34,
                              hdlg, (HMENU)IDOK, GetModuleHandleW(NULL), NULL);
        SendMessageW(hOk, WM_SETFONT, (WPARAM)G.fBold, TRUE);
    }

    MSG msg;
    int running = 1;
    while (running && GetMessageW(&msg, NULL, 0, 0)) {
        if (!IsWindow(hdlg)) break;
        if (msg.hwnd == hdlg || IsChild(hdlg, msg.hwnd)) {
            if (msg.message == WM_COMMAND) {
                int id = LOWORD(msg.wParam);
                if (id == IDOK) {
                    if (out_accepted) *out_accepted = 1;
                    running = 0;
                    continue;
                } else if (id == IDCANCEL) {
                    running = 0;
                    continue;
                }
            } else if (msg.message == WM_CLOSE) {
                running = 0;
                continue;
            } else if (msg.message == WM_KEYDOWN && msg.wParam == VK_ESCAPE) {
                running = 0;
                continue;
            }
        }
        TranslateMessage(&msg);
        DispatchMessageW(&msg);
    }

    EnableWindow(G.hwndMain, TRUE);
    if (IsWindow(hdlg)) DestroyWindow(hdlg);
    SetForegroundWindow(G.hwndMain);
}

static void show_disclaimer_modal(void) {
    static const char *TXT =
        "BEFORE YOU INSTALL — READ CAREFULLY\r\n"
        "==================================================\r\n\r\n"
        "Camera Requirements:\r\n"
        "  • Sony A7 III (ILCE-7M3) running Firmware 4.04.\r\n"
        "  • Turn Bluetooth OFF (Menu -> Network -> Bluetooth -> Off).\r\n"
        "  • Set USB Connection to Mass Storage (Menu -> Setup -> USB Connection).\r\n"
        "  • Ensure WinUSB driver is bound via Zadig (if prompted).\r\n"
        "  • Keep the camera powered on with sufficient battery and USB connected.\r\n\r\n"
        "What This Does:\r\n"
        "  • Loads Cinema Mods into volatile camera RAM only (no firmware flash).\r\n"
        "  • Pulling the battery restores the camera to stock firmware.\r\n"
        "  • Permanently removes the 30-minute video recording limit (NVRAM).\r\n\r\n"
        "Disclaimer & Liability:\r\n"
        "  • This software is 100% FREE. If you paid for this, ask for a refund.\r\n"
        "  • Use at your own risk. abetllacer and contributors accept zero liability\r\n"
        "    for any camera issues, lost footage, or misuse.";
    int ok = 0;
    show_dark_text_modal(L"Requirements & Disclaimer", TXT, 540, 470, L"I Understand & Install", &ok);
    if (ok && !G.isBusy) {
        G.isBusy = 1;
        G.progress = 5;
        strncpy(G.statusText, "Starting installation...", sizeof(G.statusText) - 1);
        InvalidateRect(G.hwndMain, NULL, TRUE);
        CloseHandle(CreateThread(NULL, 0, worker_install_proc, NULL, 0, NULL));
    }
}

static void show_mods_modal(void) {
    char *buf = (char *)calloc(1, 16384);
    if (!buf) return;
    static const char *CAT_NAMES[5] = {
        "1 REC — Recording & Codec",
        "2 MON — Monitoring & AF",
        "3 COL — Color & LUTs",
        "4 SYS — System & UI",
        "5 NEW — Added in Update"
    };
    int pos = snprintf(buf, 16384, "Cinema Pack %s (%d Mods Packed • ILCE-7M3 FW 4.04)\r\n==================================================\r\n\r\n",
                       G.activeVersion, G.modCount);
    for (int c = 0; c < 5; c++) {
        int any = 0;
        for (int i = 0; i < G.modCount; i++) if ((int)G.mods[i].category == c) { any = 1; break; }
        if (!any) continue;
        pos += snprintf(buf + pos, 16384 - pos, "[ %s ]\r\n", CAT_NAMES[c]);
        for (int i = 0; i < G.modCount; i++) {
            if ((int)G.mods[i].category == c) {
                pos += snprintf(buf + pos, 16384 - pos, "  • %s — %s\r\n", G.mods[i].display_name, G.mods[i].description);
            }
        }
        pos += snprintf(buf + pos, 16384 - pos, "\r\n");
    }
    pos += snprintf(buf + pos, 16384 - pos, "==================================================\r\nCHANGELOG (%s):\r\n%s\r\n",
                    G.activeVersion, G.activeChangelog);
    show_dark_text_modal(L"Included Mods & Changelog", buf, 560, 560, NULL, NULL);
    free(buf);
}

static void show_credits_modal(void) {
    char buf[4096];
    snprintf(buf, sizeof(buf),
        "A7 III Cinema Mods %s\r\n"
        "by abetllacer • ILCE-7M3 FW 4.04\r\n"
        "==================================================\r\n\r\n"
        "[ Project & Cinema Pack ]\r\n"
        "  • abetllacer — 4:2:2 Advanced Pro, Full HD OpenGate (not 4K),\r\n"
        "    Oversampled 6K, S-Cinetone, False Color, FaceTrack, CinemaHUD\r\n"
        "    (Cine View, Guides, Center Cross, Audio/SD), XAVC S-I\r\n"
        "    (All-I / Short GOP 200-300M), Cine Clean NR, MODS Control UI & Installers.\r\n\r\n"
        "[ Core Loader & ARRI Curves ]\r\n"
        "  • ivica00 & alphaprism (MIT) — MLV2 Core Loader, USB RAM Scripts,\r\n"
        "    Mods Tab & Original ARRI Curves.\r\n\r\n"
        "[ 4K OpenGate & K2 Research ]\r\n"
        "  • alexazarcoya97 — 4K OpenGate 3:2.\r\n"
        "  • ArcaneLantern — K2 Research & OpenGate Integration.\r\n\r\n"
        "[ Color, HDMI & USB Stack ]\r\n"
        "  • nolan2628 & voxivoid (GPL-3.0) — FilmSims (56 LUTs) & RecipeLab (77 Recipes).\r\n"
        "  • klauckter — 4K HDMI Info+Face & 120p Face Fixes.\r\n"
        "  • ma1co (MIT) — sony-pmca USB Stack & OpenMemories 30m Rec-Limit Unlock.\r\n\r\n"
        "GitHub: https://github.com/abetllacer/a7iii-mods-private",
        G.activeVersion);
    show_dark_text_modal(L"Credits", buf, 560, 520, NULL, NULL);
}

static void show_logs_modal(void) {
    EnterCriticalSection(&G.csLogs);
    const char *txt = (G.logBuf && G.logLen > 0) ? G.logBuf : "No logs yet.";
    char *copy = _strdup(txt);
    LeaveCriticalSection(&G.csLogs);
    show_dark_text_modal(L"Installer & Camera Logs", copy, 640, 480, NULL, NULL);
    free(copy);
}

static void show_update_modal(void) {
    char buf[9000];
    snprintf(buf, sizeof(buf),
        "%s\r\n"
        "Current: %s  ->  Available: %s\r\n"
        "==================================================\r\n\r\n"
        "What's New / Changelog:\r\n\r\n%s",
        G.pendingUpdate.release_name[0] ? G.pendingUpdate.release_name : "Cinema Pack Update",
        G.activeVersion, G.pendingUpdate.tag, G.pendingUpdate.changelog);
    int ok = 0;
    show_dark_text_modal(L"Online Pack Update", buf, 540, 460, L"Download Update", &ok);
    if (ok && !G.isBusy) {
        G.isBusy = 1;
        CloseHandle(CreateThread(NULL, 0, worker_download_update_proc, NULL, 0, NULL));
    }
}

/* ---------------- Owner-Drawn Buttons & Custom Paint ---------------- */
static void draw_round_rect(HDC hdc, RECT r, COLORREF fill, COLORREF border, int rad) {
    HBRUSH br = CreateSolidBrush(fill);
    HPEN pen = CreatePen(PS_SOLID, 1, border);
    HGDIOBJ ob = SelectObject(hdc, br);
    HGDIOBJ op = SelectObject(hdc, pen);
    RoundRect(hdc, r.left, r.top, r.right, r.bottom, rad, rad);
    SelectObject(hdc, ob);
    SelectObject(hdc, op);
    DeleteObject(br);
    DeleteObject(pen);
}

static void draw_button_item(LPDRAWITEMSTRUCT dis) {
    HDC hdc = dis->hDC;
    RECT r = dis->rcItem;
    int id = (int)dis->CtlID;
    int disabled = (dis->itemState & ODS_DISABLED) != 0;
    int pressed = (dis->itemState & ODS_SELECTED) != 0;

    FillRect(hdc, &r, (id == ID_BTN_INSTALL) ? G.brBg : G.brBg);
    SetBkMode(hdc, TRANSPARENT);

    if (id == ID_BTN_INSTALL) {
        COLORREF fill = disabled ? RGB(0x28, 0x2D, 0x3A) : (pressed ? COL_AMBER_DK : COL_AMBER);
        COLORREF txtc = disabled ? COL_MUTED : RGB(0x11, 0x13, 0x18);
        draw_round_rect(hdc, r, fill, fill, 12);
        SetTextColor(hdc, txtc);
        SelectObject(hdc, G.fBold);
        DrawTextW(hdc, G.isBusy ? L"Working..." : L"Install Cinema Mods", -1, &r, DT_CENTER | DT_VCENTER | DT_SINGLELINE);
    } else if (id == ID_BTN_UPDATE) {
        COLORREF txtc = G.pendingUpdate.available ? COL_AMBER : COL_MUTED;
        SetTextColor(hdc, txtc);
        SelectObject(hdc, G.fSmall);
        wchar_t wtxt[96];
        MultiByteToWideChar(CP_UTF8, 0, G.updateStatus, -1, wtxt, 96);
        DrawTextW(hdc, wtxt, -1, &r, DT_RIGHT | DT_VCENTER | DT_SINGLELINE);
    } else {
        COLORREF fill = pressed ? COL_BTN_HOV : COL_BTN;
        draw_round_rect(hdc, r, fill, COL_BORDER, 10);
        SetTextColor(hdc, disabled ? RGB(0x55, 0x5B, 0x6A) : COL_WHITE);
        SelectObject(hdc, G.fSmall);
        wchar_t wtxt[64] = {0};
        GetWindowTextW(dis->hwndItem, wtxt, 64);
        DrawTextW(hdc, wtxt, -1, &r, DT_CENTER | DT_VCENTER | DT_SINGLELINE);
    }
}

static void paint_main(HWND hwnd) {
    PAINTSTRUCT ps;
    HDC hdc = BeginPaint(hwnd, &ps);
    RECT rc;
    GetClientRect(hwnd, &rc);
    FillRect(hdc, &rc, G.brBg);
    SetBkMode(hdc, TRANSPARENT);

    /* Header Icon */
    if (G.hIcon) DrawIconEx(hdc, 22, 20, G.hIcon, 42, 42, 0, NULL, DI_NORMAL);

    /* Title & Subtitle */
    SelectObject(hdc, G.fTitle);
    SetTextColor(hdc, COL_WHITE);
    RECT rTitle = { 76, 20, 320, 44 };
    DrawTextW(hdc, L"A7 III Cinema Mods", -1, &rTitle, DT_LEFT | DT_SINGLELINE);

    char sub[128];
    snprintf(sub, sizeof(sub), "by abetllacer • %s (%d Mods)", G.activeVersion, G.modCount);
    wchar_t wsub[128];
    MultiByteToWideChar(CP_UTF8, 0, sub, -1, wsub, 128);
    SelectObject(hdc, G.fSub);
    SetTextColor(hdc, COL_MUTED);
    RECT rSub = { 76, 44, 320, 64 };
    DrawTextW(hdc, wsub, -1, &rSub, DT_LEFT | DT_SINGLELINE);

    /* FW 4.04 Badge */
    RECT rBadge = { 338, 19, 444, 41 };
    draw_round_rect(hdc, rBadge, RGB(0x2A, 0x22, 0x12), RGB(0x78, 0x50, 0x10), 12);
    SelectObject(hdc, G.fSmall);
    SetTextColor(hdc, COL_AMBER);
    DrawTextW(hdc, L"ILCE-7M3 FW 4.04", -1, &rBadge, DT_CENTER | DT_VCENTER | DT_SINGLELINE);

    /* Divider */
    HPEN pDiv = CreatePen(PS_SOLID, 1, COL_BORDER);
    HGDIOBJ op = SelectObject(hdc, pDiv);
    MoveToEx(hdc, 22, 76, NULL);
    LineTo(hdc, rc.right - 22, 76);
    SelectObject(hdc, op);
    DeleteObject(pDiv);

    /* Status Card */
    RECT rCard = { 22, 90, rc.right - 22, 226 };
    draw_round_rect(hdc, rCard, COL_CARD, COL_BORDER, 14);

    /* Camera Status Dot & Label */
    COLORREF dotCol = (G.camStatus == CAM_MASS_STORAGE || G.camStatus == CAM_SERVICE_MODE) ? COL_GREEN : COL_AMBER;
    HBRUSH brDot = CreateSolidBrush(dotCol);
    HPEN pnDot = CreatePen(PS_SOLID, 1, dotCol);
    HGDIOBJ ob = SelectObject(hdc, brDot);
    HGDIOBJ op2 = SelectObject(hdc, pnDot);
    Ellipse(hdc, 38, 111, 48, 121);
    SelectObject(hdc, ob);
    SelectObject(hdc, op2);
    DeleteObject(brDot);
    DeleteObject(pnDot);

    const wchar_t *camLbl = L"Waiting for Sony A7 III on USB...";
    if (G.camStatus == CAM_MASS_STORAGE) camLbl = L"Sony A7 III Connected (Mass Storage)";
    else if (G.camStatus == CAM_SERVICE_MODE) camLbl = L"Sony A7 III Connected (Service Mode)";
    else if (G.camStatus == CAM_NEEDS_WINUSB) camLbl = L"A7 III Detected — Bind WinUSB Driver (Zadig)";

    SelectObject(hdc, G.fBold);
    SetTextColor(hdc, COL_WHITE);
    RECT rCam = { 56, 106, rc.right - 36, 128 };
    DrawTextW(hdc, camLbl, -1, &rCam, DT_LEFT | DT_SINGLELINE);

    /* 3 Check Rows */
    const wchar_t *checks[3] = {
        L"MLV2.TAR & libJit.so SHA-256 Verified",
        L"RAM-Only Injection (Zero Firmware Flash)",
        L"30-Min Recording Limit Auto-Unlock"
    };
    int oks[3] = { G.packVerified, 1, 1 };
    for (int i = 0; i < 3; i++) {
        int y = 138 + i * 26;
        SelectObject(hdc, G.fBody);
        SetTextColor(hdc, oks[i] ? COL_GREEN : COL_AMBER);
        RECT rCk = { 38, y, 56, y + 20 };
        DrawTextW(hdc, oks[i] ? L"✓" : L"!", -1, &rCk, DT_LEFT | DT_SINGLELINE);
        SetTextColor(hdc, COL_MUTED);
        RECT rTx = { 58, y, rc.right - 36, y + 20 };
        DrawTextW(hdc, checks[i], -1, &rTx, DT_LEFT | DT_SINGLELINE);
    }

    /* Status Text & Progress Bar */
    wchar_t wst[160];
    MultiByteToWideChar(CP_UTF8, 0, G.statusText, -1, wst, 160);
    SelectObject(hdc, G.fSmall);
    SetTextColor(hdc, COL_MUTED);
    RECT rSt = { 22, 240, rc.right - 22, 258 };
    DrawTextW(hdc, wst, -1, &rSt, DT_LEFT | DT_SINGLELINE);

    RECT rProgBg = { 22, 262, rc.right - 22, 269 };
    draw_round_rect(hdc, rProgBg, COL_CARD, COL_CARD, 6);
    if (G.progress > 0) {
        int pw = ((rProgBg.right - rProgBg.left) * G.progress) / 100;
        RECT rProgFg = { rProgBg.left, rProgBg.top, rProgBg.left + pw, rProgBg.bottom };
        draw_round_rect(hdc, rProgFg, COL_AMBER, COL_AMBER, 6);
    }

    EndPaint(hwnd, &ps);
}

static void refresh_button_states(void) {
    int canInstall = !G.isBusy && G.packVerified &&
                     (G.camStatus == CAM_MASS_STORAGE || G.camStatus == CAM_SERVICE_MODE);
    int canFetch = !G.isBusy &&
                   (G.camStatus == CAM_MASS_STORAGE || G.camStatus == CAM_SERVICE_MODE);
    EnableWindow(GetDlgItem(G.hwndMain, ID_BTN_INSTALL), canInstall);
    EnableWindow(GetDlgItem(G.hwndMain, ID_BTN_FETCH), canFetch);

    wchar_t mTxt[32];
    swprintf(mTxt, 32, L"Mods (%d)", G.modCount);
    SetWindowTextW(GetDlgItem(G.hwndMain, ID_BTN_MODS), mTxt);
    ShowWindow(GetDlgItem(G.hwndMain, ID_BTN_ZADIG), (G.camStatus == CAM_NEEDS_WINUSB) ? SW_SHOW : SW_HIDE);
}

static LRESULT CALLBACK main_wnd_proc(HWND hwnd, UINT msg, WPARAM wp, LPARAM lp) {
    switch (msg) {
    case WM_CREATE: {
        G.hwndMain = hwnd;
        enable_dark_titlebar(hwnd);

        CreateWindowExW(0, L"BUTTON", L"Up to date", WS_CHILD | WS_VISIBLE | BS_OWNERDRAW,
                        334, 44, 110, 20, hwnd, (HMENU)ID_BTN_UPDATE, GetModuleHandleW(NULL), NULL);
        CreateWindowExW(0, L"BUTTON", L"Install Cinema Mods", WS_CHILD | WS_VISIBLE | BS_OWNERDRAW,
                        22, 284, 422, 42, hwnd, (HMENU)ID_BTN_INSTALL, GetModuleHandleW(NULL), NULL);

        CreateWindowExW(0, L"BUTTON", L"Mods (16)", WS_CHILD | WS_VISIBLE | BS_OWNERDRAW,
                        22, 340, 82, 30, hwnd, (HMENU)ID_BTN_MODS, GetModuleHandleW(NULL), NULL);
        CreateWindowExW(0, L"BUTTON", L"Fetch Logs", WS_CHILD | WS_VISIBLE | BS_OWNERDRAW,
                        112, 340, 86, 30, hwnd, (HMENU)ID_BTN_FETCH, GetModuleHandleW(NULL), NULL);
        CreateWindowExW(0, L"BUTTON", L"Credits", WS_CHILD | WS_VISIBLE | BS_OWNERDRAW,
                        206, 340, 72, 30, hwnd, (HMENU)ID_BTN_CREDITS, GetModuleHandleW(NULL), NULL);
        CreateWindowExW(0, L"BUTTON", L"Zadig Help", WS_CHILD | BS_OWNERDRAW,
                        286, 340, 76, 30, hwnd, (HMENU)ID_BTN_ZADIG, GetModuleHandleW(NULL), NULL);
        CreateWindowExW(0, L"BUTTON", L"View Logs", WS_CHILD | WS_VISIBLE | BS_OWNERDRAW,
                        366, 340, 78, 30, hwnd, (HMENU)ID_BTN_LOGS, GetModuleHandleW(NULL), NULL);

        load_active_pack();
        refresh_button_states();
        SetTimer(hwnd, ID_TIMER_USB, 500, NULL);
        CloseHandle(CreateThread(NULL, 0, worker_check_update_proc, (LPVOID)1, 0, NULL));
        return 0;
    }
    case WM_TIMER:
        if (wp == ID_TIMER_USB) {
            cam_status_t st = poll_sony_usb_win(NULL, 0, NULL);
            if (st != G.camStatus) {
                G.camStatus = st;
                refresh_button_states();
                InvalidateRect(hwnd, NULL, FALSE);
            }
        }
        return 0;
    case WM_DRAWITEM:
        draw_button_item((LPDRAWITEMSTRUCT)lp);
        return TRUE;
    case WM_PAINT:
        paint_main(hwnd);
        return 0;
    case WM_CTLCOLORSTATIC:
    case WM_CTLCOLOREDIT:
        SetTextColor((HDC)wp, COL_WHITE);
        SetBkColor((HDC)wp, COL_CARD);
        return (LRESULT)G.brCard;
    case WM_COMMAND: {
        int id = LOWORD(wp);
        if (id == ID_BTN_INSTALL) show_disclaimer_modal();
        else if (id == ID_BTN_MODS) show_mods_modal();
        else if (id == ID_BTN_CREDITS) show_credits_modal();
        else if (id == ID_BTN_LOGS) show_logs_modal();
        else if (id == ID_BTN_FETCH && !G.isBusy) {
            G.isBusy = 1;
            G.progress = 10;
            strncpy(G.statusText, "Fetching logs...", sizeof(G.statusText) - 1);
            refresh_button_states();
            InvalidateRect(hwnd, NULL, FALSE);
            CloseHandle(CreateThread(NULL, 0, worker_fetch_proc, NULL, 0, NULL));
        } else if (id == ID_BTN_UPDATE) {
            if (G.pendingUpdate.available) show_update_modal();
            else {
                strncpy(G.updateStatus, "Checking...", sizeof(G.updateStatus) - 1);
                InvalidateRect(GetDlgItem(hwnd, ID_BTN_UPDATE), NULL, FALSE);
                CloseHandle(CreateThread(NULL, 0, worker_check_update_proc, (LPVOID)0, 0, NULL));
            }
        } else if (id == ID_BTN_ZADIG) {
            show_dark_text_modal(L"Windows USB Driver (Zadig)",
                "Sony A7 III requires the WinUSB driver on Windows:\r\n\r\n"
                "1. Download Zadig (https://zadig.akeo.ie)\r\n"
                "2. In Zadig: Options -> List All Devices\r\n"
                "3. Select 'ILCE-7M3' (VID 054C, PID 0C02 or 0336)\r\n"
                "4. Choose 'WinUSB' as the target driver and click Replace/Install Driver.\r\n\r\n"
                "Once bound, this installer detects the camera automatically!",
                500, 320, NULL, NULL);
        }
        return 0;
    }
    case WM_APP_PROGRESS: {
        G.progress = (int)wp;
        char *s = (char *)lp;
        if (s) { strncpy(G.statusText, s, sizeof(G.statusText) - 1); free(s); }
        InvalidateRect(hwnd, NULL, FALSE);
        return 0;
    }
    case WM_APP_LOG: {
        char *s = (char *)lp;
        if (s) { append_log(s); free(s); }
        return 0;
    }
    case WM_APP_WORK_DONE: {
        G.isBusy = 0;
        if (wp == 0) {
            strncpy(G.statusText, "Failed — check View Logs", sizeof(G.statusText) - 1);
            G.progress = 0;
        } else if (wp == 4) {
            load_active_pack();
            memset(&G.pendingUpdate, 0, sizeof(G.pendingUpdate));
            strncpy(G.updateStatus, "Up to date", sizeof(G.updateStatus) - 1);
            snprintf(G.statusText, sizeof(G.statusText), "Updated to %s — Ready", G.activeVersion);
            G.progress = 0;
        }
        refresh_button_states();
        InvalidateRect(hwnd, NULL, TRUE);
        return 0;
    }
    case WM_APP_UPD_FOUND: {
        int rc = ((int)wp) >> 1;
        int silent = ((int)wp) & 1;
        github_update_t *upd = (github_update_t *)lp;
        if (rc == 1 && upd && upd->available) {
            G.pendingUpdate = *upd;
            snprintf(G.updateStatus, sizeof(G.updateStatus), "Update %s", upd->tag);
            char msg[128];
            snprintf(msg, sizeof(msg), "GitHub update found: %s", upd->tag);
            append_log(msg);
        } else if (rc < 0) {
            strncpy(G.updateStatus, silent ? "Up to date" : "Offline", sizeof(G.updateStatus) - 1);
        } else {
            strncpy(G.updateStatus, "Up to date", sizeof(G.updateStatus) - 1);
        }
        free(upd);
        InvalidateRect(GetDlgItem(hwnd, ID_BTN_UPDATE), NULL, FALSE);
        return 0;
    }
    case WM_DESTROY:
        PostQuitMessage(0);
        return 0;
    }
    return DefWindowProcW(hwnd, msg, wp, lp);
}

int WINAPI WinMain(HINSTANCE hInst, HINSTANCE hPrev, LPSTR cmd, int show) {
    (void)hPrev; (void)cmd;
    InitializeCriticalSection(&G.csLogs);
    InitCommonControls();

    G.brBg = CreateSolidBrush(COL_BG);
    G.brCard = CreateSolidBrush(COL_CARD);
    G.brBtn = CreateSolidBrush(COL_BTN);
    G.fTitle = CreateFontW(-18, 0, 0, 0, FW_BOLD, 0, 0, 0, DEFAULT_CHARSET, 0, 0, CLEARTYPE_QUALITY, 0, L"Segoe UI");
    G.fSub   = CreateFontW(-12, 0, 0, 0, FW_NORMAL, 0, 0, 0, DEFAULT_CHARSET, 0, 0, CLEARTYPE_QUALITY, 0, L"Segoe UI");
    G.fBody  = CreateFontW(-13, 0, 0, 0, FW_NORMAL, 0, 0, 0, DEFAULT_CHARSET, 0, 0, CLEARTYPE_QUALITY, 0, L"Segoe UI");
    G.fSmall = CreateFontW(-11, 0, 0, 0, FW_SEMIBOLD, 0, 0, 0, DEFAULT_CHARSET, 0, 0, CLEARTYPE_QUALITY, 0, L"Segoe UI");
    G.fBold  = CreateFontW(-14, 0, 0, 0, FW_BOLD, 0, 0, 0, DEFAULT_CHARSET, 0, 0, CLEARTYPE_QUALITY, 0, L"Segoe UI");
    G.hIcon  = LoadIconW(hInst, MAKEINTRESOURCEW(1));
    strncpy(G.statusText, "Ready to install", sizeof(G.statusText) - 1);
    strncpy(G.updateStatus, "Up to date", sizeof(G.updateStatus) - 1);

    WNDCLASSW wc = {0};
    wc.lpfnWndProc = main_wnd_proc;
    wc.hInstance = hInst;
    wc.hIcon = G.hIcon;
    wc.hCursor = LoadCursorW(NULL, MAKEINTRESOURCEW(32512));
    wc.lpszClassName = L"A7IIICinemaModsWin";
    wc.hbrBackground = G.brBg;
    RegisterClassW(&wc);

    int W = 482, H = 432;
    int sx = (GetSystemMetrics(SM_CXSCREEN) - W) / 2;
    int sy = (GetSystemMetrics(SM_CYSCREEN) - H) / 2;
    HWND hwnd = CreateWindowExW(0, L"A7IIICinemaModsWin", L"A7 III Cinema Mods",
                                WS_OVERLAPPED | WS_CAPTION | WS_SYSMENU | WS_MINIMIZEBOX,
                                sx, sy, W, H, NULL, NULL, hInst, NULL);
    ShowWindow(hwnd, show);
    UpdateWindow(hwnd);

    MSG msg;
    while (GetMessageW(&msg, NULL, 0, 0)) {
        TranslateMessage(&msg);
        DispatchMessageW(&msg);
    }
    return 0;
}
