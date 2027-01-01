# -*- coding: utf-8 -*-
with open(r"D:\Interview-Pilot-AI\frontend\src\pages\dashboard\Dashboard.jsx", "r", encoding="utf-8") as f:
    lines = f.readlines()

print(f"Total lines in Dashboard.jsx: {len(lines)}")

# Scan for major sections, headings, cards, comments
sections = []
for i, line in enumerate(lines):
    if "<section" in line or "data-section" in line or "{/*" in line:
        stripped = line.strip()
        if any(keyword in stripped.lower() for keyword in ["header", "dial", "readiness", "streak", "plan", "recovery", "weak", "adaptive", "mistake", "simulation", "journey", "analytics", "chart", "stat", "card", "away"]):
            sections.append((i + 1, stripped))

for s in sections[:40]:
    print(f"L{s[0]}: {s[1]}")

