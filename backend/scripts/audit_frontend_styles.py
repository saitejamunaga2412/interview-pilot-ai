# -*- coding: utf-8 -*-
import os
import re
from collections import defaultdict

frontend_src = r"D:\Interview-Pilot-AI\frontend\src"

hex_pattern = re.compile(r"#[0-9a-fA-F]{3,8}\b")
btn_pattern = re.compile(r"<button\b[^>]*className=[\"']([^\"']+)[\"']", re.DOTALL)
card_pattern = re.compile(r"<div\b[^>]*className=[\"']([^\"']+)[\"']", re.DOTALL)

files_with_hex = defaultdict(list)
ad_hoc_buttons = defaultdict(list)
ad_hoc_cards = defaultdict(list)

for root, _, files in os.walk(frontend_src):
    for f in files:
        if f.endswith((".jsx", ".js")) and not f.endswith(".test.js") and not f.endswith(".test.jsx"):
            path = os.path.join(root, f)
            rel = os.path.relpath(path, frontend_src)
            with open(path, "r", encoding="utf-8", errors="ignore") as fp:
                content = fp.read()
                lines = content.splitlines()

            # Find hex codes
            for i, line in enumerate(lines, 1):
                # ignore pure svg path strings or css
                matches = hex_pattern.findall(line)
                if matches and not line.strip().startswith("//") and not line.strip().startswith("/*"):
                    for m in matches:
                        files_with_hex[rel].append((i, m, line.strip()))

            # Find custom buttons
            for m in btn_pattern.finditer(content):
                cls = m.group(1)
                if any(k in cls for k in ["bg-gradient", "rounded-xl", "px-4 py-2", "shadow-lg"]) and "Button" not in cls:
                    ad_hoc_buttons[rel].append(cls)

            # Find custom card containers
            for m in card_pattern.finditer(content):
                cls = m.group(1)
                if any(k in cls for k in ["rounded-2xl", "bg-surface", "bg-[#0F1629]", "shadow-xl"]) and "Card" not in cls:
                    ad_hoc_cards[rel].append(cls)

print(f"Total files with raw hex colors: {len(files_with_hex)}")
sorted_hex = sorted(files_with_hex.items(), key=lambda x: len(x[1]), reverse=True)
print("\nTop files with raw hex colors:")
for f, items in sorted_hex[:15]:
    sample_hex = list(set([x[1] for x in items]))[:5]
    print(f"  {f:<40}: {len(items):>3} occurrences (e.g. {', '.join(sample_hex)})")

print(f"\nTotal files with ad-hoc button implementations: {len(ad_hoc_buttons)}")
sorted_btn = sorted(ad_hoc_buttons.items(), key=lambda x: len(x[1]), reverse=True)
for f, items in sorted_btn[:10]:
    print(f"  {f:<40}: {len(items):>3} ad-hoc buttons")

print(f"\nTotal files with ad-hoc card implementations: {len(ad_hoc_cards)}")
sorted_card = sorted(ad_hoc_cards.items(), key=lambda x: len(x[1]), reverse=True)
for f, items in sorted_card[:10]:
    print(f"  {f:<40}: {len(items):>3} ad-hoc cards")

