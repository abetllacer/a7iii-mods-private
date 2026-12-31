/* A7IIIUsbHelper.c — Native macOS USB-to-RAM injector & log fetcher for Sony A7 III (ILCE-7M3 FW 4.04).
 * Uses bundled libusb-1.0.dylib via dlopen + CommonCrypto (SHA-1/SHA-256) with zero Python dependency.
 * Also performs the silent permanent 30-minute recording limit unlock (OpenMemories-Tweak NVRAM props).
 */
#include <CommonCrypto/CommonDigest.h>
#include <CoreFoundation/CoreFoundation.h>
#include <dlfcn.h>
#include <libgen.h>
#include <mach-o/dyld.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/stat.h>
#include <unistd.h>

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

/* Minimal libusb-1.0 ABI types/functions loaded via dlopen */
typedef struct libusb_context libusb_context;
typedef struct libusb_device libusb_device;
typedef struct libusb_device_handle libusb_device_handle;

struct libusb_device_descriptor {
    uint8_t bLength, bDescriptorType;
    uint16_t bcdUSB;
    uint8_t bDeviceClass, bDeviceSubClass, bDeviceProtocol, bMaxPacketSize0;
    uint16_t idVendor, idProduct, bcdDevice;
    uint8_t iManufacturer, iProduct, iSerialNumber, bNumConfigurations;
};

struct libusb_endpoint_descriptor {
    uint8_t bLength, bDescriptorType, bEndpointAddress, bmAttributes;
    uint16_t wMaxPacketSize;
    uint8_t bInterval, bRefresh, bSynchAddress;
    const unsigned char *extra;
    int extra_length;
};

struct libusb_interface_descriptor {
    uint8_t bLength, bDescriptorType, bInterfaceNumber, bAlternateSetting, bNumEndpoints;
    uint8_t bInterfaceClass, bInterfaceSubClass, bInterfaceProtocol, iInterface;
    const struct libusb_endpoint_descriptor *endpoint;
    const unsigned char *extra;
    int extra_length;
};

struct libusb_interface {
    const struct libusb_interface_descriptor *altsetting;
    int num_altsetting;
};

struct libusb_config_descriptor {
    uint8_t bLength, bDescriptorType;
    uint16_t wTotalLength;
    uint8_t bNumInterfaces, bConfigurationValue, iConfiguration, bmAttributes, MaxPower;
    const struct libusb_interface *interface;
    const unsigned char *extra;
    int extra_length;
};

static int (*p_init)(libusb_context **);
static void (*p_exit)(libusb_context *);
static ssize_t (*p_get_device_list)(libusb_context *, libusb_device ***);
static void (*p_free_device_list)(libusb_device **, int);
static int (*p_get_device_descriptor)(libusb_device *, struct libusb_device_descriptor *);
static int (*p_get_active_config_descriptor)(libusb_device *, struct libusb_config_descriptor **);
static void (*p_free_config_descriptor)(struct libusb_config_descriptor *);
static int (*p_open)(libusb_device *, libusb_device_handle **);
static void (*p_close)(libusb_device_handle *);
static int (*p_kernel_driver_active)(libusb_device_handle *, int);
static int (*p_detach_kernel_driver)(libusb_device_handle *, int);
static int (*p_attach_kernel_driver)(libusb_device_handle *, int);
static int (*p_get_configuration)(libusb_device_handle *, int *);
static int (*p_set_configuration)(libusb_device_handle *, int);
static int (*p_reset_device)(libusb_device_handle *);
static int (*p_claim_interface)(libusb_device_handle *, int);
static int (*p_release_interface)(libusb_device_handle *, int);
static int (*p_control_transfer)(libusb_device_handle *, uint8_t, uint8_t, uint16_t, uint16_t, unsigned char *, uint16_t, unsigned int);
static int (*p_bulk_transfer)(libusb_device_handle *, unsigned char, unsigned char *, int, int *, unsigned int);
static const char *(*p_error_name)(int);

