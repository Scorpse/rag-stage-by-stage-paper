"""The setups. BASE is the common stack the study starts from. It follows the installed b0-baseline: about 1,200 characters a chunk, five chunks to the generator. A method that passes the rule is written into KEPT, with the round it
won, and every later round builds on it. CHANGES lists what may be tried at each stage; a round runs two or three of them."""
import json, os
_f = os.path.join(os.environ.get("STUDY_WORK", os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "work")), "main", "kept.json")
KEPT = json.load(open(_f, encoding="utf-8")) if os.path.exists(_f) else []                # [["round 1", {"budget": 3000}], ...], written by climb.py
if "STEPS" in os.environ: KEPT = KEPT[:int(os.environ["STEPS"])]                         # an earlier stack of the climb, for the unseen half: STEPS=0 is the start
START = dict(chunker="recursive", size=300, title=False, embedder="qwen-0.6b", search="hybrid", reranker=None, budget=1500, flow="single")
BASE = dict(START)
for _, change in KEPT: BASE.update(change)
CHANGES = {
    "chunking": [dict(title=True), dict(chunker="structure"), dict(chunker="fixed"), dict(size=150), dict(size=600)],
    "embedding": [dict(embedder="bge-small"), dict(embedder="bge-m3"), dict(embedder="qwen-4b")],
    "search": [dict(search="bm25"), dict(search="dense"), dict(search="dense+splade-pp"), dict(search="dense+os-v2"), dict(search="dense+granite-sparse")],
    "reranking": [dict(reranker="minilm"), dict(reranker="bge-v2-m3"), dict(reranker="granite-rr")],
    "passages": [dict(budget=750), dict(budget=3000), dict(budget=8000)],
    "generation": [dict(think=True)],
    "control": [dict(flow="closed"), dict(flow="oracle"), dict(flow="oracle_long"), dict(flow="second"), dict(flow="crag"), dict(flow="selfrag"), dict(flow="rounds"), dict(flow="agent")],
}
name = lambda c: f"base{len(KEPT)}" if not c else f"base{len(KEPT)}+" + ",".join(f"{k}={v}" for k, v in c.items())
ALL = {name({}): BASE, **{name(c): {**BASE, **c} for cs in CHANGES.values() for c in cs}}
