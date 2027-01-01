import asyncio
import sys
sys.path.insert(0, ".")
from core.database import get_database

async def main():
    db = get_database()
    col = db["questions"]
    pipeline = [
        {"$match": {"category": {"$in": ["Aptitude", "Reasoning"]}}},
        {"$group": {"_id": {"cat": "$category", "tid": "$topicId", "diff": "$difficulty"}, "count": {"$sum": 1}}},
        {"$sort": {"_id.cat": 1, "_id.tid": 1, "_id.diff": 1}}
    ]
    res = await col.aggregate(pipeline).to_list(100)
    for r in res:
        print(f"{r['_id']['cat']} | {r['_id']['tid']} | {r['_id']['diff']} : {r['count']}")

if __name__ == "__main__":
    asyncio.run(main())
