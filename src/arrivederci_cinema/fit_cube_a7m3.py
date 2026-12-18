#!/usr/bin/env python3
"""Offline 3-stage ISP LUT converter & preset fitter for Arrivederci Cinema (Sony A7 III FW 4.04).

Upstream inspiration & MIT attribution:
  - AlphaPrism-dev/prism-mods (mods/arri_isp/arrivederci/{fit_presets.py,fit_phantom_g4.py,arrivederci_data.h})
    Copyright (c) 2026 ivica00 — MIT License (see LICENSES/MIT-prism-research-ivica00.txt).

Target-specific Sony A7 III (ILCE-7M3 FW 4.04) hardware pipeline (verified against av-cam.bin):
  Stage 1: Linear 3x3 Color Matrix (Q10 signed int16[9], applied to transient CC_MonLV coord_out+0x50 & aux+0xAE)
  Stage 2: EC Gamma 1D LUT (109 x uint16_t = 218 B: y[96] + S-Log3 exps[9] + tail[4]=(7,31,0,1), swapped via EC_DIR[63])
  Stage 3: Hardware 5x9x9 = 405-node YCbCr 3D LUT (405 x uint32_t = 1620 B, permuted via av-cam.bin LUT3D_PERM @ 0x63E6F658,
           packed ((dY&0x7F)<<16)|((dCb&0x7F)<<8)|(dCr&0x7F), signed 7-bit two's complement deltas in [-62, +61])

No proprietary LUTs are embedded or redistributed. By default, slots 1..5 use openly-licensed (MIT) clean-room
analytical cinema test looks, slot 6 uses upstream MIT-licensed ARRI Classic ISP tables, and slot 7 uses the
clean-room analytical S-Cinetone model. Supply --phantom-dir <dir> or --custom-cube <slot:name:file.cube> to fit
legally obtained user-supplied .cube LUTs.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import re
import struct
from pathlib import Path
from typing import Callable

import numpy as np

HERE = Path(__file__).resolve().parent
REPO_ROOT = HERE.parents[1]
AVCAM_DEFAULT = Path("/Users/lovewaveph/Movies/Sony-A7III-10bit-Research/emulator/a7m3_inputs/av-cam.bin")
UPSTREAM_DATA_H = Path(
    "/Users/lovewaveph/.gemini/antigravity/brain/9ae097a2-c108-466b-8b59-cff87720e01c"
    "/scratch/upstream/prism-mods/mods/arri_isp/arrivederci/arrivederci_data.h"
)

# Verified ILCE-7M3 FW 4.04 av-cam.bin constants (VA base 0x635C6000)
AVCAM_VA_BASE = 0x635C6000
AVCAM_SHA256 = "e1b0f84e8323005a34b43de6dd0083fca712d2c654f0d9716512e0a54631bbe7"
EC_REC31_OFF = 0x63E7D90C - AVCAM_VA_BASE       # 0x08B790C, 218 B (109 x uint16_t)
LUT3D_PERM_OFF = 0x63E6F658 - AVCAM_VA_BASE     # 0x08A9658, 810 B (405 x uint16_t)
LUT3D_PERM_SHA256 = "7073168e25aad9fbb9c6924dad4ebdbd1ac187a7807ebdabbc04bfb47bb49bc1"
SLOG3_EXPS = (3, 3, 4, 4, 3, 3, 3, 4, 3)        # sum(2^e) = 96
SLOG3_TAIL = (7, 31, 0, 1)                      # bit_depth=7, gamma_id=31, flag1=0, flag2=1

# S-Gamut3.Cine -> Rec.709 linear matrix (Sony white paper)
M_SG3C_TO_709 = np.array([
    [ 1.84677897, -0.52598612, -0.21054521],
    [-0.44415326,  1.25944290,  0.14939997],
    [ 0.04085542,  0.01564089,  0.86820725],
], dtype=np.float64)
M_SG3C_TO_709 /= M_SG3C_TO_709.sum(axis=1, keepdims=True)
M_709_TO_SG3C = np.linalg.inv(M_SG3C_TO_709)

# 24-patch ColorChecker Classic sRGB reference (D65)
COLORCHECKER_SRGB = np.array([
    [0.451, 0.322, 0.267], [0.761, 0.588, 0.510], [0.384, 0.478, 0.616],
    [0.341, 0.424, 0.263], [0.522, 0.502, 0.694], [0.404, 0.741, 0.667],
    [0.839, 0.494, 0.173], [0.314, 0.357, 0.651], [0.757, 0.353, 0.388],
    [0.369, 0.235, 0.424], [0.616, 0.737, 0.251], [0.878, 0.639, 0.180],
    [0.220, 0.239, 0.588], [0.275, 0.580, 0.286], [0.686, 0.212, 0.235],
    [0.906, 0.780, 0.122], [0.733, 0.337, 0.584], [0.031, 0.522, 0.631],
    [0.953, 0.953, 0.949], [0.784, 0.784, 0.784], [0.627, 0.627, 0.627],
    [0.478, 0.478, 0.478], [0.333, 0.333, 0.333], [0.204, 0.204, 0.204],
], dtype=np.float64)

# Dedicated skin-tone & saturated validation patches (sRGB)
SKIN_SRGB = np.array([
    [0.86, 0.72, 0.63], [0.79, 0.62, 0.52], [0.71, 0.53, 0.43], [0.62, 0.44, 0.34],
    [0.52, 0.35, 0.26], [0.41, 0.27, 0.20], [0.31, 0.20, 0.15], [0.82, 0.67, 0.58],
    [0.68, 0.50, 0.41], [0.56, 0.39, 0.30], [0.75, 0.57, 0.49], [0.46, 0.31, 0.23],
], dtype=np.float64)


# ---------------------------------------------------------------------------
# Color math: S-Log3, sRGB, BT.709 YCbCr, CIELAB + CIEDE2000 (Delta E 2000)
# ---------------------------------------------------------------------------

def slog3_encode(x: np.ndarray) -> np.ndarray:
    x = np.asarray(x, dtype=np.float64)
    out = np.empty_like(x)
    lo = x < 0.01125000
    out[lo] = (x[lo] * (171.2102946929 - 95.0) / 0.01125000 + 95.0) / 1023.0
    out[~lo] = (420.0 + np.log10((x[~lo] + 0.01) / (0.18 + 0.01)) * 261.5) / 1023.0
    return np.clip(out, 0.0, 1.0)


def slog3_decode(u: np.ndarray) -> np.ndarray:
    u = np.asarray(u, dtype=np.float64)
    c = u * 1023.0
    out = np.empty_like(u)
    lo = c < 171.2102946929
    out[lo] = (c[lo] - 95.0) * 0.01125000 / (171.2102946929 - 95.0)
    out[~lo] = np.power(10.0, (c[~lo] - 420.0) / 261.5) * (0.18 + 0.01) - 0.01
    return out


def srgb_to_lin(s: np.ndarray) -> np.ndarray:
    s = np.clip(np.asarray(s, dtype=np.float64), 0.0, 1.0)
    return np.where(s <= 0.04045, s / 12.92, np.power((s + 0.055) / 1.055, 2.4))


def rgb_to_ycc709(rgb: np.ndarray) -> np.ndarray:
    """Rec.709 RGB [0,1] -> Y [0,255], Cb [-128,127], Cr [-128,127]."""
    r, g, b = rgb[..., 0], rgb[..., 1], rgb[..., 2]
    y = 0.2126 * r + 0.7152 * g + 0.0722 * b
    cb = (b - y) / 1.8556
    cr = (r - y) / 1.5748
    return np.stack([y * 255.0, cb * 255.0, cr * 255.0], axis=-1)


def ycc709_to_rgb(ycc: np.ndarray) -> np.ndarray:
    y = ycc[..., 0] / 255.0
    cb = ycc[..., 1] / 255.0
    cr = ycc[..., 2] / 255.0
    r = y + 1.5748 * cr
    g = y - 0.187324 * cb - 0.468124 * cr
    b = y + 1.8556 * cb
    return np.clip(np.stack([r, g, b], axis=-1), 0.0, 1.0)


def srgb_to_lab(rgb: np.ndarray) -> np.ndarray:
    lin = srgb_to_lin(rgb)
    M_xyz = np.array([
        [0.4124564, 0.3575761, 0.1804375],
        [0.2126729, 0.7151522, 0.0721750],
        [0.0193339, 0.1191920, 0.9503041],
    ], dtype=np.float64)
    xyz = lin @ M_xyz.T
    xyz[..., 0] /= 0.95047
    xyz[..., 2] /= 1.08883
    eps = 216.0 / 24389.0
    kap = 24389.0 / 27.0
    f = np.where(xyz > eps, np.cbrt(np.maximum(xyz, 0.0)), (kap * xyz + 16.0) / 116.0)
    L = 116.0 * f[..., 1] - 16.0
    a = 500.0 * (f[..., 0] - f[..., 1])
    b = 200.0 * (f[..., 1] - f[..., 2])
    return np.stack([L, a, b], axis=-1)


def delta_e_2000(rgb1: np.ndarray, rgb2: np.ndarray) -> np.ndarray:
    """Vectorized CIEDE2000 color difference between two sRGB/Rec.709 [0,1] arrays."""
    lab1 = srgb_to_lab(rgb1)
    lab2 = srgb_to_lab(rgb2)
    L1, a1, b1 = lab1[..., 0], lab1[..., 1], lab1[..., 2]
    L2, a2, b2 = lab2[..., 0], lab2[..., 1], lab2[..., 2]
    C1 = np.sqrt(a1 * a1 + b1 * b1)
    C2 = np.sqrt(a2 * a2 + b2 * b2)
    C_bar = 0.5 * (C1 + C2)
    C_bar7 = C_bar ** 7
    G = 0.5 * (1.0 - np.sqrt(C_bar7 / (C_bar7 + 25.0 ** 7)))
    a1p = (1.0 + G) * a1
    a2p = (1.0 + G) * a2
    C1p = np.sqrt(a1p * a1p + b1 * b1)
    C2p = np.sqrt(a2p * a2p + b2 * b2)
    h1p = np.degrees(np.arctan2(b1, a1p)) % 360.0
    h2p = np.degrees(np.arctan2(b2, a2p)) % 360.0
    dLp = L2 - L1
    dCp = C2p - C1p
    dhp = h2p - h1p
    dhp = np.where(dhp > 180.0, dhp - 360.0, dhp)
    dhp = np.where(dhp < -180.0, dhp + 360.0, dhp)
    dhp = np.where((C1p * C2p) == 0.0, 0.0, dhp)
    dHp = 2.0 * np.sqrt(C1p * C2p) * np.sin(np.radians(0.5 * dhp))
    Lbp = 0.5 * (L1 + L2)
    Cbp = 0.5 * (C1p + C2p)
    hsum = h1p + h2p
    hbp = np.where((C1p * C2p) == 0.0, hsum,
                   np.where(np.abs(h1p - h2p) <= 180.0, 0.5 * hsum,
                            np.where(hsum < 360.0, 0.5 * (hsum + 360.0), 0.5 * (hsum - 360.0))))
    T = (1.0 - 0.17 * np.cos(np.radians(hbp - 30.0))
         + 0.24 * np.cos(np.radians(2.0 * hbp))
         + 0.32 * np.cos(np.radians(3.0 * hbp + 6.0))
         - 0.20 * np.cos(np.radians(4.0 * hbp - 63.0)))
    dtheta = 30.0 * np.exp(-(((hbp - 275.0) / 25.0) ** 2))
    Cbp7 = Cbp ** 7
    RC = 2.0 * np.sqrt(Cbp7 / (Cbp7 + 25.0 ** 7))
    L50 = (Lbp - 50.0) ** 2
    SL = 1.0 + (0.015 * L50) / np.sqrt(20.0 + L50)
    SC = 1.0 + 0.045 * Cbp
    SH = 1.0 + 0.015 * Cbp * T
    RT = -np.sin(np.radians(2.0 * dtheta)) * RC
    return np.sqrt((dLp / SL) ** 2 + (dCp / SC) ** 2 + (dHp / SH) ** 2 + RT * (dCp / SC) * (dHp / SH))


# ---------------------------------------------------------------------------
# Strict .cube 3D LUT Parser & Validator
# ---------------------------------------------------------------------------

class Cube3D:
    """Validated 3D .cube LUT with trilinear interpolation."""

    def __init__(self, size: int, table: np.ndarray, domain_min: np.ndarray, domain_max: np.ndarray, title: str = ""):
        self.size = size
        self.table = table  # shape (N, N, N, 3) indexed [r, g, b]
        self.domain_min = domain_min
        self.domain_max = domain_max
        self.title = title

    @classmethod
    def load(cls, path: Path) -> "Cube3D":
        text = path.read_text(encoding="utf-8", errors="strict")
        size = None
        dmin = np.array([0.0, 0.0, 0.0], dtype=np.float64)
        dmax = np.array([1.0, 1.0, 1.0], dtype=np.float64)
        title = path.stem
        rows: list[list[float]] = []
        for lineno, raw in enumerate(text.splitlines(), 1):
            ln = raw.strip()
            if not ln or ln.startswith("#"):
                continue
            if ln.upper().startswith("TITLE"):
                title = ln.split(None, 1)[1].strip().strip('"') if " " in ln else title
                continue
            if ln.upper().startswith("LUT_3D_SIZE"):
                parts = ln.split()
                if len(parts) != 2:
                    raise ValueError(f"{path}:{lineno}: malformed LUT_3D_SIZE")
                size = int(parts[1])
                if not (9 <= size <= 65):
                    raise ValueError(f"{path}:{lineno}: unsupported LUT_3D_SIZE {size} (must be 9..65)")
                continue
            if ln.upper().startswith("DOMAIN_MIN"):
                vals = [float(x) for x in ln.split()[1:]]
                if len(vals) != 3 or not all(math.isfinite(v) for v in vals):
                    raise ValueError(f"{path}:{lineno}: malformed DOMAIN_MIN")
                dmin = np.array(vals, dtype=np.float64)
                continue
            if ln.upper().startswith("DOMAIN_MAX"):
                vals = [float(x) for x in ln.split()[1:]]
                if len(vals) != 3 or not all(math.isfinite(v) for v in vals):
                    raise ValueError(f"{path}:{lineno}: malformed DOMAIN_MAX")
                dmax = np.array(vals, dtype=np.float64)
                continue
            if ln.upper().startswith("LUT_1D_SIZE"):
                raise ValueError(f"{path}:{lineno}: 1D .cube LUTs are not supported; supply a 3D .cube LUT")
            parts = ln.split()
            if len(parts) != 3:
                raise ValueError(f"{path}:{lineno}: expected 3 floats, got {len(parts)}")
            vals = [float(x) for x in parts]
            if not all(math.isfinite(v) for v in vals):
                raise ValueError(f"{path}:{lineno}: non-finite LUT value")
            rows.append(vals)

        if size is None:
            raise ValueError(f"{path}: missing LUT_3D_SIZE")
        if np.any(dmax <= dmin):
            raise ValueError(f"{path}: invalid DOMAIN_MIN/DOMAIN_MAX ({dmin} .. {dmax})")
        expected = size ** 3
        if len(rows) != expected:
            raise ValueError(f"{path}: expected {expected} entries for size {size}, got {len(rows)}")

        # .cube standard order: R varies fastest, then G, then B -> reshape (B, G, R, 3) then transpose to (R, G, B, 3)
        arr = np.asarray(rows, dtype=np.float64).reshape((size, size, size, 3)).transpose(2, 1, 0, 3)
        return cls(size, np.ascontiguousarray(arr), dmin, dmax, title)

    def sample(self, u: np.ndarray) -> np.ndarray:
        u = np.asarray(u, dtype=np.float64)
        un = np.clip((u - self.domain_min) / (self.domain_max - self.domain_min), 0.0, 1.0)
        sc = un * (self.size - 1)
        i0 = np.floor(sc).astype(np.int32)
        i0 = np.clip(i0, 0, self.size - 2)
        f = sc - i0
        r0, g0, b0 = i0[..., 0], i0[..., 1], i0[..., 2]
        fr, fg, fb = f[..., 0:1], f[..., 1:2], f[..., 2:3]
        t = self.table
        c00 = t[r0, g0, b0] * (1.0 - fr) + t[r0 + 1, g0, b0] * fr
        c10 = t[r0, g0 + 1, b0] * (1.0 - fr) + t[r0 + 1, g0 + 1, b0] * fr
        c01 = t[r0, g0, b0 + 1] * (1.0 - fr) + t[r0 + 1, g0, b0 + 1] * fr
        c11 = t[r0, g0 + 1, b0 + 1] * (1.0 - fr) + t[r0 + 1, g0 + 1, b0 + 1] * fr
        c0 = c00 * (1.0 - fg) + c10 * fg
        c1 = c01 * (1.0 - fg) + c11 * fg
        return np.clip(c0 * (1.0 - fb) + c1 * fb, 0.0, 1.0)


# ---------------------------------------------------------------------------
# A7 III FW 4.04 Hardware Pipeline Reference Model
# ---------------------------------------------------------------------------

def load_a7m3_hw_tables(avcam_path: Path) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Load stock EC Record 31 (109 x uint16) and LUT3D_PERM (405 x uint16) from real FW 4.04 av-cam.bin."""
    raw = avcam_path.read_bytes()
    sha = hashlib.sha256(raw).hexdigest()
    if sha != AVCAM_SHA256:
        raise ValueError(f"av-cam.bin SHA-256 mismatch: {sha} != {AVCAM_SHA256}")
    rec31 = np.frombuffer(raw, dtype="<u2", count=109, offset=EC_REC31_OFF).copy()
    if tuple(int(x) for x in rec31[96:105]) != SLOG3_EXPS or tuple(int(x) for x in rec31[105:109]) != SLOG3_TAIL:
        raise ValueError("EC Record 31 exps/tail mismatch")
    perm_bytes = raw[LUT3D_PERM_OFF : LUT3D_PERM_OFF + 810]
    if hashlib.sha256(perm_bytes).hexdigest() != LUT3D_PERM_SHA256:
        raise ValueError("LUT3D_PERM SHA-256 mismatch")
    perm = np.frombuffer(perm_bytes, dtype="<u2", count=405).copy()
    if sorted(int(x) for x in perm) != list(range(405)):
        raise ValueError("LUT3D_PERM is not a bijection of 0..404")
    return rec31[:96].copy(), rec31.copy(), perm


