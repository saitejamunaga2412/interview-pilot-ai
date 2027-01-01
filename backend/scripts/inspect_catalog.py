import asyncio
import sys
sys.path.insert(0, ".")
from core.database import get_database

async def main():
    db = get_database()
    quant_topics = await db['learningtopics'].find({
        'category': 'Aptitude',
        'topicId': {'$nin': ['quantitative-aptitude', 'logical-reasoning', 'verbal-ability', 'technical-interview', 'hr-interview', 'communication']}
    }).to_list(100)
    print("Quant child topics count:", len(quant_topics))
    for t in quant_topics:
        print(f"'{t.get('topicId')}': '{t.get('title')}'")

    reasoning_topics = await db['learningtopics'].find({
        'category': 'Reasoning',
        'topicId': {'$nin': ['logical-reasoning']}
    }).to_list(100)
    print("\nReasoning child topics count:", len(reasoning_topics))
    for t in reasoning_topics:
        print(f"'{t.get('topicId')}': '{t.get('title')}'")

if __name__ == "__main__":
    asyncio.run(main())