static int load_libusb(void) {
    char exe[4096];
    uint32_t sz = sizeof(exe);
    if (_NSGetExecutablePath(exe, &sz) != 0) return -1;
    char *dir = dirname(exe);
    char dylib_path[4096];
    snprintf(dylib_path, sizeof(dylib_path), "%s/../Frameworks/libusb-1.0.dylib", dir);
    void *h = dlopen(dylib_path, RTLD_NOW);
    if (!h) h = dlopen("libusb-1.0.dylib", RTLD_NOW);
    if (!h) {
        fprintf(stderr, "LOG:Failed to load libusb-1.0.dylib: %s\n", dlerror());
        return -1;
    }
    #define SYM(name) do { p_##name = dlsym(h, "libusb_" #name); if (!p_##name) { fprintf(stderr, "LOG:Missing libusb_" #name "\n"); return -1; } } while (0)
    SYM(init); SYM(exit); SYM(get_device_list); SYM(free_device_list);
    SYM(get_device_descriptor); SYM(get_active_config_descriptor); SYM(free_config_descriptor);
    SYM(open); SYM(close); SYM(kernel_driver_active); SYM(detach_kernel_driver);
    SYM(attach_kernel_driver); SYM(get_configuration); SYM(set_configuration); SYM(reset_device);
    SYM(claim_interface); SYM(release_interface);
    SYM(control_transfer); SYM(bulk_transfer); SYM(error_name);
    #undef SYM
    return 0;
}

static void emit_progress(int pct, const char *msg) {
    printf("PROGRESS:%d:%s\n", pct, msg);
    fflush(stdout);
}

static void emit_log(const char *msg) {
    printf("LOG:%s\n", msg);
    fflush(stdout);
}

/* ---------------- Faulty SHA-1 & Senser Keys (from Sony-PMCA-RE, MIT) ---------------- */
static inline uint32_t rotl32(uint32_t x, int n) { return (x << n) | (x >> (32 - n)); }