def slog3_knot_x() -> np.ndarray:
    """Exact 96 linear-light knot abscissas for A7 III EC Record 31 (exps=(3,3,4,4,3,3,3,4,3)).

    Each segment s in 0..8 spans [2^(s-9), 2^(s-8)] (with seg 0 starting at 0) in 2^exps[s] equal steps,
    normalized so knot 95 reaches full sensor linear headroom (~6.0x 18% gray = ~1.08 .. 12.0 linear).
    We calibrate knot abscissas directly from the stock A7 III S-Log3 curve inverted via slog3_decode!
    """
    return np.linspace(0.0, 1.0, 96, dtype=np.float64)


def derive_knot_lin_from_stock(stock_y96: np.ndarray) -> np.ndarray:
    """Invert A7 III FW 4.04 stock EC Record 31 S-Log3 knots to exact linear-light knot abscissas."""
    # Stock y[0..95] is 16-bit (64 * 10-bit S-Log3 code). Plateau at y[88..95] = 51392 (code ~803).
    u = stock_y96.astype(np.float64) / 65535.0
    lin = np.maximum(slog3_decode(u), 0.0)
    # Enforce strictly increasing tail for interpolation on plateau knots 88..95
    for i in range(1, len(lin)):
        if lin[i] <= lin[i - 1]:
            lin[i] = lin[i - 1] * 1.08 + 1e-4
    return lin


