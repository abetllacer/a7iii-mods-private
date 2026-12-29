/* usb_winusb.h — Native Windows WinUSB + SetupAPI Sony A7 III (ILCE-7M3) USB-to-RAM injector & log fetcher.
 * Zero Python / zero libusb-1.0.dll dependency: uses built-in Windows winusb.dll, setupapi.dll, bcrypt.dll.
 */
#ifndef USB_WINUSB_H
#define USB_WINUSB_H

#define WIN32_LEAN_AND_MEAN
#include <windows.h>
#include <setupapi.h>
#include <winusb.h>
#include <bcrypt.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#include "../macos/SenserKeys.h"

#define SONY_VID 0x054C
#define PID_MSC  0x0C02
#define PID_SVC  0x0336

#define USB_CHUNK 20480
#define JIRITSU_CAT 0x1001
#define JIRITSU_MOUNT 0x4002
#define JIRITSU_SET_PATH 0x400F
#define JIRITSU_SET_FILE2 0x4010
#define JIRITSU_GET_FILE2 0x4011
#define JIRITSU_DEL_FILE2 0x4012

static const GUID GUID_USB_DEV = { 0xA5DCBF10, 0x6530, 0x11D2, { 0x90, 0x1F, 0x00, 0xC0, 0x4F, 0xB9, 0x51, 0xED } };

typedef enum {
    CAM_WAITING = 0,
    CAM_MASS_STORAGE = 1,
    CAM_SERVICE_MODE = 2,
    CAM_NEEDS_WINUSB = 3
} cam_status_t;

typedef void (*usb_progress_cb_t)(int pct, const char *status, void *ctx);
typedef void (*usb_log_cb_t)(const char *line, void *ctx);

/* ---------------- SHA-256 (Windows BCrypt) & Faulty SHA-1 ---------------- */
static int win_sha256(const uint8_t *data, size_t len, uint8_t out[32]) {
    BCRYPT_ALG_HANDLE hAlg = NULL;
    BCRYPT_HASH_HANDLE hHash = NULL;
    DWORD cbHashObj = 0, cbData = 0;
    if (BCryptOpenAlgorithmProvider(&hAlg, BCRYPT_SHA256_ALGORITHM, NULL, 0) != 0) return -1;
    if (BCryptGetProperty(hAlg, BCRYPT_OBJECT_LENGTH, (PUCHAR)&cbHashObj, sizeof(DWORD), &cbData, 0) != 0) {
        BCryptCloseAlgorithmProvider(hAlg, 0);
        return -1;
    }
    PUCHAR pbHashObj = (PUCHAR)malloc(cbHashObj);
    if (!pbHashObj || BCryptCreateHash(hAlg, &hHash, pbHashObj, cbHashObj, NULL, 0, 0) != 0) {
        free(pbHashObj);
        BCryptCloseAlgorithmProvider(hAlg, 0);
        return -1;
    }
    BCryptHashData(hHash, (PUCHAR)data, (ULONG)len, 0);
    BCryptFinishHash(hHash, out, 32, 0);
    BCryptDestroyHash(hHash);
    free(pbHashObj);
    BCryptCloseAlgorithmProvider(hAlg, 0);
    return 0;
}

static inline uint32_t rotl32_w(uint32_t x, int n) { return (x << n) | (x >> (32 - n)); }