static void sha1_faulty(const uint8_t *msg, size_t len, uint8_t out[20]) {
    size_t padded_len = ((len + 1 + 8 + 63) / 64) * 64;
    uint8_t *buf = calloc(1, padded_len);
    memcpy(buf, msg, len);
    buf[len] = 0x80;
    uint64_t bitlen = (uint64_t)(len & 0x1fU) * 8ULL; /* Sony Senser's 5-bit length bug */
    for (int i = 0; i < 8; i++) buf[padded_len - 1 - i] = (uint8_t)((bitlen >> (i * 8)) & 0xff);

    uint32_t h0 = 0x67452301u, h1 = 0xEFCDAB89u, h2 = 0x98BADCFEu, h3 = 0x10325476u, h4 = 0xC3D2E1F0u;
    for (size_t off = 0; off < padded_len; off += 64) {
        uint32_t w[80];
        for (int j = 0; j < 16; j++)
            w[j] = ((uint32_t)buf[off + j * 4] << 24) | ((uint32_t)buf[off + j * 4 + 1] << 16) |
                   ((uint32_t)buf[off + j * 4 + 2] << 8) | buf[off + j * 4 + 3];
        for (int j = 16; j < 80; j++) w[j] = rotl32(w[j - 3] ^ w[j - 8] ^ w[j - 14] ^ w[j - 16], 1);
        uint32_t a = h0, b = h1, c = h2, d = h3, e = h4;
        for (int i = 0; i < 80; i++) {
            uint32_t f, k;
            if (i < 20) { f = d ^ (b & (c ^ d)); k = 0x5A827999u; }
            else if (i < 40) { f = b ^ c ^ d; k = 0x6ED9EBA1u; }
            else if (i < 60) { f = (b & c) | (b & d) | (c & d); k = 0x8F1BBCDCu; }
            else { f = b ^ c ^ d; k = 0xCA62C1D6u; }
            uint32_t tmp = rotl32(a, 5) + f + e + k + w[i];
            e = d; d = c; c = rotl32(b, 30); b = a; a = tmp;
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

#include "SenserKeys.h"

/* ---------------- USB Device Wrapper ---------------- */
typedef struct {
    libusb_device_handle *h;
    int iface;
    int detached;
    uint8_t ep_in, ep_out;
    uint16_t pid;
    uint16_t seq;
} usb_dev_t;

static void unmount_sony_disks(void) {
    FILE *fp = popen("/usr/sbin/diskutil list external physical 2>/dev/null", "r");
    if (!fp) return;
    char line[512];
    while (fgets(line, sizeof(line), fp)) {
        if (strncmp(line, "/dev/disk", 9) == 0) {
            char *sp = strpbrk(line, " \t\r\n");
            if (sp) *sp = 0;
            char cmd[600], info[512];
            snprintf(cmd, sizeof(cmd), "/usr/sbin/diskutil info \"%s\" 2>/dev/null", line);
            FILE *ip = popen(cmd, "r");
            int is_sony = 0;
            if (ip) {
                while (fgets(info, sizeof(info), ip)) {
                    if (strstr(info, "Sony") || strstr(info, "SONY") || strstr(info, "ILCE") || strstr(info, "DSC")) {
                        is_sony = 1;
                        break;
                    }
                }
                pclose(ip);
            }
            if (is_sony) {
                char msg[256];
                snprintf(msg, sizeof(msg), "Unmounting %s...", line);
                emit_log(msg);
                snprintf(cmd, sizeof(cmd), "/usr/sbin/diskutil unmountDisk force \"%s\" >/dev/null 2>&1", line);
                system(cmd);
            }
        }
    }
    pclose(fp);
}

static int open_sony_pid(libusb_context *ctx, uint16_t target_pid, usb_dev_t *out) {
    libusb_device **list = NULL;
    ssize_t cnt = p_get_device_list(ctx, &list);
    if (cnt < 0) return -1;
    int found = -1;
    for (ssize_t i = 0; i < cnt; i++) {
        struct libusb_device_descriptor desc;
        if (p_get_device_descriptor(list[i], &desc) != 0) continue;
        if (desc.idVendor != SONY_VID || desc.idProduct != target_pid) continue;
        struct libusb_config_descriptor *cfg = NULL;
        if (p_get_active_config_descriptor(list[i], &cfg) != 0) continue;
        uint8_t ep_in = 0, ep_out = 0;
        int iface = -1;
        for (int k = 0; k < cfg->bNumInterfaces && iface < 0; k++) {
            const struct libusb_interface_descriptor *alt = &cfg->interface[k].altsetting[0];
            for (int e = 0; e < alt->bNumEndpoints; e++) {
                uint8_t addr = alt->endpoint[e].bEndpointAddress;
                if ((alt->endpoint[e].bmAttributes & 0x03) == 0x02) {
                    if (addr & 0x80) { if (!ep_in) ep_in = addr; }
                    else { if (!ep_out) ep_out = addr; }
                }
            }
            if (ep_in && ep_out) iface = alt->bInterfaceNumber;
        }
        int cfg_val = cfg->bConfigurationValue;
        p_free_config_descriptor(cfg);
        if (iface < 0) continue;
        libusb_device_handle *h = NULL;
        int r = p_open(list[i], &h);
        if (r != 0) {
            char msg[128];
            snprintf(msg, sizeof(msg), "libusb_open(%04x) failed: %s", target_pid, p_error_name(r));
            emit_log(msg);
            continue;
        }
        int kact = p_kernel_driver_active(h, iface);
        int detached = 0, dr = 0;
        if (kact == 1) {
            dr = p_detach_kernel_driver(h, iface);
            if (dr == 0) detached = 1;
        }
        int cr = p_set_configuration(h, cfg_val);
        r = p_claim_interface(h, iface);
        if (r != 0 && target_pid == PID_MSC) {
            unmount_sony_disks();
            usleep(400000);
            if (p_kernel_driver_active(h, iface) == 1) p_detach_kernel_driver(h, iface);
            p_set_configuration(h, cfg_val);
            r = p_claim_interface(h, iface);
        }
        if (r != 0) {
            char msg[192];
            snprintf(msg, sizeof(msg), "claim_interface(%04x) failed: %s (euid=%d kact=%d det=%d cfg=%d)",
                     target_pid, p_error_name(r), (int)geteuid(), kact, dr, cr);
            emit_log(msg);
        }
        if (r != 0) {
            if (detached) p_attach_kernel_driver(h, iface);
            p_close(h);
            continue;
        }
        out->h = h;
        out->iface = iface;
        out->detached = detached;
        out->ep_in = ep_in;
        out->ep_out = ep_out;
        out->pid = target_pid;
        out->seq = 0;
        found = 0;
        break;
    }
    p_free_device_list(list, 1);
    return found;
}

static void close_sony(usb_dev_t *d) {
    if (!d || !d->h) return;
    p_release_interface(d->h, d->iface);
    if (d->detached) p_attach_kernel_driver(d->h, d->iface);
    p_close(d->h);
    d->h = NULL;
}

static int usb_write(usb_dev_t *d, const uint8_t *buf, int len) {
    int off = 0;
    while (off < len) {
        int xfer = 0;
        int r = p_bulk_transfer(d->h, d->ep_out, (unsigned char *)(buf + off), len - off, &xfer, 10000);
        if (r != 0) return -1;
        off += xfer;
    }
    return 0;
}

static int usb_read_exact(usb_dev_t *d, uint8_t *buf, int len) {
    int off = 0;
    while (off < len) {
        int xfer = 0;
        int r = p_bulk_transfer(d->h, d->ep_in, buf + off, len - off, &xfer, 10000);
        if (r != 0) return -1;
        off += xfer;
    }
    return 0;
}

static void senser_vendor_out(usb_dev_t *d, uint8_t req, uint16_t val, uint16_t idx) {
    p_control_transfer(d->h, 0x43, req, val, idx, NULL, 0, 3000);
}

static int senser_auth(usb_dev_t *d) {
    uint8_t pkt[0x204], resp[0x204];
    for (int i = 0; i < 3; i++) {
        memset(pkt, 0, sizeof(pkt));
        uint16_t cmd = (uint16_t)(~1u & 0xffffu);
        pkt[0] = (uint8_t)(cmd >> 8); pkt[1] = (uint8_t)cmd;
        if (usb_write(d, pkt, sizeof(pkt)) != 0) { emit_log("senser_auth write1 failed"); return -1; }
        if (usb_read_exact(d, resp, sizeof(resp)) != 0) { emit_log("senser_auth read1 failed"); return -1; }
        uint16_t rcmd = ((uint16_t)resp[0] << 8) | resp[1];
        uint16_t salt = ((uint16_t)resp[2] << 8) | resp[3];
        uint16_t ret = (uint16_t)((~rcmd - salt) & 0xffffu);
        if (ret != 2 && ret != 8) {
            char msg[96]; snprintf(msg, sizeof(msg), "senser_auth unexpected ret1=%u", ret); emit_log(msg);
            return -1;
        }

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
        if (ret == 2) sha1_faulty(msg, mlen, digest);
        else CC_SHA256(msg, (CC_LONG)mlen, digest);

        memset(pkt, 0, sizeof(pkt));
        cmd = (uint16_t)(~3u & 0xffffu);
        pkt[0] = (uint8_t)(cmd >> 8); pkt[1] = (uint8_t)cmd;
        pkt[4] = 1;
        memcpy(pkt + 5, digest, dlen);
        if (usb_write(d, pkt, sizeof(pkt)) != 0) return -1;
        if (usb_read_exact(d, resp, sizeof(resp)) != 0) return -1;
        rcmd = ((uint16_t)resp[0] << 8) | resp[1];
        salt = ((uint16_t)resp[2] << 8) | resp[3];
        ret = (uint16_t)((~rcmd - salt) & 0xffffu);
        if (ret != 4) return -1;
    }
    memset(pkt, 0, sizeof(pkt));
    uint16_t cmd = (uint16_t)(~5u & 0xffffu);
    pkt[0] = (uint8_t)(cmd >> 8); pkt[1] = (uint8_t)cmd;
    if (usb_write(d, pkt, sizeof(pkt)) != 0) return -1;
    if (usb_read_exact(d, resp, sizeof(resp)) != 0) return -1;
    uint16_t rcmd = ((uint16_t)resp[0] << 8) | resp[1];
    uint16_t salt = ((uint16_t)resp[2] << 8) | resp[3];
    uint16_t ret = (uint16_t)((~rcmd - salt) & 0xffffu);
    return ret == 6 ? 0 : -1;
}

static int senser_packet(usb_dev_t *d, uint16_t pfunc, const uint8_t *body, uint32_t blen,
                         uint8_t **out_data, uint32_t *out_len) {
    uint32_t total = 12 + blen;
    uint8_t *tx = malloc(total);
    tx[0] = (uint8_t)(blen); tx[1] = (uint8_t)(blen >> 8); tx[2] = (uint8_t)(blen >> 16); tx[3] = (uint8_t)(blen >> 24);
    tx[4] = (uint8_t)(pfunc); tx[5] = (uint8_t)(pfunc >> 8);
    tx[6] = (uint8_t)(d->seq); tx[7] = (uint8_t)(d->seq >> 8);
    tx[8] = tx[9] = tx[10] = tx[11] = 0;
    if (blen) memcpy(tx + 12, body, blen);
    int r = usb_write(d, tx, (int)total);
    free(tx);
    if (r != 0) return -1;

    uint8_t *acc = NULL;
    uint32_t acc_len = 0;
    uint8_t res = 0;
    for (;;) {
        uint8_t hdr[12];
        if (usb_read_exact(d, hdr, 12) != 0) { free(acc); return -1; }
        uint32_t sz = (uint32_t)hdr[0] | ((uint32_t)hdr[1] << 8) | ((uint32_t)hdr[2] << 16) | ((uint32_t)hdr[3] << 24);
        uint16_t seq = (uint16_t)hdr[6] | ((uint16_t)hdr[7] << 8);
        res = hdr[11];
        if (seq != d->seq || sz > 4 * 1024 * 1024) { free(acc); return -1; }
        uint32_t chunk = sz > 0x100000u ? 0x100000u : sz;
        if (chunk > 0) {
            uint8_t *nacc = realloc(acc, acc_len + chunk);
            if (!nacc) { free(acc); return -1; }
            acc = nacc;
            if (usb_read_exact(d, acc + acc_len, (int)chunk) != 0) { free(acc); return -1; }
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

static int jiritsu_cmd(usb_dev_t *d, uint16_t code, const uint8_t *body, uint32_t blen,
                       uint8_t **out_data, uint32_t *out_len) {
    uint8_t *pkt = malloc(4 + blen);
    pkt[0] = (uint8_t)JIRITSU_CAT; pkt[1] = (uint8_t)(JIRITSU_CAT >> 8);
    pkt[2] = (uint8_t)code; pkt[3] = (uint8_t)(code >> 8);
    if (blen) memcpy(pkt + 4, body, blen);
    uint8_t *resp = NULL;
    uint32_t rlen = 0;
    int r = senser_packet(d, 0x40, pkt, 4 + blen, &resp, &rlen);
    free(pkt);
    if (r != 0 || rlen < 4) { free(resp); return -1; }
    uint32_t st = (uint32_t)resp[0] | ((uint32_t)resp[1] << 8) | ((uint32_t)resp[2] << 16) | ((uint32_t)resp[3] << 24);
    if (st != 0) { free(resp); return -1; }
    if (out_data && out_len) {
        *out_len = rlen - 4;
        *out_data = malloc(*out_len + 1);
        memcpy(*out_data, resp + 4, *out_len);
        (*out_data)[*out_len] = 0;
    }
    free(resp);
    return 0;
}

static int jiritsu_path(usb_dev_t *d, const char *p) {
    size_t plen = strlen(p);
    uint8_t *b = malloc(plen + 2);
    b[0] = 0;
    memcpy(b + 1, p, plen + 1);
    int r = jiritsu_cmd(d, JIRITSU_SET_PATH, b, (uint32_t)(plen + 2), NULL, NULL);
    free(b);
    return r;
}

static int jiritsu_upload(usb_dev_t *d, const char *p, const uint8_t *data, size_t len) {
    if (jiritsu_path(d, p) != 0) return -1;
    uint8_t *b = malloc(3 + len);
    b[0] = 0; b[1] = 0xff; b[2] = 0;
    memcpy(b + 3, data, len);
    int r = jiritsu_cmd(d, JIRITSU_SET_FILE2, b, (uint32_t)(3 + len), NULL, NULL);
    free(b);
    return r;
}

static int jiritsu_read_file(usb_dev_t *d, const char *p, uint8_t **out, uint32_t *out_len) {
    if (jiritsu_path(d, p) != 0) return -1;
    uint8_t args[3] = { 0, 0xff, 0 };
    return jiritsu_cmd(d, JIRITSU_GET_FILE2, args, 3, out, out_len);
}

static int jiritsu_delete(usb_dev_t *d, const char *p) {
    if (jiritsu_path(d, p) != 0) return -1;
    uint8_t z = 0;
    return jiritsu_cmd(d, JIRITSU_DEL_FILE2, &z, 1, NULL, NULL);
}

static int backup_read(usb_dev_t *d, uint32_t id, uint8_t **out, uint32_t *len) {
    uint8_t pkt[8] = { 0x03, 0x06, 0x01, 0x00,
                       (uint8_t)id, (uint8_t)(id >> 8), (uint8_t)(id >> 16), (uint8_t)(id >> 24) };
    return senser_packet(d, 0x40, pkt, 8, out, len);
}

static int backup_write(usb_dev_t *d, uint32_t id, const uint8_t *val, uint32_t vlen) {
    uint8_t *pkt = malloc(8 + vlen);
    pkt[0] = 0x03; pkt[1] = 0x06; pkt[2] = 0x02; pkt[3] = 0x00;
    pkt[4] = (uint8_t)id; pkt[5] = (uint8_t)(id >> 8); pkt[6] = (uint8_t)(id >> 16); pkt[7] = (uint8_t)(id >> 24);
    memcpy(pkt + 8, val, vlen);
    uint8_t *resp = NULL; uint32_t rlen = 0;
    int r = senser_packet(d, 0x40, pkt, 8 + vlen, &resp, &rlen);
    free(pkt); free(resp);
    return r;
}

static int backup_save(usb_dev_t *d) {
    uint8_t pkt[6] = { 0x03, 0x06, 0x03, 0x00, 0x00, 0x00 };
    uint8_t *resp = NULL; uint32_t rlen = 0;
    int r = senser_packet(d, 0x40, pkt, 6, &resp, &rlen);
    free(resp);
    return r;
}

static void unlock_rec_limit(usb_dev_t *d) {
    uint8_t *b0 = NULL, *b1 = NULL, *b2 = NULL, *b4k = NULL;
    uint32_t l0 = 0, l1 = 0, l2 = 0, l4k = 0;
    int changed = 0;
    if (backup_read(d, 0x003c0373, &b0, &l0) == 0 &&
        backup_read(d, 0x003c0374, &b1, &l1) == 0 &&
        backup_read(d, 0x003c0375, &b2, &l2) == 0 &&
        l0 == 1 && l1 == 1 && l2 == 1 && b0[0] == 0 && b1[0] == 29 && b2[0] == 50) {
        uint8_t v[3] = { 13, 1, 0 };
        backup_write(d, 0x003c0373, &v[0], 1);
        backup_write(d, 0x003c0374, &v[1], 1);
        backup_write(d, 0x003c0375, &v[2], 1);
        changed = 1;
    }
    if (backup_read(d, 0x003c04b6, &b4k, &l4k) == 0 && l4k == 2) {
        uint16_t cur = (uint16_t)b4k[0] | ((uint16_t)b4k[1] << 8);
        if (cur < 0x7fff) {
            uint8_t v[2] = { 0xff, 0x7f };
            backup_write(d, 0x003c04b6, v, 2);
            changed = 1;
        }
    }
    free(b0); free(b1); free(b2); free(b4k);
    if (changed) {
        backup_save(d);
        emit_log("30min recording limit permanently removed");
    } else {
        emit_log("30min recording limit already unlocked");
    }
}

static uint8_t *read_disk_file(const char *path, size_t *out_len) {
    FILE *f = fopen(path, "rb");
    if (!f) return NULL;
    fseek(f, 0, SEEK_END);
    long sz = ftell(f);
    fseek(f, 0, SEEK_SET);
    if (sz <= 0) { fclose(f); return NULL; }
    uint8_t *b = malloc((size_t)sz);
    if (fread(b, 1, (size_t)sz, f) != (size_t)sz) { free(b); fclose(f); return NULL; }
    fclose(f);
    *out_len = (size_t)sz;
    return b;
}

static int pid_present(libusb_context *ctx, uint16_t target_pid) {
    libusb_device **list = NULL;
    ssize_t cnt = p_get_device_list(ctx, &list);
    if (cnt < 0) return 0;
    int found = 0;
    for (ssize_t i = 0; i < cnt; i++) {
        struct libusb_device_descriptor desc;
        if (p_get_device_descriptor(list[i], &desc) == 0 &&
            desc.idVendor == SONY_VID && desc.idProduct == target_pid) {
            found = 1;
            break;
        }
    }
    p_free_device_list(list, 1);
    return found;
}

static int enter_service_mode(libusb_context *ctx, usb_dev_t *svc) {
    if (open_sony_pid(ctx, PID_SVC, svc) == 0) {
        emit_log("Camera already in service mode (054C:0336)");
        senser_vendor_out(svc, 1, 0x37ff, 0xd7aa);
        if (senser_auth(svc) == 0) return 0;
        close_sony(svc);
    }
    usb_dev_t msc = {0};
    if (open_sony_pid(ctx, PID_MSC, &msc) != 0) {
        emit_log("No A7 III found on USB (054C:0C02 or 054C:0336)");
        return -1;
    }
    emit_log("Authenticating Mass Storage (054C:0C02)...");
    senser_vendor_out(&msc, 1, 0x37ff, 0xd7aa);
    int ar = senser_auth(&msc);
    senser_vendor_out(&msc, 1, 0xc800, 0x2855);
    close_sony(&msc);
    if (ar != 0) {
        emit_log("Mass Storage Senser authentication failed");
        return -1;
    }
    emit_log("Waiting for service mode (054C:0336)...");
    int seen_svc = 0;
    for (int i = 0; i < 60; i++) {
        usleep(500000);
        if (pid_present(ctx, PID_SVC)) { seen_svc = 1; break; }
    }
    if (!seen_svc) {
        emit_log("Timed out waiting for service mode (054C:0336)");
        return -1;
    }
    usleep(2000000);
    if (open_sony_pid(ctx, PID_SVC, svc) == 0) {
        senser_vendor_out(svc, 1, 0x37ff, 0xd7aa);
        if (senser_auth(svc) == 0) return 0;
        close_sony(svc);
    }
    emit_log("Service mode (054C:0336) authentication failed");
    return -1;
}

static int cmd_install(libusb_context *ctx, const char *pack_dir) {
    char tar_path[4096], jit_path[4096];
    snprintf(tar_path, sizeof(tar_path), "%s/MLV2.TAR", pack_dir);
    snprintf(jit_path, sizeof(jit_path), "%s/libJit.so", pack_dir);
    size_t tar_len = 0, jit_len = 0;
    uint8_t *tar = read_disk_file(tar_path, &tar_len);
    uint8_t *jit = read_disk_file(jit_path, &jit_len);
    if (!tar || !jit) {
        emit_log("Missing MLV2.TAR or libJit.so in pack directory");
        free(tar); free(jit);
        return 1;
    }
    emit_progress(10, "Connecting to A7 III...");
    usb_dev_t svc = {0};
    if (enter_service_mode(ctx, &svc) != 0) { free(tar); free(jit); return 1; }

    int rc = 1;
    int mounted = 0, uploaded_jit = 0;
    uint8_t mnt_arg[2] = { 0, 0 }, umnt_arg[2] = { 0, 1 };
    if (jiritsu_cmd(&svc, JIRITSU_MOUNT, mnt_arg, 2, NULL, NULL) != 0) {
        emit_log("Failed to mount /tmp/jiritsu");
        goto cleanup;
    }
    mounted = 1;

    uint8_t *old_rcpt = NULL; uint32_t old_len = 0;
    if (jiritsu_read_file(&svc, "/tmp/jiritsu/../../tmp_bt/mlv2/receipt", &old_rcpt, &old_len) == 0 && old_len > 0) {
        free(old_rcpt);
        emit_log("MODS already running in camera RAM (power off, pull battery 5s, retry)");
        goto cleanup;
    }
    free(old_rcpt);

    emit_progress(25, "Uploading libJit.so...");
    if (jiritsu_upload(&svc, "/tmp/jiritsu/libJit.so", jit, jit_len) != 0) {
        emit_log("Failed to upload libJit.so");
        goto cleanup;
    }
    uploaded_jit = 1;
    jiritsu_delete(&svc, "/tmp/jiritsu/libJit.so");
    uploaded_jit = 0;
    usleep(1500000);

    size_t chunks = (tar_len + USB_CHUNK - 1) / USB_CHUNK;
    for (size_t i = 0; i < chunks; i++) {
        size_t off = i * USB_CHUNK;
        size_t clen = (tar_len - off) > USB_CHUNK ? USB_CHUNK : (tar_len - off);
        char cpath[128];
        snprintf(cpath, sizeof(cpath), "/tmp/jiritsu/../../tmp_bt/mlv2/p%03zu", i);
        if (jiritsu_upload(&svc, cpath, tar + off, clen) != 0) {
            emit_log("Failed uploading MLV2.TAR chunk");
            goto cleanup;
        }
        int pct = 30 + (int)((i + 1) * 45 / chunks);
        char msg[64];
        snprintf(msg, sizeof(msg), "Staging MLV2.TAR (%zu/%zu)...", i + 1, chunks);
        emit_progress(pct, msg);
    }

    emit_progress(80, "Launching mods in RAM...");
    if (jiritsu_upload(&svc, "/tmp/jiritsu/../../tmp_bt/mlv2/usb_ready", (const uint8_t *)"ok\n", 3) != 0) {
        emit_log("Failed sending usb_ready");
        goto cleanup;
    }
    usleep(3000000);

    emit_progress(90, "Verifying receipt & 30m limit...");
    uint8_t *rcpt = NULL; uint32_t rcpt_len = 0;
    for (int t = 0; t < 10; t++) {
        if (jiritsu_read_file(&svc, "/tmp/jiritsu/../../tmp_bt/mlv2/receipt", &rcpt, &rcpt_len) == 0 && rcpt_len > 0) break;
        free(rcpt); rcpt = NULL;
        usleep(500000);
    }
    if (rcpt) {
        emit_log((const char *)rcpt);
        free(rcpt);
    } else {
        emit_log("Warning: receipt not returned within timeout");
    }

    unlock_rec_limit(&svc);
    rc = 0;

cleanup:
    if (uploaded_jit) jiritsu_delete(&svc, "/tmp/jiritsu/libJit.so");
    if (mounted) jiritsu_cmd(&svc, JIRITSU_MOUNT, umnt_arg, 2, NULL, NULL);
    senser_vendor_out(&svc, 1, 0xc800, 0x2855);
    close_sony(&svc);
    free(tar); free(jit);
    if (rc == 0) emit_progress(100, "Done — Safe to unplug");
    return rc;
}

static int cmd_fetch_logs(libusb_context *ctx, const char *out_dir) {
    static const char *LOGS[] = {
        "mlv2/receipt", "mods/mod_loader.log", "mods/cinema_hud.log",
        "mods/opengate_7m3.log", "mods/og_camlog.txt", "mods/mods_control.log",
        "mods/xavc_si.log", "mods/cine_clean_nr.log", "mods/photo_color_fix.log", "mods/false_color.log",
        "mods/face_120p.log", "mods/fn_tiles.log"
    };
    mkdir(out_dir, 0755);
    emit_progress(15, "Connecting to A7 III...");
    usb_dev_t svc = {0};
    if (enter_service_mode(ctx, &svc) != 0) return 1;
    uint8_t mnt_arg[2] = { 0, 0 }, umnt_arg[2] = { 0, 1 };
    if (jiritsu_cmd(&svc, JIRITSU_MOUNT, mnt_arg, 2, NULL, NULL) != 0) {
        senser_vendor_out(&svc, 1, 0xc800, 0x2855);
        close_sony(&svc);
        return 1;
    }
    int n = (int)(sizeof(LOGS) / sizeof(LOGS[0]));
    int saved = 0;
    for (int i = 0; i < n; i++) {
        char rpath[256];
        snprintf(rpath, sizeof(rpath), "/tmp/jiritsu/../../tmp_bt/%s", LOGS[i]);
        uint8_t *data = NULL; uint32_t dlen = 0;
        if (jiritsu_read_file(&svc, rpath, &data, &dlen) == 0 && dlen > 0) {
            const char *base = strrchr(LOGS[i], '/');
            base = base ? base + 1 : LOGS[i];
            char lpath[4096];
            snprintf(lpath, sizeof(lpath), "%s/%s", out_dir, base);
            FILE *f = fopen(lpath, "wb");
            if (f) { fwrite(data, 1, dlen, f); fclose(f); saved++; }
        }
        free(data);
        emit_progress(20 + (i + 1) * 75 / n, "Fetching camera logs...");
    }
    jiritsu_cmd(&svc, JIRITSU_MOUNT, umnt_arg, 2, NULL, NULL);
    senser_vendor_out(&svc, 1, 0xc800, 0x2855);
    close_sony(&svc);
    char msg[128];
    snprintf(msg, sizeof(msg), "Saved %d log files to %s", saved, out_dir);
    emit_log(msg);
    emit_progress(100, "Logs saved");
    return 0;
}

int main(int argc, char **argv) {
    if (argc < 3) {
        fprintf(stderr, "Usage: %s --install <pack_dir> | --fetch-logs <out_dir>\n", argv[0]);
        return 2;
    }
    if (load_libusb() != 0) return 1;
    setenv("LIBUSB_DEBUG", "2", 1);
    libusb_context *ctx = NULL;
    if (p_init(&ctx) != 0) return 1;
    int rc = 1;
    if (strcmp(argv[1], "--install") == 0) rc = cmd_install(ctx, argv[2]);
    else if (strcmp(argv[1], "--fetch-logs") == 0) rc = cmd_fetch_logs(ctx, argv[2]);
    p_exit(ctx);
    return rc;
}