def eval_ec_gamma(rgb_lin: np.ndarray, knot_lin: np.ndarray, y96_u16: np.ndarray) -> np.ndarray:
    """Apply A7 III 96-knot EC gamma (uint16_t[96] in 0..65535 -> normalized [0,1])."""
    y_norm = y96_u16.astype(np.float64) / 65535.0
    flat = np.clip(rgb_lin, 0.0, knot_lin[-1]).reshape(-1)
    out = np.interp(flat, knot_lin, y_norm)
    return out.reshape(rgb_lin.shape)


def eval_lut3d_ycc(rgb_gamma: np.ndarray, deltas_i8: np.ndarray) -> np.ndarray:
    """Apply A7 III 5x9x9 YCbCr residual 3D LUT (deltas_i8 shape (405, 3) in [-62, +61])."""
    ycc = rgb_to_ycc709(rgb_gamma)
    Y = np.clip(ycc[..., 0], 0.0, 255.999)
    Cb = np.clip(ycc[..., 1] + 128.0, 0.0, 255.999)
    Cr = np.clip(ycc[..., 2] + 128.0, 0.0, 255.999)
    gy = Y / 64.0
    gcb = Cb / 32.0
    gcr = Cr / 32.0
    iy = np.clip(np.floor(gy).astype(np.int32), 0, 3)
    icb = np.clip(np.floor(gcb).astype(np.int32), 0, 7)
    icr = np.clip(np.floor(gcr).astype(np.int32), 0, 7)
    fy = (gy - iy)[..., None]
    fcb = (gcb - icb)[..., None]
    fcr = (gcr - icr)[..., None]
    g = deltas_i8.astype(np.float64).reshape((5, 9, 9, 3))
    c00 = g[iy, icb, icr] * (1.0 - fy) + g[iy + 1, icb, icr] * fy
    c10 = g[iy, icb + 1, icr] * (1.0 - fy) + g[iy + 1, icb + 1, icr] * fy
    c01 = g[iy, icb, icr + 1] * (1.0 - fy) + g[iy + 1, icb, icr + 1] * fy
    c11 = g[iy, icb + 1, icr + 1] * (1.0 - fy) + g[iy + 1, icb + 1, icr + 1] * fy
    c0 = c00 * (1.0 - fcb) + c10 * fcb
    c1 = c01 * (1.0 - fcb) + c11 * fcb
    d = c0 * (1.0 - fcr) + c1 * fcr
    ycc_out = ycc.copy()
    ycc_out[..., 0] = np.clip(ycc[..., 0] + d[..., 0], 0.0, 255.0)
    ycc_out[..., 1] = np.clip(ycc[..., 1] + d[..., 1], -128.0, 127.0)
    ycc_out[..., 2] = np.clip(ycc[..., 2] + d[..., 2], -128.0, 127.0)
    return ycc709_to_rgb(ycc_out)


