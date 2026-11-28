#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Created on Sat Nov 28 11:15:25 2026

@author: linuxlaptop
"""

import os
import shutil

BASE_DIR = "/home/linuxlaptop/Documents/Python Experiments/KY Election Data"
PNG_DIR = os.path.join(BASE_DIR, "output_png")
os.makedirs(PNG_DIR, exist_ok=True)

OUTPUT_IMG = os.path.join(PNG_DIR, "ky_ind_other_minor_parties_2017_2026.png")


os.makedirs(PNG_DIR, exist_ok=True)

moved = 0
for filename in os.listdir(BASE_DIR):
    if filename.lower().endswith(".png"):
        src = os.path.join(BASE_DIR, filename)
        dst = os.path.join(PNG_DIR, filename)
        shutil.move(src, dst)
        print(f"Moved: {filename}  -->  output_png/{filename}")
        moved += 1

print(f"\nDone! Moved {moved} PNG file(s) into {PNG_DIR}")
