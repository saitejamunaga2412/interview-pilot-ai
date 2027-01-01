# -*- coding: utf-8 -*-
import re
import os

app_path = r"D:\Interview-Pilot-AI\frontend\src\App.jsx"
with open(app_path, "r", encoding="utf-8") as f:
    code = f.read()

# Find imports
imports = {}
for line in code.splitlines():
    m = re.search(r"const\s+(\w+)\s*=\s*lazy\(\(\)\s*=>\s*import\(['\"]([^'\"]+)['\"]\)\);", line)
    if m:
        name, imp_path = m.groups()
        imports[name] = imp_path

# Find routes
routes = []
for line in code.splitlines():
    m = re.search(r"<Route\s+path=['\"]([^'\"]+)['\"]\s+element=\{<ProtectedRoute><(\w+)\s*/?></ProtectedRoute>\}", line)
    if m:
        routes.append((m.group(1), m.group(2), True))
        continue
    m = re.search(r"<Route\s+path=['\"]([^'\"]+)['\"]\s+element=\{<(\w+)\s*/?>\}", line)
    if m:
        routes.append((m.group(1), m.group(2), False))

print(f"Total routes found: {len(routes)}")

audited_routes = {
    "/dashboard", "/journey", "/profile", "/career-assessment", "/advisor",
    "/learning", "/learning/arrays", "/arena", "/arena/6a8b006899920ee9b17f74b7",
    "/aptitude", "/interview", "/history", "/resume", "/projects", "/mistakes",
    "/simulation", "/company", "/assessment", "/settings", "/notifications"
}

route_details = []
for path, comp, is_prot in routes:
    rel_path = imports.get(comp, "")
    # Check on disk
    base = r"D:\Interview-Pilot-AI\frontend\src"
    cand1 = os.path.normpath(os.path.join(base, rel_path + ".jsx"))
    cand2 = os.path.normpath(os.path.join(base, rel_path + ".js"))
    cand3 = os.path.normpath(os.path.join(base, rel_path, "index.jsx"))
    cand4 = os.path.normpath(os.path.join(base, rel_path, "index.js"))
    exists = any(os.path.isfile(c) for c in [cand1, cand2, cand3, cand4])
    
    # Check if audited
    # Note: /learning/:topicId was audited at /learning/arrays
    # Note: /arena/:id was audited at /arena/6a8b006899920ee9b17f74b7
    # Note: /career/assessment is an alias of /career-assessment
    # Note: /reasoning is an alias of /aptitude
    is_audited = (path in audited_routes) or \
                 (path == "/learning/:topicId") or \
                 (path == "/arena/:id")
                 
    route_details.append({
        "path": path,
        "comp": comp,
        "protected": is_prot,
        "file_exists": exists,
        "rel_path": rel_path,
        "audited": is_audited
    })

print(f"{'Path':<26} {'Component':<22} {'Protected':<10} {'Exists':<8} {'Audited':<8} {'Import'}")
print("-" * 90)
for r in route_details:
    print(f"{r['path']:<26} {r['comp']:<22} {str(r['protected']):<10} {str(r['file_exists']):<8} {str(r['audited']):<8} {r['rel_path']}")

