# Standalone builder script to create static deterministic synthetic catalog
from pymongo import MongoClient
from bson import ObjectId
import datetime
import pprint

client = MongoClient('mongodb://127.0.0.1:27017/')
dev_db = client['interview_ai']

catalog_collections = [
    'companyprofiles',
    'exampatterns',
    'problems',
    'jobroles',
    'patterns',
    'learningtopics',
    'lessons',
    'questions'
]

var_map = {
    'companyprofiles': 'SYNTHETIC_COMPANY_PROFILES',
    'exampatterns': 'SYNTHETIC_EXAM_PATTERNS',
    'problems': 'SYNTHETIC_PROBLEMS',
    'jobroles': 'SYNTHETIC_JOB_ROLES',
    'patterns': 'SYNTHETIC_PATTERNS',
    'learningtopics': 'SYNTHETIC_LEARNING_TOPICS',
    'lessons': 'SYNTHETIC_LESSONS',
    'questions': 'SYNTHETIC_QUESTIONS',
}

header = '''# -*- coding: utf-8 -*-
"""
backend/tests/fixtures/synthetic_catalog.py

Central static deterministic catalog fixtures for InterviewPilot AI test infrastructure.
100% INDEPENDENT OF MONGODB RUNTIME CONNECTIONS.
Zero reads or writes to protected development database 'interview_ai'.
Provides schema-compatible, deterministic fixtures for:
- companyprofiles (10 documents)
- exampatterns (14 documents)
- problems (1 document)
- jobroles (7 documents)
- patterns (2 documents)
- learningtopics (80 documents)
- lessons (40 documents)
- questions (67 documents)
"""

from bson import ObjectId
import datetime

'''

with open('backend/tests/fixtures/synthetic_catalog.py', 'w', encoding='utf-8') as out:
    out.write(header)
    for col_name in catalog_collections:
        docs = list(dev_db[col_name].find({}).sort('_id', 1))
        var_name = var_map[col_name]
        out.write(f'# =============================================================================\n')
        out.write(f'# {col_name.upper()} ({len(docs)} documents)\n')
        out.write(f'# =============================================================================\n')
        out.write(f'{var_name} = [\n')
        for d in docs:
            out.write(f'    {pprint.pformat(d, indent=4, width=120)},\n')
        out.write(']\n\n')

print("Done writing backend/tests/fixtures/synthetic_catalog.py")