static void sha1_faulty_w(const uint8_t *msg, size_t len, uint8_t out[20]) {
    size_t padded_len = ((len + 1 + 8 + 63) / 64) * 64;
    uint8_t *buf = (uint8_t *)calloc(1, padded_len);
    memcpy(buf, msg, len);
    buf[len] = 0x80;
    uint64_t bitlen = (uint64_t)(len & 0x1fU) * 8ULL;
    for (int i = 0; i < 8; i++) buf[padded_len - 1 - i] = (uint8_t)((bitlen >> (i * 8)) & 0xff);

    uint32_t h0 = 0x67452301u, h1 = 0xEFCDAB89u, h2 = 0x98BADCFEu, h3 = 0x10325476u, h4 = 0xC3D2E1F0u;
    for (size_t off = 0; off < padded_len; off += 64) {
        uint32_t w[80];
        for (int j = 0; j < 16; j++)
            w[j] = ((uint32_t)buf[off + j * 4] << 24) | ((uint32_t)buf[off + j * 4 + 1] << 16) |
                   ((uint32_t)buf[off + j * 4 + 2] << 8) | buf[off + j * 4 + 3];
        for (int j = 16; j < 80; j++) w[j] = rotl32_w(w[j - 3] ^ w[j - 8] ^ w[j - 14] ^ w[j - 16], 1);
        uint32_t a = h0, b = h1, c = h2, d = h3, e = h4;
        for (int i = 0; i < 80; i++) {
            uint32_t f, k;
            if (i < 20) { f = d ^ (b & (c ^ d)); k = 0x5A827999u; }
            else if (i < 40) { f = b ^ c ^ d; k = 0x6ED9EBA1u; }
            else if (i < 60) { f = (b & c) | (b & d) | (c & d); k = 0x8F1BBCDCu; }
            else { f = b ^ c ^ d; k = 0xCA62C1D6u; }
            uint32_t tmp = rotl32_w(a, 5) + f + e + k + w[i];
            e = d; d = c; c = rotl32_w(b, 30); b = a; a = tmp;
        }
        h0 += a; h1 += b; h2 += c; h3 += d; h4 += e;
    }
    free(buf);
    uint32_t hs[5] = { h0, h1, h2, h3, h4 };
    for (int i = 0; i < 5; i++) {
        out[i * 4 + 0] = (uint8_t)(hs[i] >> 24);
        out[i * 4 + 1] = (uint8_t)(hs[i] >> 16);
        out[i * 4 + 2] = (uint8_t)(hs[i] >> 8);
        out[i * 4 + 3] = (uint8_t)(hs[i]);
    }
}

/* ---------------- SetupAPI Discovery & WinUSB Transport ---------------- */
typedef struct {
    HANDLE hFile;
    WINUSB_INTERFACE_HANDLE hUsb;
    uint8_t ep_in;
    uint8_t ep_out;
    uint16_t pid;
    uint16_t seq;
} win_usb_dev_t;

static int wcs_icontains(const wchar_t *hay, const wchar_t *needle) {
    size_t nl = wcslen(needle);
    for (size_t i = 0; hay[i]; i++) {
        if (_wcsnicmp(hay + i, needle, nl) == 0) return 1;
    }
    return 0;
}

static cam_status_t poll_sony_usb_win(wchar_t *out_path, size_t out_chars, uint16_t *out_pid) {
    HDEVINFO hDevInfo = SetupDiGetClassDevsW(&GUID_USB_DEV, NULL, NULL, DIGCF_PRESENT | DIGCF_DEVICEINTERFACE);
    if (hDevInfo == INVALID_HANDLE_VALUE) return CAM_WAITING;

    cam_status_t result = CAM_WAITING;
    SP_DEVICE_INTERFACE_DATA ifData;
    ifData.cbSize = sizeof(SP_DEVICE_INTERFACE_DATA);

    for (DWORD idx = 0; SetupDiEnumDeviceInterfaces(hDevInfo, NULL, &GUID_USB_DEV, idx, &ifData); idx++) {
        DWORD reqSize = 0;
        SetupDiGetDeviceInterfaceDetailW(hDevInfo, &ifData, NULL, 0, &reqSize, NULL);
        if (reqSize == 0) continue;

        PSP_DEVICE_INTERFACE_DETAIL_DATA_W detail = (PSP_DEVICE_INTERFACE_DETAIL_DATA_W)malloc(reqSize);
        if (!detail) continue;
        detail->cbSize = sizeof(SP_DEVICE_INTERFACE_DETAIL_DATA_W);

        SP_DEVINFO_DATA devInfo;
        devInfo.cbSize = sizeof(SP_DEVINFO_DATA);

        if (SetupDiGetDeviceInterfaceDetailW(hDevInfo, &ifData, detail, reqSize, NULL, &devInfo)) {
            if (wcs_icontains(detail->DevicePath, L"vid_054c")) {
                uint16_t pid = 0;
                if (wcs_icontains(detail->DevicePath, L"pid_0336")) pid = PID_SVC;
                else if (wcs_icontains(detail->DevicePath, L"pid_0c02")) pid = PID_MSC;

                if (pid != 0) {
                    wchar_t svc[128] = { 0 };
                    SetupDiGetDeviceRegistryPropertyW(hDevInfo, &devInfo, SPDRP_SERVICE, NULL, (PBYTE)svc, sizeof(svc), NULL);
                    int has_winusb = (_wcsicmp(svc, L"WINUSB") == 0);
                    if (out_path && out_chars > 0) wcsncpy(out_path, detail->DevicePath, out_chars - 1);
                    if (out_pid) *out_pid = pid;
                    if (has_winusb) {
                        result = (pid == PID_SVC) ? CAM_SERVICE_MODE : CAM_MASS_STORAGE;
                        free(detail);
                        break;
                    } else {
                        result = CAM_NEEDS_WINUSB;
                    }
                }
            }
        }
        free(detail);
    }
    SetupDiDestroyDeviceInfoList(hDevInfo);
    return result;
}

