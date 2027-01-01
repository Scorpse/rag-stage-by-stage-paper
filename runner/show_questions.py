"""Prints questions with their expected answer and the sentences of their own articles that share most words with both, for reading.
Usage: python show_questions.py COLLECTION KIND FIRST LAST [SENTENCES_PER_ARTICLE]"""
import json, random, re, sys
import bm25s
D, kind, a, b = sys.argv[1], sys.argv[2], int(sys.argv[3]), int(sys.argv[4]); K = int(sys.argv[5]) if len(sys.argv) > 5 else 3
docs = {d["id"]: d for d in map(json.loads, open(f"{D}/docs.jsonl", encoding="utf-8"))}
C = [c for c in map(json.loads, open(f"{D}/candidates.jsonl", encoding="utf-8")) if c["kind"] == kind]
random.Random(11).shuffle(C)
tok = lambda x: bm25s.tokenize(x, stopwords="en", show_progress=False)
for c in C[a:b]:
    print(f"\n### {c['id']} | {c['q']}\n  EXPECTED: {' // '.join(c['answers'])}")
    if kind != "chained": print(f"  [{c['docs'][0]}] {c['evidence'][:420]}"); continue
    for t in c["docs"]:
        s = [x for x in re.split(r"(?<=[.!?])\s+|\n", docs[t]["text"]) if len(x.split()) > 4]
        m = bm25s.BM25(); m.index(tok(s), show_progress=False)
        top = [int(i) for i in m.retrieve(tok([c["q"] + " " + c["answers"][0]]), k=min(K, len(s)), show_progress=False)[0][0]]
        print(f"  [{t}] {s[0][:170]}"); [print("     -", s[i][:230]) for i in sorted(top) if i]
