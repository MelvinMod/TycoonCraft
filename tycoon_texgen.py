#!/usr/bin/env python3
"""
TycoonCraft 26.3 — procedural 8-bit texture pack generator
===========================================================

Generates an original Minecraft Java Edition 26.3 resource pack in a
warm, 256-colour "Transport Tycoon Deluxe (1995) x RollerCoaster Tycoon 2
(2002)" style: chunky pixels, hard edges, dark outlines, isometric-style
bevels, a fixed palette and no modern anti-aliasing.

The vanilla / Golden Days textures are used only as:
  * a list of texture paths that Minecraft 26.3 expects,
  * a size / animation-frame guide,
  * an alpha silhouette guide for complex non-cube shapes (doors, plants,
    items, entities, GUI).
Full cube blocks are generated from scratch with the pattern functions
below, so the pack is an alternative texture set, not a recolour of vanilla.

Requirements: Python 3.10+, Pillow, numpy.

Example:
  python3 tycoon_texgen.py
  python3 tycoon_texgen.py --only block,item --preview
  python3 tycoon_texgen.py --out ./build --zip ./TycoonCraft-26.3.zip
"""

from __future__ import annotations

import argparse
import hashlib
import io
import json
import math
import os
import re
import struct
import sys
import zipfile
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Iterable

import numpy as np
from PIL import Image

# ---------------------------------------------------------------------------
# Paths / constants
# ---------------------------------------------------------------------------

HOME = Path.home()
DESKTOP = HOME / "Desktop" / "textures"
INSTANCE = HOME / ".local/share/PrismLauncher/instances/26.3 + VR"
RESOURCEPACKS = INSTANCE / "minecraft/resourcepacks"

DEFAULT_ALPHA_ZIP = RESOURCEPACKS / "golden-days-alpha-16.5-[1.20-to-26.4].zip"
DEFAULT_BASE_ZIP = RESOURCEPACKS / "golden-days-base-16.7-[1.20-to-26.4].zip"
DEFAULT_CLIENT_JAR = (
    HOME
    / ".local/share/PrismLauncher/libraries/com/mojang/minecraft/26.3/minecraft-26.3-client.jar"
)
FALLBACK_CLIENT_JARS = [
    HOME / ".minecraft/versions/26.3/26.3.jar",
    HOME / ".local/share/horizon-launcher/versions/nightly-2026-11-22-f1bb66f/.local/minecraft/26.3/jars/client.jar",
]

DEFAULT_OUT = DESKTOP / "build" / "TycoonCraft-26.3"
DEFAULT_ZIP = DESKTOP / "TycoonCraft-26.3.zip"
DEFAULT_INSTALL_ZIP = RESOURCEPACKS / "TycoonCraft-26.3.zip"

PACK_FORMAT = 97  # Minecraft 26.3 resource pack major format
PACK_DESCRIPTION = (
    "§6TycoonCraft §8- §eWarm 8-bit isometric textures\n"
    "§7Transport Tycoon 1995 × RollerCoaster Tycoon 2 2002\n"
    "§8for Minecraft 26.3"
)

# ---------------------------------------------------------------------------
# Palette
# ---------------------------------------------------------------------------
# 256 colours based on the OpenTTD / Transport Tycoon Deluxe DOS palette.
# The 12 duplicate pinks and the 28 animated-black slots in the original
# palette are replaced with a magenta ramp and extra Minecraft-friendly
# snow / ice / emerald / amethyst / ruby shades.
TTD_HEX = """
000000 101010 202020 303030 414041 525052 626562 737573 838583 949594 a8a8a8 b8b8b8 c8c8c8 d8d8d8 e8e8e8 fcfcfc
343c48 444c5c 586070 6c7484 848c98 9ca0ac b0b8c4 ccd0dc 302c04 403c0c 504c14 605c1c 787840 949464 b0b084 cccca8
482c04 583c14 68502c 7c6848 98845c b8a078 d4bc94 f4dcb0 400004 580410 701020 882034 a0384c bc546c cc687c dc8490
ec9ca4 fcbcc0 fcd400 fce83c fcf880 4c2800 603c08 74581c 887438 9c8850 b09c6c c4b488 441800 602c04 804408 9c6010
b87818 d49c20 e8b810 fcd400 fcf880 fcfcc0 200400 401408 541c10 6c2c1c 803828 944838 a85c4c b86c58 c4806c d49480
083400 104000 205004 306004 40700c 548414 68941c 80a82c 1c3418 2c4420 3c5830 50683c 687c4c 80945c 98b06c b4cc7c
103418 20482c 386048 4c7458 60886c 78a488 98c0a8 b8dcc8 201800 381c00 482804 58340c 684018 7c542c 8c6c40 a08058
4c2810 603418 744428 885438 a46040 b87050 cc8060 d49470 e0a880 ecbc94 501c04 642814 783828 8c4c40 a06460 b88888
242844 303454 404064 505074 646488 8484a4 acacc0 d4d4e0 281470 402c90 5840ac 684cc4 7858e0 8c68fc a088fc bca8fc
00186c 002484 0034a0 0048b8 0060d4 1878dc 3890e8 58a8f0 80c4fc bce0fc 104060 18506c 286078 347084 508ca0 74acc0
9cccdc ccf0fc ac3434 d43434 fc3434 fc6458 fc907c fcb8a0 fcd8c8 fcf4ec 481470 5c2c8c 7044a8 8c64c4 a888e0 ccb4fc
ccb4fc e8d0fc 3c0000 5c0000 800000 a00000 c40000 e00000 fc0000 fc5000 fc6c00 fc8800 fca400 fcc000 fcdc00 fcfc00
cc8808 e49004 fc9c00 fcb030 fcc464 fcd898 081858 0c2468 14347c 1c448c 285ca4 3878bc 4898d8 64ace0 5c9c34 6cb040
7cc84c 90e05c e0f4fc ccf0fc b4dcec 84bcd8 5898ac 301030 481848 602060 7c2c7c 983c98 b850b8 d468d4 e884e8 f8a8f8
fcc8fc ffe0ff fff4ff ffffff fffcf0 fcf4d8 f8ecc0 f4e0a8 ecd090 e4c078 dcb068 e0fcfc b8f0f8 88e0f0 58c8e8 30a8d8
1880b8 b4fcb4 78e878 40c850 209830 e8c8fc c8a0f0 a070d8 7848b8 ffc8c8 fc9090 fc5858 e82030 c00020 900018 fcfcfc
"""

PALETTE: list[tuple[int, int, int]] = [
    tuple(int(h[i : i + 2], 16) for i in (0, 2, 4))
    for h in TTD_HEX.split()
]
assert len(PALETTE) == 256, f"palette has {len(PALETTE)} colours"

PALETTE_IMAGE = Image.new("P", (1, 1))
PALETTE_IMAGE.putpalette(
    [v for c in PALETTE for v in c] + [0, 0, 0] * (768 - 3 * len(PALETTE))
)

BAYER4 = np.array(
    [[0, 8, 2, 10], [12, 4, 14, 6], [3, 11, 1, 9], [15, 7, 13, 5]],
    dtype=np.float32,
)

LUM = np.array([0.299, 0.587, 0.114], dtype=np.float32)

# Block textures that Minecraft tints with a biome / block colour.
# They are kept grayscale so the engine tint does the colouring.
TINTED_BLOCKS = {
    "acacia_leaves",
    "attached_melon_stem",
    "attached_pumpkin_stem",
    "bamboo_large_leaves",
    "bamboo_small_leaves",
    "bamboo_stage0",
    "birch_leaves",
    "bush",
    "cherry_leaves",
    "dark_oak_leaves",
    "fern",
    "grass_block_side_overlay",
    "grass_block_top",
    "jungle_leaves",
    "large_fern_bottom",
    "large_fern_top",
    "leaf_litter",
    "lily_pad",
    "mangrove_leaves",
    "melon_stem",
    "oak_leaves",
    "pale_oak_leaves",
    "pink_petals_stem",
    "powder_snow",
    "pumpkin_stem",
    "short_grass",
    "spruce_leaves",
    "stonecutter_saw",
    "sugar_cane",
    "tall_grass_bottom",
    "tall_grass_top",
    "vine",
    "water_flow",
    "water_overlay",
    "water_still",
    "wildflowers_stem",
    "redstone_dust_dot",
    "redstone_dust_line0",
    "redstone_dust_line1",
    "redstone_dust_overlay",
    "tripwire",
}

# Subset of TINTED_BLOCKS whose *vanilla* texture is grayscale and therefore
# must stay grayscale in the pack.  Some packs (Golden Days) pre-colour these
# textures; keeping that colour would make Minecraft tint them a second time.
# Cherry / azalea leaves, sugar cane, bamboo and lava are intentionally
# coloured and are NOT in this set.
GRAYSCALE_BLOCKS = {
    "acacia_leaves",
    "attached_melon_stem",
    "attached_pumpkin_stem",
    "birch_leaves",
    "bush",
    "dark_oak_leaves",
    "fern",
    "grass_block_side_overlay",
    "grass_block_top",
    "jungle_leaves",
    "large_fern_bottom",
    "large_fern_top",
    "leaf_litter",
    "lily_pad",
    "mangrove_leaves",
    "melon_stem",
    "oak_leaves",
    "pale_oak_leaves",
    "pink_petals_stem",
    "powder_snow",
    "pumpkin_stem",
    "redstone_dust_dot",
    "redstone_dust_line0",
    "redstone_dust_line1",
    "redstone_dust_overlay",
    "short_grass",
    "spruce_leaves",
    "stonecutter_saw",
    "tall_grass_bottom",
    "tall_grass_top",
    "tripwire",
    "vine",
    "water_flow",
    "water_overlay",
    "water_still",
    "wildflowers_stem",
}

# Overlay / effect textures that must keep their alpha and should not get a
# sticker outline (cracks, beams, portals, fire, etc.).
OVERLAY_BLOCKS = {
    "beacon_beam",
    "destroy_stage_0",
    "destroy_stage_1",
    "destroy_stage_2",
    "destroy_stage_3",
    "destroy_stage_4",
    "destroy_stage_5",
    "destroy_stage_6",
    "destroy_stage_7",
    "destroy_stage_8",
    "destroy_stage_9",
    "dragon_breath",
    "end_gateway",
    "end_portal",
    "fire_0",
    "fire_1",
    "mob_spawner",
    "nether_portal",
    "soul_fire_0",
    "soul_fire_1",
    "vignette",
    "water_overlay",
}

# Water textures are kept slightly translucent; the game's fluid renderer
# multiplies this with its own water alpha.
WATER_ALPHA = 210

# Colours that should stay recognisable regardless of the source pack.
FIXED_COLOURS = {
    "iron": (214, 214, 214),
    "gold": (252, 216, 40),
    "diamond": (90, 230, 230),
    "emerald": (40, 200, 80),
    "lapis": (40, 80, 190),
    "redstone": (200, 30, 30),
    "copper": (200, 110, 60),
    "netherite": (70, 60, 60),
    "quartz": (240, 236, 220),
    "amethyst": (160, 110, 220),
    "coal": (35, 35, 38),
    "snow": (248, 250, 252),
    "ice": (150, 210, 240),
    "water": (40, 90, 180),
    "lava": (240, 100, 20),
    "grass": (100, 160, 60),
    "dirt": (120, 84, 56),
    "sand": (214, 182, 120),
    "red_sand": (190, 110, 50),
    "stone": (120, 118, 112),
    "obsidian": (35, 24, 48),
    "end_stone": (220, 220, 160),
    "purpur": (160, 100, 160),
    "netherrack": (120, 40, 40),
    "soul_sand": (90, 70, 50),
    "crimson": (140, 30, 60),
    "warped": (30, 120, 110),
    "moss": (80, 130, 50),
    "calcite": (232, 228, 216),
    "basalt": (70, 68, 70),
    "deepslate": (72, 72, 76),
    "gravel": (128, 122, 116),
    "clay": (158, 164, 176),
    "terracotta": (170, 96, 68),
    "tuff": (110, 112, 96),
    "dripstone": (150, 118, 92),
    "sculk": (24, 58, 62),
    "glowstone": (226, 176, 84),
    "sea_lantern": (206, 232, 226),
    "prismarine": (72, 156, 144),
    "magma": (92, 36, 24),
    "shroomlight": (238, 150, 70),
    "soul_soil": (76, 60, 48),
    "nether_wart": (128, 24, 30),
    "warped_wart": (24, 104, 100),
    "honey": (238, 170, 44),
    "slime": (110, 190, 90),
    "bone": (226, 220, 196),
    "sponge": (200, 190, 70),
    "quartz_block": (236, 230, 218),
}

# ---------------------------------------------------------------------------
# Small colour / array helpers
# ---------------------------------------------------------------------------


def clamp8(v: float) -> int:
    return 0 if v < 0 else 255 if v > 255 else int(v)


def shade(c: tuple[int, int, int], k: float) -> tuple[int, int, int]:
    return (clamp8(c[0] * k), clamp8(c[1] * k), clamp8(c[2] * k))


def mix(a: tuple[int, int, int], b: tuple[int, int, int], t: float) -> tuple[int, int, int]:
    return (
        clamp8(a[0] * (1 - t) + b[0] * t),
        clamp8(a[1] * (1 - t) + b[1] * t),
        clamp8(a[2] * (1 - t) + b[2] * t),
    )


def avg_color(a: np.ndarray) -> tuple[int, int, int]:
    op = a[a[..., 3] > 32]
    if len(op) == 0:
        return (128, 128, 128)
    return tuple(int(v) for v in op[:, :3].mean(axis=0))


def mean_saturation(a: np.ndarray) -> float:
    op = a[a[..., 3] > 32]
    if len(op) == 0:
        return 0.0
    rgb = op[:, :3].astype(np.int16)
    return float((rgb.max(axis=1) - rgb.min(axis=1)).mean() / 255.0)


def mean_luminance(a: np.ndarray) -> float:
    op = a[a[..., 3] > 32]
    if len(op) == 0:
        return 0.5
    return float((op[:, :3].astype(np.float32) @ LUM).mean() / 255.0)


def rgb_to_hsv(c: tuple[int, int, int]) -> tuple[float, float, float]:
    r, g, b = (v / 255.0 for v in c)
    mx, mn = max(r, g, b), min(r, g, b)
    d = mx - mn
    if d == 0:
        h = 0.0
    elif mx == r:
        h = ((g - b) / d) % 6.0
    elif mx == g:
        h = (b - r) / d + 2.0
    else:
        h = (r - g) / d + 4.0
    return h / 6.0, 0.0 if mx == 0 else d / mx, mx


def hsv_to_rgb(h: float, s: float, v: float) -> tuple[int, int, int]:
    h = h % 1.0
    i = int(h * 6.0)
    f = h * 6.0 - i
    p = v * (1.0 - s)
    q = v * (1.0 - f * s)
    t = v * (1.0 - (1.0 - f) * s)
    r, g, b = [
        (v, t, p),
        (q, v, p),
        (p, v, t),
        (p, q, v),
        (t, p, v),
        (v, p, q),
    ][i % 6]
    return (clamp8(r * 255), clamp8(g * 255), clamp8(b * 255))


def tweak_colour(
    c: tuple[int, int, int],
    *,
    h: float | None = None,
    s: float | None = None,
    v: float | None = None,
    warm: float = 0.0,
) -> tuple[int, int, int]:
    hh, ss, vv = rgb_to_hsv(c)
    if h is not None:
        hh = h
    if s is not None:
        ss = s
    if v is not None:
        vv = v
    out = hsv_to_rgb(hh, ss, vv)
    if warm:
        out = (
            clamp8(out[0] + 10 * warm),
            clamp8(out[1] + 4 * warm),
            clamp8(out[2] - 8 * warm),
        )
    return out


# ---------------------------------------------------------------------------
# Noise
# ---------------------------------------------------------------------------


def hash2(x: int, y: int, seed: int) -> int:
    n = (x * 374761393 + y * 668265263 + seed * 2246822519) & 0xFFFFFFFF
    n = ((n ^ (n >> 13)) * 1274126177) & 0xFFFFFFFF
    n ^= n >> 16
    return n


def noise(x: int, y: int, seed: int) -> float:
    return (hash2(x, y, seed) & 0xFFFFFF) / 16777215.0


def noise2(x: int, y: int, seed: int) -> float:
    return (hash2(x, y, seed) & 0xFFFF) / 65535.0


