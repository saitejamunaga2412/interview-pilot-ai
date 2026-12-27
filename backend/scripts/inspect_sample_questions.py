from pymongo import MongoClient

c = MongoClient("mongodb://127.0.0.1:27017")
db = c["interview_ai"]

print("--- SAMPLE APTITUDE QUESTION ---")
apt_q = db["questions"].find_one({"category": "Aptitude"})
if apt_q:
    for k, v in apt_q.items():
        if k != "_id":
            print(f"  {k}: {repr(v)[:80]}")

print("\n--- SAMPLE REASONING QUESTION ---")
rsn_q = db["questions"].find_one({"category": "Reasoning"})
if rsn_q:
    for k, v in rsn_q.items():
        if k != "_id":
            print(f"  {k}: {repr(v)[:80]}")

c.close()