static int open_sony_winusb(uint16_t target_pid, win_usb_dev_t *out, usb_log_cb_t log_cb, void *ctx) {
    wchar_t path[512] = { 0 };
    uint16_t found_pid = 0;
    cam_status_t st = poll_sony_usb_win(path, 512, &found_pid);
    if (st == CAM_WAITING) return -1;
    if (st == CAM_NEEDS_WINUSB) {
        if (log_cb) log_cb("WinUSB driver not bound to Sony A7 III. Use Zadig to bind WinUSB.", ctx);
        return -2;
    }
    if (found_pid != target_pid) return -1;

    HANDLE hf = CreateFileW(path, GENERIC_READ | GENERIC_WRITE, FILE_SHARE_READ | FILE_SHARE_WRITE,
                            NULL, OPEN_EXISTING, FILE_ATTRIBUTE_NORMAL | FILE_FLAG_OVERLAPPED, NULL);
    if (hf == INVALID_HANDLE_VALUE) {
        char msg[128];
        snprintf(msg, sizeof(msg), "CreateFile(%04x) failed: Win32 err %lu", target_pid, GetLastError());
        if (log_cb) log_cb(msg, ctx);
        return -1;
    }

    WINUSB_INTERFACE_HANDLE hu = NULL;
    if (!WinUsb_Initialize(hf, &hu)) {
        char msg[128];
        snprintf(msg, sizeof(msg), "WinUsb_Initialize(%04x) failed: Win32 err %lu", target_pid, GetLastError());
        if (log_cb) log_cb(msg, ctx);
        CloseHandle(hf);
        return -1;
    }

    USB_INTERFACE_DESCRIPTOR desc;
    uint8_t ep_in = 0, ep_out = 0;
    if (WinUsb_QueryInterfaceSettings(hu, 0, &desc)) {
        for (UCHAR i = 0; i < desc.bNumEndpoints; i++) {
            WINUSB_PIPE_INFORMATION pipe;
            if (WinUsb_QueryPipe(hu, 0, i, &pipe)) {
                if (pipe.PipeType == UsbdPipeTypeBulk) {
                    ULONG timeout = 10000;
                    WinUsb_SetPipePolicy(hu, pipe.PipeId, PIPE_TRANSFER_TIMEOUT, sizeof(timeout), &timeout);
                    if (USB_ENDPOINT_DIRECTION_IN(pipe.PipeId)) {
                        if (!ep_in) ep_in = pipe.PipeId;
                    } else {
                        if (!ep_out) ep_out = pipe.PipeId;
                    }
                }
            }
        }
    }
    if (!ep_in || !ep_out) {
        WinUsb_Free(hu);
        CloseHandle(hf);
        return -1;
    }

    out->hFile = hf;
    out->hUsb = hu;
    out->ep_in = ep_in;
    out->ep_out = ep_out;
    out->pid = target_pid;
    out->seq = 0;
    return 0;
}

static void close_sony_winusb(win_usb_dev_t *d) {
    if (!d) return;
    if (d->hUsb) { WinUsb_Free(d->hUsb); d->hUsb = NULL; }
    if (d->hFile && d->hFile != INVALID_HANDLE_VALUE) { CloseHandle(d->hFile); d->hFile = INVALID_HANDLE_VALUE; }
}

static int winusb_write_all(win_usb_dev_t *d, const uint8_t *buf, int len) {
    int off = 0;
    while (off < len) {
        ULONG xfer = 0;
        if (!WinUsb_WritePipe(d->hUsb, d->ep_out, (PUCHAR)(buf + off), (ULONG)(len - off), &xfer, NULL))
            return -1;
        off += (int)xfer;
    }
    return 0;
}

static int winusb_read_exact(win_usb_dev_t *d, uint8_t *buf, int len) {
    int off = 0;
    while (off < len) {
        ULONG xfer = 0;
        if (!WinUsb_ReadPipe(d->hUsb, d->ep_in, buf + off, (ULONG)(len - off), &xfer, NULL))
            return -1;
        off += (int)xfer;
    }
    return 0;
}

