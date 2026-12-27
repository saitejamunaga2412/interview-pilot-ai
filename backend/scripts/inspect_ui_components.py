# -*- coding: utf-8 -*-
import os

ui_dir = r"D:\Interview-Pilot-AI\frontend\src\components\ui"
files = sorted([f for f in os.listdir(ui_dir) if f.endswith(('.jsx', '.js', '.tsx', '.ts'))])

print(f"Total files in {ui_dir}: {len(files)}")
for f in files:
    path = os.path.join(ui_dir, f)
    size = os.path.getsize(path)
    with open(path, "r", encoding="utf-8") as fp:
        lines = fp.readlines()
    first_export = "Unknown"
    for l in lines:
        if "export default" in l or "export function" in l or "export const" in l:
            first_export = l.strip()
            break
    print(f"{f:<22} ({size:>5} bytes, {len(lines):>3} lines) -> {first_export[:55]}")

