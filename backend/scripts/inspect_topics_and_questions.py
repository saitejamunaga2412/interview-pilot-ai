from pymongo import MongoClient

c = MongoClient("mongodb://127.0.0.1:27017")
db = c["interview_ai"]

print("--- LEARNING TOPICS ---")
for cat in ["Aptitude", "Reasoning", "quantitative-aptitude", "logical-reasoning"]:
    cnt = db["learningtopics"].count_documents({"category": cat})
    print(f"Category '{cat}': {cnt} topics")

distinct_cats = db["learningtopics"].distinct("category")
print(f"All distinct categories in learningtopics: {distinct_cats}")

apt_topics = list(db["learningtopics"].find({"category": "Aptitude"}, {"topicId": 1, "title": 1, "subCategory": 1}))
print(f"\nAptitude topics ({len(apt_topics)}):")
for t in apt_topics[:10]:
    print(f"  - {t.get('topicId')}: {t.get('title')} ({t.get('subCategory')})")

rsn_topics = list(db["learningtopics"].find({"category": "Reasoning"}, {"topicId": 1, "title": 1, "subCategory": 1}))
print(f"\nReasoning topics ({len(rsn_topics)}):")
for t in rsn_topics[:10]:
    print(f"  - {t.get('topicId')}: {t.get('title')} ({t.get('subCategory')})")

print("\n--- QUESTIONS ---")
for cat in ["Aptitude", "Reasoning", "Logical Reasoning", "Quantitative Aptitude"]:
    cnt = db["questions"].count_documents({"category": cat})
    print(f"Category '{cat}': {cnt} questions")

q_distinct_cats = db["questions"].distinct("category")
print(f"All distinct categories in questions: {q_distinct_cats}")

q_distinct_subcats_apt = db["questions"].distinct("subCategory", {"category": "Aptitude"})
print(f"Aptitude distinct subCategories ({len(q_distinct_subcats_apt)}): {q_distinct_subcats_apt[:10]}")

q_distinct_subcats_rsn = db["questions"].distinct("subCategory", {"category": "Reasoning"})
print(f"Reasoning distinct subCategories ({len(q_distinct_subcats_rsn)}): {q_distinct_subcats_rsn[:10]}")

c.close()