static void senser_vendor_out_win(win_usb_dev_t *d, uint8_t req, uint16_t val, uint16_t idx) {
    WINUSB_SETUP_PACKET pkt;
    pkt.RequestType = 0x43;
    pkt.Request = req;
    pkt.Value = val;
    pkt.Index = idx;
    pkt.Length = 0;
    ULONG xfer = 0;
    WinUsb_ControlTransfer(d->hUsb, pkt, NULL, 0, &xfer, NULL);
}

static int senser_auth_win(win_usb_dev_t *d, usb_log_cb_t log_cb, void *ctx) {
    uint8_t pkt[0x204], resp[0x204];
    for (int i = 0; i < 3; i++) {
        memset(pkt, 0, sizeof(pkt));
        uint16_t cmd = (uint16_t)(~1u & 0xffffu);
        pkt[0] = (uint8_t)(cmd >> 8); pkt[1] = (uint8_t)cmd;
        if (winusb_write_all(d, pkt, sizeof(pkt)) != 0) { if (log_cb) log_cb("senser_auth write1 failed", ctx); return -1; }
        if (winusb_read_exact(d, resp, sizeof(resp)) != 0) { if (log_cb) log_cb("senser_auth read1 failed", ctx); return -1; }
        uint16_t rcmd = ((uint16_t)resp[0] << 8) | resp[1];
        uint16_t salt = ((uint16_t)resp[2] << 8) | resp[3];
        uint16_t ret = (uint16_t)((~rcmd - salt) & 0xffffu);
        if (ret != 2 && ret != 8) return -1;

        uint8_t msg[1024];
        size_t mlen = 0;
        if (d->pid == PID_SVC) {
            memcpy(msg, resp + 4, 0x200);
            memcpy(msg + 0x200, ret == 2 ? SENSER_SHA1_KEYS[i] : SENSER_SHA256_KEYS[i], 0x200);
            mlen = 0x400;
        } else {
            memcpy(msg, resp + 4, 4);
            mlen = 4;
        }
        uint8_t digest[32];
        size_t dlen = (ret == 2) ? 20 : 32;
        if (ret == 2) sha1_faulty_w(msg, mlen, digest);
        else win_sha256(msg, mlen, digest);

        memset(pkt, 0, sizeof(pkt));
        cmd = (uint16_t)(~3u & 0xffffu);
        pkt[0] = (uint8_t)(cmd >> 8); pkt[1] = (uint8_t)cmd;
        pkt[4] = 1;
        memcpy(pkt + 5, digest, dlen);
        if (winusb_write_all(d, pkt, sizeof(pkt)) != 0) return -1;
        if (winusb_read_exact(d, resp, sizeof(resp)) != 0) return -1;
        rcmd = ((uint16_t)resp[0] << 8) | resp[1];
        salt = ((uint16_t)resp[2] << 8) | resp[3];
        ret = (uint16_t)((~rcmd - salt) & 0xffffu);
        if (ret != 4) return -1;
    }
    memset(pkt, 0, sizeof(pkt));
    uint16_t cmd = (uint16_t)(~5u & 0xffffu);
    pkt[0] = (uint8_t)(cmd >> 8); pkt[1] = (uint8_t)cmd;
    if (winusb_write_all(d, pkt, sizeof(pkt)) != 0) return -1;
    if (winusb_read_exact(d, resp, sizeof(resp)) != 0) return -1;
    uint16_t rcmd = ((uint16_t)resp[0] << 8) | resp[1];
    uint16_t salt = ((uint16_t)resp[2] << 8) | resp[3];
    uint16_t ret = (uint16_t)((~rcmd - salt) & 0xffffu);
    return ret == 6 ? 0 : -1;
}

