# -*- coding: utf-8 -*-
from pymongo import MongoClient

client = MongoClient("mongodb://127.0.0.1:27017/")
db = client["interview_ai"]

pipeline = [
    {
        "$group": {
            "_id": {"userId": "$userId", "topic": "$topic"},
            "count": {"$sum": 1},
            "domains": {"$addToSet": "$domain"},
            "sourceTypes": {"$addToSet": "$sourceType"}
        }
    },
    {"$match": {"count": {"$gt": 1}}},
    {"$sort": {"count": -1}},
    {"$limit": 10}
]

dups = list(db["mistakes"].aggregate(pipeline))
print(f"Total duplicate (userId, topic) groups: {len(dups)}")
for d in dups[:5]:
    print(d)

print("\n--- Total mistake documents per domain ---")
for dom in db["mistakes"].distinct("domain"):
    c = db["mistakes"].count_documents({"domain": dom})
    print(f"domain: '{dom}' -> {c}")

c_none_domain = db["mistakes"].count_documents({"domain": None})
print(f"domain: None -> {c_none_domain}")

print("\n--- Total mistake documents per sourceType ---")
for st in db["mistakes"].distinct("sourceType"):
    c = db["mistakes"].count_documents({"sourceType": st})
    print(f"sourceType: '{st}' -> {c}")

client.close()