def block_noise(x: int, y: int, size: int, seed: int) -> float:
    return noise(x // size, y // size, seed)


def seed_of(name: str) -> int:
    return int(hashlib.md5(name.encode("utf-8")).hexdigest()[:8], 16)


# ---------------------------------------------------------------------------
# Image helpers
# ---------------------------------------------------------------------------


def blank(w: int = 16, h: int = 16) -> np.ndarray:
    return np.zeros((h, w, 4), dtype=np.uint8)


def put(a: np.ndarray, x: int, y: int, c: tuple[int, int, int], alpha: int = 255) -> None:
    if 0 <= x < a.shape[1] and 0 <= y < a.shape[0]:
        a[y, x] = (c[0], c[1], c[2], alpha)


def quantize(a: np.ndarray, dither: int = 8) -> np.ndarray:
    """Map RGB to the fixed 256-colour palette, preserving alpha."""
    if a.size == 0:
        return a
    h, w = a.shape[:2]
    alpha = a[..., 3].copy()
    rgb = a[..., :3].astype(np.float32)
    if dither:
        tile = np.tile(BAYER4, (h // 4 + 1, w // 4 + 1))[:h, :w]
        rgb += (tile[..., None] - 7.5) * (dither / 7.5)
    rgb = np.clip(rgb, 0, 255).astype(np.uint8)
    im = Image.fromarray(rgb, "RGB").quantize(
        palette=PALETTE_IMAGE, dither=Image.Dither.NONE
    )
    out = np.asarray(im.convert("RGB")).astype(np.uint8)
    return np.dstack([out, alpha]).astype(np.uint8)


def _shift_mask(mask: np.ndarray, dy: int, dx: int) -> np.ndarray:
    out = np.zeros_like(mask)
    ys = slice(max(0, dy), mask.shape[0] + min(0, dy))
    xs = slice(max(0, dx), mask.shape[1] + min(0, dx))
    yd = slice(max(0, -dy), mask.shape[0] + min(0, -dy))
    xd = slice(max(0, -dx), mask.shape[1] + min(0, -dx))
    out[yd, xd] = mask[ys, xs]
    return out


def bevel(
    a: np.ndarray,
    strength: float = 1.0,
    *,
    grid: bool = True,
    tinted: bool = False,
) -> np.ndarray:
    """Inset isometric bevel: light top/left, shadow bottom/right."""
    h, w = a.shape[:2]
    if h < 3 or w < 3 or strength <= 0:
        return a
    if (a[..., 3] > 32).mean() < 0.80:
        return a
    out = a.copy()
    rgb = out[..., :3].astype(np.float32)
    k = strength
    rgb[0, :, :] *= 1.0 + 0.18 * k
    rgb[:, 0, :] *= 1.0 + 0.09 * k
    rgb[-1, :, :] *= 1.0 - 0.24 * k
    rgb[:, -1, :] *= 1.0 - 0.13 * k
    if h > 3 and w > 3:
        rgb[1, 1:-1, :] *= 1.0 + 0.07 * k
        rgb[1:-1, 1, :] *= 1.0 + 0.04 * k
        rgb[-2, 1:-1, :] *= 1.0 - 0.09 * k
        rgb[1:-1, -2, :] *= 1.0 - 0.06 * k
    if grid:
        rgb[0, :, :] *= 0.93
        rgb[-1, :, :] *= 0.93
        rgb[:, 0, :] *= 0.93
        rgb[:, -1, :] *= 0.93
    if tinted:
        # Keep tinted textures grayscale (the engine multiplies a biome colour).
        g = rgb @ LUM
        rgb = np.stack([g, g * 0.985, g * 0.95], axis=-1)
    out[..., :3] = np.clip(rgb, 0, 255).astype(np.uint8)
    return out


def outline_alpha(
    a: np.ndarray,
    dark: tuple[int, int, int] = (24, 16, 12),
    light: tuple[int, int, int] = (255, 244, 208),
    *,
    tinted: bool = False,
    strength: float = 1.0,
) -> np.ndarray:
    """Add a 1px dark sticker outline and a top-left highlight to a cutout."""
    if strength <= 0:
        return a
    h, w = a.shape[:2]
    mask = a[..., 3] > 32
    if not mask.any():
        return a
    out = a.copy()
    if tinted:
        g = int(sum(dark) / 3)
        lg = int(sum(light) / 3)
        dark = (g, g, g)
        light = (lg, lg, lg)

    # Outside ring.
    ring = np.zeros_like(mask)
    for dy, dx in ((-1, 0), (1, 0), (0, -1), (0, 1)):
        ring |= _shift_mask(mask, dy, dx) & ~mask
    out[ring] = (*dark, 255)

    # Inner highlight / shadow.
    up = _shift_mask(mask, -1, 0)
    left = _shift_mask(mask, 0, -1)
    down = _shift_mask(mask, 1, 0)
    right = _shift_mask(mask, 0, 1)
    edge_light = mask & (~up | ~left)
    edge_dark = mask & (~down | ~right)
    rgb = out[..., :3].astype(np.float32)
    lc = np.array(light, dtype=np.float32)
    rgb[edge_light] = rgb[edge_light] * (1 - 0.20 * strength) + lc * (0.20 * strength)
    rgb[edge_dark] *= 1.0 - 0.18 * strength
    out[..., :3] = np.clip(rgb, 0, 255).astype(np.uint8)
    return out


def source_style(
    a: np.ndarray,
    *,
    warm: float = 1.0,
    contrast: float = 1.10,
    saturation: float = 1.0,
    tinted: bool = False,
    dither: int = 6,
    outline: bool = False,
    outline_strength: float = 1.0,
    bevel_strength: float = 0.0,
    bevel_grid: bool = True,
    palette: bool = True,
) -> np.ndarray:
    """Restyle an existing texture with the Tycoon palette and shading."""
    f = a.astype(np.float32) / 255.0
    rgb = f[..., :3]
    alpha = f[..., 3]
    lum = rgb @ LUM
    if tinted:
        v = np.clip(0.5 + (lum - 0.5) * contrast, 0, 1)
        rgb = np.stack([v, v * 0.985, v * 0.95], axis=-1)
    else:
        gray = lum[..., None]
        rgb = gray + (rgb - gray) * saturation
        mx = rgb.max(axis=-1)
        mn = rgb.min(axis=-1)
        neutral = np.clip(1.0 - (mx - mn) * 2.6, 0, 1)[..., None]
        rgb = rgb + neutral * np.array([0.045, 0.018, -0.040]) * warm
        rgb = 0.5 + (rgb - 0.5) * contrast
    rgb = np.clip(rgb, 0, 1)
    out = np.dstack([rgb * 255, alpha * 255]).astype(np.uint8)
    if outline:
        out = outline_alpha(out, tinted=tinted, strength=outline_strength)
    if bevel_strength:
        out = bevel(out, bevel_strength, grid=bevel_grid, tinted=tinted)
    if palette:
        return quantize(out, dither=dither)
    return out


# ---------------------------------------------------------------------------
# Procedural block patterns
# ---------------------------------------------------------------------------


def gen_grass_top(seed: int, tinted: bool = True) -> np.ndarray:
    a = blank()
    clump = np.array(
        [[noise(x, y, seed + 31) for x in range(8)] for y in range(8)],
        dtype=np.float32,
    )
    for y in range(16):
        for x in range(16):
            n = noise(x, y, seed)
            c = clump[y // 2, x // 2]
            l = 0.78 + 0.14 * n + 0.12 * c
            if n > 0.93:
                l -= 0.10
            if c > 0.82:
                l += 0.035
            if x == 0 or y == 0:
                l *= 0.91
            if x == 15 or y == 15:
                l *= 0.85
            v = clamp8(l * 255)
            if tinted:
                a[y, x] = (v, clamp8(v * 0.99), clamp8(v * 0.94), 255)
            else:
                a[y, x] = (clamp8(v * 0.52), clamp8(v * 0.84), clamp8(v * 0.34), 255)
    return a


def gen_grass_side(dirt: tuple[int, int, int], seed: int) -> np.ndarray:
    a = gen_dirt(dirt, seed)
    for x in range(16):
        n = noise(x, 0, seed + 11)
        top = 3 + (1 if n > 0.50 else 0)
        if x in (0, 15):
            top += 1
        for y in range(top):
            l = 0.78 + 0.26 * noise(x, y, seed + 13)
            c = shade((96, 154, 52), l)
            a[y, x] = (*c, 255)
        if noise(x, 1, seed + 17) > 0.55:
            y = top
            c = shade((96, 154, 52), 0.70 + 0.20 * noise(x, y, seed + 19))
            a[y, x] = (*c, 255)
    return a


def gen_grass_overlay(seed: int) -> np.ndarray:
    a = blank()
    for x in range(16):
        n = noise(x, 0, seed + 23)
        top = 3 + (1 if n > 0.50 else 0)
        if x in (0, 15):
            top += 1
        for y in range(top):
            l = 0.78 + 0.26 * noise(x, y, seed + 29)
            v = clamp8(l * 255)
            a[y, x] = (v, clamp8(v * 0.99), clamp8(v * 0.94), 255)
        if noise(x, 1, seed + 31) > 0.55:
            y = top
            v = clamp8((0.70 + 0.20 * noise(x, y, seed + 37)) * 255)
            a[y, x] = (v, clamp8(v * 0.99), clamp8(v * 0.94), 255)
    return a


def gen_dirt(base: tuple[int, int, int], seed: int) -> np.ndarray:
    a = blank()
    for y in range(16):
        for x in range(16):
            n = noise(x, y, seed)
            n2 = block_noise(x, y, 2, seed + 3)
            l = 0.80 + 0.30 * n + 0.10 * n2
            c = shade(base, l)
            if n > 0.88:
                c = shade(base, 0.52)
            elif n < 0.08:
                c = shade(base, 1.24)
            if x == 0 or y == 0:
                c = shade(c, 0.91)
            if x == 15 or y == 15:
                c = shade(c, 0.83)
            a[y, x] = (*c, 255)
    return a


def gen_path(top: tuple[int, int, int], seed: int) -> np.ndarray:
    a = gen_dirt(shade(top, 0.75), seed)
    for y in range(2, 14):
        for x in range(2, 14):
            n = noise(x, y, seed + 41)
            l = 0.88 + 0.22 * n
            c = shade(top, l)
            if (x + y) % 7 == 0:
                c = shade(c, 0.85)
            a[y, x] = (*c, 255)
    return a


def gen_stone(base: tuple[int, int, int], seed: int) -> np.ndarray:
    a = blank()
    patch = np.array(
        [[noise(x, y, seed + 43) for x in range(4)] for y in range(4)],
        dtype=np.float32,
    )
    for y in range(16):
        for x in range(16):
            n = noise(x, y, seed)
            p = patch[(y // 4) % 4, (x // 4) % 4]
            l = 0.78 + 0.24 * n + 0.10 * p
            c = shade(base, l)
            if (x * 3 + y * 5 + seed) % 29 == 0:
                c = shade(c, 0.62)
            if x == 0 or y == 0:
                c = shade(c, 0.93)
            if x == 15 or y == 15:
                c = shade(c, 0.84)
            a[y, x] = (*c, 255)
    return a


def gen_cobble(base: tuple[int, int, int], seed: int, *, mossy: bool = False) -> np.ndarray:
    a = blank()
    pts: list[tuple[int, int]] = []
    for gy in range(4):
        for gx in range(4):
            jx = noise(gx, gy, seed + 1)
            jy = noise(gx, gy, seed + 2)
            pts.append(
                (
                    (gx * 4 + 2 + int((jx - 0.5) * 3)) % 16,
                    (gy * 4 + 2 + int((jy - 0.5) * 3)) % 16,
                )
            )
    for y in range(16):
        for x in range(16):
            ds = sorted(((x - px) ** 2 + (y - py) ** 2, i) for i, (px, py) in enumerate(pts))
            d1, i1 = ds[0]
            d2, _ = ds[1]
            edge = math.sqrt(d2) - math.sqrt(d1)
            n = noise(x, y, seed + 9)
            if edge < 0.95:
                c = shade(base, 0.38 + 0.10 * n)
            else:
                c = shade(base, 0.86 + 0.22 * n + 0.03 * min(3.0, math.sqrt(d1)))
                px, py = pts[i1]
                if (x - px) + (y - py) < -1:
                    c = shade(c, 1.14)
                elif (x - px) + (y - py) > 1:
                    c = shade(c, 0.82)
            if mossy and noise(x, y, seed + 101) > 0.72:
                c = mix(c, (78, 126, 46), 0.55)
            if x == 0 or y == 0:
                c = shade(c, 0.92)
            if x == 15 or y == 15:
                c = shade(c, 0.82)
            a[y, x] = (*c, 255)
    return a


def gen_planks(base: tuple[int, int, int], seed: int) -> np.ndarray:
    a = blank()
    for y in range(16):
        board = y // 4
        for x in range(16):
            n = noise(x, y, seed + board * 7)
            c = shade(base, 0.84 + 0.24 * n)
            if y % 4 == 3:
                c = shade(base, 0.43)
            elif y % 4 == 0:
                c = shade(c, 1.14)
            elif y % 4 == 2:
                c = shade(c, 0.87)
            joint = (board * 5 + 3) % 16
            if x == joint or (x == (joint + 8) % 16 and board % 2 == 0):
                c = shade(base, 0.52)
            if (x * 5 + y * 3 + board * 11 + seed) % 17 == 0:
                c = shade(c, 0.78)
            if x in (2, 13) and y % 4 == 1 and noise(x, y, seed + 5) > 0.65:
                c = shade(base, 0.48)  # nail
            if x == 0 or y == 0:
                c = shade(c, 0.91)
            if x == 15 or y == 15:
                c = shade(c, 0.80)
            a[y, x] = (*c, 255)
    return a


def gen_log(base: tuple[int, int, int], seed: int) -> np.ndarray:
    a = blank()
    for y in range(16):
        for x in range(16):
            n = noise(x, y, seed)
            stripe = x % 4
            if stripe == 0:
                c = shade(base, 0.52 + 0.10 * n)
            elif stripe == 1:
                c = shade(base, 1.16 + 0.10 * n)
            else:
                c = shade(base, 0.84 + 0.22 * n)
            if noise(x // 3, y // 3, seed + 5) > 0.86:
                c = shade(c, 0.68)
            if x == 0 or y == 0:
                c = shade(c, 0.91)
            if x == 15 or y == 15:
                c = shade(c, 0.80)
            a[y, x] = (*c, 255)
    return a


def gen_log_top(base: tuple[int, int, int], seed: int) -> np.ndarray:
    a = blank()
    for y in range(16):
        for x in range(16):
            d = math.hypot(x - 7.5, y - 7.5)
            ring = int(d) % 4
            n = noise(x, y, seed)
            if d > 7.6:
                c = shade(base, 0.52)
            elif ring == 0:
                c = shade(base, 0.68 + 0.10 * n)
            elif ring == 1:
                c = shade(base, 1.14 + 0.10 * n)
            else:
                c = shade(base, 0.88 + 0.16 * n)
            a[y, x] = (*c, 255)
    return a


def gen_bricks(base: tuple[int, int, int], seed: int) -> np.ndarray:
    a = blank()
    for y in range(16):
        row = y // 4
        off = (row % 2) * 4
        for x in range(16):
            n = noise(x, y, seed + row * 5)
            brick_id = ((x + off) // 8, row)
            bh = noise(brick_id[0], brick_id[1], seed + 61)
            if y % 4 == 3 or (x + off) % 8 == 7:
                c = shade(base, 0.42)
            else:
                c = shade(base, 0.78 + 0.22 * n + 0.10 * bh)
                if y % 4 == 0:
                    c = shade(c, 1.12)
                elif y % 4 == 2:
                    c = shade(c, 0.84)
                if (x + off) % 8 == 0:
                    c = shade(c, 1.10)
            if x == 0 or y == 0:
                c = shade(c, 0.91)
            if x == 15 or y == 15:
                c = shade(c, 0.80)
            a[y, x] = (*c, 255)
    return a


def gen_sand(base: tuple[int, int, int], seed: int) -> np.ndarray:
    a = blank()
    for y in range(16):
        for x in range(16):
            n = noise(x, y, seed)
            n2 = block_noise(x, y, 2, seed + 7)
            l = 0.84 + 0.24 * n + 0.06 * n2
            c = shade(base, l)
            if n > 0.90:
                c = shade(c, 0.78)
            if n < 0.06:
                c = shade(c, 1.16)
            if y % 5 == 0:
                c = shade(c, 1.05)
            if y % 5 == 3:
                c = shade(c, 0.95)
            if x == 0 or y == 0:
                c = shade(c, 0.94)
            if x == 15 or y == 15:
                c = shade(c, 0.85)
            a[y, x] = (*c, 255)
    return a


def gen_sandstone(base: tuple[int, int, int], seed: int) -> np.ndarray:
    a = blank()
    for y in range(16):
        band = y // 4
        for x in range(16):
            n = noise(x, y, seed + band * 3)
            l = 0.86 + 0.20 * n
            if y % 4 == 0:
                l *= 1.10
            elif y % 4 == 3:
                l *= 0.82
            c = shade(base, l)
            if (x + y * 3) % 11 == 0:
                c = shade(c, 0.82)
            if x == 0 or y == 0:
                c = shade(c, 0.93)
            if x == 15 or y == 15:
                c = shade(c, 0.84)
            a[y, x] = (*c, 255)
    return a


def gen_ore(stone: tuple[int, int, int], mineral: tuple[int, int, int], seed: int) -> np.ndarray:
    a = gen_stone(stone, seed)
    pts = [(3, 3), (11, 4), (5, 11), (12, 12), (8, 7)]
    for bi, (cx, cy) in enumerate(pts):
        if noise(cx, cy, seed + 3) < 0.15:
            continue
        radius = 2 if bi == 4 or noise(cx, cy, seed + 5) > 0.65 else 1
        for dy in range(-radius, radius + 1):
            for dx in range(-radius, radius + 1):
                d = abs(dx) + abs(dy)
                if d > radius:
                    continue
                if d == radius and noise(cx + dx, cy + dy, seed + 7) < 0.38:
                    continue
                x, y = cx + dx, cy + dy
                if not (0 <= x < 16 and 0 <= y < 16):
                    continue
                l = 1.0 + 0.22 * noise(x, y, seed + 11)
                if dx + dy < -1:
                    l *= 1.28
                elif dx + dy > 1:
                    l *= 0.72
                a[y, x] = (*shade(mineral, l), 255)
    return a


def gen_metal(base: tuple[int, int, int], seed: int, *, gem: bool = False) -> np.ndarray:
    a = blank()
    for y in range(16):
        for x in range(16):
            n = noise(x, y, seed)
            if gem:
                d = (x + y) % 8
                if d < 2:
                    c = shade(base, 1.36)
                elif d < 4:
                    c = shade(base, 1.10)
                elif d < 6:
                    c = shade(base, 0.84)
                else:
                    c = shade(base, 0.62)
                if x + y > 22:
                    c = shade(c, 0.76)
            else:
                c = shade(base, 0.86 + 0.22 * n)
                if (x + y) % 12 == 0:
                    c = shade(c, 1.18)
                if (x - y) % 12 == 0:
                    c = shade(c, 0.80)
                if x in (2, 13) and y in (2, 13):
                    c = shade(base, 1.32)
            if x == 0 or y == 0:
                c = shade(c, 1.08)
            if x == 15 or y == 15:
                c = shade(c, 0.68)
            a[y, x] = (*c, 255)
    return a


def gen_wool(base: tuple[int, int, int], seed: int) -> np.ndarray:
    h, s, v = rgb_to_hsv(base)
    if s > 0.04:
        base = hsv_to_rgb(h, min(0.95, s * 1.22 + 0.06), min(1.0, v * 1.06))
    a = blank()
    for y in range(16):
        for x in range(16):
            n = noise(x, y, seed)
            l = 0.86 + 0.22 * n
            if (x // 2 + y // 2) % 2 == 0:
                l *= 1.05
            else:
                l *= 0.95
            c = shade(base, l)
            if noise(x, y, seed + 7) > 0.90:
                c = shade(c, 1.14)
            elif noise(x, y, seed + 9) < 0.08:
                c = shade(c, 0.82)
            if x == 0 or y == 0:
                c = shade(c, 1.06)
            if x == 15 or y == 15:
                c = shade(c, 0.84)
            a[y, x] = (*c, 255)
    return a


def gen_flat(base: tuple[int, int, int], seed: int) -> np.ndarray:
    a = blank()
    for y in range(16):
        for x in range(16):
            n = noise(x, y, seed)
            c = shade(base, 0.92 + 0.14 * n)
            if x == 0 or y == 0:
                c = shade(c, 1.05)
            if x == 15 or y == 15:
                c = shade(c, 0.86)
            a[y, x] = (*c, 255)
    return a


def gen_concrete(base: tuple[int, int, int], seed: int) -> np.ndarray:
    """Smooth dyed concrete with only a whisper of grain."""
    a = blank()
    for y in range(16):
        for x in range(16):
            n = noise(x, y, seed)
            c = shade(base, 0.975 + 0.045 * n)
            if x == 0 or y == 0:
                c = shade(c, 1.03)
            if x == 15 or y == 15:
                c = shade(c, 0.90)
            a[y, x] = (*c, 255)
    return a


def gen_gravel(base: tuple[int, int, int], seed: int) -> np.ndarray:
    a = blank()
    pts: list[tuple[int, int]] = []
    for gy in range(5):
        for gx in range(5):
            jx = noise(gx, gy, seed + 1)
            jy = noise(gx, gy, seed + 2)
            pts.append(
                (
                    (gx * 3 + 1 + int((jx - 0.5) * 2)) % 16,
                    (gy * 3 + 1 + int((jy - 0.5) * 2)) % 16,
                )
            )
    for y in range(16):
        for x in range(16):
            ds = sorted(((x - px) ** 2 + (y - py) ** 2, i) for i, (px, py) in enumerate(pts))
            d1, i1 = ds[0]
            d2, _ = ds[1]
            edge = math.sqrt(d2) - math.sqrt(d1)
            n = noise(x, y, seed + 7)
            if edge < 0.85:
                c = shade(base, 0.42 + 0.12 * n)
            else:
                c = shade(base, 0.78 + 0.28 * n)
                px, py = pts[i1]
                if y <= py and x <= px:
                    c = shade(c, 1.12)
                if y >= py and x >= px:
                    c = shade(c, 0.82)
            if x == 0 or y == 0:
                c = shade(c, 0.92)
            if x == 15 or y == 15:
                c = shade(c, 0.82)
            a[y, x] = (*c, 255)
    return a


def gen_snow(base: tuple[int, int, int], seed: int) -> np.ndarray:
    a = blank()
    for y in range(16):
        for x in range(16):
            n = noise(x, y, seed)
            n2 = block_noise(x, y, 2, seed + 3)
            l = 0.95 + 0.05 * n + 0.025 * n2
            c = shade(base, l)
            if n < 0.05:
                c = (196, 214, 232)
            elif n > 0.96:
                c = (255, 255, 255)
            if x == 0 or y == 0:
                c = shade(c, 0.96)
            if x == 15 or y == 15:
                c = shade(c, 0.90)
            a[y, x] = (*c, 255)
    return a


def gen_ice(base: tuple[int, int, int], seed: int) -> np.ndarray:
    a = blank()
    for y in range(16):
        for x in range(16):
            n = noise(x, y, seed)
            c = shade(base, 0.88 + 0.18 * n)
            if (x * 3 + y * 5 + seed) % 19 == 0:
                c = shade(c, 0.68)
            if (x * 5 - y * 2 + seed) % 23 == 0:
                c = shade(c, 1.28)
            if x == 0 or y == 0:
                c = shade(c, 0.92)
            if x == 15 or y == 15:
                c = shade(c, 0.84)
            a[y, x] = (*c, 255)
    return a


def gen_magma(base: tuple[int, int, int], seed: int, frame: int = 0) -> np.ndarray:
    a = blank()
    phase = frame * 0.55
    for y in range(16):
        for x in range(16):
            n = noise(x // 2, y // 2, seed + frame * 3)
            n2 = noise(x, y, seed + 5 + frame * 2)
            c = shade(base, 0.72 + 0.28 * n)
            # Crack channels drift across frames so the crust looks molten.
            crack = (
                (x * 3 + y * 5 + seed + int(round(2.0 * math.sin(phase + y * 0.4)))) % 13 == 0
                or (x * 5 - y * 3 + seed + int(round(2.0 * math.cos(phase + x * 0.3)))) % 17 == 0
            )
            if crack or n > 0.88:
                glow = 0.5 + 0.5 * math.sin(phase + (x + y) * 0.35)
                c = (252, clamp8(110 + 110 * n2 + 25 * glow), 24)
                if n2 > 0.7 or glow > 0.92:
                    c = (252, 220, 60)
            elif n < 0.10:
                c = (40, 16, 12)
            if x == 0 or y == 0:
                c = shade(c, 0.90)
            if x == 15 or y == 15:
                c = shade(c, 0.72)
            a[y, x] = (*c, 255)
    return a


def gen_glowstone(base: tuple[int, int, int], seed: int) -> np.ndarray:
    a = blank()
    for y in range(16):
        for x in range(16):
            cell = ((x // 4) * 4 + (y // 4)) % 5
            n = noise(x, y, seed)
            l = 0.82 + 0.24 * n + 0.06 * cell
            if x % 4 == 3 or y % 4 == 3:
                l *= 0.72
            if x % 4 == 0 or y % 4 == 0:
                l *= 1.10
            c = shade(base, l)
            if n > 0.93:
                c = (255, 252, 200)
            if x == 0 or y == 0:
                c = shade(c, 0.92)
            if x == 15 or y == 15:
                c = shade(c, 0.80)
            a[y, x] = (*c, 255)
    return a


def gen_sea_lantern(base: tuple[int, int, int], seed: int) -> np.ndarray:
    a = blank()
    for y in range(16):
        for x in range(16):
            cell_x, cell_y = x // 4, y // 4
            n = noise(cell_x, cell_y, seed)
            c = shade(base, 0.86 + 0.18 * n)
            if x % 4 == 0 or y % 4 == 0:
                c = shade(base, 0.62)
            elif x % 4 == 2 and y % 4 == 2:
                c = shade(base, 1.18)
            elif x % 4 == 1 and y % 4 == 1:
                c = shade(base, 1.08)
            if x == 0 or y == 0:
                c = shade(c, 0.92)
            if x == 15 or y == 15:
                c = shade(c, 0.82)
            a[y, x] = (*c, 255)
    return a


def gen_lamp(base: tuple[int, int, int], seed: int, *, on: bool = False) -> np.ndarray:
    """Redstone lamp: a 2x2 grid of warm glass panels in a dark frame."""
    a = blank()
    grout = (56, 32, 24)
    frame = (104, 58, 40)
    hot = (252, 202, 92) if on else (126, 62, 42)
    warm = (234, 154, 58) if on else (94, 48, 34)
    for y in range(16):
        for x in range(16):
            n = noise(x, y, seed)
            px, py = x % 8, y % 8
            c = shade(grout, 0.90 + 0.10 * n)
            if 1 <= px <= 6 and 1 <= py <= 6:
                if px in (1, 6) or py in (1, 6):
                    c = shade(frame, 0.92 + 0.08 * n)
                elif px in (2, 5) or py in (2, 5):
                    c = shade(warm, 0.94 + 0.10 * n)
                else:
                    c = shade(hot, 0.96 + 0.08 * n)
                    if on and (px + py) % 3 == 0:
                        c = shade(c, 1.12)
                if px == 1 or py == 1:
                    c = shade(c, 1.10)
                elif px == 6 or py == 6:
                    c = shade(c, 0.84)
            a[y, x] = (*c, 255)
    return a


def gen_hay(base: tuple[int, int, int], seed: int, *, top: bool = False) -> np.ndarray:
    a = blank()
    for y in range(16):
        for x in range(16):
            n = noise(x, y, seed)
            if top:
                d = min(x, y, 15 - x, 15 - y)
                l = 0.74 + 0.24 * n
                if d % 3 == 0:
                    l *= 0.82
                elif d % 3 == 1:
                    l *= 1.10
                c = shade(base, l)
            else:
                l = 0.78 + 0.26 * n
                if x % 3 == 0:
                    l *= 0.84
                elif x % 3 == 1:
                    l *= 1.10
                c = shade(base, l)
                if y in (1, 2, 13, 14):
                    c = shade(base, 0.58 + 0.10 * n)
                elif y in (0, 15):
                    c = shade(c, 0.84)
            a[y, x] = (*c, 255)
    return a


def gen_pumpkin(base: tuple[int, int, int], seed: int, *, top: bool = False) -> np.ndarray:
    a = blank()
    for y in range(16):
        for x in range(16):
            n = noise(x, y, seed)
            if top:
                d = math.hypot(x - 7.5, y - 7.5)
                if d < 2.2:
                    c = shade((92, 104, 40), 0.82 + 0.18 * n)
                else:
                    l = 0.76 + 0.22 * n
                    if int(d) % 3 == 0:
                        l *= 0.80
                    elif int(d) % 3 == 1:
                        l *= 1.10
                    c = shade(base, l)
            else:
                rib = x % 4
                l = 0.78 + 0.18 * n
                if rib == 0:
                    l *= 0.66
                elif rib == 1:
                    l *= 1.12
                elif rib == 2:
                    l *= 0.92
                c = shade(base, l)
                if y in (0, 15):
                    c = shade(c, 0.84)
            a[y, x] = (*c, 255)
    return a


def gen_melon(base: tuple[int, int, int], seed: int, *, top: bool = False) -> np.ndarray:
    a = blank()
    for y in range(16):
        for x in range(16):
            n = noise(x, y, seed)
            if top:
                d = math.hypot(x - 7.5, y - 7.5)
                if d < 1.8:
                    c = shade((96, 84, 48), 0.84 + 0.16 * n)
                else:
                    l = 0.74 + 0.22 * n
                    if int(d) % 4 == 0:
                        l *= 0.82
                    elif int(d) % 4 == 1:
                        l *= 1.10
                    c = shade(base, l)
            else:
                stripe = (x // 3) % 2
                l = 0.74 + 0.22 * n
                if stripe:
                    l *= 0.80
                else:
                    l *= 1.08
                if n > 0.88:
                    l *= 1.18
                c = shade(base, l)
                if y in (0, 15):
                    c = shade(c, 0.86)
            a[y, x] = (*c, 255)
    return a


def gen_basalt(base: tuple[int, int, int], seed: int, *, top: bool = False) -> np.ndarray:
    a = blank()
    for y in range(16):
        for x in range(16):
            n = noise(x, y, seed)
            if top:
                d = math.hypot(x - 7.5, y - 7.5)
                l = 0.82 + 0.16 * n
                if int(d) % 3 == 0:
                    l *= 0.74
                elif int(d) % 3 == 1:
                    l *= 1.10
            else:
                stripe = x % 3
                l = 0.76 + 0.20 * n
                if stripe == 0:
                    l *= 0.62
                elif stripe == 1:
                    l *= 1.14
                if noise(x // 2, y // 5, seed + 3) > 0.86:
                    l *= 0.78
            c = shade(base, l)
            if x == 0 or y == 0:
                c = shade(c, 0.90)
            if x == 15 or y == 15:
                c = shade(c, 0.80)
            a[y, x] = (*c, 255)
    return a


def gen_deepslate(base: tuple[int, int, int], seed: int) -> np.ndarray:
    a = blank()
    for y in range(16):
        for x in range(16):
            n = noise(x, y, seed)
            n2 = block_noise(x, y, 2, seed + 3)
            l = 0.82 + 0.18 * n + 0.06 * n2
            if x % 5 == 0:
                l *= 0.90
            if (x * 3 + y * 7 + seed) % 31 == 0:
                l *= 0.72
            c = shade(base, l)
            if x == 0 or y == 0:
                c = shade(c, 0.94)
            if x == 15 or y == 15:
                c = shade(c, 0.86)
            a[y, x] = (*c, 255)
    return a


def gen_farmland(base: tuple[int, int, int], seed: int, *, moist: bool = False) -> np.ndarray:
    a = gen_dirt(base, seed)
    furrow = shade(base, 0.62 if moist else 0.72)
    crest = shade(base, 1.12 if not moist else 1.02)
    for y in range(16):
        for x in range(16):
            if y % 4 == 3:
                a[y, x] = (*furrow, 255)
            elif y % 4 == 0:
                a[y, x] = (*crest, 255)
            elif moist and noise(x, y, seed + 9) > 0.70:
                a[y, x] = (*shade(base, 0.82), 255)
    return a


def gen_path_side(base: tuple[int, int, int], top: tuple[int, int, int], seed: int) -> np.ndarray:
    a = gen_dirt(base, seed)
    for x in range(16):
        depth = 3 + (1 if noise(x, 0, seed + 11) > 0.5 else 0)
        if x in (0, 15):
            depth += 1
        for y in range(depth):
            c = shade(top, 0.84 + 0.22 * noise(x, y, seed + 13))
            a[y, x] = (*c, 255)
        if noise(x, 1, seed + 17) > 0.55:
            a[depth, x] = (*shade(top, 0.70), 255)
    return a


def gen_podzol(base: tuple[int, int, int], seed: int, *, top: bool = False) -> np.ndarray:
    if top:
        a = gen_dirt(base, seed)
        for y in range(16):
            for x in range(16):
                n = noise(x, y, seed + 21)
                if n > 0.86:
                    a[y, x] = (*shade((148, 88, 40), 0.92 + 0.16 * n), 255)
                elif n > 0.78:
                    a[y, x] = (*shade((124, 76, 36), 0.94 + 0.12 * n), 255)
                elif n < 0.10:
                    a[y, x] = (*shade((172, 132, 76), 0.90 + 0.12 * n), 255)
                elif n < 0.18:
                    a[y, x] = (*shade(base, 0.62), 255)
        return a
    a = gen_dirt(FIXED_COLOURS["dirt"], seed)
    for x in range(16):
        depth = 3 + (1 if noise(x, 0, seed + 11) > 0.5 else 0)
        for y in range(depth):
            c = shade(base, 0.78 + 0.28 * noise(x, y, seed + 13))
            a[y, x] = (*c, 255)
        if noise(x, 1, seed + 17) > 0.6:
            a[depth, x] = (*shade(base, 0.66), 255)
    return a


def gen_mycelium(base: tuple[int, int, int], seed: int, *, top: bool = False) -> np.ndarray:
    if top:
        a = gen_dirt(base, seed)
        for y in range(16):
            for x in range(16):
                n = noise(x, y, seed + 23)
                if n > 0.78:
                    a[y, x] = (*shade(base, 1.24), 255)
                elif n < 0.14:
                    a[y, x] = (*shade(base, 0.60), 255)
                elif (x + y) % 7 == 0:
                    a[y, x] = (*shade((152, 126, 152), 1.0), 255)
        return a
    a = gen_dirt(FIXED_COLOURS["dirt"], seed)
    for x in range(16):
        depth = 3 + (1 if noise(x, 0, seed + 11) > 0.5 else 0)
        for y in range(depth):
            c = shade(base, 0.80 + 0.24 * noise(x, y, seed + 13))
            a[y, x] = (*c, 255)
        if noise(x, 1, seed + 17) > 0.6:
            a[depth, x] = (*shade(base, 0.68), 255)
    return a


def gen_nylium(base: tuple[int, int, int], seed: int, *, top: bool = False) -> np.ndarray:
    if top:
        a = gen_dirt(base, seed)
        for y in range(16):
            for x in range(16):
                n = noise(x, y, seed + 27)
                if n > 0.80:
                    a[y, x] = (*shade(base, 1.28), 255)
                elif n < 0.12:
                    a[y, x] = (*shade(base, 0.58), 255)
        return a
    a = gen_dirt(FIXED_COLOURS["netherrack"], seed)
    for x in range(16):
        depth = 3 + (1 if noise(x, 0, seed + 11) > 0.5 else 0)
        for y in range(depth):
            c = shade(base, 0.80 + 0.26 * noise(x, y, seed + 13))
            a[y, x] = (*c, 255)
        if noise(x, 1, seed + 17) > 0.6:
            a[depth, x] = (*shade(base, 0.66), 255)
    return a


def gen_soul(base: tuple[int, int, int], seed: int) -> np.ndarray:
    a = blank()
    for y in range(16):
        for x in range(16):
            n = noise(x, y, seed)
            n2 = block_noise(x, y, 2, seed + 5)
            l = 0.80 + 0.24 * n + 0.08 * n2
            c = shade(base, l)
            if (x * 3 + y * 5 + seed) % 17 == 0:
                c = shade(c, 0.58)
            if n > 0.92:
                c = shade(c, 1.18)
            if x == 0 or y == 0:
                c = shade(c, 0.92)
            if x == 15 or y == 15:
                c = shade(c, 0.82)
            a[y, x] = (*c, 255)
    return a


def gen_moss(base: tuple[int, int, int], seed: int) -> np.ndarray:
    a = blank()
    for y in range(16):
        for x in range(16):
            n = noise(x, y, seed)
            n2 = block_noise(x, y, 2, seed + 3)
            l = 0.72 + 0.34 * n + 0.10 * n2
            if n < 0.18:
                l *= 0.62
            c = shade(base, l)
            if n > 0.92:
                c = shade(c, 1.22)
            if x == 0 or y == 0:
                c = shade(c, 0.92)
            if x == 15 or y == 15:
                c = shade(c, 0.82)
            a[y, x] = (*c, 255)
    return a


def gen_wart(base: tuple[int, int, int], seed: int) -> np.ndarray:
    a = blank()
    for y in range(16):
        for x in range(16):
            n = noise(x // 2, y // 2, seed)
            l = 0.78 + 0.26 * n
            c = shade(base, l)
            if (x // 2 + y // 2) % 3 == 0:
                c = shade(c, 0.72)
            if noise(x, y, seed + 7) > 0.90:
                c = shade(c, 1.20)
            if x == 0 or y == 0:
                c = shade(c, 0.92)
            if x == 15 or y == 15:
                c = shade(c, 0.82)
            a[y, x] = (*c, 255)
    return a


def gen_bone(base: tuple[int, int, int], seed: int) -> np.ndarray:
    a = blank()
    for y in range(16):
        for x in range(16):
            n = noise(x, y, seed)
            c = shade(base, 0.90 + 0.14 * n)
            if y % 8 == 7 or (y % 8 == 0 and x % 8 == 0):
                c = shade(base, 0.62)
            if x % 8 == 4 and y % 8 in (2, 3, 4, 5):
                c = shade(base, 0.72)
            if x == 0 or y == 0:
                c = shade(c, 1.04)
            if x == 15 or y == 15:
                c = shade(c, 0.86)
            a[y, x] = (*c, 255)
    return a


def gen_sponge(base: tuple[int, int, int], seed: int) -> np.ndarray:
    a = blank()
    for y in range(16):
        for x in range(16):
            n = noise(x, y, seed)
            c = shade(base, 0.82 + 0.24 * n)
            if (x * 3 + y * 5 + seed) % 11 == 0 or n < 0.08:
                c = shade(base, 0.52)
            elif n > 0.92:
                c = shade(base, 1.20)
            if x == 0 or y == 0:
                c = shade(c, 0.94)
            if x == 15 or y == 15:
                c = shade(c, 0.82)
            a[y, x] = (*c, 255)
    return a


def gen_honeycomb(base: tuple[int, int, int], seed: int) -> np.ndarray:
    a = blank()
    for y in range(16):
        for x in range(16):
            n = noise(x // 2, y // 2, seed)
            c = shade(base, 0.86 + 0.16 * n)
            # Offset honeycomb cells.
            cx = (x + (2 if (y // 4) % 2 else 0)) % 4
            cy = y % 4
            if cx == 0 or cy == 0:
                c = shade(base, 0.58)
            elif cx == 1 and cy == 1:
                c = shade(base, 1.22)
            if x == 0 or y == 0:
                c = shade(c, 0.94)
            if x == 15 or y == 15:
                c = shade(c, 0.82)
            a[y, x] = (*c, 255)
    return a


def gen_slime(base: tuple[int, int, int], seed: int) -> np.ndarray:
    a = blank()
    for y in range(16):
        for x in range(16):
            n = noise(x, y, seed)
            c = shade(base, 0.84 + 0.22 * n)
            if x in (0, 15) or y in (0, 15):
                a[y, x] = (*shade(c, 1.05), 255)
            else:
                if (x + y) % 7 == 0:
                    c = shade(c, 1.12)
                a[y, x] = (*c, 210)
    return a


def gen_froglight(base: tuple[int, int, int], seed: int) -> np.ndarray:
    a = blank()
    for y in range(16):
        for x in range(16):
            n = noise(x // 2, y // 2, seed)
            c = shade(base, 0.84 + 0.22 * n)
            if (x // 2 + y // 2) % 4 == 0:
                c = shade(c, 1.16)
            elif (x // 2 + y // 2) % 4 == 2:
                c = shade(c, 0.88)
            if x == 0 or y == 0:
                c = shade(c, 1.04)
            if x == 15 or y == 15:
                c = shade(c, 0.86)
            a[y, x] = (*c, 255)
    return a


def gen_quartz(base: tuple[int, int, int], seed: int) -> np.ndarray:
    a = blank()
    for y in range(16):
        for x in range(16):
            n = noise(x, y, seed)
            c = shade(base, 0.94 + 0.08 * n)
            if y % 8 == 7:
                c = shade(base, 0.78)
            elif x % 8 == 7:
                c = shade(base, 0.86)
            if x == 0 or y == 0:
                c = shade(c, 1.02)
            if x == 15 or y == 15:
                c = shade(c, 0.90)
            a[y, x] = (*c, 255)
    return a


def gen_terracotta(base: tuple[int, int, int], seed: int) -> np.ndarray:
    a = blank()
    for y in range(16):
        for x in range(16):
            n = noise(x, y, seed)
            l = 0.86 + 0.20 * n
            if y % 4 == 0:
                l *= 1.06
            elif y % 4 == 3:
                l *= 0.90
            c = shade(base, l)
            if x == 0 or y == 0:
                c = shade(c, 1.04)
            if x == 15 or y == 15:
                c = shade(c, 0.86)
            a[y, x] = (*c, 255)
    return a


def gen_glass(base: tuple[int, int, int], seed: int, *, stained: bool = False) -> np.ndarray:
    a = blank()
    frame_light = shade(base, 1.34)
    frame_mid = shade(base, 0.94)
    frame_dark = shade(base, 0.62)
    inner_alpha = 80 if stained else 0
    for y in range(16):
        for x in range(16):
            if x == 0 or y == 0:
                a[y, x] = (*frame_light, 255)
            elif x == 15 or y == 15:
                a[y, x] = (*frame_mid, 255)
            elif x == 1 or y == 1:
                a[y, x] = (*frame_dark, 190 if stained else 140)
            elif x == 14 or y == 14:
                a[y, x] = (*frame_dark, 170 if stained else 110)
            else:
                a[y, x] = (*base, inner_alpha)
    # Two short diagonal glints, not a full cross.
    for i in range(3, 7):
        a[i, i] = (*shade(base, 1.62), 200)
        if i + 1 < 16:
            a[i, i + 1] = (*shade(base, 1.34), 150)
    for i in range(9, 12):
        a[i, 15 - i] = (*shade(base, 1.42), 150)
    a[3, 12] = (*shade(base, 1.55), 180)
    a[12, 3] = (*shade(base, 1.48), 160)
    return a


def gen_water(seed: int, frame: int = 0, *, flow: bool = False, tinted: bool = True) -> np.ndarray:
    a = blank()
    for y in range(16):
        for x in range(16):
            if flow:
                v = math.sin((x * 0.70 + y * 0.40 + frame * 0.55)) * 0.5 + 0.5
                v2 = math.sin((x * 0.30 - y * 0.80 + frame * 0.35)) * 0.5 + 0.5
            else:
                v = math.sin((x * 0.45 + y * 0.25 + frame * 0.22)) * 0.5 + 0.5
                v2 = math.sin((x * 0.20 - y * 0.50 + frame * 0.17)) * 0.5 + 0.5
            l = 0.60 + 0.24 * v + 0.12 * v2
            if (x + y + frame) % 9 == 0:
                l *= 0.84
            if (x - y + frame) % 13 == 0:
                l *= 1.08
            if x == 0 or y == 0:
                l *= 0.93
            if x == 15 or y == 15:
                l *= 0.85
            vv = clamp8(l * 255)
            if tinted:
                a[y, x] = (vv, clamp8(vv * 0.99), clamp8(vv * 0.96), 255)
            else:
                a[y, x] = (clamp8(vv * 0.25), clamp8(vv * 0.55), clamp8(vv * 0.95), 255)
    return a


def gen_lava(seed: int, frame: int = 0) -> np.ndarray:
    a = blank()
    for y in range(16):
        for x in range(16):
            n = noise(x // 2, y // 2, seed + frame * 3)
            v = math.sin((x * 0.5 + y * 0.3 + frame * 0.4)) * 0.5 + 0.5
            if n > 0.66:
                c = (252, clamp8(160 + 60 * v), clamp8(24 + 30 * v))
            elif n > 0.34:
                c = (232, clamp8(96 + 50 * v), 16)
            else:
                c = (clamp8(128 + 40 * v), 32, 8)
            if x == 0 or y == 0:
                c = shade(c, 0.90)
            if x == 15 or y == 15:
                c = shade(c, 0.72)
            a[y, x] = (*c, 255)
    return a


def gen_leaves(
    seed: int,
    *,
    tinted: bool = True,
    base: tuple[int, int, int] = (80, 140, 50),
) -> np.ndarray:
    a = blank()
    for y in range(16):
        for x in range(16):
            n = noise(x, y, seed)
            n2 = block_noise(x, y, 2, seed + 3)
            if n < 0.17 + n2 * 0.10:
                continue
            l = 0.62 + 0.42 * n + 0.10 * n2
            if tinted:
                v = clamp8(l * 255)
                c = (v, clamp8(v * 0.99), clamp8(v * 0.95))
            else:
                c = shade(base, l)
            if noise(x, y, seed + 9) > 0.90:
                c = shade(c, 1.22)
            a[y, x] = (*c, 255)
    # Dark outline around holes.
    mask = a[..., 3] > 32
    ring = np.zeros_like(mask)
    for dy, dx in ((-1, 0), (1, 0), (0, -1), (0, 1)):
        ring |= _shift_mask(mask, dy, dx) & ~mask
    for y, x in zip(*np.where(ring)):
        vals = []
        for dy in (-1, 0, 1):
            for dx in (-1, 0, 1):
                yy, xx = y + dy, x + dx
                if 0 <= yy < 16 and 0 <= xx < 16 and mask[yy, xx]:
                    vals.append(a[yy, xx, :3])
        if vals:
            c = np.mean(vals, axis=0) * 0.55
            a[y, x] = (int(c[0]), int(c[1]), int(c[2]), 255)
    return a


def gen_coral(base: tuple[int, int, int], seed: int) -> np.ndarray:
    a = gen_stone(base, seed)
    for y in range(16):
        for x in range(16):
            n = noise(x, y, seed + 71)
            if n > 0.86:
                a[y, x] = (*shade(base, 1.35), 255)
            elif n < 0.10:
                a[y, x] = (*shade(base, 0.65), 255)
    return a


def gen_mushroom_block(base: tuple[int, int, int], seed: int) -> np.ndarray:
    a = gen_flat(base, seed)
    for y in range(16):
        for x in range(16):
            n = noise(x // 3, y // 3, seed + 73)
            if n > 0.78:
                a[y, x] = (*shade(base, 0.70), 255)
            elif n < 0.14:
                a[y, x] = (*shade(base, 1.22), 255)
    return a


def gen_machine(base: tuple[int, int, int], seed: int) -> np.ndarray:
    a = gen_metal(base, seed)
    # Central panel with rivets.
    for y in range(4, 12):
        for x in range(4, 12):
            a[y, x] = (*shade(base, 0.94 + 0.10 * noise(x, y, seed + 77)), 255)
    for x, y in ((2, 2), (13, 2), (2, 13), (13, 13)):
        a[y, x] = (*shade(base, 1.35), 255)
    return a


def gen_rail(
    base: tuple[int, int, int],
    seed: int,
    *,
    style: str = "normal",
    corner: bool = False,
) -> np.ndarray:
    """Transparent-background rail: wooden sleepers and two metal rails.

    The straight texture keeps the vanilla orientation (rails run vertically)
    because the flat rail model rotates it for east-west tracks.
    """
    wood = (118, 86, 48)
    rail_col = {
        "powered": (232, 190, 62),
        "powered_on": (255, 226, 86),
        "detector": (184, 184, 196),
        "detector_on": (208, 208, 218),
        "activator": (184, 184, 196),
        "activator_on": (202, 202, 212),
    }.get(style, (184, 184, 196))
    a = blank()

    if corner:
        # Quarter-circle track around the top-left corner, matching the
        # vanilla rail_corner orientation.
        for y in range(16):
            for x in range(16):
                d = math.hypot(x, y)
                ang = math.atan2(y, x)
                seg = (ang / (math.pi / 8.0)) % 1.0
                if 8.0 <= d <= 15.4 and seg < 0.24:
                    n = noise(x, y, seed)
                    c = shade(wood, 0.82 + 0.20 * n)
                    if d > 14.8:
                        c = shade(c, 0.70)
                    elif seg < 0.08:
                        c = shade(c, 1.12)
                    a[y, x] = (*c, 255)
        for y in range(16):
            for x in range(16):
                d = math.hypot(x, y)
                for r0, r1 in ((11.4, 12.6), (13.6, 14.8)):
                    if r0 <= d < r1:
                        n = noise(x, y, seed + 3)
                        c = shade(rail_col, 0.86 + 0.16 * n)
                        if d < r0 + 0.55:
                            c = shade(rail_col, 1.20)
                        elif d > r1 - 0.45:
                            c = shade(rail_col, 0.70)
                        a[y, x] = (*c, 255)
        return a

    # Sleepers (three horizontal bands).
    for y in range(16):
        band = None
        for by in (2, 7, 12):
            if by <= y <= by + 2:
                band = by
        if band is None:
            continue
        for x in range(1, 15):
            n = noise(x, y, seed)
            c = shade(wood, 0.80 + 0.22 * n)
            if y == band:
                c = shade(c, 1.16)
            elif y == band + 2:
                c = shade(c, 0.66)
            if x in (1, 14):
                c = shade(c, 0.72)
            a[y, x] = (*c, 255)

    # Two rails, light inner edge and dark outer edge.
    for x in (3, 4, 11, 12):
        for y in range(16):
            n = noise(x, y, seed + 5)
            c = shade(rail_col, 0.86 + 0.16 * n)
            if x in (3, 11):
                c = shade(c, 1.20)
            else:
                c = shade(c, 0.76)
            if y in (0, 15):
                c = shade(c, 0.86)
            a[y, x] = (*c, 255)

    # Style-specific centre detail.
    if style.startswith("powered"):
        for y in range(16):
            for x in (7, 8):
                lit = (y // 4) % 2 == 0
                c = (252, 216, 40) if lit else (150, 30, 30)
                if style.endswith("_on"):
                    c = shade(c, 1.16)
                if x == 8:
                    c = shade(c, 0.80)
                a[y, x] = (*c, 255)
    elif style.startswith("detector"):
        on = style.endswith("_on")
        border = (236, 44, 44) if on else (150, 30, 34)
        centre = (226, 214, 206) if on else (168, 164, 160)
        for y in range(5, 11):
            for x in range(5, 11):
                if y in (5, 10) or x in (5, 10):
                    c = border
                    if y == 5 or x == 5:
                        c = shade(c, 1.14)
                else:
                    c = centre
                    if y == 6 or x == 6:
                        c = shade(c, 1.10)
                    elif y == 9 or x == 9:
                        c = shade(c, 0.88)
                a[y, x] = (*c, 255)
    elif style.startswith("activator"):
        for y in range(16):
            for x in (7, 8):
                band = any(by <= y <= by + 2 for by in (2, 7, 12))
                c = (126, 22, 28) if band else (206, 58, 48)
                if style.endswith("_on"):
                    c = shade(c, 1.18)
                if x == 8:
                    c = shade(c, 0.78)
                a[y, x] = (*c, 255)

    return a


def gen_door(base: tuple[int, int, int], seed: int, *, top: bool = False) -> np.ndarray:
    a = gen_planks(base, seed)
    frame = shade(base, 0.46)
    panel_dark = shade(base, 0.62)
    panel_light = shade(base, 1.12)
    glass = (96, 138, 154)
    glass_light = (176, 214, 222)
    for y in range(16):
        for x in range(16):
            if x in (0, 15) or y in (0, 15):
                c = frame
            elif x in (2, 13):
                c = panel_dark
            elif top:
                if 2 < y < 10 and 2 < x < 13:
                    c = glass
                    if x in (7, 8) or y in (5, 6):
                        c = frame
                    elif (x + y) % 5 == 0:
                        c = glass_light
                    elif x in (3, 12) or y in (3, 9):
                        c = shade(glass, 1.16)
                elif 10 < y < 14 and 2 < x < 13:
                    c = panel_light if y == 11 else shade(base, 0.94)
                    if x in (3, 12) or y in (10, 13):
                        c = panel_dark
                else:
                    c = shade(base, 0.90 + 0.14 * noise(x, y, seed))
            else:
                if 2 < y < 7 and 2 < x < 13:
                    c = panel_light if y in (3, 4) else shade(base, 0.96)
                    if x in (3, 12) or y in (2, 6):
                        c = panel_dark
                elif 8 < y < 14 and 2 < x < 13:
                    c = panel_light if y in (9, 10) else shade(base, 0.92)
                    if x in (3, 12) or y in (8, 13):
                        c = panel_dark
                else:
                    c = shade(base, 0.90 + 0.14 * noise(x, y, seed))
            if x == 0 or y == 0:
                c = shade(c, 1.08)
            if x == 15 or y == 15:
                c = shade(c, 0.82)
            a[y, x] = (*c, 255)
    # Handle.
    hx, hy = (12, 11) if top else (12, 7)
    a[hy, hx] = (*shade(base, 1.70), 255)
    a[hy + 1, hx] = (*shade(base, 1.15), 255)
    return a


def gen_trapdoor(base: tuple[int, int, int], seed: int) -> np.ndarray:
    a = gen_planks(base, seed)
    for y in range(16):
        for x in range(16):
            if x in (0, 15) or y in (0, 15):
                a[y, x] = (*shade(base, 0.55), 255)
            elif y % 4 == 0:
                a[y, x] = (*shade(base, 0.65), 255)
            elif x % 5 == 0:
                a[y, x] = (*shade(base, 0.75), 255)
    return a


def gen_fence(base: tuple[int, int, int], seed: int) -> np.ndarray:
    a = blank()
    for y in range(16):
        for x in range(16):
            if 2 <= x <= 4 or 11 <= x <= 13:
                c = shade(base, 0.90 + 0.15 * noise(x, y, seed))
                if x in (2, 11):
                    c = shade(c, 1.12)
                if x in (4, 13):
                    c = shade(c, 0.78)
            else:
                c = shade(base, 0.72)
            a[y, x] = (*c, 255)
    for y in (4, 5, 10, 11):
        for x in range(2, 14):
            a[y, x] = (*shade(base, 1.05 if y in (4, 10) else 0.82), 255)
    return a


def gen_plant(source: np.ndarray, seed: int, *, tinted: bool = False) -> np.ndarray:
    """Source-guided plant with a bold 8-bit outline and palette."""
    return source_style(
        source,
        warm=0.8,
        contrast=1.22,
        saturation=1.12,
        tinted=tinted,
        dither=6,
        outline=True,
        outline_strength=1.0,
        bevel_strength=0.0,
    )


def gen_sun(size: int = 32) -> np.ndarray:
    """Chunky octagonal sun with hard pixel edges and four short rays."""
    a = blank(size, size)
    c = (size - 1) / 2.0
    r = size * 0.39
    for y in range(size):
        for x in range(size):
            dx, dy = abs(x - c), abs(y - c)
            d = math.hypot(dx, dy)
            man = max(dx, dy)
            if d <= r and man <= r - 0.6:
                if d > r - 1.8 or man > r - 1.8:
                    col = (224, 104, 16)
                elif d > r * 0.74:
                    col = (248, 168, 24)
                elif d > r * 0.48:
                    col = (252, 212, 48)
                else:
                    col = (255, 248, 160)
                a[y, x] = (*col, 255)
            elif (dx <= 1.2 and r + 1.0 <= dy <= r + 3.0) or (
                dy <= 1.2 and r + 1.0 <= dx <= r + 3.0
            ):
                a[y, x] = (248, 200, 32, 255)
    return a


def gen_moon(phase: str, size: int = 32) -> np.ndarray:
    """Cream pixel moon with a two-circle terminator and simple craters."""
    a = blank(size, size)
    c = (size - 1) / 2.0
    r = size * 0.36
    # Shadow-circle offset: 0 = new moon, +/-2 = full moon.
    offset = {
        "new_moon": 0.0,
        "waxing_crescent": -0.72,
        "first_quarter": -1.0,
        "waxing_gibbous": -1.42,
        "full_moon": -2.2,
        "waning_gibbous": 1.42,
        "third_quarter": 1.0,
        "waning_crescent": 0.72,
    }.get(phase, -2.2)
    craters = [(-3.0, -3.0, 2.2), (3.5, -1.5, 1.7), (-1.0, 4.0, 1.5), (4.0, 3.0, 1.2)]
    for y in range(size):
        for x in range(size):
            u = (x - c) / r
            v = (y - c) / r
            d2 = u * u + v * v
            if d2 > 1.0:
                continue
            shadow = (u - offset) ** 2 + v * v <= 1.0
            if phase == "new_moon":
                # Faint dark disc so the new moon keeps its silhouette.
                col = (46, 44, 52)
                alpha = 90 if d2 > 0.78 else 60
                a[y, x] = (*col, alpha)
                continue
            if shadow:
                continue
            # Moon body and rim.
            if d2 > 0.86:
                col = (196, 190, 168)
            else:
                col = (236, 230, 204)
            # Craters.
            for cx, cy, cr in craters:
                if math.hypot(x - c - cx, y - c - cy) <= cr:
                    col = (182, 174, 148)
                    break
            # Subtle shading on the lower-right limb.
            if u > 0.55 and v > 0.45 and d2 > 0.55:
                col = shade(col, 0.86)
            a[y, x] = (*col, 255)
    return a


def gen_source_block(
    source: np.ndarray,
    seed: int,
    *,
    tinted: bool = False,
    bevel_strength: float = 0.8,
    outline: bool = True,
    dither: int = 6,
    warm: float = 1.0,
    contrast: float = 1.16,
    saturation: float = 1.06,
) -> np.ndarray:
    return source_style(
        source,
        warm=warm,
        contrast=contrast,
        saturation=saturation,
        tinted=tinted,
        dither=dither,
        outline=outline,
        outline_strength=1.0,
        bevel_strength=bevel_strength,
    )


# ---------------------------------------------------------------------------
# Block classification
# ---------------------------------------------------------------------------


@dataclass
class BlockSpec:
    kind: str
    mode: str  # "full" or "partial"
    tinted: bool = False
    base: tuple[int, int, int] | None = None
    bevel: float = 1.0
    dither: int = 8
    outline: bool = False
    grid: bool = True
    mineral: tuple[int, int, int] | None = None
    gem: bool = False
    stained: bool = False


def _is_tinted(name: str, src: np.ndarray) -> bool:
    # Always decide from the vanilla-derived grayscale list, never from the
    # source pack's colours (Golden Days ships pre-tinted leaf textures).
    return name in GRAYSCALE_BLOCKS


def _colour_for(name: str, src: np.ndarray, kind: str) -> tuple[int, int, int]:
    base = avg_color(src)

    # Exact / family overrides so recognisable blocks stay recognisable even
    # when the source pack uses a very different palette.
    special = {
        "calcite": FIXED_COLOURS["calcite"],
        "basalt": FIXED_COLOURS["basalt"],
        "basalt_side": FIXED_COLOURS["basalt"],
        "basalt_top": shade(FIXED_COLOURS["basalt"], 1.15),
        "smooth_basalt": shade(FIXED_COLOURS["basalt"], 1.08),
        "deepslate": FIXED_COLOURS["deepslate"],
        "cobbled_deepslate": shade(FIXED_COLOURS["deepslate"], 0.92),
        "polished_deepslate": shade(FIXED_COLOURS["deepslate"], 1.12),
        "deepslate_bricks": shade(FIXED_COLOURS["deepslate"], 1.06),
        "deepslate_tiles": shade(FIXED_COLOURS["deepslate"], 1.02),
        "chiseled_deepslate": shade(FIXED_COLOURS["deepslate"], 1.10),
        "tuff": FIXED_COLOURS["tuff"],
        "polished_tuff": shade(FIXED_COLOURS["tuff"], 1.12),
        "tuff_bricks": shade(FIXED_COLOURS["tuff"], 1.08),
        "chiseled_tuff": shade(FIXED_COLOURS["tuff"], 1.14),
        "end_stone": FIXED_COLOURS["end_stone"],
        "purpur_block": FIXED_COLOURS["purpur"],
        "purpur_pillar": FIXED_COLOURS["purpur"],
        "purpur_pillar_top": shade(FIXED_COLOURS["purpur"], 1.12),
        "prismarine": FIXED_COLOURS["prismarine"],
        "dark_prismarine": shade(FIXED_COLOURS["prismarine"], 0.55),
        "prismarine_bricks": shade(FIXED_COLOURS["prismarine"], 1.12),
        "netherrack": FIXED_COLOURS["netherrack"],
        "soul_sand": FIXED_COLOURS["soul_sand"],
        "soul_soil": FIXED_COLOURS["soul_soil"],
        "magma": FIXED_COLOURS["magma"],
        "glowstone": FIXED_COLOURS["glowstone"],
        "sea_lantern": FIXED_COLOURS["sea_lantern"],
        "shroomlight": FIXED_COLOURS["shroomlight"],
        "ochre_froglight": (222, 196, 110),
        "verdant_froglight": (150, 196, 120),
        "pearlescent_froglight": (210, 186, 208),
        "sculk": FIXED_COLOURS["sculk"],
        "sculk_catalyst": shade(FIXED_COLOURS["sculk"], 1.12),
        "moss_block": FIXED_COLOURS["moss"],
        "pale_moss_block": (126, 154, 108),
        "gravel": FIXED_COLOURS["gravel"],
        "clay": FIXED_COLOURS["clay"],
        "terracotta": FIXED_COLOURS["terracotta"],
        "dripstone_block": FIXED_COLOURS["dripstone"],
        "snow": FIXED_COLOURS["snow"],
        "powder_snow": FIXED_COLOURS["snow"],
        "ice": FIXED_COLOURS["ice"],
        "packed_ice": shade(FIXED_COLOURS["ice"], 1.04),
        "blue_ice": shade(FIXED_COLOURS["ice"], 0.82),
        "frosted_ice": shade(FIXED_COLOURS["ice"], 1.10),
        "honeycomb_block": FIXED_COLOURS["honey"],
        "honey_block": shade(FIXED_COLOURS["honey"], 1.02),
        "slime_block": FIXED_COLOURS["slime"],
        "bone_block": FIXED_COLOURS["bone"],
        "bone_block_side": FIXED_COLOURS["bone"],
        "bone_block_top": shade(FIXED_COLOURS["bone"], 1.04),
        "sponge": FIXED_COLOURS["sponge"],
        "wet_sponge": shade(FIXED_COLOURS["sponge"], 0.88),
        "nether_wart_block": FIXED_COLOURS["nether_wart"],
        "warped_wart_block": FIXED_COLOURS["warped_wart"],
        "obsidian": FIXED_COLOURS["obsidian"],
        "crying_obsidian": shade(FIXED_COLOURS["obsidian"], 1.15),
        "blackstone": (54, 46, 54),
        "gilded_blackstone": (72, 56, 48),
        "quartz_block": FIXED_COLOURS["quartz_block"],
        "smooth_quartz": FIXED_COLOURS["quartz_block"],
        "quartz_pillar": FIXED_COLOURS["quartz_block"],
        "quartz_pillar_top": FIXED_COLOURS["quartz_block"],
        "chiseled_quartz_block": FIXED_COLOURS["quartz_block"],
        "cobblestone": shade(FIXED_COLOURS["stone"], 1.10),
        "mossy_cobblestone": shade(FIXED_COLOURS["stone"], 1.05),
        "mossy_stone_bricks": shade(FIXED_COLOURS["stone"], 1.02),
        "stone": FIXED_COLOURS["stone"],
        "smooth_stone": shade(FIXED_COLOURS["stone"], 1.10),
        "stone_bricks": shade(FIXED_COLOURS["stone"], 1.06),
    }
    if name in special:
        return special[name]

    if "deepslate" in name:
        return FIXED_COLOURS["deepslate"]
    if "tuff" in name:
        return FIXED_COLOURS["tuff"]
    if "end_stone" in name:
        return FIXED_COLOURS["end_stone"]
    if "purpur" in name:
        return FIXED_COLOURS["purpur"]
    if "prismarine" in name:
        return FIXED_COLOURS["prismarine"]
    if "netherrack" in name:
        return FIXED_COLOURS["netherrack"]
    if "soul_sand" in name or "soul_soil" in name:
        return FIXED_COLOURS["soul_soil"]
    if "froglight" in name:
        return (210, 190, 140)
    if "sculk" in name:
        return FIXED_COLOURS["sculk"]
    if "moss" in name:
        return FIXED_COLOURS["moss"]
    if "gravel" in name:
        return FIXED_COLOURS["gravel"]
    if "clay" in name:
        return FIXED_COLOURS["clay"]
    if "terracotta" in name:
        return FIXED_COLOURS["terracotta"]
    if "dripstone" in name:
        return FIXED_COLOURS["dripstone"]
    if "snow" in name:
        return FIXED_COLOURS["snow"]
    if "ice" in name:
        return FIXED_COLOURS["ice"]
    if "honey" in name:
        return FIXED_COLOURS["honey"]
    if "slime" in name:
        return FIXED_COLOURS["slime"]
    if "bone" in name:
        return FIXED_COLOURS["bone"]
    if "sponge" in name:
        return FIXED_COLOURS["sponge"]
    if "wart" in name:
        return FIXED_COLOURS["nether_wart"]
    if "quartz" in name:
        return FIXED_COLOURS["quartz_block"]

    if kind == "sand":
        if "red" in name:
            return FIXED_COLOURS["red_sand"]
        return FIXED_COLOURS["sand"]
    if kind == "dirt":
        return FIXED_COLOURS["dirt"]
    if kind == "grass":
        return FIXED_COLOURS["grass"]
    if kind == "stone":
        # Preserve the source's light/dark family but warm it slightly.
        return tweak_colour(base, s=min(0.12, mean_saturation(src)), warm=0.25)
    if kind == "planks" or kind == "log" or kind == "log_top":
        return tweak_colour(base, s=min(0.55, max(0.25, rgb_to_hsv(base)[1])), warm=0.2)
    if kind == "leaves":
        return tweak_colour(base, s=min(0.55, max(0.30, rgb_to_hsv(base)[1])), warm=0.15)
    if kind == "ore":
        return FIXED_COLOURS["stone"]
    if kind == "metal":
        for key in ("iron", "gold", "diamond", "emerald", "lapis", "redstone", "copper", "netherite", "quartz", "amethyst"):
            if key in name:
                return FIXED_COLOURS[key]
        return base
    if kind in ("wool", "flat", "terracotta", "glass"):
        return base
    if kind == "water":
        return FIXED_COLOURS["water"]
    if kind == "lava":
        return FIXED_COLOURS["lava"]
    if kind == "coral":
        return base
    if kind == "mushroom":
        return base
    if kind == "machine":
        return base
    if kind == "rail":
        return (150, 130, 90)
    if kind == "door":
        return base
    return base


def _mineral_for(name: str) -> tuple[int, int, int]:
    if "coal" in name:
        return FIXED_COLOURS["coal"]
    if "iron" in name:
        return (220, 180, 150)
    if "copper" in name:
        return (220, 130, 70)
    if "gold" in name:
        return FIXED_COLOURS["gold"]
    if "redstone" in name:
        return FIXED_COLOURS["redstone"]
    if "emerald" in name:
        return FIXED_COLOURS["emerald"]
    if "diamond" in name:
        return FIXED_COLOURS["diamond"]
    if "lapis" in name:
        return FIXED_COLOURS["lapis"]
    if "quartz" in name:
        return FIXED_COLOURS["quartz"]
    if "debris" in name:
        return (120, 80, 60)
    return (200, 200, 200)


def classify_block(name: str, src: np.ndarray) -> BlockSpec:
    n = name.lower()
    tinted = _is_tinted(name, src)

    # --- overlays / effects ---------------------------------------------------
    if n in OVERLAY_BLOCKS:
        return BlockSpec("source", "partial", tinted=tinted, bevel=0.0, outline=False, dither=4)
    if n.startswith("redstone_dust"):
        return BlockSpec("source", "partial", tinted=True, bevel=0.0, outline=False, dither=2)

    # --- exact / special terrain ---------------------------------------------
    if n == "grass_block_top":
        return BlockSpec("grass_top", "full", tinted=True, base=FIXED_COLOURS["grass"])
    if n == "grass_block_side":
        return BlockSpec("grass_side", "full", base=FIXED_COLOURS["dirt"])
    if n == "grass_block_side_overlay":
        return BlockSpec("grass_overlay", "partial", tinted=True)
    if n == "grass_block_snow":
        return BlockSpec("grass_snow_side", "full", base=FIXED_COLOURS["dirt"])
    if n == "dirt_path_top":
        return BlockSpec("path", "full", base=(170, 140, 90))
    if n == "dirt_path_side":
        return BlockSpec("path_side", "full", base=FIXED_COLOURS["dirt"], mineral=(170, 140, 90))
    if n in ("farmland", "farmland_moist"):
        return BlockSpec("farmland", "full", base=FIXED_COLOURS["dirt"], stained=("moist" in n))
    if n == "podzol_top":
        return BlockSpec("podzol_top", "full", base=(92, 62, 34))
    if n == "podzol_side":
        return BlockSpec("podzol_side", "full", base=(92, 62, 34))
    if n == "mycelium_top":
        return BlockSpec("mycelium_top", "full", base=(132, 112, 132))
    if n == "mycelium_side":
        return BlockSpec("mycelium_side", "full", base=(132, 112, 132))
    if n in ("crimson_nylium", "crimson_nylium_side"):
        return BlockSpec(
            "nylium_top" if n == "crimson_nylium" else "nylium_side",
            "full",
            base=FIXED_COLOURS["crimson"],
        )
    if n in ("warped_nylium", "warped_nylium_side"):
        return BlockSpec(
            "nylium_top" if n == "warped_nylium" else "nylium_side",
            "full",
            base=FIXED_COLOURS["warped"],
        )
    if n in ("soul_sand", "soul_soil"):
        return BlockSpec("soul", "full", base=FIXED_COLOURS["soul_soil"])
    if n == "magma":
        return BlockSpec("magma", "full", base=FIXED_COLOURS["magma"])
    if n in ("glowstone", "shroomlight"):
        return BlockSpec("glowstone", "full", base=FIXED_COLOURS["glowstone"] if n == "glowstone" else FIXED_COLOURS["shroomlight"])
    if n == "sea_lantern":
        return BlockSpec("sea_lantern", "full", base=FIXED_COLOURS["sea_lantern"])
    if n in ("snow", "powder_snow", "snow_block"):
        return BlockSpec("snow", "full", base=FIXED_COLOURS["snow"], tinted=(n == "powder_snow"))
    if n in ("ice", "packed_ice", "blue_ice", "frosted_ice"):
        base = {
            "ice": FIXED_COLOURS["ice"],
            "packed_ice": shade(FIXED_COLOURS["ice"], 1.04),
            "blue_ice": shade(FIXED_COLOURS["ice"], 0.82),
            "frosted_ice": shade(FIXED_COLOURS["ice"], 1.10),
        }[n]
        return BlockSpec("ice", "full", base=base)
    if n in ("gravel", "suspicious_gravel"):
        return BlockSpec("gravel", "full", base=FIXED_COLOURS["gravel"])
    if n == "clay":
        return BlockSpec("flat", "full", base=FIXED_COLOURS["clay"], dither=4)
    if n == "terracotta":
        return BlockSpec("terracotta", "full", base=FIXED_COLOURS["terracotta"])
    if n in ("moss_block", "pale_moss_block"):
        return BlockSpec("moss", "full", base=FIXED_COLOURS["moss"] if n == "moss_block" else (126, 154, 108))
    if n in ("sponge", "wet_sponge"):
        return BlockSpec("sponge", "full", base=FIXED_COLOURS["sponge"] if n == "sponge" else shade(FIXED_COLOURS["sponge"], 0.88))
    if n == "honeycomb_block":
        return BlockSpec("honeycomb", "full", base=FIXED_COLOURS["honey"])
    if n == "honey_block":
        return BlockSpec("flat", "full", base=FIXED_COLOURS["honey"], dither=4)
    if n == "slime_block":
        return BlockSpec("slime", "full", base=FIXED_COLOURS["slime"])
    if n in ("bone_block_side", "bone_block_top"):
        return BlockSpec("bone", "full", base=FIXED_COLOURS["bone"])
    if n in ("nether_wart_block", "warped_wart_block"):
        return BlockSpec("wart", "full", base=FIXED_COLOURS["nether_wart"] if "nether" in n else FIXED_COLOURS["warped_wart"])
    if n in ("ochre_froglight", "verdant_froglight", "pearlescent_froglight"):
        base = {
            "ochre_froglight": (222, 196, 110),
            "verdant_froglight": (150, 196, 120),
            "pearlescent_froglight": (210, 186, 208),
        }[n]
        return BlockSpec("froglight", "full", base=base)
    if n in ("basalt_side", "basalt_top", "smooth_basalt"):
        return BlockSpec("basalt", "full", base=FIXED_COLOURS["basalt"], stained=(n == "basalt_top"))
    if n == "deepslate":
        return BlockSpec("deepslate", "full", base=FIXED_COLOURS["deepslate"])
    if n == "calcite":
        return BlockSpec("flat", "full", base=FIXED_COLOURS["calcite"], dither=4)
    if n == "quartz_block":
        return BlockSpec("quartz", "full", base=FIXED_COLOURS["quartz_block"])
    if n == "dripstone_block":
        return BlockSpec("stone", "full", base=FIXED_COLOURS["dripstone"])
    if n in ("end_stone", "purpur_block", "prismarine", "netherrack", "obsidian", "blackstone"):
        return BlockSpec("stone", "full", base=_colour_for(n, src, "stone"))
    if n in ("rooted_dirt",):
        return BlockSpec("source", "full", bevel=0.5, outline=False)
    if n == "dirt":
        return BlockSpec("dirt", "full", base=FIXED_COLOURS["dirt"])
    if n == "coarse_dirt":
        return BlockSpec("dirt", "full", base=FIXED_COLOURS["dirt"])
    if n == "mud":
        return BlockSpec("dirt", "full", base=(80, 60, 44))
    if n == "muddy_mangrove_roots":
        return BlockSpec("source", "full", bevel=0.5, outline=False)
    if n in ("cobblestone", "mossy_cobblestone", "cobbled_deepslate"):
        base = _colour_for(n, src, "stone")
        return BlockSpec("cobble", "full", base=base, stained=("mossy" in n))

    # --- water / lava ---------------------------------------------------------
    if n in ("water_still", "water_flow"):
        return BlockSpec("water", "full", tinted=True, base=FIXED_COLOURS["water"])
    if n == "water_overlay":
        return BlockSpec("source", "partial", tinted=True, bevel=0.0, outline=False, dither=4)
    if n in ("lava_still", "lava_flow"):
        return BlockSpec("lava", "full", base=FIXED_COLOURS["lava"])

    # --- glass ----------------------------------------------------------------
    if n == "glass":
        return BlockSpec("glass", "full", base=(200, 225, 235))
    if n == "tinted_glass":
        return BlockSpec("glass", "full", base=(58, 58, 68), stained=True)
    if n.endswith("_stained_glass") or n.endswith("_glass_opaque"):
        return BlockSpec("glass", "full", base=avg_color(src), stained=True)
    if n.endswith("_stained_glass_pane_top") or n == "glass_pane_top":
        return BlockSpec("source", "partial", tinted=False, bevel=0.0, outline=True)

    # --- rails ----------------------------------------------------------------
    if n.startswith("powered_rail"):
        return BlockSpec("rail", "full", stained=False)
    if n.startswith("detector_rail"):
        return BlockSpec("rail", "full", stained=True)
    if n.startswith("activator_rail"):
        return BlockSpec("rail", "full", stained=True)
    if n in ("rail", "rail_corner"):
        return BlockSpec("rail", "full")

    # --- doors / trapdoors / fences ------------------------------------------
    if n.endswith("_door_top"):
        if n.startswith(("iron_", "copper_")):
            return BlockSpec("source", "full", bevel=0.6, outline=False)
        return BlockSpec("door", "full", base=avg_color(src), stained=True)
    if n.endswith("_door_bottom"):
        if n.startswith(("iron_", "copper_")):
            return BlockSpec("source", "full", bevel=0.6, outline=False)
        return BlockSpec("door", "full", base=avg_color(src), stained=False)
    if n.endswith("_trapdoor"):
        if n.startswith(("iron_", "copper_")):
            return BlockSpec("source", "full", bevel=0.6, outline=False)
        return BlockSpec("trapdoor", "full", base=avg_color(src))
    if n == "nether_brick_fence":
        return BlockSpec("source", "full", bevel=0.6, outline=False)
    if n.endswith("_fence") or n.endswith("_fence_gate"):
        return BlockSpec("fence", "full", base=avg_color(src))

    # --- leaves ---------------------------------------------------------------
    if "azalea" in n and "leaves" in n:
        return BlockSpec("source", "full", bevel=0.6, outline=False)
    if n.endswith("_leaves") or n.endswith("_leaves_bushy"):
        return BlockSpec("leaves", "full", tinted=tinted, base=avg_color(src))

    # --- planks ---------------------------------------------------------------
    if n.endswith("_planks") or n.endswith("_mosaic") or n.endswith("_shelf"):
        return BlockSpec("planks", "full", base=avg_color(src))

    # --- plant stems that must not be treated as logs ------------------------
    if n in (
        "melon_stem",
        "pumpkin_stem",
        "attached_melon_stem",
        "attached_pumpkin_stem",
        "wildflowers_stem",
        "pink_petals_stem",
        "mushroom_stem",
    ) or "dripleaf_stem" in n:
        return BlockSpec("source", "partial", tinted=tinted, bevel=0.0, outline=True)

    # --- logs / wood ----------------------------------------------------------
    if n.endswith("_log_top") or n.endswith("_stem_top"):
        return BlockSpec("log_top", "full", base=avg_color(src))
    if n.endswith("_log") or n.endswith("_stem") or n.endswith("_wood"):
        return BlockSpec("log", "full", base=avg_color(src))

    # --- ores -----------------------------------------------------------------
    if n.endswith("_ore"):
        ore_base = FIXED_COLOURS["stone"]
        if "deepslate" in n:
            ore_base = FIXED_COLOURS["deepslate"]
        elif "nether" in n:
            ore_base = FIXED_COLOURS["netherrack"]
        return BlockSpec(
            "ore",
            "full",
            base=ore_base,
            mineral=_mineral_for(n),
        )

    # --- raw ore blocks -------------------------------------------------------
    if n.startswith("raw_") and n.endswith("_block"):
        return BlockSpec(
            "raw",
            "full",
            base=FIXED_COLOURS["stone"],
            mineral=_mineral_for(n),
        )

    # --- grates / bars / chains ----------------------------------------------
    if any(
        k in n
        for k in (
            "copper_grate",
            "copper_bulb",
            "copper_bars",
            "copper_chain",
            "copper_lantern",
            "copper_torch",
            "iron_bars",
            "iron_chain",
            "lightning_rod",
        )
    ):
        return BlockSpec("source", "partial", bevel=0.6, outline=False, dither=4)

    # --- metal / gem blocks ---------------------------------------------------
    metal_names = (
        "iron_block", "gold_block", "diamond_block", "emerald_block", "lapis_block",
        "redstone_block", "coal_block", "copper_block", "exposed_copper",
        "weathered_copper", "oxidized_copper", "cut_copper", "exposed_cut_copper",
        "weathered_cut_copper", "oxidized_cut_copper", "chiseled_copper",
        "exposed_chiseled_copper", "weathered_chiseled_copper",
        "oxidized_chiseled_copper", "netherite_block", "amethyst_block",
        "budding_amethyst",
    )
    copper_family = "copper" in n and not any(
        k in n
        for k in ("ore", "door", "trapdoor", "grate", "bulb", "bars", "chain", "lantern", "torch", "chest")
    )
    metal_family = any(
        k in n
        for k in (
            "iron_block", "gold_block", "diamond_block", "emerald_block",
            "lapis_block", "redstone_block", "coal_block", "netherite_block",
            "amethyst_block",
        )
    )
    if (
        n in metal_names
        or metal_family
        or (n.endswith("_block") and any(k in n for k in ("iron", "gold", "diamond", "emerald", "lapis", "redstone", "coal", "netherite", "amethyst")))
        or copper_family
    ):
        gem = any(k in n for k in ("diamond", "emerald", "amethyst", "lapis"))
        if "copper" in n:
            copper_base = avg_color(src)
            base = tweak_colour(
                copper_base,
                s=max(0.35, min(0.80, rgb_to_hsv(copper_base)[1])),
                warm=0.1,
            )
        else:
            base = _colour_for(n, src, "metal")
        return BlockSpec("metal", "full", base=base, gem=gem)

    # --- quartz (non-brick) ---------------------------------------------------
    if "quartz" in n and "bricks" not in n and "ore" not in n:
        return BlockSpec("quartz", "full", base=FIXED_COLOURS["quartz_block"])

    # --- wool / concrete / terracotta ----------------------------------------
    if n.endswith("_wool"):
        return BlockSpec("wool", "full", base=avg_color(src))
    if n.endswith("_concrete"):
        return BlockSpec("concrete", "full", base=avg_color(src), dither=2)
    if n.endswith("_concrete_powder"):
        return BlockSpec("flat", "full", base=avg_color(src), dither=6)
    if n.endswith("_terracotta") and "glazed" not in n:
        return BlockSpec("terracotta", "full", base=avg_color(src), dither=6)
    if n.endswith("_glazed_terracotta"):
        return BlockSpec("source", "partial", base=avg_color(src), bevel=0.8, outline=False)
    if n.endswith("_shulker_box"):
        return BlockSpec("source", "partial", base=avg_color(src), bevel=0.8, outline=False)
    if n.endswith("_bed") or "_bed_" in n:
        return BlockSpec("source", "partial", base=avg_color(src), bevel=0.4, outline=False)

    # --- hay / pumpkin / melon ------------------------------------------------
    if n in ("hay_block_side", "hay_block_top"):
        return BlockSpec("hay", "full", base=(214, 178, 66), stained=(n.endswith("_top")))
    if n in ("pumpkin_side", "pumpkin_top"):
        return BlockSpec("pumpkin", "full", base=(226, 138, 40), stained=(n.endswith("_top")))
    if n in ("melon_side", "melon_top"):
        return BlockSpec("melon", "full", base=(108, 158, 58), stained=(n.endswith("_top")))
    if n in ("carved_pumpkin", "jack_o_lantern"):
        return BlockSpec("source", "full", bevel=0.4, outline=False)

    # --- bricks / tiles -------------------------------------------------------
    if n == "bricks" or n.endswith("_bricks") or n.endswith("_brick") or n.endswith("_tiles"):
        if any(k in n for k in ("stone", "deepslate", "tuff", "blackstone", "end_stone", "prismarine", "quartz")):
            return BlockSpec("bricks", "full", base=_colour_for(n, src, "stone"))
        return BlockSpec("bricks", "full", base=avg_color(src))
    if "chiseled" in n and any(k in n for k in ("stone", "deepslate", "blackstone", "sandstone", "tuff", "copper", "cinnabar", "sulfur", "ice")):
        return BlockSpec("bricks", "full", base=avg_color(src))

    # --- sand / sandstone ----------------------------------------------------
    if n in ("sand", "red_sand", "suspicious_sand"):
        return BlockSpec("sand", "full", base=_colour_for(n, src, "sand"))
    if "sandstone" in n:
        return BlockSpec("sandstone", "full", base=_colour_for(n, src, "sand"))
    if n == "packed_mud":
        return BlockSpec("dirt", "full", base=(120, 88, 64))

    # --- shaped / cutout utility blocks --------------------------------------
    if n == "stonecutter_saw":
        # Animated grayscale saw blade; tinted by the block model.
        return BlockSpec("source", "partial", tinted=True, bevel=0.0, outline=False, dither=4)
    if any(
        k in n
        for k in (
            "sign",
            "button",
            "pressure_plate",
            "scaffolding",
            "ladder",
            "cake",
            "candle",
            "_particle",
            "beehive",
            "bee_nest",
            "resin_clump",
        )
    ):
        return BlockSpec("source", "partial", bevel=0.3, outline=False, dither=4)
    if n in ("azalea_side", "azalea_top", "flowering_azalea_side", "flowering_azalea_top"):
        return BlockSpec("source", "full", bevel=0.5, outline=False)
    if "egg" in n:
        return BlockSpec("source", "partial", bevel=0.3, outline=False, dither=4)

    # --- detailed full cubes that should keep their silhouette ----------------
    if n.startswith("ancient_debris"):
        return BlockSpec("source", "full", bevel=0.5, outline=False)
    if n.startswith("bamboo_block"):
        return BlockSpec("source", "full", bevel=0.5, outline=False)
    if "chest" in n:
        return BlockSpec("source", "full", bevel=0.4, outline=False)
    if "command_block" in n:
        return BlockSpec("source", "full", bevel=0.4, outline=False)
    if n == "bed_down":
        return BlockSpec("source", "full", bevel=0.3, outline=False)

    # --- special 26.x families ------------------------------------------------
    if n.startswith(("frosted_ice", "brittle_ice")) or n == "ice_opaque":
        return BlockSpec("source", "full", bevel=0.5, outline=False)
    if n.startswith("water_") and "notint" in n:
        return BlockSpec("water", "full", tinted=False, base=FIXED_COLOURS["water"])
    if n.startswith("honey_block"):
        return BlockSpec("flat", "full", base=FIXED_COLOURS["honey"], dither=4)
    if n.startswith("slime_block"):
        return BlockSpec("slime", "full", base=FIXED_COLOURS["slime"])
    if "_froglight_" in n:
        return BlockSpec("source", "full", bevel=0.5, outline=False)
    if n == "pale_moss_carpet":
        return BlockSpec("source", "partial", bevel=0.3, outline=False)
    if n == "resin_block":
        return BlockSpec("source", "full", bevel=0.5, outline=False)
    if n == "shulker_box":
        return BlockSpec("source", "partial", bevel=0.8, outline=False)
    if n.startswith(("structure_block", "jigsaw", "test_block", "test_instance_block", "debug", "nether_reactor_core", "end_portal_frame", "lodestone", "reinforced_deepslate", "dried_ghast")):
        return BlockSpec("source", "full", bevel=0.4, outline=False)
    if n.startswith(("item_frame", "glow_item_frame")):
        return BlockSpec("source", "partial", bevel=0.2, outline=False)
    if n.startswith(("pointed_dripstone", "sulfur_spike")):
        return BlockSpec("source", "partial", bevel=0.0, outline=True)
    if n.startswith("suspicious_") and n[-1].isdigit():
        return BlockSpec("source", "partial", bevel=0.0, outline=False, dither=4)
    if n.startswith("polished_") and not (n.endswith("_bricks") or n.endswith("_tiles")):
        return BlockSpec("flat", "full", base=_colour_for(n, src, "stone"), dither=4)
    if n.startswith("smooth_stone"):
        return BlockSpec("flat", "full", base=_colour_for(n, src, "stone"), dither=4)

    if n.startswith("torchflower"):
        return BlockSpec("source", "partial", bevel=0.0, outline=True)
    if n.endswith("_portal_opaque"):
        return BlockSpec("source", "full", bevel=0.0, outline=False)
    if n in ("redstone_lamp", "redstone_lamp_on"):
        return BlockSpec("lamp", "full", base=FIXED_COLOURS["redstone"], stained=n.endswith("_on"))

    # --- machines / functional blocks ----------------------------------------
    machine_keys = (
        "furnace", "smoker", "blast_furnace", "crafting_table", "cartography_table",
        "fletching_table", "smithing_table", "loom", "stonecutter", "grindstone",
        "anvil", "beacon", "conduit", "observer", "piston", "dispenser", "dropper",
        "hopper", "target", "tnt", "bookshelf", "barrel", "composter", "lectern",
        "cauldron", "brewing_stand", "enchanting_table", "respawn_anchor", "vault",
        "trial_spawner", "crafter", "chiseled_bookshelf", "jukebox", "note_block",
        "redstone_lamp", "daylight_detector", "repeater", "comparator", "lever",
        "tripwire_hook", "sculk_sensor", "sculk_shrieker", "sculk_catalyst",
        "calibrated_sculk_sensor", "creaking_heart", "decorated_pot", "campfire",
        "soul_campfire", "lantern", "soul_lantern", "torch", "soul_torch",
        "redstone_torch", "copper_torch", "chain", "bars", "grindstone",
    )
    if any(k in n for k in machine_keys):
        return BlockSpec("machine", "partial", bevel=0.6, outline=True, dither=6)

    # --- stone family ---------------------------------------------------------
    if any(k in n for k in (
        "stone", "deepslate", "tuff", "andesite", "diorite", "granite", "calcite",
        "basalt", "blackstone", "dripstone", "netherrack", "obsidian", "bedrock",
        "ancient_debris", "end_stone", "purpur", "prismarine", "sulfur", "cinnabar",
        "resin",
    )):
        return BlockSpec("stone", "full", base=_colour_for(n, src, "stone"))

    # --- plants ---------------------------------------------------------------
    if "leaves" in n:
        return BlockSpec("leaves", "full", tinted=tinted, base=avg_color(src))
    if any(k in n for k in (
        "sapling", "flower", "tulip", "orchid", "allium", "bluet", "daisy", "poppy",
        "rose", "lilac", "peony", "sunflower", "petals", "bush", "grass", "fern",
        "kelp", "seagrass", "crop", "wheat", "carrots", "potatoes", "beetroots",
        "wart", "sweet_berry", "cocoa", "vine", "roots", "sprouts", "fungus",
        "cactus", "bamboo", "sugar_cane", "lily_pad", "spore_blossom", "dripleaf",
        "azalea_plant", "mushroom", "coral_fan", "coral", "dead_bush", "firefly_bush",
        "eyeblossom", "torchflower", "pitcher_crop", "sea_pickle", "cave_vines",
        "hanging_roots", "twisting_vines", "weeping_vines", "chorus", "litter",
    )):
        if "coral_block" in n:
            return BlockSpec("coral", "full", base=avg_color(src))
        if "mushroom_block" in n:
            return BlockSpec("mushroom", "full", base=avg_color(src))
        return BlockSpec("source", "partial", tinted=tinted, bevel=0.0, outline=True)

    # --- fallback: full opaque -> stone/flat, cutout -> source ---------------
    if (src[..., 3] > 32).mean() > 0.90:
        return BlockSpec("stone", "full", base=_colour_for(n, src, "stone"))
    return BlockSpec("source", "partial", tinted=tinted, bevel=0.0, outline=True)


# ---------------------------------------------------------------------------
# Themed texture families
# ---------------------------------------------------------------------------
# A deliberately small set of signature blocks/items borrows motifs from the
# six mash-up packs the user supplied, while staying inside the TycoonCraft
# palette (warm, chunky, hard-edged 8-bit).  These are original procedural
# interpretations, not copies of the reference textures.

FLOWER_STYLES = {
    "poppy": ((220, 40, 50), (42, 28, 28)),
    "dandelion": ((252, 216, 40), (180, 120, 20)),
    "cornflower": ((70, 110, 220), (30, 40, 100)),
    "azure_bluet": ((222, 232, 250), (244, 196, 60)),
    "oxeye_daisy": ((250, 250, 240), (252, 200, 50)),
}


def _theme_cube(base: tuple[int, int, int], seed: int, grain: float = 0.14) -> np.ndarray:
    a = blank()
    for y in range(16):
        for x in range(16):
            k = 0.92 + grain * noise(x, y, seed)
            if y < 2:
                k *= 1.07
            elif y > 13:
                k *= 0.87
            a[y, x] = (*shade(base, k), 255)
    return a


def _hex_cell(a: np.ndarray, cx: int, cy: int, color: tuple[int, int, int]) -> None:
    for dx, dy in ((0, -2), (1, -1), (1, 1), (0, 2), (-1, 1), (-1, -1)):
        put(a, cx + dx, cy + dy, color)
    for dx, dy in ((0, -3), (2, 0), (0, 3), (-2, 0)):
        put(a, cx + dx, cy + dy, shade(color, 0.72))


def _meander(a: np.ndarray, y0: int, color: tuple[int, int, int]) -> None:
    for x in range(16):
        put(a, x, y0, color)
        if (x // 2) % 2 == 0:
            put(a, x, y0 + 1, color)
            put(a, x, y0 + 2, color)
        else:
            put(a, x, y0 + 2, shade(color, 0.78))


def _ankh(
    a: np.ndarray,
    cx: int,
    cy: int,
    color: tuple[int, int, int],
    dark: tuple[int, int, int] | None = None,
) -> None:
    dark = dark or shade(color, 0.52)
    loop = (
        (-1, -4),
        (0, -5),
        (1, -4),
        (-2, -3),
        (2, -3),
        (-2, -2),
        (2, -2),
        (-1, -1),
        (0, -1),
        (1, -1),
    )
    for dx, dy in loop:
        put(a, cx + dx, cy + dy, dark)
    for dx, dy in ((-1, -3), (0, -4), (1, -3), (-1, -2), (1, -2)):
        put(a, cx + dx, cy + dy, color)
    for dx in range(-2, 3):
        put(a, cx + dx, cy + 1, color)
    for dy in range(1, 6):
        put(a, cx, cy + dy, color)
    put(a, cx + 1, cy + 2, dark)


def _flower_sprite(
    petal: tuple[int, int, int],
    center: tuple[int, int, int],
    seed: int,
) -> np.ndarray:
    a = blank()
    stem = (66, 132, 58)
    for y in range(7, 16):
        put(a, 8, y, shade(stem, 0.95 + 0.08 * noise(8, y, seed)))
    for x, y in ((7, 12), (6, 11), (9, 12), (10, 11)):
        put(a, x, y, shade(stem, 0.86))
    for x, y in ((5, 10), (4, 10), (6, 9), (10, 9), (11, 8), (9, 8)):
        put(a, x, y, (78, 150, 66))
    dark = shade(petal, 0.55)
    offsets = ((0, -2), (2, 0), (1, 2), (-1, 2), (-2, 0))
    for ox, oy in offsets:
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                put(a, 8 + ox + dx, 5 + oy + dy, dark)
        put(a, 8 + ox, 5 + oy, petal)
        hx = 1 if ox > 0 else -1 if ox < 0 else 0
        hy = 1 if oy > 0 else -1 if oy < 0 else 0
        put(a, 8 + ox + hx, 5 + oy + hy, shade(petal, 1.18))
    put(a, 8, 5, center)
    put(a, 8, 4, shade(center, 1.12))
    return quantize(a)


def _grass_sprite(seed: int, fern: bool = False) -> np.ndarray:
    a = blank()
    base = (64, 136, 56)
    count = 7 if fern else 5
    for i in range(count):
        x = 2 + i * 2
        h = 5 + int(noise(i, 0, seed) * 8)
        for y in range(15, 15 - h, -1):
            c = shade(base, 0.82 + 0.24 * noise(x, y, seed))
            put(a, x, y, c)
            if fern and i % 2 == 0 and y < 13:
                put(a, x - 1, y, shade(c, 0.92))
                put(a, x + 1, y - 1, shade(c, 1.08))
    return quantize(a)


def _cookie_item(seed: int) -> np.ndarray:
    a = blank()
    for y in range(16):
        for x in range(16):
            d = math.hypot(x - 7.5, y - 7.5)
            if d <= 7.0:
                c = shade((198, 142, 78), 0.86 + 0.18 * noise(x, y, seed))
                if d > 6.1:
                    c = shade(c, 0.70)
                elif y < 6 and x < 10:
                    c = shade(c, 1.10)
                a[y, x] = (*c, 255)
    for x, y in ((5, 5), (9, 4), (6, 8), (10, 8), (8, 11), (12, 6)):
        for dx, dy in ((0, 0), (1, 0), (0, 1)):
            put(a, x + dx, y + dy, (74, 42, 26))
        put(a, x, y, (112, 66, 38))
    for x, y in ((4, 4), (5, 3), (6, 3)):
        put(a, x, y, (232, 188, 120))
    return quantize(a)


def _cake_item(seed: int) -> np.ndarray:
    a = blank()
    for x in range(2, 14):
        put(a, x, 14, (206, 206, 202))
        put(a, x, 15, (158, 158, 154))
    for y in range(7, 14):
        for x in range(3, 13):
            if y < 9:
                c = (250, 236, 224)
            elif y == 9:
                c = (244, 220, 210) if x % 2 else (230, 150, 170)
            else:
                c = (120, 70, 45)
            a[y, x] = (*shade(c, 0.95 + 0.08 * noise(x, y, seed)), 255)
    for x in range(3, 13, 2):
        put(a, x, 9, (250, 240, 230))
        put(a, x, 10, (250, 240, 230))
    put(a, 8, 3, (80, 160, 60))
    put(a, 8, 4, (240, 60, 70))
    put(a, 8, 5, (200, 30, 40))
    for x in (2, 13):
        for y in range(6, 14):
            put(a, x, y, (92, 54, 34))
    for y in range(2, 14):
        put(a, 3, y, (92, 54, 34))
        put(a, 12, y, (92, 54, 34))
    return quantize(a)


def _paper_item(seed: int) -> np.ndarray:
    a = blank()
    for y in range(2, 14):
        for x in range(3, 14):
            c = (246, 238, 210)
            if y == 2 or x == 3:
                c = (220, 210, 180)
            a[y, x] = (*shade(c, 0.97 + 0.05 * noise(x, y, seed)), 255)
    for i in range(3):
        for j in range(3 - i):
            put(a, 13 - i, 2 + j, (220, 210, 180))
    for x, y in ((10, 9), (11, 9), (10, 10), (11, 10)):
        put(a, x, y, (190, 30, 40))
    for y in (5, 7):
        for x in range(5, 10):
            put(a, x, y, (120, 100, 80))
    for x, y in ((5, 11), (6, 11), (5, 12), (6, 12)):
        put(a, x, y, (190, 30, 40))
    return quantize(a)


def _trident_item(src: np.ndarray) -> np.ndarray:
    """Keep the classic three-prong trident silhouette.

    The previous gold luminance ramp merged the thin prongs and the shaft
    into one brown/gold shape that read as a wand in the hotbar.  A gentle
    warm grade keeps the teal metal, white prongs and wooden shaft legible.
    """
    return source_style(
        src,
        warm=0.55,
        contrast=1.08,
        saturation=1.04,
        tinted=False,
        dither=3,
        outline=False,
        bevel_strength=0.0,
    )


def _restyle_baby(a: np.ndarray, name: str) -> np.ndarray:
    """Readable warm grade for every baby sheet.

    Vanilla baby sheets are already tiny, but several are so dark that they
    read as black blobs in caves or at night (the cow was the worst).  A gamma
    lift raises only the shadows, so pure black eyes/outlines stay black while
    dark brown/grey bodies gain detail.  Neutral pixels get a small cream
    tint, which keeps white sheep and wolves from looking cold next to the
    TycoonCraft blocks.

    Tintable overlays (sheep wool, collars) stay grayscale because Minecraft
    multiplies them by the dye/collar colour at runtime.
    """
    out = a.copy()
    alpha = out[..., 3]
    if not (alpha > 0).any():
        return out

    base = name.rsplit("/", 1)[-1].lower()
    if "markings" in base:
        # Thin white/black pattern overlays: leave the pixels untouched.
        return out
    tinted = "sheep_wool" in base or "collar" in base

    hsv = np.asarray(
        Image.fromarray(out[..., :3], "RGB").convert("HSV"), dtype=np.uint8
    ).astype(np.float32) / 255.0
    h = hsv[..., 0].copy()
    s = hsv[..., 1]
    v = hsv[..., 2]

    gamma = 0.87 if "black" in base else 0.82
    v2 = np.power(np.clip(v, 0.0, 1.0), gamma)
    # A tiny midtone contrast bump; black and white endpoints stay put.
    v2 = np.clip(0.5 + (v2 - 0.5) * 1.03, 0.0, 1.0)

    if tinted:
        s2 = np.zeros_like(s)
    else:
        neutral = np.clip(1.0 - s * 4.5, 0.0, 1.0)
        h = h * (1.0 - neutral * 0.7) + 0.072 * (neutral * 0.7)
        s2 = np.clip(s * 1.08 + neutral * 0.055, 0.0, 1.0)

    hsv2 = np.stack([h, s2, v2], axis=-1)
    rgb = np.asarray(
        Image.fromarray((np.clip(hsv2, 0.0, 1.0) * 255).astype(np.uint8), "HSV").convert(
            "RGB"
        ),
        dtype=np.uint8,
    )
    out[..., :3] = rgb
    return out


def _restyle_baby_cow(a: np.ndarray) -> np.ndarray:
    """Turn the near-black vanilla calf into a readable chocolate/cream calf.

    The vanilla sheet is technically correct but its dark brown body reads as
    pure black under most cave/Nether lighting, with only the tiny pink udder
    pixels surviving.  A short explicit ramp keeps the UV layout untouched
    while making the patches and muzzle legible.
    """
    out = a.copy()
    rgb = out[..., :3].astype(np.float32) / 255.0
    alpha = out[..., 3]
    m = alpha > 0
    lum = rgb @ LUM
    mx = rgb.max(axis=-1)
    mn = rgb.min(axis=-1)
    sat = mx - mn
    # Only the tiny udder/muzzle pixels: both green and blue are high and
    # nearly equal there.  The old broad test also caught every warm-brown
    # body pixel, which flattened the cold/warm calves into a pink blob.
    pink = (
        m
        & (rgb[..., 0] > 0.55)
        & (rgb[..., 1] > 0.38)
        & (rgb[..., 2] > 0.38)
        & (rgb[..., 2] > rgb[..., 1] * 0.94)
        & (rgb[..., 0] > rgb[..., 1] * 1.30)
        & (rgb[..., 0] > rgb[..., 2] * 1.15)
    )
    ramp = np.array(
        [
            [0.24, 0.16, 0.12],
            [0.36, 0.23, 0.15],
            [0.48, 0.32, 0.21],
            [0.61, 0.44, 0.30],
            [0.78, 0.60, 0.43],
            [0.94, 0.84, 0.70],
        ],
        dtype=np.float32,
    )
    t = np.clip((lum - 0.03) / 0.78, 0.0, 0.999)
    idx = (t * len(ramp)).astype(np.int32)
    for i, c in enumerate(ramp):
        sel = m & (idx == i)
        if sel.any():
            rgb[sel] = c
    # Keep the little pink udder/muzzle, but warm it so it does not look like
    # a magenta missing-texture artefact.
    if pink.any():
        rgb[pink] = np.array([0.91, 0.58, 0.55], dtype=np.float32)
    out[..., :3] = np.clip(rgb * 255, 0, 255).astype(np.uint8)
    return out


def gen_theme_block(name: str, src: np.ndarray, seed: int) -> np.ndarray | None:
    # --- Candy ------------------------------------------------------------
    if name == "cake_top":
        a = _theme_cube((244, 184, 198), seed, 0.08)
        for i in range(16):
            for x, y in ((i, 0), (i, 15), (0, i), (15, i)):
                put(a, x, y, (252, 244, 232) if i % 3 else (230, 120, 150))
        for x, y, c in (
            (4, 4, (220, 60, 70)),
            (8, 6, (252, 216, 40)),
            (11, 4, (70, 150, 220)),
            (5, 11, (80, 180, 110)),
            (10, 11, (240, 120, 180)),
            (13, 8, (252, 170, 50)),
        ):
            put(a, x, y, c)
            put(a, x + 1, y, shade(c, 0.80))
        return quantize(a)

    if name == "cake_side":
        a = blank()
        for y in range(16):
            for x in range(16):
                a[y, x] = (*shade((118, 68, 44), 0.90 + 0.15 * noise(x, y, seed)), 255)
        for x in range(16):
            drip = 3 + int(noise(x, 0, seed) * 2)
            if x % 7 == 0:
                drip += 2
            for y in range(0, min(8, drip)):
                c = (250, 238, 228) if y == 0 else (244, 226, 214)
                a[y, x] = (*shade(c, 1.05 if y == 0 else 0.95), 255)
        for cx in (3, 11):
            for dx, dy in ((0, -1), (0, 0), (1, 0), (0, 1)):
                a[6 + dy, cx + dx] = (190, 30, 40, 255)
            put(a, cx, 5, (240, 70, 80))
        for x in range(16):
            a[10, x] = (*shade((118, 68, 44), 0.75), 255)
        return quantize(a)

    if name == "cake_bottom":
        a = _theme_cube((110, 64, 42), seed, 0.10)
        for x in range(16):
            a[0, x] = (*shade((110, 64, 42), 1.18), 255)
            a[15, x] = (*shade((110, 64, 42), 0.72), 255)
        return quantize(a)

    if name == "honey_block_side" or name == "honey_block_top":
        a = _theme_cube((238, 170, 44), seed, 0.10)
        for cy in (4, 12):
            for cx in (4, 12):
                _hex_cell(a, cx, cy, (180, 110, 20))
                for dx, dy in ((0, -1), (1, 0), (0, 1), (-1, 0)):
                    put(a, cx + dx, cy + dy, (255, 214, 90))
        for x, y in ((2, 2), (3, 2), (2, 3)):
            put(a, x, y, (255, 245, 180))
        return quantize(a)

    if name == "sugar_cane":
        a = blank()
        for sx in (2, 7, 12):
            for y in range(16):
                for x in range(sx, sx + 3):
                    phase = (x + y * 2 + sx) % 6
                    c = (248, 244, 232) if phase < 2 else (220, 50, 60)
                    if x == sx:
                        c = shade(c, 0.80)
                    elif x == sx + 2:
                        c = shade(c, 1.10)
                    a[y, x] = (*c, 255)
            for dx, dy in ((1, 0), (2, 0), (3, 1)):
                put(a, sx + dx, dy, (80, 160, 70))
        return quantize(a)

    if name == "melon_side":
        a = blank()
        for y in range(16):
            for x in range(16):
                v = math.sin(x * 0.8 + math.sin(y * 0.4) * 1.5)
                base = (80, 150, 60)
                if v > 0.5:
                    base = (110, 190, 80)
                elif v < -0.5:
                    base = (50, 110, 40)
                a[y, x] = (*shade(base, 0.85 + 0.15 * noise(x, y, seed)), 255)
        for x, y in ((5, 5), (11, 10)):
            put(a, x, y, (240, 120, 140))
        return quantize(a)

    if name == "melon_top":
        a = blank()
        for y in range(16):
            for x in range(16):
                d = math.hypot(x - 7.5, y - 7.5)
                if d > 7.0:
                    c = (60, 120, 40)
                elif d > 5.5:
                    c = (100, 180, 70)
                else:
                    c = (245, 140, 160)
                if d <= 2.0:
                    c = (230, 80, 110)
                a[y, x] = (*shade(c, 0.92 + 0.12 * noise(x, y, seed)), 255)
        for x, y in ((8, 5), (5, 8), (10, 10)):
            put(a, x, y, (70, 40, 30))
        return quantize(a)

    # --- Pattern ----------------------------------------------------------
    if name.endswith("_wool"):
        base = avg_color(src)
        a = blank()
        for y in range(16):
            for x in range(16):
                k = 0.82 + 0.10 * ((x // 2 + y // 2) % 2) + 0.07 * noise(x, y, seed)
                if (x + y) % 8 < 1:
                    k *= 0.86
                if (x - y) % 8 < 1:
                    k *= 1.12
                if x in (0, 15) or y in (0, 15):
                    k = 0.72 if (x + y) % 2 else 1.18
                a[y, x] = (*shade(base, k), 255)
        return quantize(a)

    if name.endswith("_glazed_terracotta"):
        base = avg_color(src)
        a = blank()
        for y in range(16):
            for x in range(16):
                d = max(abs(x - 7.5), abs(y - 7.5))
                k = 0.78 + 0.12 * (int(d / 2.0) % 2)
                if abs(x - y) < 1 or abs(x + y - 15) < 1:
                    k = 1.18
                a[y, x] = (*shade(base, k), 255)
        for x, y in ((7, 7), (8, 7), (7, 8), (8, 8)):
            put(a, x, y, (252, 216, 40))
        return quantize(a)

    if name == "terracotta":
        base = avg_color(src)
        a = _theme_cube(base, seed, 0.12)
        for y in (2, 3, 12, 13):
            for x in range(16):
                c = shade(base, 0.75) if (x + y) % 4 < 2 else shade(base, 1.18)
                put(a, x, y, c)
        return quantize(a)

    if name == "red_terracotta":
        base = (178, 44, 40)
        a = _theme_cube(base, seed, 0.10)
        for y in (1, 2, 13, 14):
            for x in range(16):
                if (x // 2 + y) % 3 == 0:
                    put(a, x, y, (238, 190, 60))
                elif (x // 2 + y) % 3 == 1:
                    put(a, x, y, (220, 100, 70))
        for cx, cy in ((4, 6), (12, 10)):
            for dx, dy in ((0, 0), (1, 0), (2, 1), (2, 2), (1, 2), (0, 1)):
                put(a, cx + dx, cy + dy, (238, 190, 60))
        return quantize(a)

    # --- Greek ------------------------------------------------------------
    if name in (
        "quartz_block_side",
        "quartz_block_top",
        "quartz_block_bottom",
        "chiseled_quartz_block",
        "chiseled_quartz_block_top",
        "quartz_bricks",
        "quartz_pillar_side",
        "quartz_pillar_top",
        "calcite",
        "chiseled_stone_bricks",
    ):
        base = (238, 234, 224) if "quartz" in name else avg_color(src)
        if name == "chiseled_stone_bricks":
            base = (118, 118, 112)
        a = blank()
        for y in range(16):
            for x in range(16):
                v = math.sin(x * 0.7 + y * 0.35 + noise(x // 2, y // 2, seed) * 2.0)
                k = 0.93 + 0.05 * noise(x, y, seed)
                if abs(v) < 0.13:
                    k *= 0.88
                a[y, x] = (*shade(base, k), 255)
        if "pillar_side" in name:
            for y in range(16):
                for x in range(16):
                    a[y, x] = (*shade(base, 0.90 + 0.10 * ((x // 2) % 2)), 255)
            for x in range(16):
                a[0, x] = (*shade(base, 1.12), 255)
                a[15, x] = (*shade(base, 0.82), 255)
        if "pillar_top" in name:
            for y in range(16):
                for x in range(16):
                    d = max(abs(x - 7.5), abs(y - 7.5))
                    a[y, x] = (*shade(base, 0.82 + 0.10 * (int(d / 2) % 2)), 255)
        if "chiseled" in name or "bricks" in name:
            _meander(a, 1, (166, 158, 142))
            _meander(a, 13, (166, 158, 142))
            for x, y in ((7, 7), (8, 7), (7, 8), (8, 8)):
                put(a, x, y, (190, 180, 160))
            put(a, 8, 6, (210, 200, 180))
            put(a, 8, 9, (210, 200, 180))
        if name == "quartz_bricks":
            for y in (5, 10):
                for x in range(16):
                    put(a, x, y, (205, 200, 188))
            for x in (0, 8):
                for y in range(16):
                    put(a, x, y, (205, 200, 188))
        return quantize(a)

    # --- Egyptian ---------------------------------------------------------
    egypt_sand = (
        "sandstone",
        "cut_sandstone",
        "chiseled_sandstone",
        "sandstone_top",
        "sandstone_bottom",
        "red_sandstone",
        "cut_red_sandstone",
        "chiseled_red_sandstone",
        "red_sandstone_top",
        "red_sandstone_bottom",
        "sand",
        "red_sand",
        "gold_block",
        "lapis_block",
    )
    if name in egypt_sand:
        red = "red" in name
        base = (190, 110, 50) if red else (214, 182, 120)
        if name == "gold_block":
            base = (252, 216, 40)
        elif name == "lapis_block":
            base = (40, 80, 190)
        a = blank()
        for y in range(16):
            for x in range(16):
                if name in ("sand", "red_sand"):
                    k = 0.88 + 0.18 * noise(x, y, seed)
                else:
                    k = 0.92 + 0.08 * math.sin(y * 0.9 + noise(x // 2, y // 2, seed) * 1.2)
                a[y, x] = (*shade(base, k), 255)
        if name in ("chiseled_sandstone", "chiseled_red_sandstone"):
            for x in range(16):
                put(a, x, 0, (60, 80, 90))
                put(a, x, 15, (60, 80, 90))
            _ankh(a, 8, 8, (42, 78, 100) if not red else (80, 40, 30))
            for gx, gy in ((3, 4), (3, 9), (12, 4), (12, 9)):
                put(a, gx, gy, (190, 150, 60))
                put(a, gx + 1, gy, (190, 150, 60))
                put(a, gx, gy + 1, (190, 150, 60))
        elif name in ("cut_sandstone", "cut_red_sandstone"):
            for y in (3, 4, 11, 12):
                for x in range(16):
                    put(a, x, y, (60, 80, 90))
            for gx in range(2, 16, 4):
                put(a, gx, 3, (200, 160, 70))
                put(a, gx + 1, 4, (200, 160, 70))
                put(a, gx + 2, 3, (200, 160, 70))
        elif name == "gold_block":
            for y in range(3, 8):
                for x in range(16):
                    if (x + y) % 4 == 0:
                        c = (40, 80, 190)
                    elif (x + y) % 4 == 1:
                        c = (190, 50, 40)
                    else:
                        c = (252, 216, 40)
                    a[y, x] = (*c, 255)
            _ankh(a, 8, 10, (120, 80, 10), (60, 40, 10))
        elif name == "lapis_block":
            for x, y in ((3, 3), (12, 5), (5, 12), (11, 11)):
                put(a, x, y, (252, 216, 40))
            _ankh(a, 8, 8, (252, 216, 40), (120, 90, 20))
        return quantize(a)

    # --- Chinese ----------------------------------------------------------
    if name == "lantern":
        a = blank()
        for y in range(16):
            for x in range(16):
                al = int(src[y, x, 3])
                if al == 0:
                    continue
                if y <= 2:
                    c = (210, 160, 60)
                elif y in (3, 12):
                    c = (240, 190, 70)
                elif y >= 13:
                    c = (180, 40, 40)
                else:
                    k = 0.82 + 0.16 * math.cos((x - 7.5) * 0.7)
                    c = shade((210, 40, 40), k)
                    if x in (3, 7, 11):
                        c = shade(c, 0.70)
                    if 6 <= x <= 9 and 5 <= y <= 10:
                        c = (255, 180, 70)
                a[y, x] = (*c, al)
        return quantize(a)

    if name == "emerald_block":
        base = (40, 180, 110)
        a = _theme_cube(base, seed, 0.12)
        for cx, cy in ((4, 5), (12, 10)):
            for dx, dy in ((0, 0), (1, 0), (2, 1), (2, 2), (1, 2), (0, 1)):
                put(a, cx + dx, cy + dy, (120, 230, 160))
        for x, y in ((8, 3), (3, 12), (13, 4)):
            put(a, x, y, (252, 216, 40))
        return quantize(a)

    if name == "cherry_planks":
        base = (132, 60, 66)
        a = blank()
        for y in range(16):
            for x in range(16):
                k = 0.90 + 0.08 * noise(x, y, seed)
                if y % 4 == 3:
                    k *= 0.72
                if noise(x // 2, y, seed) > 0.82:
                    k *= 1.08
                a[y, x] = (*shade(base, k), 255)
        for cx, cy in ((4, 5), (11, 11)):
            for dx, dy in ((0, -1), (1, 0), (0, 1), (-1, 0)):
                put(a, cx + dx, cy + dy, (246, 190, 200))
            put(a, cx, cy, (252, 216, 80))
        return quantize(a)

    if name == "cherry_log":
        base = (90, 44, 48)
        a = blank()
        for y in range(16):
            for x in range(16):
                k = 0.82 + 0.14 * noise(x // 2, y, seed)
                if x % 5 == 0:
                    k *= 0.78
                a[y, x] = (*shade(base, k), 255)
        for cx, cy in ((5, 6), (12, 12)):
            for dx, dy in ((0, -1), (1, 0), (0, 1), (-1, 0)):
                put(a, cx + dx, cy + dy, (246, 190, 200))
            put(a, cx, cy, (252, 216, 80))
        return quantize(a)

    if name == "cherry_log_top":
        base = (150, 80, 80)
        a = blank()
        for y in range(16):
            for x in range(16):
                d = math.hypot(x - 7.5, y - 7.5)
                k = 0.82 + 0.12 * (int(d / 2) % 2)
                if d > 7:
                    k = 0.70
                a[y, x] = (*shade(base, k), 255)
        for cx, cy in ((8, 8),):
            for dx, dy in ((0, -1), (1, 0), (0, 1), (-1, 0)):
                put(a, cx + dx, cy + dy, (246, 190, 200))
            put(a, cx, cy, (252, 216, 80))
        return quantize(a)

    if name in ("bamboo_block", "bamboo_planks"):
        base = (120, 160, 70) if name == "bamboo_block" else (190, 160, 90)
        a = _theme_cube(base, seed, 0.12)
        if name == "bamboo_block":
            for y in (3, 8, 13):
                for x in range(16):
                    put(a, x, y, (80, 110, 40))
            for x in (0, 15):
                for y in range(16):
                    put(a, x, y, (90, 120, 50))
        else:
            for y in (3, 7, 11, 15):
                for x in range(16):
                    put(a, x, y, (130, 100, 55))
            for x in range(0, 16, 4):
                for y in range(16):
                    put(a, x, y, (210, 180, 110))
        return quantize(a)

    # --- Natural ----------------------------------------------------------
    if name == "moss_block":
        base = (80, 130, 50)
        a = _theme_cube(base, seed, 0.22)
        for x, y in ((3, 3), (12, 4), (5, 12), (10, 10), (7, 7)):
            put(a, x, y, (130, 190, 80))
        return quantize(a)

    if name == "clay":
        base = (158, 164, 176)
        a = _theme_cube(base, seed, 0.14)
        for x, y in ((4, 4), (10, 6), (7, 11)):
            put(a, x, y, (190, 196, 206))
        return quantize(a)

    if name in ("short_grass", "fern"):
        return _grass_sprite(seed, fern=(name == "fern"))

    if name in FLOWER_STYLES:
        petal, center = FLOWER_STYLES[name]
        return _flower_sprite(petal, center, seed)

    return None


def gen_theme_item(name: str, src: np.ndarray, seed: int) -> np.ndarray | None:
    if name == "cookie":
        return _cookie_item(seed)
    if name == "cake":
        return _cake_item(seed)
    if name == "paper":
        return _paper_item(seed)
    if name == "trident":
        return _trident_item(src)
    return None


def gen_rail_style(name: str, src: np.ndarray, seed: int) -> np.ndarray:
    """Restyle a vanilla rail while preserving its exact pixel/alpha layout.

    Keeping the vanilla silhouette is important: rail corners and straight
    sections must meet at precisely the same edge pixels or neighbouring
    tracks look broken even though the blockstate connection is valid.
    """
    style = (
        "powered"
        if "powered" in name
        else "detector"
        if "detector" in name
        else "activator"
        if "activator" in name
        else "normal"
    )
    if name.endswith("_on"):
        style += "_on"
    metal = {
        "powered": (236, 190, 54),
        "powered_on": (255, 230, 96),
        "detector": (192, 192, 198),
        "detector_on": (224, 224, 230),
        "activator": (192, 192, 198),
        "activator_on": (220, 220, 226),
    }.get(style, (192, 192, 198))
    a = blank(src.shape[1], src.shape[0])
    for y in range(src.shape[0]):
        for x in range(src.shape[1]):
            r, g, b, al = (int(v) for v in src[y, x])
            if al == 0:
                continue
            mx = max(r, g, b)
            mn = min(r, g, b)
            sat = mx - mn
            lum = 0.299 * r + 0.587 * g + 0.114 * b
            if r > 150 and r > g * 1.35 and r > b * 1.35:
                c = (196, 34, 34) if style.endswith("_on") else (148, 28, 32)
            elif r > 170 and g > 135 and b < 120:
                c = (254, 220, 70)
            elif sat < 26 and lum > 38:
                t = min(1.0, max(0.0, (lum - 38.0) / 170.0))
                c = mix(shade(metal, 0.58), shade(metal, 1.24), t)
            elif r >= g >= b and r > 55:
                t = min(1.0, max(0.0, lum / 180.0))
                c = mix((92, 62, 36), (176, 126, 72), t)
            else:
                c = (140, 110, 80)
            c = shade(c, 0.97 + 0.06 * noise(x, y, seed))
            a[y, x] = (*c, al)
    return quantize(a, dither=0)


def gen_candle(src: np.ndarray) -> np.ndarray:
    """Restyle the 26.3 candle strip without changing its 2x11 UV footprint.

    Candles use the top-left corner of the sheet, like the end rod.  Golden
    Days draws the candle in the centre instead, so using its pixels makes
    every candle (including coloured and lit variants) invisible.
    """
    out = source_style(
        src,
        warm=0.45,
        contrast=1.10,
        saturation=1.05,
        tinted=False,
        dither=0,
        outline=False,
        bevel_strength=0.0,
    )
    out[..., 3] = src[..., 3]
    return out


def gen_end_rod(src: np.ndarray) -> np.ndarray:
    """26.3 end rod: ivory shaft with a warm copper base.

    The model samples a very specific 6x16 corner of the sheet (the rod's
    sides use x=0..2, the base uses x=2..6).  An older centred-rod texture
    leaves those UVs transparent and makes the block invisible, so this is
    drawn directly into the vanilla silhouette instead of as a free sprite.
    """
    a = blank(src.shape[1], src.shape[0])
    ivory_top = (255, 250, 232)
    ivory_bottom = (232, 196, 138)
    base_light = (226, 168, 122)
    base_mid = (182, 118, 82)
    base_dark = (126, 78, 54)
    base_edge = (96, 58, 40)

    # Rod shaft: x=0..1 for y=0..14, with a left highlight and warm falloff.
    for y in range(15):
        t = y / 14.0
        c = mix(ivory_top, ivory_bottom, t)
        if y in (4, 9):
            c = shade(c, 0.94)
        elif y in (5, 10):
            c = shade(c, 1.03)
        put(a, 0, y, shade(c, 1.04))
        put(a, 1, y, shade(c, 0.86))

    # Rod top cap (up face of the thin shaft).
    put(a, 2, 0, (255, 252, 238))
    put(a, 3, 0, (250, 238, 206))
    put(a, 2, 1, (248, 232, 196))
    put(a, 3, 1, (238, 216, 168))

    # Base top/bottom face: a small beveled copper plate.
    plate = [
        (base_edge, base_mid, base_mid, base_edge),
        (base_mid, base_light, base_light, base_mid),
        (base_mid, base_light, base_light, base_mid),
        (base_edge, base_mid, base_mid, base_edge),
    ]
    for py, row in enumerate(plate):
        for px, c in enumerate(row):
            put(a, 2 + px, 2 + py, c)

    # Base sides (one-pixel UV strip) and the unused tail row.
    side = (base_light, base_mid, base_mid, base_dark)
    for px, c in enumerate(side):
        put(a, 2 + px, 6, c)
        put(a, 2 + px, 7, shade(c, 0.82))

    a[..., 3] = src[..., 3]
    return quantize(a, dither=0)


def generate_block(name: str, src: np.ndarray, frame: int = 0) -> np.ndarray:
    themed = gen_theme_block(name, src, seed_of(name))
    if themed is not None:
        return themed

    if name == "end_rod":
        return gen_end_rod(src)

    if name == "candle" or name == "candle_lit" or name.endswith("_candle") or name.endswith("_candle_lit"):
        return gen_candle(src)

    spec = classify_block(name, src)
    seed = seed_of(name)
    base = spec.base or avg_color(src)

    # Complex blocks keep their silhouette/detail; only the palette and
    # shading are restyled.  This is what makes furnaces, pistons, bookshelves,
    # beds, shulkers, etc. still recognisable.
    if spec.kind in ("source", "machine"):
        out = gen_source_block(
            src,
            seed,
            tinted=spec.tinted,
            bevel_strength=spec.bevel,
            outline=spec.outline,
            dither=spec.dither,
            warm=1.0,
            contrast=1.14 if spec.kind == "machine" else 1.16,
            saturation=1.04 if spec.kind == "machine" else 1.06,
        )
        if "water" in name and "overlay" in name:
            out = out.copy()
            out[..., 3] = np.minimum(out[..., 3], WATER_ALPHA)
        return out

    if spec.kind == "grass_top":
        out = gen_grass_top(seed, tinted=True)
    elif spec.kind == "grass_side":
        out = gen_grass_side(FIXED_COLOURS["dirt"], seed)
    elif spec.kind == "grass_overlay":
        out = gen_grass_overlay(seed)
    elif spec.kind == "grass_snow_side":
        out = gen_path_side(FIXED_COLOURS["dirt"], FIXED_COLOURS["snow"], seed)
    elif spec.kind == "path":
        out = gen_path(base, seed)
    elif spec.kind == "path_side":
        out = gen_path_side(FIXED_COLOURS["dirt"], spec.mineral or (170, 140, 90), seed)
    elif spec.kind == "farmland":
        out = gen_farmland(base, seed, moist=spec.stained)
    elif spec.kind == "podzol_top":
        out = gen_podzol(base, seed, top=True)
    elif spec.kind == "podzol_side":
        out = gen_podzol(base, seed, top=False)
    elif spec.kind == "mycelium_top":
        out = gen_mycelium(base, seed, top=True)
    elif spec.kind == "mycelium_side":
        out = gen_mycelium(base, seed, top=False)
    elif spec.kind == "nylium_top":
        out = gen_nylium(base, seed, top=True)
    elif spec.kind == "nylium_side":
        out = gen_nylium(base, seed, top=False)
    elif spec.kind == "soul":
        out = gen_soul(base, seed)
    elif spec.kind == "magma":
        out = gen_magma(base, seed, frame)
    elif spec.kind == "glowstone":
        out = gen_glowstone(base, seed)
    elif spec.kind == "sea_lantern":
        out = gen_sea_lantern(base, seed)
    elif spec.kind == "lamp":
        out = gen_lamp(base, seed, on=spec.stained)
    elif spec.kind == "hay":
        out = gen_hay(base, seed, top=spec.stained)
    elif spec.kind == "pumpkin":
        out = gen_pumpkin(base, seed, top=spec.stained)
    elif spec.kind == "melon":
        out = gen_melon(base, seed, top=spec.stained)
    elif spec.kind == "snow":
        out = gen_snow(base, seed)
    elif spec.kind == "ice":
        out = gen_ice(base, seed)
    elif spec.kind == "gravel":
        out = gen_gravel(base, seed)
    elif spec.kind == "moss":
        out = gen_moss(base, seed)
    elif spec.kind == "sponge":
        out = gen_sponge(base, seed)
    elif spec.kind == "honeycomb":
        out = gen_honeycomb(base, seed)
    elif spec.kind == "slime":
        out = gen_slime(base, seed)
    elif spec.kind == "bone":
        out = gen_bone(base, seed)
    elif spec.kind == "wart":
        out = gen_wart(base, seed)
    elif spec.kind == "froglight":
        out = gen_froglight(base, seed)
    elif spec.kind == "basalt":
        out = gen_basalt(base, seed, top=spec.stained)
    elif spec.kind == "deepslate":
        out = gen_deepslate(base, seed)
    elif spec.kind == "quartz":
        out = gen_quartz(base, seed)
    elif spec.kind == "concrete":
        out = gen_concrete(base, seed)
    elif spec.kind == "raw":
        out = gen_ore(base, spec.mineral or (200, 200, 200), seed)
    elif spec.kind == "dirt":
        out = gen_dirt(base, seed)
    elif spec.kind == "stone":
        out = gen_stone(base, seed)
    elif spec.kind == "cobble":
        out = gen_cobble(base, seed, mossy=spec.stained)
    elif spec.kind == "planks":
        out = gen_planks(base, seed)
    elif spec.kind == "log":
        out = gen_log(base, seed)
    elif spec.kind == "log_top":
        out = gen_log_top(base, seed)
    elif spec.kind == "bricks":
        out = gen_bricks(base, seed)
    elif spec.kind == "sand":
        out = gen_sand(base, seed)
    elif spec.kind == "sandstone":
        out = gen_sandstone(base, seed)
    elif spec.kind == "ore":
        out = gen_ore(base, spec.mineral or (200, 200, 200), seed)
    elif spec.kind == "metal":
        out = gen_metal(base, seed, gem=spec.gem)
    elif spec.kind == "wool":
        out = gen_wool(base, seed)
    elif spec.kind == "flat":
        out = gen_flat(base, seed)
    elif spec.kind == "terracotta":
        out = gen_terracotta(base, seed)
    elif spec.kind == "glass":
        out = gen_glass(base, seed, stained=spec.stained)
    elif spec.kind == "water":
        out = gen_water(seed, frame, flow=("flow" in name), tinted=spec.tinted)
        out = out.copy()
        out[..., 3] = np.minimum(out[..., 3], WATER_ALPHA)
    elif spec.kind == "lava":
        out = gen_lava(seed, frame)
    elif spec.kind == "leaves":
        out = gen_leaves(seed, tinted=spec.tinted, base=base)
    elif spec.kind == "coral":
        out = gen_coral(base, seed)
    elif spec.kind == "mushroom":
        out = gen_mushroom_block(base, seed)
    elif spec.kind == "rail":
        style = (
            "powered"
            if "powered" in name
            else "detector"
            if "detector" in name
            else "activator"
            if "activator" in name
            else "normal"
        )
        if name.endswith("_on"):
            style += "_on"
        out = gen_rail_style(name, src, seed)
    elif spec.kind == "door":
        out = gen_door(base, seed, top=spec.stained)
    elif spec.kind == "trapdoor":
        out = gen_trapdoor(base, seed)
    elif spec.kind == "fence":
        out = gen_fence(base, seed)
    else:
        return gen_source_block(
            src,
            seed,
            tinted=spec.tinted,
            bevel_strength=spec.bevel,
            outline=spec.outline,
            dither=spec.dither,
        )

    if spec.kind not in ("water", "lava", "glass"):
        out = bevel(out, spec.bevel, grid=spec.grid, tinted=spec.tinted)
    return quantize(out, dither=spec.dither)


# ---------------------------------------------------------------------------
# Item / entity / GUI styling
# ---------------------------------------------------------------------------


def generate_item(name: str, src: np.ndarray) -> np.ndarray:
    themed = gen_theme_item(name, src, seed_of(name))
    if themed is not None:
        return themed

    tinted = name.startswith("leather_") or name == "spawn_egg" or name.startswith("potion")
    out = source_style(
        src,
        warm=1.0,
        contrast=1.20,
        saturation=1.08,
        tinted=tinted,
        dither=4,
        outline=True,
        outline_strength=1.0,
        bevel_strength=0.0,
    )
    return out


def generate_entity(path: str, src: np.ndarray) -> np.ndarray:
    # ``path`` is the archive path so /baby/ sheets (villager, zombie
    # villager) are recognised too, not just *_baby.png names.
    name = Path(path).stem
    if _is_baby_entity_texture(path):
        # The vanilla cow sheets are almost black with tiny pink udder
        # pixels; give them a dedicated chocolate-and-cream ramp.  Every
        # other baby gets the generic warm shadow lift so no baby species is
        # left as an unreadable dark blob.
        if "cow" in name:
            return _restyle_baby_cow(src)
        return _restyle_baby(src, path)

    return source_style(
        src,
        warm=0.25,
        contrast=1.00,
        saturation=1.00,
        tinted=False,
        dither=0,
        outline=False,
        bevel_strength=0.0,
        palette=False,
    )


def generate_gui(name: str, src: np.ndarray) -> np.ndarray:
    return source_style(
        src,
        warm=0.65,
        contrast=1.02,
        saturation=0.98,
        tinted=False,
        dither=0,
        outline=False,
        bevel_strength=0.0,
    )


def generate_generic(name: str, src: np.ndarray) -> np.ndarray:
    return source_style(
        src,
        warm=0.8,
        contrast=1.10,
        saturation=1.02,
        tinted=False,
        dither=4,
        outline=False,
        bevel_strength=0.0,
    )


# ---------------------------------------------------------------------------
# Colormaps
# ---------------------------------------------------------------------------


def gen_colormap(kind: str, size: int = 256) -> np.ndarray:
    """Warm Tycoon grass / foliage / dry-foliage colormap."""
    if kind == "grass":
        dark = np.array((60, 100, 30), dtype=np.float32)
        light = np.array((150, 210, 90), dtype=np.float32)
    elif kind == "foliage":
        dark = np.array((45, 80, 25), dtype=np.float32)
        light = np.array((120, 180, 70), dtype=np.float32)
    else:  # dry_foliage
        dark = np.array((90, 90, 35), dtype=np.float32)
        light = np.array((190, 180, 90), dtype=np.float32)
    a = np.zeros((size, size, 4), dtype=np.uint8)
    for y in range(size):
        for x in range(size):
            t = (x / (size - 1)) * 0.65 + (y / (size - 1)) * 0.35
            n = noise(x // 8, y // 8, seed_of(kind))
            c = dark * (1 - t) + light * t
            c *= 0.94 + 0.12 * n
            a[y, x] = (clamp8(c[0]), clamp8(c[1]), clamp8(c[2]), 255)
    return quantize(a, dither=10)


# ---------------------------------------------------------------------------
# Source index
# ---------------------------------------------------------------------------


def _is_baby_entity_texture(name: str) -> bool:
    """Baby entity sheets follow the current model's UV layout.

    ``generate_entity`` receives only the file stem, while the source-priority
    code passes a full archive path, so accept both forms here.
    """
    base = name.rsplit("/", 1)[-1]
    return (
        "_baby" in base
        or "/baby/" in name
        or "/tadpole/" in name
        or base == "tadpole"
    )


def _vanilla_only_texture(name: str) -> bool:
    """Textures whose 26.3 UV layout changed from the old Golden Days sheet.

    The old trident entity sheet is the same 32x32 size but omits half of the
    new prong pixels and uses the old layout, so it renders as giant grey
    blocks on the 26.3 trident model.  Baby sheets have the same problem.
    Keep these sourced from the 26.3 jar regardless of pack priority.
    """
    base = name.rsplit("/", 1)[-1]
    is_candle = (
        base in ("candle.png", "candle_lit.png")
        or base.endswith("_candle.png")
        or base.endswith("_candle_lit.png")
    )
    return (
        _is_baby_entity_texture(name)
        or "/textures/entity/trident/" in name
        or name.endswith("/textures/item/trident.png")
        # Old packs draw these as centred strips, but the 26.3 models sample
        # the top-left corner of the sheet; the centred versions are invisible.
        or name.endswith("/textures/block/end_rod.png")
        or is_candle
    )


def _png_size(data: bytes) -> tuple[int, int] | None:
    """Read the IHDR dimensions from PNG bytes without decoding pixels."""
    if len(data) < 24 or data[:8] != b"\x89PNG\r\n\x1a\n" or data[12:16] != b"IHDR":
        return None
    return struct.unpack(">II", data[16:24])


def _png_alpha(data: bytes) -> bytes | None:
    """Return the raw alpha channel so two sheets' UV silhouettes can match."""
    try:
        with Image.open(io.BytesIO(data)) as im:
            return im.convert("RGBA").getchannel("A").tobytes()
    except Exception:
        return None


# Entity and item sheets are UV-mapped, so a replacement with different
# dimensions than the current client breaks the model (stretched, offset or
# black areas).  Older packs contain plenty of 2x-HD sheets; keep those out.
_DIMENSION_LOCKED = (
    "assets/minecraft/textures/entity/",
    "assets/minecraft/textures/models/",
    "assets/minecraft/textures/item/",
)

# A same-size sheet can still use an older UV silhouette (the Golden Days
# trident omits half the 26.3 prong pixels).  For entity/model sheets require
# the vanilla alpha layout too, otherwise the model samples empty pixels and
# renders as giant grey/green blocks.
_LAYOUT_LOCKED = (
    "assets/minecraft/textures/entity/",
    "assets/minecraft/textures/models/",
)


def _dimension_locked(name: str) -> bool:
    return name.startswith(_DIMENSION_LOCKED)


def _layout_locked(name: str) -> bool:
    return name.startswith(_LAYOUT_LOCKED)


class SourceIndex:
    def __init__(self) -> None:
        self.textures: dict[str, bytes] = {}
        self.metas: dict[str, bytes] = {}
        self.tex_priority: dict[str, int] = {}
        self.meta_priority: dict[str, int] = {}
        self.vanilla_dims: dict[str, tuple[int, int]] = {}
        self.vanilla_alpha: dict[str, bytes] = {}
        self.dim_skipped = 0
        self.layout_skipped = 0

    def _compatible(self, name: str, data: bytes) -> bool:
        """Reject UV-mapped replacements that vanilla's model cannot sample.

        Matching dimensions are not enough: 26.3 changed several entity UV
        layouts while keeping the same sheet size.  A source that leaves a
        vanilla-opaque pixel transparent makes the model sample nothing there
        (the old trident is the clearest example).  Extra opaque pixels are
        harmless, so only require the vanilla silhouette to be covered.
        """
        if not _dimension_locked(name):
            return True
        expected = self.vanilla_dims.get(name)
        if expected is None:
            return True
        size = _png_size(data)
        if size is not None and size != expected:
            self.dim_skipped += 1
            return False
        if _layout_locked(name):
            kept = self.vanilla_alpha.get(name)
            alpha = _png_alpha(data)
            if kept is not None and alpha is not None and len(kept) == len(alpha):
                v = np.frombuffer(kept, dtype=np.uint8)
                s = np.frombuffer(alpha, dtype=np.uint8)
                if np.any((v > 0) & (s == 0)):
                    self.layout_skipped += 1
                    return False
        return True

    def add_zip(self, path: Path, priority: int) -> None:
        if not path.exists():
            print(f"  [skip] missing source: {path}")
            return
        print(f"  [load] {path.name} (priority {priority})")
        with zipfile.ZipFile(path) as z:
            for info in z.infolist():
                name = info.filename
                if not name.startswith("assets/minecraft/textures/"):
                    continue
                if name.endswith(".png"):
                    # Old packs can ship pre-26.x baby/trident sheets whose
                    # UVs no longer match the current models.
                    if priority > 1 and _vanilla_only_texture(name):
                        continue
                    data = z.read(info)
                    if priority > 1 and not self._compatible(name, data):
                        continue
                    if priority > self.tex_priority.get(name, -1):
                        self.textures[name] = data
                        self.tex_priority[name] = priority
                elif name.endswith(".mcmeta"):
                    if priority > self.meta_priority.get(name, -1):
                        self.metas[name] = z.read(info)
                        self.meta_priority[name] = priority

    def add_jar(self, path: Path, priority: int) -> None:
        if not path.exists():
            print(f"  [skip] missing client jar: {path}")
            return
        print(f"  [load] {path.name} (priority {priority})")
        with zipfile.ZipFile(path) as z:
            for info in z.infolist():
                name = info.filename
                if not name.startswith("assets/minecraft/textures/"):
                    continue
                if name.endswith(".png"):
                    if priority > 1 and _vanilla_only_texture(name):
                        continue
                    data = z.read(info)
                    if priority == 1:
                        size = _png_size(data)
                        if size is not None:
                            self.vanilla_dims[name] = size
                        if _layout_locked(name):
                            alpha = _png_alpha(data)
                            if alpha is not None:
                                self.vanilla_alpha[name] = alpha
                    elif not self._compatible(name, data):
                        continue
                    if priority > self.tex_priority.get(name, -1):
                        self.textures[name] = data
                        self.tex_priority[name] = priority
                elif name.endswith(".mcmeta"):
                    if priority > self.meta_priority.get(name, -1):
                        self.metas[name] = z.read(info)
                        self.meta_priority[name] = priority

    def get(self, path: str) -> bytes | None:
        return self.textures.get(path)

    def get_meta(self, path: str) -> bytes | None:
        return self.metas.get(path)


# ---------------------------------------------------------------------------
# Texture processing
# ---------------------------------------------------------------------------


def _frame_layout(w: int, h: int) -> tuple[int, int, int, str]:
    """Return (frame_w, frame_h, frames, orientation)."""
    if h > w and h % w == 0:
        return w, w, h // w, "vertical"
    if w > h and w % h == 0:
        return h, h, w // h, "horizontal"
    return w, h, 1, "single"


def _resize_frame(frame: Image.Image, target: int = 16) -> Image.Image:
    if frame.size == (target, target):
        return frame
    return frame.resize((target, target), Image.Resampling.BOX)


def _adjust_mcmeta(
    data: bytes,
    old_w: int,
    old_h: int,
    new_w: int,
    new_h: int,
) -> bytes:
    try:
        j = json.loads(data)
    except Exception:
        return data
    anim = j.get("animation")
    if isinstance(anim, dict):
        if new_w != old_w:
            anim["width"] = new_w
        if new_h != old_h:
            anim["height"] = new_h
        anim["interpolate"] = False
    return json.dumps(j, indent=2, ensure_ascii=False).encode("utf-8")


def _sanitize_animation(data: bytes, w: int, h: int) -> bytes:
    """Drop frame indices that point past the end of a sprite sheet."""
    try:
        j = json.loads(data)
    except Exception:
        return data
    anim = j.get("animation")
    if not isinstance(anim, dict):
        return data
    fh = anim.get("height")
    fw = anim.get("width")
    if isinstance(fh, int) and fh > 0 and h % fh == 0:
        avail = h // fh
    elif isinstance(fw, int) and fw > 0 and w % fw == 0:
        avail = w // fw
    elif h % w == 0:
        avail = h // w
    elif w % h == 0:
        avail = w // h
    else:
        avail = 1
    frames = anim.get("frames")
    if frames:
        idx = [f if isinstance(f, int) else f.get("index", 0) for f in frames]
        if idx and max(idx) >= avail:
            anim.pop("frames", None)
            anim.pop("height", None)
            if avail <= 1:
                j.pop("animation", None)
    return json.dumps(j, indent=2, ensure_ascii=False).encode("utf-8")


def process_texture(
    rel_path: str,
    data: bytes,
    meta: bytes | None,
    *,
    seed: int,
    keep_resolution: bool = True,
) -> tuple[bytes, bytes | None, str]:
    """Return (png_bytes, mcmeta_bytes, note)."""
    name = Path(rel_path).stem
    cat = "misc"
    if "/textures/block/" in rel_path:
        cat = "block"
    elif "/textures/item/" in rel_path:
        cat = "item"
    elif "/textures/entity/" in rel_path or "/textures/models/" in rel_path:
        cat = "entity"
    elif "/textures/gui/" in rel_path:
        cat = "gui"
    elif "/textures/particle/" in rel_path:
        cat = "particle"
    elif "/textures/environment/" in rel_path:
        cat = "environment"
    elif "/textures/painting/" in rel_path:
        cat = "painting"
    elif "/textures/colormap/" in rel_path:
        cat = "colormap"
    elif "/textures/effect/" in rel_path:
        cat = "effect"
    elif "/textures/map/" in rel_path:
        cat = "map"
    elif "/textures/font/" in rel_path:
        cat = "font"
    elif "/textures/palettes/" in rel_path or "/textures/trims/" in rel_path:
        cat = "data"

    # Fonts, trim palettes and map icons are functional; keep them unchanged.
    if cat in ("font", "data", "map"):
        return data, meta, f"{cat}:copied"

    im = Image.open(io.BytesIO(data)).convert("RGBA")
    w, h = im.size
    fw, fh, frames, orient = _frame_layout(w, h)

    # Colormaps get a custom warm gradient.
    if cat == "colormap":
        kind = name.replace(".png", "")
        if kind in ("grass", "foliage", "dry_foliage"):
            out = gen_colormap(kind)
            return _png_bytes(out), meta, "colormap:generated"
        # Other colormaps: palette-remap.
        arr = np.asarray(im)
        arr = quantize(arr, dither=4)
        return _png_bytes(arr), meta, "colormap:styled"

    # Animated block/item textures: process each frame.
    if cat in ("block", "item") and frames > 1:
        target = 16 if not keep_resolution or cat == "block" else fw
        out_frames = []
        for i in range(frames):
            if orient == "vertical":
                box = (0, i * fh, fw, (i + 1) * fh)
            else:
                box = (i * fw, 0, (i + 1) * fw, fh)
            frame = im.crop(box)
            if target and frame.size != (target, target):
                frame = _resize_frame(frame, target)
            arr = np.asarray(frame)
            if cat == "block":
                out = generate_block(name, arr, frame=i)
            else:
                out = generate_item(name, arr)
            out_frames.append(out)
        if orient == "vertical":
            stacked = np.vstack(out_frames)
        else:
            stacked = np.hstack(out_frames)
        new_meta = None
        if meta:
            new_meta = _adjust_mcmeta(meta, fw, fh, target, target)
        return _png_bytes(stacked), new_meta, f"{cat}:animated"

    # Static textures.
    if cat == "block":
        if keep_resolution:
            target = 16
        else:
            target = 16
        if (w, h) != (target, target):
            im = _resize_frame(im, target)
        arr = np.asarray(im)
        out = generate_block(name, arr)
        new_meta = _adjust_mcmeta(meta, w, h, target, target) if meta else None
        # Golden Days ships 16x16 magma with three-frame metadata. Build the
        # full strip so the animation is valid and actually moves.
        if name == "magma" and meta:
            try:
                j = json.loads(meta)
                anim = j.get("animation", {})
                frames = anim.get("frames")
                if frames:
                    idx = [
                        f if isinstance(f, int) else f.get("index", 0)
                        for f in frames
                    ]
                    n = max(idx) + 1
                    if n > 1:
                        out = np.vstack(
                            [generate_block(name, arr, frame=i) for i in range(n)]
                        )
                        new_meta = json.dumps(
                            {
                                "animation": {
                                    "frametime": anim.get("frametime", 8),
                                    "interpolate": False,
                                    "frames": list(range(n)),
                                }
                            },
                            indent=2,
                        ).encode("utf-8")
            except Exception:
                pass
        return _png_bytes(out), new_meta, "block:generated"

    if cat == "item":
        if (w, h) != (16, 16):
            im = _resize_frame(im, 16)
        arr = np.asarray(im)
        out = generate_item(name, arr)
        new_meta = _adjust_mcmeta(meta, w, h, 16, 16) if meta else None
        return _png_bytes(out), new_meta, "item:styled"

    if cat == "entity":
        arr = np.asarray(im)
        out = generate_entity(rel_path, arr)
        return _png_bytes(out), meta, "entity:styled"

    if cat == "gui":
        arr = np.asarray(im)
        out = generate_gui(name, arr)
        if meta:
            meta = _sanitize_animation(meta, w, h)
        return _png_bytes(out), meta, "gui:styled"

    if cat == "particle":
        arr = np.asarray(im)
        out = source_style(arr, warm=0.8, contrast=1.12, saturation=1.05, dither=2)
        return _png_bytes(out), meta, "particle:styled"

    if cat == "environment":
        if name == "sun":
            return _png_bytes(gen_sun()), meta, "environment:sun"
        if name in (
            "new_moon",
            "waxing_crescent",
            "first_quarter",
            "waxing_gibbous",
            "full_moon",
            "waning_gibbous",
            "third_quarter",
            "waning_crescent",
        ):
            return _png_bytes(gen_moon(name)), meta, "environment:moon"
        arr = np.asarray(im)
        out = source_style(arr, warm=0.7, contrast=1.10, saturation=1.03, dither=2)
        return _png_bytes(out), meta, "environment:styled"

    if cat == "painting":
        arr = np.asarray(im)
        out = source_style(arr, warm=0.9, contrast=1.05, saturation=1.02, dither=4)
        return _png_bytes(out), meta, "painting:styled"

    if cat == "effect":
        arr = np.asarray(im)
        out = source_style(arr, warm=0.7, contrast=1.10, saturation=1.05, dither=2)
        return _png_bytes(out), meta, "effect:styled"

    arr = np.asarray(im)
    out = generate_generic(name, arr)
    return _png_bytes(out), meta, "misc:styled"


def _png_bytes(a: np.ndarray) -> bytes:
    buf = io.BytesIO()
    Image.fromarray(a, "RGBA").save(buf, format="PNG", optimize=True)
    return buf.getvalue()


# ---------------------------------------------------------------------------
# Pack icon / previews
# ---------------------------------------------------------------------------


def _sample_face(
    tex: np.ndarray,
    size: int,
    *,
    shade_k: float = 1.0,
) -> np.ndarray:
    im = Image.fromarray(tex, "RGBA").resize((size, size), Image.Resampling.NEAREST)
    a = np.asarray(im).astype(np.float32)
    a[..., :3] *= shade_k
    return np.clip(a, 0, 255).astype(np.uint8)


def _iso_cube(
    canvas: Image.Image,
    cx: int,
    cy: int,
    size: int,
    top: np.ndarray,
    left: np.ndarray,
    right: np.ndarray,
) -> None:
    """Draw a simple 2:1 isometric cube with three textured faces."""
    w = size
    h = size // 2
    ch = size // 2
    # Polygons (x, y).
    top_poly = [(cx, cy - h), (cx + w, cy), (cx, cy + h), (cx - w, cy)]
    left_poly = [(cx - w, cy), (cx, cy + h), (cx, cy + h + ch), (cx - w, cy + ch)]
    right_poly = [(cx, cy + h), (cx + w, cy), (cx + w, cy + ch), (cx, cy + h + ch)]

    def fill_poly(poly, tex, shade_k):
        xs = [p[0] for p in poly]
        ys = [p[1] for p in poly]
        x0, x1 = max(0, min(xs)), min(canvas.width, max(xs) + 1)
        y0, y1 = max(0, min(ys)), min(canvas.height, max(ys) + 1)
        if x0 >= x1 or y0 >= y1:
            return
        patch = canvas.crop((x0, y0, x1, y1))
        arr = np.asarray(patch).astype(np.float32)
        src = _sample_face(tex, size, shade_k=shade_k)
        # Inverse bilinear-ish mapping via barycentric coordinates of two triangles.
        p0, p1, p2, p3 = poly
        for yy in range(y0, y1):
            for xx in range(x0, x1):
                # Point in polygon (ray casting).
                inside = False
                j = len(poly) - 1
                for i in range(len(poly)):
                    xi, yi = poly[i]
                    xj, yj = poly[j]
                    if ((yi > yy) != (yj > yy)) and (
                        xx < (xj - xi) * (yy - yi) / (yj - yi + 1e-9) + xi
                    ):
                        inside = not inside
                    j = i
                if not inside:
                    continue
                # Map using the bounding parallelogram (top face is a diamond,
                # sides are parallelograms; this is a cheap approximation).
                if poly is top_poly:
                    u = (xx - (cx - w)) / (2 * w)
                    v = (yy - (cy - h)) / (2 * h)
                    u = min(1, max(0, u + (v - 0.5) * 0.0))
                    v = min(1, max(0, v))
                else:
                    u = (xx - (cx - w)) / (2 * w)
                    v = (yy - (cy - h)) / (2 * h)
                    u = min(1, max(0, u))
                    v = min(1, max(0, v))
                tx = min(size - 1, int(u * size))
                ty = min(size - 1, int(v * size))
                arr[yy - y0, xx - x0, :3] = src[ty, tx, :3]
                arr[yy - y0, xx - x0, 3] = 255
        canvas.paste(Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), "RGBA"), (x0, y0))

    fill_poly(top_poly, top, 1.12)
    fill_poly(left_poly, left, 0.82)
    fill_poly(right_poly, right, 0.62)


def make_pack_png(index: SourceIndex) -> bytes:
    """Generate a 128x128 isometric pack icon."""
    canvas = Image.new("RGBA", (128, 128), (36, 30, 24, 255))
    # Background grid.
    for y in range(0, 128, 8):
        for x in range(0, 128, 8):
            if (x // 8 + y // 8) % 2 == 0:
                canvas.paste(Image.new("RGBA", (8, 8), (44, 38, 30, 255)), (x, y))

    def tex(name: str, fallback: tuple[int, int, int]) -> np.ndarray:
        p = f"assets/minecraft/textures/block/{name}.png"
        raw = index.get(p)
        if raw:
            try:
                return np.asarray(Image.open(io.BytesIO(raw)).convert("RGBA"))
            except Exception:
                pass
        a = blank()
        a[:, :] = (*fallback, 255)
        return a

    grass = tex("grass_block_top", (100, 160, 60))
    dirt = tex("dirt", (120, 84, 56))
    stone = tex("stone", (120, 118, 112))
    planks = tex("oak_planks", (178, 140, 86))
    leaves = tex("oak_leaves", (60, 120, 50))
    bricks = tex("bricks", (150, 80, 60))

    # Ground tiles.
    _iso_cube(canvas, 64, 88, 34, grass, dirt, dirt)
    _iso_cube(canvas, 32, 104, 24, grass, dirt, dirt)
    _iso_cube(canvas, 96, 104, 24, grass, dirt, dirt)
    # A little house.
    _iso_cube(canvas, 64, 60, 24, bricks, planks, planks)
    _iso_cube(canvas, 64, 44, 16, bricks, bricks, bricks)
    # A tree.
    _iso_cube(canvas, 96, 68, 12, leaves, leaves, leaves)
    _iso_cube(canvas, 96, 58, 10, leaves, leaves, leaves)
    _iso_cube(canvas, 96, 74, 6, planks, planks, planks)
    # A stone path.
    _iso_cube(canvas, 32, 84, 12, stone, stone, stone)

    buf = io.BytesIO()
    canvas.save(buf, format="PNG", optimize=True)
    return buf.getvalue()


def make_preview(
    index: SourceIndex,
    out_path: Path,
    *,
    kind: str = "blocks",
    scale: int = 5,
) -> None:
    """Contact sheet preview with tint simulation for tinted textures."""
    if kind == "blocks":
        names = [
            "grass_block_top", "grass_block_side", "grass_block_snow", "dirt", "stone",
            "cobblestone", "oak_planks", "spruce_planks", "birch_planks", "oak_log",
            "oak_log_top", "sand", "sandstone", "bricks", "stone_bricks", "deepslate",
            "tuff", "oak_leaves", "cherry_leaves", "glass", "water_still", "lava_still",
            "iron_block", "gold_block", "diamond_block", "emerald_block", "coal_ore",
            "iron_ore", "gold_ore", "diamond_ore", "redstone_ore", "copper_ore",
            "white_wool", "red_wool", "blue_wool", "green_wool", "black_wool",
            "white_concrete", "red_concrete", "blue_concrete", "terracotta",
            "snow", "ice", "obsidian", "netherrack", "end_stone", "purpur_block",
            "prismarine", "crimson_planks", "warped_planks", "moss_block",
            "gravel", "clay", "bamboo_planks", "cherry_planks", "mangrove_planks",
            "calcite", "basalt_side", "basalt_top", "blackstone", "amethyst_block",
            "sculk", "mud_bricks", "nether_bricks", "red_nether_bricks",
            "copper_block", "oxidized_copper", "quartz_block", "dirt_path_top",
            "farmland", "podzol_top", "mycelium_top", "crimson_nylium",
            "warped_nylium", "soul_sand", "magma", "glowstone", "sea_lantern",
            "honeycomb_block", "bone_block_side", "dripstone_block",
            "redstone_lamp", "redstone_lamp_on", "rail", "rail_corner",
            "powered_rail", "detector_rail", "oak_door_top", "oak_trapdoor",
            "iron_trapdoor", "stonecutter_saw", "furnace_front",
            "crafting_table_top", "bookshelf", "target_side", "tnt_side",
            "lantern", "chain",
        ]
        cols = 10
        cell = 16 * scale
        gap = 6
        rows = (len(names) + cols - 1) // cols
        sheet = Image.new("RGBA", (cols * (cell + gap) + gap, rows * (cell + gap) + gap), (36, 30, 24, 255))
        for i, n in enumerate(names):
            raw = index.get(f"assets/minecraft/textures/block/{n}.png")
            if not raw:
                continue
            src = np.asarray(Image.open(io.BytesIO(raw)).convert("RGBA"))
            out = generate_block(n, src)
            if n in GRAYSCALE_BLOCKS and n not in ("stonecutter_saw", "powder_snow"):
                tint = (110, 170, 70)
                if "water" in n:
                    tint = (60, 110, 190)
                elif "redstone" in n:
                    tint = (220, 44, 30)
                out = out.copy()
                out[..., :3] = np.clip(out[..., :3].astype(np.float32) * np.array(tint) / 255.0, 0, 255).astype(np.uint8)
            im = Image.fromarray(out, "RGBA").resize((cell, cell), Image.Resampling.NEAREST)
            x = gap + (i % cols) * (cell + gap)
            y = gap + (i // cols) * (cell + gap)
            sheet.alpha_composite(im, (x, y))
        sheet.convert("RGB").save(out_path)
        return

    if kind == "items":
        names = [
            "wooden_pickaxe", "stone_pickaxe", "iron_pickaxe", "golden_pickaxe", "diamond_pickaxe",
            "netherite_pickaxe", "wooden_axe", "iron_axe", "diamond_axe", "wooden_sword",
            "iron_sword", "diamond_sword", "netherite_sword", "bow", "arrow",
            "iron_helmet", "iron_chestplate", "iron_leggings", "iron_boots",
            "diamond_helmet", "diamond_chestplate", "diamond_leggings", "diamond_boots",
            "apple", "bread", "cooked_beef", "golden_apple", "carrot", "wheat",
            "coal", "iron_ingot", "gold_ingot", "copper_ingot", "diamond", "emerald",
            "lapis_lazuli", "redstone", "quartz", "amethyst_shard", "netherite_ingot",
            "stick", "string", "feather", "flint", "leather", "paper", "book",
            "potion", "glass_bottle", "bucket", "water_bucket", "lava_bucket",
            "compass", "clock", "map", "shears", "flint_and_steel", "torch",
            "oak_boat", "minecart", "chest_minecart", "furnace_minecart",
            "oak_door", "oak_sign", "painting", "item_frame",
        ]
        cols = 8
        cell = 16 * scale
        gap = 6
        rows = (len(names) + cols - 1) // cols
        sheet = Image.new("RGBA", (cols * (cell + gap) + gap, rows * (cell + gap) + gap), (36, 30, 24, 255))
        for i, n in enumerate(names):
            raw = index.get(f"assets/minecraft/textures/item/{n}.png")
            if not raw:
                continue
            src = np.asarray(Image.open(io.BytesIO(raw)).convert("RGBA"))
            out = generate_item(n, src)
            im = Image.fromarray(out, "RGBA").resize((cell, cell), Image.Resampling.NEAREST)
            x = gap + (i % cols) * (cell + gap)
            y = gap + (i // cols) * (cell + gap)
            sheet.alpha_composite(im, (x, y))
        sheet.convert("RGB").save(out_path)
        return

    if kind == "palette":
        cell = 24
        sheet = Image.new("RGB", (16 * cell, 16 * cell), (0, 0, 0))
        for i, c in enumerate(PALETTE):
            x = (i % 16) * cell
            y = (i // 16) * cell
            sheet.paste(Image.new("RGB", (cell, cell), c), (x, y))
        sheet.save(out_path)


# ---------------------------------------------------------------------------
# Pack writing
# ---------------------------------------------------------------------------


def write_pack(
    index: SourceIndex,
    out_dir: Path,
    *,
    only: set[str] | None = None,
    limit: int | None = None,
    keep_resolution: bool = True,
    progress: bool = True,
) -> dict[str, int]:
    out_dir.mkdir(parents=True, exist_ok=True)
    assets_dir = out_dir / "assets/minecraft/textures"
    assets_dir.mkdir(parents=True, exist_ok=True)

    # pack.mcmeta
    # Minecraft 26.3 rejects `supported_formats` for pack formats >= 65;
    # the modern range keys are min_format / max_format.
    mcmeta = {
        "pack": {
            "description": PACK_DESCRIPTION,
            "pack_format": PACK_FORMAT,
            "min_format": PACK_FORMAT,
            "max_format": PACK_FORMAT,
        }
    }
    (out_dir / "pack.mcmeta").write_text(
        json.dumps(mcmeta, indent=2, ensure_ascii=False), encoding="utf-8"
    )

    # pack.png
    (out_dir / "pack.png").write_bytes(make_pack_png(index))

    counts: dict[str, int] = {}
    paths = sorted(index.textures)
    if only:
        paths = [p for p in paths if any(f"/textures/{o}/" in p for o in only)]
    if limit:
        paths = paths[:limit]

    total = len(paths)
    for i, rel in enumerate(paths):
        data = index.get(rel)
        if data is None:
            continue
        meta = index.get_meta(rel + ".mcmeta")
        try:
            out_png, out_meta, note = process_texture(
                rel, data, meta, seed=0, keep_resolution=keep_resolution
            )
        except Exception as e:
            print(f"  [warn] {rel}: {e}")
            continue
        dest = out_dir / rel
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(out_png)
        if out_meta:
            dest.with_name(dest.name + ".mcmeta").write_bytes(out_meta)
        counts[note] = counts.get(note, 0) + 1
        if progress and (i + 1) % 200 == 0:
            print(f"  {i + 1}/{total} textures...")

    # Copy functional data textures that we skipped (font, trim palettes, map icons).
    for rel in sorted(index.textures):
        if only and not any(f"/textures/{o}/" in rel for o in only):
            continue
        if "/textures/font/" in rel or "/textures/palettes/" in rel or "/textures/trims/" in rel or "/textures/map/" in rel:
            dest = out_dir / rel
            if not dest.exists():
                dest.parent.mkdir(parents=True, exist_ok=True)
                dest.write_bytes(index.get(rel))
                if index.get_meta(rel + ".mcmeta"):
                    dest.with_name(dest.name + ".mcmeta").write_bytes(index.get_meta(rel + ".mcmeta"))

    # Some 26.3 models (and a few mods) still reference the old infested
    # block textures directly. Without these aliases the model loader falls
    # back to the black/magenta missing-texture checkerboard.
    block_dir = out_dir / "assets/minecraft/textures/block"
    aliases = {
        "infested_stone": "stone",
        "infested_cobblestone": "cobblestone",
        "infested_stone_bricks": "stone_bricks",
        "infested_mossy_stone_bricks": "mossy_stone_bricks",
        "infested_cracked_stone_bricks": "cracked_stone_bricks",
        "infested_chiseled_stone_bricks": "chiseled_stone_bricks",
        "infested_deepslate": "deepslate",
    }
    for dst, src_name in aliases.items():
        src_path = block_dir / f"{src_name}.png"
        dst_path = block_dir / f"{dst}.png"
        if src_path.exists() and not dst_path.exists():
            dst_path.write_bytes(src_path.read_bytes())

    # Some older models/mods still ask for the pre-26.3 flat trident path.
    # Point it at the corrected 26.3-layout sheet instead of Golden Days'
    # old prong layout.
    trident_dir = out_dir / "assets/minecraft/textures/entity/trident"
    new_trident = trident_dir / "trident.png"
    old_trident = out_dir / "assets/minecraft/textures/entity/trident.png"
    if new_trident.exists():
        old_trident.write_bytes(new_trident.read_bytes())

    return counts


def zip_pack(src_dir: Path, zip_path: Path) -> None:
    zip_path.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        for root, dirs, files in os.walk(src_dir):
            dirs.sort()
            for f in sorted(files):
                p = Path(root) / f
                arc = p.relative_to(src_dir).as_posix()
                z.write(p, arc)
    print(f"  wrote {zip_path} ({zip_path.stat().st_size / 1024 / 1024:.1f} MB)")


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------


def build_index(args: argparse.Namespace) -> SourceIndex:
    idx = SourceIndex()
    print("Loading source textures:")
    idx.add_jar(Path(args.client_jar), 1)
    idx.add_zip(Path(args.base_zip), 2)
    idx.add_zip(Path(args.alpha_zip), 3)
    if not idx.textures:
        raise SystemExit(
            "No textures found. Check --client-jar / --base-zip / --alpha-zip."
        )
    print(f"  {len(idx.textures)} texture paths, {len(idx.metas)} mcmeta files")
    if idx.dim_skipped:
        print(
            "  kept vanilla size for "
            f"{idx.dim_skipped} entity/item source texture(s)"
        )
    if idx.layout_skipped:
        print(
            "  kept vanilla UV layout for "
            f"{idx.layout_skipped} entity/model source texture(s)"
        )
    return idx


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", type=Path, default=DEFAULT_OUT, help="output pack directory")
    ap.add_argument("--zip", type=Path, default=DEFAULT_ZIP, help="output zip")
    ap.add_argument("--install-zip", type=Path, default=DEFAULT_INSTALL_ZIP, help="copy of the zip in the PrismLauncher resourcepacks folder")
    ap.add_argument("--client-jar", type=Path, default=DEFAULT_CLIENT_JAR)
    ap.add_argument("--base-zip", type=Path, default=DEFAULT_BASE_ZIP)
    ap.add_argument("--alpha-zip", type=Path, default=DEFAULT_ALPHA_ZIP)
    ap.add_argument("--only", type=str, default="", help="comma-separated categories: block,item,entity,gui,particle,environment,painting")
    ap.add_argument("--limit", type=int, default=0, help="limit number of textures (debug)")
    ap.add_argument("--no-zip", action="store_true", help="do not create the zip")
    ap.add_argument("--no-install", action="store_true", help="do not copy the zip to the resourcepacks folder")
    ap.add_argument("--preview", action="store_true", help="write preview contact sheets")
    ap.add_argument("--keep-res", action="store_true", help="keep source resolution for non-block textures (default)")
    ap.add_argument("--low-res", action="store_true", help="force 16x16 for block textures (default)")
    args = ap.parse_args(argv)

    only = {s.strip() for s in args.only.split(",") if s.strip()} or None
    index = build_index(args)

    print(f"Generating pack in {args.out}")
    counts = write_pack(
        index,
        args.out,
        only=only,
        limit=args.limit or None,
        keep_resolution=not args.low_res,
    )
    print("  categories:", ", ".join(f"{k}={v}" for k, v in sorted(counts.items())))

    if args.preview:
        print("Writing previews:")
        preview_dir = args.out.parent
        preview_dir.mkdir(parents=True, exist_ok=True)
        make_preview(index, preview_dir / "preview_blocks.png", kind="blocks")
        make_preview(index, preview_dir / "preview_items.png", kind="items")
        make_preview(index, preview_dir / "preview_palette.png", kind="palette")
        print(f"  {preview_dir / 'preview_blocks.png'}")
        print(f"  {preview_dir / 'preview_items.png'}")
        print(f"  {preview_dir / 'preview_palette.png'}")

    if not args.no_zip:
        print("Zipping:")
        zip_pack(args.out, args.zip)
        if not args.no_install and args.install_zip:
            args.install_zip.parent.mkdir(parents=True, exist_ok=True)
            import shutil
            shutil.copy2(args.zip, args.install_zip)
            print(f"  installed {args.install_zip}")

    print("Done.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
