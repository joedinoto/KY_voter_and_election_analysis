#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Created on Sun Dec 20 13:08:37 2026

@author: linuxlaptop
"""

import re
from PIL import Image, ImageOps

OCR_CHAR_MAP = str.maketrans({
    "O": "0", "o": "0", "Q": "0", "D": "0", "°": "0",
    "I": "1", "l": "1", "|": "1", "!": "1",
    "Z": "2", "z": "2",
    "S": "5", "s": "5",
    "G": "6", "b": "6",
    "B": "8",
})

def preprocess_scan(img: Image.Image) -> Image.Image:
    """Converts to grayscale and enhances contrast without erasing faint digits."""
    gray = ImageOps.grayscale(img)
    return ImageOps.autocontrast(gray, cutoff=1)

def clean_ocr_int(token: str):
    """Converts a noisy OCR numeric token into an integer, or returns None."""
    cleaned = token.translate(OCR_CHAR_MAP)
    digits = re.sub(r"[^0-9]", "", cleaned)
    return int(digits) if digits else None

def parse_sbn_ocr_line(ln: str, max_reg: int = 600_000):
    """
    Extracts (label, [8 ints: tot_reg, tot_vot, dem_reg, dem_vot, rep_reg, rep_vot, oth_reg, oth_vot])
    from a noisy OCR SBNVRSAG row, ignoring percentage tokens and enforcing Dem+Rep+Other == Total.
    """
    up = ln.upper().strip()
    m = re.match(r"^[^A-Z0-9]*(FEMALES|MALES|TOTAL\s+C[O0]D[E3]\s+\d+)\b(.*)$", up)
    if not m:
        return None, None

    label = re.sub(r"\s+", " ", m.group(1)).replace("C0D", "COD").replace("DE3", "DE")
    rest = m.group(2)

    tokens = re.split(r"[\s\-:;]+", rest)
    int_vals = []
    for tok in tokens:
        t_norm = tok.translate(OCR_CHAR_MAP)
        if re.search(r"\d+[.,]\d\b", t_norm):
            continue
        val = clean_ocr_int(t_norm)
        if val is not None:
            int_vals.append(val)

    if len(int_vals) in (0, 1, 2, 3, 4, 5, 6, 7):
        return None, None

    vals = int_vals[:8]
    if vals[2] + vals[4] + vals[6] != vals[0]:
        vals[0] = vals[2] + vals[4] + vals[6]
    if vals[3] + vals[5] + vals[7] != vals[1]:
        vals[1] = vals[3] + vals[5] + vals[7]

    if vals[1] > vals[0] or vals[3] > vals[2] or vals[5] > vals[4]:
        return None, None
    if vals[0] > max_reg:
        return None, None

    return label, vals