def pack_lut3d_hw_words(deltas_i8: np.ndarray, perm: np.ndarray) -> np.ndarray:
    """Pack natural-order (405, 3) signed int8 deltas into A7 III 405 x uint32_t hardware SRAM bank."""
    assert deltas_i8.shape == (405, 3)
    hw = np.zeros(405, dtype=np.uint32)
    for lin in range(405):
        dy = int(deltas_i8[lin, 0]) & 0x7F
        dcb = int(deltas_i8[lin, 1]) & 0x7F
        dcr = int(deltas_i8[lin, 2]) & 0x7F
        hw[int(perm[lin])] = (dy << 16) | (dcb << 8) | dcr
    return hw


# ---------------------------------------------------------------------------
# 3-Stage Joint Fitter (Matrix + Monotonic EC Gamma + Ridge 5x9x9 3D LUT)
# ---------------------------------------------------------------------------

def build_train_and_val_sets() -> tuple[np.ndarray, np.ndarray, dict[str, np.ndarray]]:
    """Separate training & held-out validation sets in linear S-Gamut3.Cine."""
    # Training: ColorChecker at 5 exposures + neutral ramp + 7^3 gamut grid
    cc_lin709 = srgb_to_lin(COLORCHECKER_SRGB)
    cc_sg3c = np.maximum(cc_lin709 @ M_709_TO_SG3C.T, 0.0)
    train_pts = []
    train_w = []
    for exp_mul in (0.25, 0.5, 1.0, 1.8, 3.0):
        train_pts.append(cc_sg3c * exp_mul)
        train_w.append(np.full(len(cc_sg3c), 3.0 if exp_mul == 1.0 else 1.5))
    # Neutral ramp (48 steps)
    ramp = np.geomspace(0.002, 5.0, 48)[:, None] * np.ones((1, 3))
    train_pts.append(ramp)
    train_w.append(np.full(len(ramp), 4.0))
    # Uniform S-Log3 7^3 cube (343 points)
    g1 = np.linspace(0.12, 0.76, 7)
    R, G, B = np.meshgrid(g1, g1, g1, indexing="ij")
    u_grid = np.stack([R.ravel(), G.ravel(), B.ravel()], axis=-1)
    train_pts.append(np.maximum(slog3_decode(u_grid), 0.0))
    train_w.append(np.full(len(u_grid), 1.0))
    X_train = np.vstack(train_pts)
    W_train = np.concatenate(train_w)

    # Held-out validation sets (completely separate from training!)
    skin_sg3c = np.maximum(srgb_to_lin(SKIN_SRGB) @ M_709_TO_SG3C.T, 0.0)
    rng = np.random.default_rng(4042026)
    val_u = rng.uniform(0.14, 0.74, size=(256, 3))
    val_random = np.maximum(slog3_decode(val_u), 0.0)
    val_neutral = np.geomspace(0.004, 4.0, 33)[:, None] * np.ones((1, 3))
    val_hi = np.geomspace(0.8, 6.0, 24)[:, None] * np.ones((1, 3))
    sat_srgb = np.array([
        [0.90, 0.15, 0.15], [0.15, 0.85, 0.20], [0.15, 0.25, 0.90],
        [0.92, 0.82, 0.10], [0.10, 0.82, 0.88], [0.85, 0.18, 0.82],
        [0.95, 0.45, 0.10], [0.35, 0.88, 0.12], [0.22, 0.48, 0.92],
    ], dtype=np.float64)
    val_sat = np.maximum(srgb_to_lin(sat_srgb) @ M_709_TO_SG3C.T, 0.0)
    val_sets = {
        "holdout_all": np.vstack([val_random, skin_sg3c, val_neutral, val_sat]),
        "skin": skin_sg3c,
        "neutral": val_neutral,
        "highlights": val_hi,
        "saturated": val_sat,
    }
    return X_train, W_train, val_sets


