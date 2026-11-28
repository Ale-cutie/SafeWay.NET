"""Small bilingual lexical RAG, no external embedding service required."""
import json
import re
import unicodedata
from pathlib import Path


def normalize(text):
    return ''.join(c for c in unicodedata.normalize('NFKD', text.lower())
                   if not unicodedata.combining(c))


def search_guidelines(query, limit=3):
    docs = json.loads(Path(__file__).with_name('knowledge_base.json').read_text(encoding='utf-8'))
    q = normalize(query)
    ranked = []
    for doc in docs:
        score = sum(bool(re.search(r'\b' + re.escape(normalize(term)), q)) for term in doc['keywords'])
        if score:
            ranked.append((score, doc))
    ranked.sort(key=lambda item: item[0], reverse=True)
    return [{k: v for k, v in doc.items() if k != 'keywords'} for _, doc in ranked[:limit]]


def rag_context(query):
    return json.dumps(search_guidelines(query), ensure_ascii=False)
