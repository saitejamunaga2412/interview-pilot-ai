# -*- coding: utf-8 -*-
from pymongo import MongoClient

client = MongoClient("mongodb://127.0.0.1:27017/")
db = client["interview_ai_test"]

db["test_max"].drop()
# Insert doc with attemptCount = 10
db["test_max"].insert_one({"_id": "m1", "attemptCount": 10, "legacyAttemptCount": 8})

# Stale worker tries to update with 9 using $max
db["test_max"].update_one(
    {"_id": "m1"},
    {
        "$set": {"last": 1},
        "$max": {"attemptCount": 9}
    }
)
doc1 = db["test_max"].find_one({"_id": "m1"})
print("After stale update (9): attemptCount =", doc1["attemptCount"])
assert doc1["attemptCount"] == 10, "Stale worker decreased count!"

# Newer worker updates with 12 using $max
db["test_max"].update_one(
    {"_id": "m1"},
    {
        "$set": {"last": 2},
        "$max": {"attemptCount": 12}
    }
)
doc2 = db["test_max"].find_one({"_id": "m1"})
print("After newer update (12): attemptCount =", doc2["attemptCount"])
assert doc2["attemptCount"] == 12, "Newer worker failed to increase count!"

# Upsert test with $max
db["test_max"].update_one(
    {"_id": "m2"},
    {
        "$set": {"domain": "Coding", "topic": "Trees"},
        "$max": {"attemptCount": 1},
        "$setOnInsert": {"createdAt": "now"}
    },
    upsert=True
)
doc3 = db["test_max"].find_one({"_id": "m2"})
print("After upsert with $max: attemptCount =", doc3["attemptCount"])
assert doc3["attemptCount"] == 1, "Upsert with $max failed!"

db["test_max"].drop()
client.close()
print("ALL TESTS PASSED!")