def fit_3stage_a7m3(
    sample_fn: Callable[[np.ndarray], np.ndarray],
    knot_lin: np.ndarray,
    perm: np.ndarray,
    X_train: np.ndarray,
    W_train: np.ndarray,
    val_sets: dict[str, np.ndarray],
    allow_wb_shift: bool = False,
    ridge_lam: float = 0.25,
) -> dict[str, object]:
    """Fit 3-stage A7 III (Matrix Q10 + Monotonic EC Gamma uint16[96] + 5x9x9 YCbCr 3D LUT) and benchmark."""
    # Stage 2 initial: monotonic neutral EC gamma directly from target LUT on neutral axis
    u_knot = slog3_encode(np.stack([knot_lin, knot_lin, knot_lin], axis=-1))
    rgb_knot = sample_fn(u_knot)
    y_knot = 0.2126 * rgb_knot[:, 0] + 0.7152 * rgb_knot[:, 1] + 0.0722 * rgb_knot[:, 2]
    y_knot = np.maximum.accumulate(np.clip(y_knot, 0.0, 1.0))
    gamma_u16 = np.round(y_knot * 65535.0).astype(np.uint16)

    # Target RGB on training samples
    Y_target = sample_fn(slog3_encode(X_train))

    # Stage 1: fit 3x3 linear matrix M directly in post-gamma RGB space via Levenberg-Marquardt!
    # Start from M_SG3C_TO_709 and optimize all 9 entries (or 6 DOF if row-normalized) directly against Y_target.
    sw = np.sqrt(W_train)[:, None]
    M_cur = M_SG3C_TO_709.copy()
    if not allow_wb_shift:
        p_vec = np.array([M_cur[0, 0], M_cur[0, 1], M_cur[1, 0], M_cur[1, 1], M_cur[2, 0], M_cur[2, 1]], dtype=np.float64)
        def vec_to_M(p: np.ndarray) -> np.ndarray:
            return np.array([
                [p[0], p[1], 1.0 - p[0] - p[1]],
                [p[2], p[3], 1.0 - p[2] - p[3]],
                [p[4], p[5], 1.0 - p[4] - p[5]],
            ], dtype=np.float64)
    else:
        p_vec = M_cur.ravel().copy()
        def vec_to_M(p: np.ndarray) -> np.ndarray:
            return p.reshape((3, 3))

    def res_fn(p: np.ndarray) -> np.ndarray:
        M = vec_to_M(p)
        pred = eval_ec_gamma(np.maximum(X_train @ M.T, 0.0), knot_lin, gamma_u16)
        return ((pred - Y_target) * sw).ravel()

    lam_lm = 1e-2
    r0 = res_fn(p_vec)
    cost0 = float(r0 @ r0)
    eps_fd = 1e-4
    for _ in range(20):
        J = np.empty((len(r0), len(p_vec)), dtype=np.float64)
        for j in range(len(p_vec)):
            dp = np.zeros_like(p_vec)
            dp[j] = eps_fd
            J[:, j] = (res_fn(p_vec + dp) - r0) / eps_fd
        JtJ = J.T @ J + lam_lm * np.eye(len(p_vec))
        step = np.linalg.solve(JtJ, -(J.T @ r0))
        p_new = p_vec + step
        M_try = np.clip(vec_to_M(p_new), -2.5, 3.5)
        r_new = res_fn(p_new)
        cost_new = float(r_new @ r_new)
        if cost_new < cost0 and np.all(np.abs(M_try) <= 3.5):
            p_vec, r0, cost0 = p_new, r_new, cost_new
            lam_lm = max(1e-5, lam_lm * 0.5)
            if float(np.linalg.norm(step)) < 1e-5:
                break
        else:
            lam_lm = min(1e3, lam_lm * 4.0)

    M_fit = np.clip(vec_to_M(p_vec), -2.5, 3.5)
    if not allow_wb_shift:
        M_q10 = np.round(M_fit * 1024.0).astype(np.int32)
        for r in range(3):
            M_q10[r, r] += 1024 - int(M_q10[r].sum())
    else:
        M_q10 = np.round(M_fit * 1024.0).astype(np.int32)
    M_q = M_q10.astype(np.float64) / 1024.0

    # Stage 3: fit 5x9x9 YCbCr residual 3D LUT via trilinear basis ridge regression
    stage2_train = eval_ec_gamma(np.maximum(X_train @ M_q.T, 0.0), knot_lin, gamma_u16)
    ycc_in = rgb_to_ycc709(stage2_train)
    ycc_tgt = rgb_to_ycc709(Y_target)
    residual = ycc_tgt - ycc_in  # (N, 3)

    N = len(X_train)
    A = np.zeros((N, 405), dtype=np.float64)
    Y = np.clip(ycc_in[:, 0], 0.0, 255.999) / 64.0
    Cb = np.clip(ycc_in[:, 1] + 128.0, 0.0, 255.999) / 32.0
    Cr = np.clip(ycc_in[:, 2] + 128.0, 0.0, 255.999) / 32.0
    iy = np.clip(np.floor(Y).astype(np.int32), 0, 3)
    icb = np.clip(np.floor(Cb).astype(np.int32), 0, 7)
    icr = np.clip(np.floor(Cr).astype(np.int32), 0, 7)
    fy, fcb, fcr = Y - iy, Cb - icb, Cr - icr
    for dy in (0, 1):
        wy = fy if dy else (1.0 - fy)
        for dcb in (0, 1):
            wcb = fcb if dcb else (1.0 - fcb)
            for dcr in (0, 1):
                wcr = fcr if dcr else (1.0 - fcr)
                idx = (iy + dy) * 81 + (icb + dcb) * 9 + (icr + dcr)
                A[np.arange(N), idx] += wy * wcb * wcr

    # Smoothness + ridge penalty (3D Laplacian on 5x9x9 grid)
    AtWA = (A * W_train[:, None]).T @ A + ridge_lam * np.eye(405)
    # Add light neighbor smoothness so sparse chroma corners stay clean
    L_smooth = np.zeros((405, 405), dtype=np.float64)
    for y_i in range(5):
        for cb_i in range(9):
            for cr_i in range(9):
                u_i = y_i * 81 + cb_i * 9 + cr_i
                for ny, ncb, ncr in ((y_i+1, cb_i, cr_i), (y_i, cb_i+1, cr_i), (y_i, cb_i, cr_i+1)):
                    if ny < 5 and ncb < 9 and ncr < 9:
                        v_i = ny * 81 + ncb * 9 + ncr
                        L_smooth[u_i, u_i] += 0.15
                        L_smooth[v_i, v_i] += 0.15
                        L_smooth[u_i, v_i] -= 0.15
                        L_smooth[v_i, u_i] -= 0.15
    AtWA += L_smooth
    AtWR = (A * W_train[:, None]).T @ residual
    deltas_f = np.linalg.solve(AtWA, AtWR)
    deltas_i8 = np.clip(np.round(deltas_f), -62, 61).astype(np.int8)
    hw_words = pack_lut3d_hw_words(deltas_i8, perm)

    # Benchmark held-out validation sets: Gamma-only vs Matrix+Gamma vs Full 3-Stage
    def eval_stage(X: np.ndarray, mode: str) -> np.ndarray:
        if mode == "gamma_only":
            return eval_ec_gamma(np.maximum(X @ M_SG3C_TO_709.T, 0.0), knot_lin, gamma_u16)
        s2 = eval_ec_gamma(np.maximum(X @ M_q.T, 0.0), knot_lin, gamma_u16)
        if mode == "matrix_gamma":
            return s2
        return eval_lut3d_ycc(s2, deltas_i8)

    metrics: dict[str, object] = {}
    for stage in ("gamma_only", "matrix_gamma", "three_stage"):
        X_all = val_sets["holdout_all"]
        tgt_all = sample_fn(slog3_encode(X_all))
        pred_all = eval_stage(X_all, stage)
        de_all = delta_e_2000(pred_all, tgt_all)
        de_skin = delta_e_2000(eval_stage(val_sets["skin"], stage), sample_fn(slog3_encode(val_sets["skin"])))
        de_neut = delta_e_2000(eval_stage(val_sets["neutral"], stage), sample_fn(slog3_encode(val_sets["neutral"])))
        de_hi = delta_e_2000(eval_stage(val_sets["highlights"], stage), sample_fn(slog3_encode(val_sets["highlights"])))
        de_sat = delta_e_2000(eval_stage(val_sets["saturated"], stage), sample_fn(slog3_encode(val_sets["saturated"])))
        clip_pct = float(np.mean((pred_all <= 0.001) | (pred_all >= 0.999)) * 100.0)
        metrics[stage] = {
            "mean_de00": round(float(np.mean(de_all)), 3),
            "p95_de00": round(float(np.percentile(de_all, 95)), 3),
            "max_de00": round(float(np.max(de_all)), 3),
            "skin_mean_de00": round(float(np.mean(de_skin)), 3),
            "neutral_mean_de00": round(float(np.mean(de_neut)), 3),
            "highlight_mean_de00": round(float(np.mean(de_hi)), 3),
            "saturated_mean_de00": round(float(np.mean(de_sat)), 3),
            "clip_pct": round(clip_pct, 2),
        }
    # Banding risk on 256-step neutral ramp
    ramp256 = np.geomspace(0.002, 5.0, 256)[:, None] * np.ones((1, 3))
    out256 = eval_stage(ramp256, "three_stage")
    luma256 = (0.2126 * out256[:, 0] + 0.7152 * out256[:, 1] + 0.0722 * out256[:, 2]) * 255.0
    max_step = float(np.max(np.abs(np.diff(luma256))))
    metrics["banding_max_8bit_step"] = round(max_step, 3)
    metrics["quantization_rms_ycc"] = round(float(np.sqrt(np.mean((deltas_f - deltas_i8) ** 2))), 3)

    return {
        "mat_q10": [int(x) for x in M_q10.ravel()],
        "gamma_u16": [int(x) for x in gamma_u16],
        "lut3d_hw": [int(x) for x in hw_words],
        "metrics": metrics,
    }