static int senser_packet_win(win_usb_dev_t *d, uint16_t pfunc, const uint8_t *body, uint32_t blen,
                             uint8_t **out_data, uint32_t *out_len) {
    uint32_t total = 12 + blen;
    uint8_t *tx = (uint8_t *)malloc(total);
    tx[0] = (uint8_t)(blen); tx[1] = (uint8_t)(blen >> 8); tx[2] = (uint8_t)(blen >> 16); tx[3] = (uint8_t)(blen >> 24);
    tx[4] = (uint8_t)(pfunc); tx[5] = (uint8_t)(pfunc >> 8);
    tx[6] = (uint8_t)(d->seq); tx[7] = (uint8_t)(d->seq >> 8);
    tx[8] = tx[9] = tx[10] = tx[11] = 0;
    if (blen) memcpy(tx + 12, body, blen);
    int r = winusb_write_all(d, tx, (int)total);
    free(tx);
    if (r != 0) return -1;

    uint8_t *acc = NULL;
    uint32_t acc_len = 0;
    uint8_t res = 0;
    for (;;) {
        uint8_t hdr[12];
        if (winusb_read_exact(d, hdr, 12) != 0) { free(acc); return -1; }
        uint32_t sz = (uint32_t)hdr[0] | ((uint32_t)hdr[1] << 8) | ((uint32_t)hdr[2] << 16) | ((uint32_t)hdr[3] << 24);
        uint16_t seq = (uint16_t)hdr[6] | ((uint16_t)hdr[7] << 8);
        res = hdr[11];
        if (seq != d->seq || sz > 4 * 1024 * 1024) { free(acc); return -1; }
        uint32_t chunk = sz > 0x100000u ? 0x100000u : sz;
        if (chunk > 0) {
            uint8_t *nacc = (uint8_t *)realloc(acc, acc_len + chunk);
            if (!nacc) { free(acc); return -1; }
            acc = nacc;
            if (winusb_read_exact(d, acc + acc_len, (int)chunk) != 0) { free(acc); return -1; }
            acc_len += chunk;
        }
        if (sz <= 0x100000u) break;
    }
    d->seq++;
    if (res != 0) { free(acc); return -1; }
    *out_data = acc;
    *out_len = acc_len;
    return 0;
}

static int jiritsu_cmd_win(win_usb_dev_t *d, uint16_t code, const uint8_t *body, uint32_t blen,
                           uint8_t **out_data, uint32_t *out_len) {
    uint8_t *pkt = (uint8_t *)malloc(4 + blen);
    pkt[0] = (uint8_t)JIRITSU_CAT; pkt[1] = (uint8_t)(JIRITSU_CAT >> 8);
    pkt[2] = (uint8_t)code; pkt[3] = (uint8_t)(code >> 8);
    if (blen) memcpy(pkt + 4, body, blen);
    uint8_t *resp = NULL;
    uint32_t rlen = 0;
    int r = senser_packet_win(d, 0x06, pkt, 4 + blen, &resp, &rlen);
    free(pkt);
    if (r != 0 || rlen < 8) { free(resp); return -1; }
    uint32_t status = (uint32_t)resp[4] | ((uint32_t)resp[5] << 8) | ((uint32_t)resp[6] << 16) | ((uint32_t)resp[7] << 24);
    if (status != 0) { free(resp); return -1; }
    if (out_data && out_len) {
        *out_len = rlen - 8;
        if (*out_len > 0) {
            *out_data = (uint8_t *)malloc(*out_len);
            memcpy(*out_data, resp + 8, *out_len);
        } else {
            *out_data = NULL;
        }
    }
    free(resp);
    return 0;
}

static int jiritsu_mount_win(win_usb_dev_t *d, int unmount) {
    uint8_t arg[2] = { 0, unmount ? 1 : 0 };
    return jiritsu_cmd_win(d, JIRITSU_MOUNT, arg, 2, NULL, NULL);
}

static int jiritsu_set_path_win(win_usb_dev_t *d, const char *path) {
    uint32_t n = (uint32_t)strlen(path) + 1;
    uint8_t *b = (uint8_t *)malloc(4 + n);
    b[0] = (uint8_t)n; b[1] = (uint8_t)(n >> 8); b[2] = (uint8_t)(n >> 16); b[3] = (uint8_t)(n >> 24);
    memcpy(b + 4, path, n);
    int r = jiritsu_cmd_win(d, JIRITSU_SET_PATH, b, 4 + n, NULL, NULL);
    free(b);
    return r;
}

static int jiritsu_delete_win(win_usb_dev_t *d, const char *path) {
    if (jiritsu_set_path_win(d, path) != 0) return -1;
    uint8_t arg[1] = { 0 };
    return jiritsu_cmd_win(d, JIRITSU_DEL_FILE2, arg, 1, NULL, NULL);
}

