#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Created on Mon Dec  7 14:11:38 2026

@author: linuxlaptop
"""

import os
import shutil

RESULTS_DIR = (
    "/home/linuxlaptop/Documents/Python Experiments/KY Election Data/results"
)
IGNORE_DIR = os.path.join(RESULTS_DIR, "ignore")

os.makedirs(IGNORE_DIR, exist_ok=True)

kept_files = []
moved_count = 0

for filename in sorted(os.listdir(RESULTS_DIR)):
  src_path = os.path.join(RESULTS_DIR, filename)

  # Skip directories (including the ignore folder itself)
  if os.path.isdir(src_path):
    continue

  name_lower = filename.lower()

  # Keep only general election statewide files (excluding recaps)
  is_general = "_g_" in name_lower
  is_statewide = "statewide" in name_lower
  is_recap = "recap" in name_lower

  if is_general and is_statewide and not is_recap:
    kept_files.append(filename)
  else:
    dst_path = os.path.join(IGNORE_DIR, filename)
    shutil.move(src_path, dst_path)
    moved_count += 1

print(f"Moved {moved_count} files to: {IGNORE_DIR}\n")
print(f"Kept {len(kept_files)} statewide general election files in /results:")
for f in kept_files:
  print(f"  - {f}")
