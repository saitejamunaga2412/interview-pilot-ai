# -*- coding: utf-8 -*-
"""
Captures a deterministic index manifest of all collections in the target MongoDB database.
Strictly read-only; never alters any data or indexes.
"""

import sys
import json
import logging
from pymongo import MongoClient

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger("index_snapshot")

def snapshot_indexes(db_name: str, mongo_uri: str, output_path: str):
    client = MongoClient(mongo_uri, serverSelectionTimeoutMS=5000)
    db = client[db_name]

    col_names = sorted(db.list_collection_names())
    manifest = {}

    for c_name in col_names:
        col = db[c_name]
        try:
            indexes = list(col.list_indexes())
            # Clean up and sort indexes by name
            cleaned_indexes = []
            for idx in indexes:
                # idx is a dict, e.g. {'v': 2, 'key': {'_id': 1}, 'name': '_id_'}
                # Convert SON/dict to standard json-serializable dict
                cleaned = {
                    "name": idx.get("name"),
                    "key": dict(idx.get("key", {})),
                    "unique": idx.get("unique", False),
                    "sparse": idx.get("sparse", False)
                }
                if "expireAfterSeconds" in idx:
                    cleaned["expireAfterSeconds"] = idx.get("expireAfterSeconds")
                if "partialFilterExpression" in idx:
                    cleaned["partialFilterExpression"] = dict(idx.get("partialFilterExpression", {}))
                cleaned_indexes.append(cleaned)

            cleaned_indexes.sort(key=lambda x: x["name"])
            manifest[c_name] = {
                "collection": c_name,
                "indexCount": len(cleaned_indexes),
                "indexes": cleaned_indexes
            }
        except Exception as e:
            logger.warning(f"Could not list indexes on '{c_name}': {e}")
            manifest[c_name] = {"collection": c_name, "error": str(e)}

    client.close()

    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(manifest, f, indent=2, sort_keys=True)

    logger.info(f"Index manifest saved to {output_path} ({len(col_names)} collections).")

if __name__ == "__main__":
    out_file = sys.argv[1] if len(sys.argv) > 1 else "artifacts/indexes_snapshot.json"
    target_db = sys.argv[2] if len(sys.argv) > 2 else "interview_ai"
    uri = sys.argv[3] if len(sys.argv) > 3 else "mongodb://127.0.0.1:27017/"
    snapshot_indexes(target_db, uri, out_file)