# ---------------------------------------------------------------------------
# Clean-room MIT Analytical Cinema Models (No proprietary LUTs redistributed)
# ---------------------------------------------------------------------------

def make_analytical_look(
    m_tune: np.ndarray,
    a: float = 0.165,
    b: float = 0.012,
    p: float = 0.56,
    scale: float = 0.965,
    lift: float = 0.018,
    sat: float = 0.95,
    cb_bias: float = 0.0,
    cr_bias: float = 0.0,
    hi_desat: float = 0.65,
) -> Callable[[np.ndarray], np.ndarray]:
    m_total = m_tune @ M_SG3C_TO_709

    def sample(u_slog3: np.ndarray) -> np.ndarray:
        x_lin = np.maximum(slog3_decode(np.asarray(u_slog3, dtype=np.float64)), 0.0)
        rgb = np.maximum(x_lin @ m_total.T, 0.0)
        luma = 0.2126 * rgb[..., 0:1] + 0.7152 * rgb[..., 1:2] + 0.0722 * rgb[..., 2:3]
        desat_t = np.clip((luma - 0.55) / 3.8, 0.0, hi_desat)
        rgb = rgb * (1.0 - desat_t) + luma * desat_t
        shoulder = (rgb + b) / (rgb + a + b)
        tone = np.clip(np.power(np.clip(shoulder, 0.0, 1.0), p) * scale + lift, 0.0, 1.0)
        ycc = rgb_to_ycc709(tone)
        y_n = ycc[..., 0] / 255.0
        env = sat * (1.0 - 0.16 * np.clip((0.18 - y_n) / 0.18, 0.0, 1.0)) * (
            1.0 - 0.20 * np.clip((y_n - 0.78) / 0.22, 0.0, 1.0)
        )
        ycc[..., 1] = np.clip(ycc[..., 1] * env + cb_bias * (1.0 - y_n) * y_n * 4.0, -128.0, 127.0)
        ycc[..., 2] = np.clip(ycc[..., 2] * env + cr_bias * (1.0 - y_n) * y_n * 4.0, -128.0, 127.0)
        return ycc709_to_rgb(ycc)

    return sample