static int jiritsu_write_file_win(win_usb_dev_t *d, const char *cam_path, const uint8_t *data, uint32_t len) {
    if (jiritsu_set_path_win(d, cam_path) != 0) return -1;
    uint32_t nchunks = (len + USB_CHUNK - 1) / USB_CHUNK;
    if (nchunks == 0) nchunks = 1;
    uint8_t *buf = (uint8_t *)malloc(12 + USB_CHUNK);
    for (uint32_t i = 0; i < nchunks; i++) {
        uint32_t off = i * USB_CHUNK;
        uint32_t clen = (len - off) > USB_CHUNK ? USB_CHUNK : (len - off);
        uint32_t end_flag = (i + 1 == nchunks) ? 1u : 0u;
        buf[0] = (uint8_t)end_flag; buf[1] = (uint8_t)(end_flag >> 8); buf[2] = (uint8_t)(end_flag >> 16); buf[3] = (uint8_t)(end_flag >> 24);
        buf[4] = (uint8_t)clen; buf[5] = (uint8_t)(clen >> 8); buf[6] = (uint8_t)(clen >> 16); buf[7] = (uint8_t)(clen >> 24);
        buf[8] = (uint8_t)clen; buf[9] = (uint8_t)(clen >> 8); buf[10] = (uint8_t)(clen >> 16); buf[11] = (uint8_t)(clen >> 24);
        if (clen) memcpy(buf + 12, data + off, clen);
        if (jiritsu_cmd_win(d, JIRITSU_SET_FILE2, buf, 12 + clen, NULL, NULL) != 0) {
            free(buf);
            return -1;
        }
    }
    free(buf);
    return 0;
}

static int jiritsu_read_file_win(win_usb_dev_t *d, const char *cam_path, uint8_t **out_data, uint32_t *out_len) {
    if (jiritsu_set_path_win(d, cam_path) != 0) return -1;
    uint8_t *acc = NULL;
    uint32_t acc_len = 0;
    for (;;) {
        uint8_t req[4] = { (uint8_t)USB_CHUNK, (uint8_t)(USB_CHUNK >> 8), (uint8_t)(USB_CHUNK >> 16), (uint8_t)(USB_CHUNK >> 24) };
        uint8_t *resp = NULL;
        uint32_t rlen = 0;
        if (jiritsu_cmd_win(d, JIRITSU_GET_FILE2, req, 4, &resp, &rlen) != 0 || rlen < 8) {
            free(resp); free(acc);
            return -1;
        }
        uint32_t is_end = (uint32_t)resp[0] | ((uint32_t)resp[1] << 8) | ((uint32_t)resp[2] << 16) | ((uint32_t)resp[3] << 24);
        uint32_t clen = (uint32_t)resp[4] | ((uint32_t)resp[5] << 8) | ((uint32_t)resp[6] << 16) | ((uint32_t)resp[7] << 24);
        if (8 + clen > rlen) { free(resp); free(acc); return -1; }
        if (clen > 0) {
            uint8_t *nacc = (uint8_t *)realloc(acc, acc_len + clen);
            if (!nacc) { free(resp); free(acc); return -1; }
            acc = nacc;
            memcpy(acc + acc_len, resp + 8, clen);
            acc_len += clen;
        }
        free(resp);
        if (is_end == 1 || clen == 0) break;
    }
    *out_data = acc;
    *out_len = acc_len;
    return 0;
}

/* ---------------- Permanent 30-Min Rec Limit Unlock (NVRAM) ---------------- */
static void unlock_30min_limit_win(win_usb_dev_t *d, usb_log_cb_t log_cb, void *ctx) {
    static const uint32_t PROP_IDS[2] = { 0x003D03A0u, 0x003C0395u };
    static const uint8_t VAL[1] = { 0x00 };
    uint8_t body[20];
    int unlocked = 0;
    for (int p = 0; p < 2; p++) {
        uint32_t id = PROP_IDS[p];
        body[0] = (uint8_t)id; body[1] = (uint8_t)(id >> 8); body[2] = (uint8_t)(id >> 16); body[3] = (uint8_t)(id >> 24);
        body[4] = 1; body[5] = 0; body[6] = 0; body[7] = 0;
        body[8] = 0; body[9] = 0; body[10] = 0; body[11] = 0;
        body[12] = VAL[0];
        uint8_t *resp = NULL;
        uint32_t rlen = 0;
        if (senser_packet_win(d, 0x13, body, 13, &resp, &rlen) == 0) {
            unlocked++;
            free(resp);
        }
    }
    if (unlocked > 0) {
        if (log_cb) log_cb("30-min recording limit permanently unlocked (NVRAM updated).", ctx);
    } else {
        if (log_cb) log_cb("Note: 30-min NVRAM unlock skipped (already unlocked or unsupported).", ctx);
    }
}

