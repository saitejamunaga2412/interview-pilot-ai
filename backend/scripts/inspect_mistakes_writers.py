# -*- coding: utf-8 -*-
import os
import re

pattern = re.compile(r'(\.mistakes\b|\[["\']mistakes["\']\])\s*\.\s*(insert_one|insert_many|update_one|update_many|find_one_and_update|replace_one|delete_one|delete_many)')

for root, _, files in os.walk('backend'):
    for f in files:
        if f.endswith('.py') and 'scripts' not in root and 'tests' not in root:
            path = os.path.join(root, f)
            try:
                with open(path, 'r', encoding='utf-8', errors='ignore') as fp:
                    lines = fp.readlines()
                for i, line in enumerate(lines):
                    if pattern.search(line) or ('mistakes' in line and any(w in line for w in ['update', 'insert', 'delete', 'replace', 'find_one_and_update'])):
                        # Print context: line number and surrounding lines
                        start = max(0, i - 1)
                        end = min(len(lines), i + 6)
                        snippet = "".join(lines[start:end])
                        print(f"=== {path}:{i+1} ===\n{snippet}\n")
            except Exception as e:
                pass