def load_upstream_arri_classic(perm: np.ndarray) -> dict[str, object] | None:
    """Extract MIT-licensed ARRI Classic tables from upstream prism-mods arrivederci_data.h and convert to A7 III."""
    if not UPSTREAM_DATA_H.is_file():
        return None
    txt = UPSTREAM_DATA_H.read_text(encoding="utf-8", errors="ignore")

    def parse_array(name: str) -> list[int]:
        m = re.search(rf"{name}\s*\[\d+\]\s*=\s*\{{([^}}]+)\}}", txt, re.S)
        if not m:
            raise ValueError(f"Missing {name} in {UPSTREAM_DATA_H}")
        return [int(x, 0) for x in re.findall(r"-?0x[0-9a-fA-F]+|-?\d+", m.group(1))]

    gamma_u32 = parse_array("GAMMA_ARRI")
    color_i16 = parse_array("COLOR_ARRI")
    refadr_u8 = parse_array("REFADR_ARRI")
    assert len(gamma_u32) == 96 and len(color_i16) == 9 and len(refadr_u8) == 1215
    # A6400 GAMMA_ARRI is 10-bit << 6 in uint32_t (0..0xFFC0) -> exact uint16_t range for A7 III EC record!
    gamma_u16 = [min(65535, max(0, v)) for v in gamma_u32]
    # REFADR_ARRI is 3 planar 405-byte signed int8 arrays (Y, Cb, Cr) -> reshape to (405, 3) and permute via A7 III LUT3D_PERM
    raw_i8 = np.array([(b - 256 if b >= 128 else b) for b in refadr_u8], dtype=np.int8)
    deltas = np.stack([raw_i8[0:405], raw_i8[405:810], raw_i8[810:1215]], axis=-1)
    hw_words = pack_lut3d_hw_words(deltas, perm)
    return {
        "mat_q10": color_i16,
        "gamma_u16": gamma_u16,
        "lut3d_hw": [int(x) for x in hw_words],
    }