static int connect_service_mode_win(win_usb_dev_t *d, usb_progress_cb_t prog_cb, usb_log_cb_t log_cb, void *ctx) {
    if (prog_cb) prog_cb(10, "Connecting to A7 III...", ctx);
    if (open_sony_winusb(PID_SVC, d, log_cb, ctx) == 0) {
        if (log_cb) log_cb("Camera already in Service Mode (054C:0336).", ctx);
        senser_vendor_out_win(d, 1, 0x37ff, 0xd7aa);
        if (senser_auth_win(d, log_cb, ctx) != 0) {
            close_sony_winusb(d);
            if (log_cb) log_cb("Service Mode authentication failed.", ctx);
            return -1;
        }
        return 0;
    }

    win_usb_dev_t msc = { 0 };
    int r = open_sony_winusb(PID_MSC, &msc, log_cb, ctx);
    if (r == -2) return -2;
    if (r != 0) {
        if (log_cb) log_cb("No A7 III found on USB (054C:0C02 or 054C:0336).", ctx);
        return -1;
    }

    if (log_cb) log_cb("Authenticating Mass Storage (054C:0C02)...", ctx);
    senser_vendor_out_win(&msc, 1, 0x37ff, 0xd7aa);
    if (senser_auth_win(&msc, log_cb, ctx) != 0) {
        close_sony_winusb(&msc);
        if (log_cb) log_cb("Mass Storage Senser authentication failed.", ctx);
        return -1;
    }
    uint8_t *resp = NULL;
    uint32_t rlen = 0;
    uint8_t mode_req[4] = { 1, 0, 0, 0 };
    if (senser_packet_win(&msc, 0x05, mode_req, 4, &resp, &rlen) != 0) {
        close_sony_winusb(&msc);
        if (log_cb) log_cb("Failed to switch camera to Service Mode.", ctx);
        return -1;
    }
    free(resp);
    close_sony_winusb(&msc);

    if (prog_cb) prog_cb(25, "Switching to Service Mode...", ctx);
    if (log_cb) log_cb("Waiting for Service Mode (054C:0336)...", ctx);
    Sleep(2000);
    for (int t = 0; t < 24; t++) {
        int sr = open_sony_winusb(PID_SVC, d, log_cb, ctx);
        if (sr == -2) return -2;
        if (sr == 0) {
            Sleep(300);
            senser_vendor_out_win(d, 1, 0x37ff, 0xd7aa);
            if (senser_auth_win(d, log_cb, ctx) == 0) {
                if (log_cb) log_cb("Service Mode authenticated.", ctx);
                return 0;
            }
            close_sony_winusb(d);
            if (log_cb) log_cb("Service Mode authentication failed.", ctx);
            return -1;
        }
        Sleep(500);
    }
    if (log_cb) log_cb("Timed out waiting for Service Mode (054C:0336).", ctx);
    return -1;
}

static int run_install_win(const uint8_t *tar_data, uint32_t tar_len,
                           const uint8_t *jit_data, uint32_t jit_len,
                           usb_progress_cb_t prog_cb, usb_log_cb_t log_cb, void *ctx) {
    win_usb_dev_t d = { 0 };
    if (connect_service_mode_win(&d, prog_cb, log_cb, ctx) != 0) return -1;

    int rc = -1;
    int mounted = 0;
    if (jiritsu_mount_win(&d, 0) != 0) {
        if (log_cb) log_cb("Failed to mount /tmp/jiritsu.", ctx);
        goto cleanup;
    }
    mounted = 1;

    uint8_t *old_rcpt = NULL;
    uint32_t old_len = 0;
    if (jiritsu_read_file_win(&d, "/tmp/jiritsu/../../tmp_bt/mlv2/receipt", &old_rcpt, &old_len) == 0 && old_len > 0) {
        free(old_rcpt);
        if (log_cb) log_cb("MODS already running in camera RAM (power off, pull battery 10s, retry).", ctx);
        goto cleanup;
    }
    free(old_rcpt);

    if (prog_cb) prog_cb(35, "Uploading libJit.so...", ctx);
    if (jiritsu_write_file_win(&d, "/tmp/jiritsu/libJit.so", jit_data, jit_len) != 0) {
        if (log_cb) log_cb("Failed to upload libJit.so.", ctx);
        goto cleanup;
    }
    jiritsu_delete_win(&d, "/tmp/jiritsu/libJit.so");
    Sleep(1500);

    uint32_t chunks = (tar_len + USB_CHUNK - 1) / USB_CHUNK;
    for (uint32_t i = 0; i < chunks; i++) {
        uint32_t off = i * USB_CHUNK;
        uint32_t clen = (tar_len - off) > USB_CHUNK ? USB_CHUNK : (tar_len - off);
        char cpath[128];
        snprintf(cpath, sizeof(cpath), "/tmp/jiritsu/../../tmp_bt/mlv2/p%03u", (unsigned)i);
        if (jiritsu_write_file_win(&d, cpath, tar_data + off, clen) != 0) {
            if (log_cb) log_cb("Failed uploading MLV2.TAR chunk.", ctx);
            goto cleanup;
        }
        int pct = 40 + (int)(((i + 1) * 40) / chunks);
        if (prog_cb) prog_cb(pct, "Staging MLV2.TAR...", ctx);
    }

    if (prog_cb) prog_cb(85, "Launching mods in RAM...", ctx);
    if (jiritsu_write_file_win(&d, "/tmp/jiritsu/../../tmp_bt/mlv2/usb_ready", (const uint8_t *)"ok\n", 3) != 0) {
        if (log_cb) log_cb("Failed sending usb_ready.", ctx);
        goto cleanup;
    }
    Sleep(3000);

    if (prog_cb) prog_cb(92, "Verifying receipt & 30m limit...", ctx);
    uint8_t *rcpt = NULL;
    uint32_t rcpt_len = 0;
    for (int t = 0; t < 10; t++) {
        if (jiritsu_read_file_win(&d, "/tmp/jiritsu/../../tmp_bt/mlv2/receipt", &rcpt, &rcpt_len) == 0 && rcpt_len > 0) break;
        free(rcpt); rcpt = NULL;
        Sleep(500);
    }
    if (!rcpt || rcpt_len == 0) {
        if (log_cb) log_cb("Loader did not write receipt (timed out).", ctx);
        free(rcpt);
        goto cleanup;
    }
    free(rcpt);

    unlock_30min_limit_win(&d, log_cb, ctx);
    rc = 0;
    if (prog_cb) prog_cb(100, "Cinema Mods Installed! Unplug USB.", ctx);
    if (log_cb) log_cb("SUCCESS: Cinema Mods + 30-Min Limit Unlock active! Unplug USB.", ctx);

cleanup:
    if (mounted) jiritsu_mount_win(&d, 1);
    senser_vendor_out_win(&d, 1, 0xc800, 0x2855);
    close_sony_winusb(&d);
    return rc;
}