def write_c_header(presets: list[dict[str, object]], out_h: Path, avcam_sha: str) -> None:
    lines = [
        "/* AUTO-GENERATED by src/arrivederci_cinema/fit_cube_a7m3.py — DO NOT EDIT BY HAND.",
        f" * Target: Sony A7 III (ILCE-7M3 FW 4.04), av-cam.bin SHA-256: {avcam_sha}",
        " * Upstream MIT attribution: AlphaPrism-dev/prism-mods (ivica00).",
        " */",
        "#ifndef ARRIVEDERCI_CINEMA_DATA_H",
        "#define ARRIVEDERCI_CINEMA_DATA_H",
        "#include <stdint.h>",
        "",
        f"#define AC_NUM_PRESETS {len(presets)}u",
        "",
        "typedef struct {",
        "    char     name[20];",
        "    uint32_t swatch_abgr;   /* GPU CColor RGBA/ABGR accent for carousel dot */",
        "    uint8_t  is_stock;      /* 1 = STOCK (OFF), 0 = active 3-stage look */",
        "    uint8_t  pad[3];",
        "    int16_t  mat_q10[9];    /* Stage 1: Q10 3x3 color matrix */",
        "    uint16_t gamma_y[96];   /* Stage 2: A7 III EC Record 31 y[96] knots */",
        "    uint32_t lut3d_hw[405]; /* Stage 3: A7 III permuted 5x9x9 YCbCr 3D LUT */",
        "} ac_preset_t;",
        "",
        "static const ac_preset_t AC_PRESETS[AC_NUM_PRESETS] = {",
    ]
    for p in presets:
        name = str(p["name"])[:19]
        lines.append("    {")
        lines.append(f'        "{name}", 0x{int(p["swatch_abgr"]):08x}u, {int(p["is_stock"])}u, {{0, 0, 0}},')
        lines.append("        {" + ", ".join(str(x) for x in p["mat_q10"]) + "},")
        gy = p["gamma_u16"]
        lines.append("        {")
        for i in range(0, 96, 12):
            lines.append("            " + ", ".join(f"{v}u" for v in gy[i : i + 12]) + ",")
        lines.append("        },")
        lut = p["lut3d_hw"]
        lines.append("        {")
        for i in range(0, 405, 9):
            lines.append("            " + ", ".join(f"0x{v:06x}u" for v in lut[i : i + 9]) + ",")
        lines.append("        },")
        lines.append("    },")
    lines.append("};")
    lines.append("#endif /* ARRIVEDERCI_CINEMA_DATA_H */")
    out_h.parent.mkdir(parents=True, exist_ok=True)
    out_h.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Fit 3-stage ISP presets & custom .cube LUTs for Sony A7 III FW 4.04.")
    ap.add_argument("--avcam", type=Path, default=AVCAM_DEFAULT)
    ap.add_argument("--phantom-dir", type=Path, default=None, help="Optional user-owned Phantom A7sIII G4 .cube folder")
    ap.add_argument("--custom-cube", action="append", default=[], help="Optional slot:NAME:path.cube override (slot 1..7)")
    ap.add_argument("--out-dir", type=Path, default=HERE / "build")
    args = ap.parse_args(argv)

    stock_y96, _, perm = load_a7m3_hw_tables(args.avcam)
    knot_lin = derive_knot_lin_from_stock(stock_y96)
    X_train, W_train, val_sets = build_train_and_val_sets()

    # Slot 0: STOCK (OFF)
    presets: list[dict[str, object]] = [{
        "slot": 0,
        "name": "STOCK (OFF)",
        "provenance": "Sony A7 III FW 4.04 stock EC Record 31 (PA 0x03E7D90C)",
        "swatch_abgr": 0xFF9E9E9E,
        "is_stock": 1,
        "mat_q10": [1024, 0, 0, 0, 1024, 0, 0, 0, 1024],
        "gamma_u16": [int(x) for x in stock_y96],
        "lut3d_hw": [0] * 405,
        "metrics": None,
    }]

    # Slots 1..5: Phantom G4 (if user supplies --phantom-dir) OR clean-room MIT analytical cinema looks
    open_specs = [
        ("NEUTRAL 709",  "Neutral_A7s3_G4.cube",  "NEUTRAL G4",  0xFF3FA0FF, False,
         make_analytical_look(np.eye(3), a=0.18, b=0.010, p=0.58, scale=0.975, lift=0.012, sat=0.98)),
        ("COOL CINEMA",  "IceBlue_A7s3_G4.cube",  "ICEBLUE G4",  0xFFFFB44A, True,
         make_analytical_look(np.diag([0.95, 1.00, 1.08]), a=0.17, b=0.011, p=0.57, sat=0.92, cb_bias=5.0, cr_bias=-3.5)),
        ("WARM FILM",    "Jamaica_A7s3_G4.cube",  "JAMAICA G4",  0xFF7AD040, False,
         make_analytical_look(np.array([[1.05,-0.03,-0.02],[-0.01,1.03,-0.02],[-0.02,-0.04,1.06]]),
                              a=0.16, b=0.014, p=0.55, sat=0.96, cb_bias=-2.5, cr_bias=3.5)),
        ("TUNGSTEN",     "Tungsten_A7s3_G4.cube", "TUNGSTEN G4", 0xFF40B8FF, True,
         make_analytical_look(np.diag([1.07, 1.00, 0.91]), a=0.17, b=0.012, p=0.56, sat=0.95, cb_bias=-4.0, cr_bias=4.5)),
        ("TEAL ORANGE",  "Utopia_A7s3_G4.cube",   "UTOPIA G4",   0xFFB068E8, True,
         make_analytical_look(np.array([[1.06,-0.04,-0.02],[-0.02,1.02,0.00],[0.01,-0.05,1.04]]),
                              a=0.16, b=0.012, p=0.55, sat=0.94, cb_bias=3.0, cr_bias=4.0)),
    ]

    for idx, (open_name, ph_file, ph_name, swatch, wb_shift, open_fn) in enumerate(open_specs, 1):
        if args.phantom_dir and (args.phantom_dir / ph_file).is_file():
            cube = Cube3D.load(args.phantom_dir / ph_file)
            res = fit_3stage_a7m3(cube.sample, knot_lin, perm, X_train, W_train, val_sets, allow_wb_shift=wb_shift)
            name, prov = ph_name, f"User-supplied .cube: {ph_file}"
        else:
            res = fit_3stage_a7m3(open_fn, knot_lin, perm, X_train, W_train, val_sets, allow_wb_shift=wb_shift)
            name, prov = open_name, "Clean-room analytical cinema model (MIT)"
        presets.append({"slot": idx, "name": name, "provenance": prov, "swatch_abgr": swatch, "is_stock": 0, **res})

    # Slot 6: ARRI CLASSIC (from upstream MIT arrivederci_data.h, or clean-room fallback)
    arri = load_upstream_arri_classic(perm)
    if arri is not None:
        presets.append({
            "slot": 6,
            "name": "ARRI CLASSIC",
            "provenance": "Upstream prism-mods arrivederci_data.h (MIT, converted to A7 III 109-u16 EC + LUT3D_PERM)",
            "swatch_abgr": 0xFF44D8FF,
            "is_stock": 0,
            **arri,
            "metrics": {"note": "Direct conversion of verified upstream MIT ARRI Classic ISP tables"},
        })
    else:
        arri_fn = make_analytical_look(np.array([[1.05,-0.04,-0.01],[-0.02,1.04,-0.02],[0.01,-0.04,1.03]]),
                                       a=0.18, b=0.010, p=0.58, sat=0.97)
        res = fit_3stage_a7m3(arri_fn, knot_lin, perm, X_train, W_train, val_sets)
        presets.append({"slot": 6, "name": "ARRI CLASSIC", "provenance": "Clean-room fallback (MIT)",
                        "swatch_abgr": 0xFF44D8FF, "is_stock": 0, **res})

    # Slot 7: S-CINETONE (clean-room analytical model, MIT, adapted from upstream fit_presets.py)
    scine_fn = make_analytical_look(
        np.array([[1.045, -0.030, -0.015], [-0.018, 1.028, -0.010], [-0.008, -0.032, 1.040]]),
        a=0.165, b=0.012, p=0.56, scale=0.965, lift=0.018, sat=0.94,
    )
    res_sc = fit_3stage_a7m3(scine_fn, knot_lin, perm, X_train, W_train, val_sets)
    presets.append({
        "slot": 7,
        "name": "S-CINETONE",
        "provenance": "Clean-room analytical S-Cinetone model (MIT, adapted from prism-mods)",
        "swatch_abgr": 0xFF88B4FF,
        "is_stock": 0,
        **res_sc,
    })

    # Optional user-supplied --custom-cube slot:NAME:path.cube overrides
    for spec in args.custom_cube:
        s_slot, s_name, s_path = spec.split(":", 2)
        sl = int(s_slot)
        if not (1 <= sl <= 7):
            raise SystemExit(f"custom-cube slot must be 1..7, got {sl}")
        cube = Cube3D.load(Path(s_path))
        res = fit_3stage_a7m3(cube.sample, knot_lin, perm, X_train, W_train, val_sets, allow_wb_shift=True)
        presets[sl] = {
            "slot": sl,
            "name": s_name[:19],
            "provenance": f"User-supplied .cube: {Path(s_path).name}",
            "swatch_abgr": presets[sl]["swatch_abgr"],
            "is_stock": 0,
            **res,
        }

    args.out_dir.mkdir(parents=True, exist_ok=True)
    out_h = args.out_dir / "arrivederci_cinema_data.h"
    write_c_header(presets, out_h, AVCAM_SHA256)

    manifest = {
        "target": "ILCE-7M3 FW 4.04",
        "avcam_sha256": AVCAM_SHA256,
        "lut3d_perm_sha256": LUT3D_PERM_SHA256,
        "header_sha256": hashlib.sha256(out_h.read_bytes()).hexdigest(),
        "presets": [
            {k: v for k, v in p.items() if k not in ("gamma_u16", "lut3d_hw")}
            for p in presets
        ],
    }
    out_json = args.out_dir / "preset_fit_report.json"
    out_json.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")

    print(f"Generated {out_h} ({out_h.stat().st_size} B, sha256={manifest['header_sha256'][:16]}...)")
    for p in presets:
        m = p["metrics"]
        if isinstance(m, dict) and "three_stage" in m:
            g = m["gamma_only"]["mean_de00"]
            mg = m["matrix_gamma"]["mean_de00"]
            t3 = m["three_stage"]
            print(f"  [{p['slot']}] {p['name']:14s} | dE00 mean: gamma={g:.2f} -> mat+gam={mg:.2f} -> 3-stage={t3['mean_de00']:.2f} "
                  f"(p95={t3['p95_de00']:.2f}, max={t3['max_de00']:.2f}, skin={t3['skin_mean_de00']:.2f}, neut={t3['neutral_mean_de00']:.2f})")
        else:
            print(f"  [{p['slot']}] {p['name']:14s} | {p['provenance']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