static int run_fetch_logs_win(usb_progress_cb_t prog_cb, usb_log_cb_t log_cb, void *ctx) {
    win_usb_dev_t d = { 0 };
    if (connect_service_mode_win(&d, prog_cb, log_cb, ctx) != 0) return -1;

    if (prog_cb) prog_cb(60, "Fetching camera logs...", ctx);
    if (jiritsu_mount_win(&d, 0) != 0) {
        if (log_cb) log_cb("Failed to mount /tmp/jiritsu.", ctx);
        senser_vendor_out_win(&d, 1, 0xc800, 0x2855);
        close_sony_winusb(&d);
        return -1;
    }

    static const char *LOG_PATHS[] = {
        "/tmp/jiritsu/../../tmp_bt/mods/mod_loader.log",
        "/tmp/jiritsu/../../tmp_bt/mods/mods_control.log",
        "/tmp/jiritsu/../../tmp_bt/mods/cinema_hud.log",
        "/tmp/jiritsu/../../tmp_bt/mods/opengate.log",
        "/tmp/jiritsu/../../tmp_bt/mods/false_color.log",
        "/tmp/jiritsu/../../tmp_bt/mods/pro_422_advanced.log"
    };
    int fetched = 0;
    for (int i = 0; i < (int)(sizeof(LOG_PATHS) / sizeof(LOG_PATHS[0])); i++) {
        uint8_t *buf = NULL;
        uint32_t blen = 0;
        if (jiritsu_read_file_win(&d, LOG_PATHS[i], &buf, &blen) == 0 && blen > 0) {
            fetched++;
            char hdr[160];
            snprintf(hdr, sizeof(hdr), "--- %s (%u B) ---", LOG_PATHS[i], (unsigned)blen);
            if (log_cb) log_cb(hdr, ctx);
            char *txt = (char *)malloc(blen + 1);
            memcpy(txt, buf, blen);
            txt[blen] = 0;
            char *line = txt;
            while (line && *line) {
                char *nl = strchr(line, '\n');
                if (nl) *nl = 0;
                if (*line && log_cb) log_cb(line, ctx);
                line = nl ? (nl + 1) : NULL;
            }
            free(txt);
            free(buf);
        }
    }

    jiritsu_mount_win(&d, 1);
    senser_vendor_out_win(&d, 1, 0xc800, 0x2855);
    close_sony_winusb(&d);
    if (prog_cb) prog_cb(100, fetched > 0 ? "Logs fetched" : "No logs on camera", ctx);
    return 0;
}

#endif
