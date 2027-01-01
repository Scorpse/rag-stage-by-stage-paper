"""Runs setups from whole documents to answers.

Usage: python pipeline.py COLLECTION MODEL SETUP [SETUP ...]      (names from setups.py, or: all, or a stage such as reranking)
Reads  WORK/COLLECTION/docs.jsonl and questions.jsonl
Writes WORK/COLLECTION/answers/MODEL/SETUP.jsonl, one line for each question: the answer, what was handed over, whether the
needed evidence was in it, model calls, tokens and seconds. Everything slow is stored and reused.
"""
import os, pickle, re, sys, time
import numpy as np
from tokenizers import Tokenizer
import chunkers
from record import record
from common import *
from setups import ALL, BASE, CHANGES, name as setup_name

DEPTH = 50                                                       # candidates for the reranker


class Collection:
    def __init__(self, coll):
        self.coll = coll; self.docs = {d["id"]: d for d in read(path(coll, "docs.jsonl"))}; self.qs = questions(coll)
        self.tok = Tokenizer.from_pretrained("BAAI/bge-small-en-v1.5"); self.tok.no_truncation(); self.tok.no_padding(); self.mem = {}

    def once(self, key, make):
        """In memory, else on disk, else made now. The time to make it is kept with it."""
        if key not in self.mem:
            f = path(self.coll, "index", re.sub(r"[^\w.+-]", "_", "-".join(map(str, key))) + ".pkl")
            if os.path.exists(f): self.mem[key] = pickle.load(open(f, "rb"))
            else:
                t0 = time.time(); x = make(); self.mem[key] = (x, time.time() - t0)
                pickle.dump(self.mem[key], open(f + ".part", "wb"), protocol=5); os.replace(f + ".part", f); log("made", *key, f"{time.time() - t0:.0f} s")
        return self.mem[key][0]

    def cut(self, c):
        def make():
            out = []
            for d in self.docs.values():
                fn = getattr(chunkers, c["chunker"])
                for a, b, e in fn(d["text"], chunkers.Counter(self.tok, d["text"]), c["size"]):
                    out.append(dict(doc=d["id"], a=a, b=b, text=(d["title"] + "\n" if c["title"] else "") + e))
            for x, enc in zip(out, self.tok.encode_batch([x["text"] for x in out], add_special_tokens=False)): x["n"] = len(enc.ids)
            return out
        return self.once(("chunks", c["chunker"], c["size"], c["title"]), make)


class Search:
    """The search of one setup. Called with a question, it returns chunk numbers, best first."""
    def __init__(self, C, c):
        self.C, self.c, self.chunks = C, c, C.cut(c); self.texts = [x["text"] for x in self.chunks]; self.seconds = 0.0
        cut = (c["chunker"], c["size"], c["title"]); parts = {"hybrid": ["dense", "bm25"]}.get(c["search"], c["search"].split("+")); self.parts = []
        for p in parts:
            if p == "bm25":
                b = BM25(self.texts); self.parts.append(lambda q, b=b: b([q], DEPTH)[0])
            elif p == "dense":
                m = self.model(Dense, c["embedder"]); V = C.once(("dense", c["embedder"], *cut), lambda: m(self.texts))
                self.parts.append(lambda q, m=m, V=V: best(m([q], query=True) @ V.T, DEPTH)[0])
            else:
                m = self.model(Sparse, p); V = C.once(("sparse", p, *cut), lambda: m(self.texts))
                self.parts.append(lambda q, m=m, V=V: best((m([q], query=True) @ V.T).toarray(), DEPTH)[0])
        self.rr = self.model(Reranker, c["reranker"]) if c["reranker"] else None; self.cache = {}

    def model(self, cls, name):
        if (cls, name) not in self.C.mem: self.C.mem[(cls, name)] = (cls(name), 0)
        return self.C.mem[(cls, name)][0]

    def __call__(self, q):
        if q not in self.cache:
            t0 = time.time(); l = [p(q) for p in self.parts]; l = (rrf(l) if len(l) > 1 else l[0])[:DEPTH]
            if self.rr:
                s = self.rr(q, [self.texts[i] for i in l]); l = [l[j] for j in np.argsort(-np.array(s), kind="stable")]
            self.cache[q] = l, time.time() - t0
        l, s = self.cache[q]; self.seconds += s
        return l

    def fill(self, ranked, budget, have=()):
        """The best chunks that fit the budget, whole chunks only, so that small and large chunks fill the same space."""
        out, n = [], 0
        for i in ranked:
            if i in have: continue
            if out and n + self.chunks[i]["n"] > budget: break
            out.append(i); n += self.chunks[i]["n"]
        return out


# ---------- from passages to an answer ----------
ANSWER = ("Answer the question using only the sources below. Reply with the answer as a short phrase or one sentence, followed by the labels of the "
          "sources you used, for example: Paris [S2]. If the sources do not contain the answer, reply exactly: Not in the sources.")
NONE = "Not in the sources."
GRADE = ("You check search results before an answer is written. correct: the sources hold everything needed to answer. ambiguous: they hold a part "
         "of it. incorrect: they hold nothing that helps. Give a short reason, then the verdict.")
REWORD = "You write one search query. The first search did not find everything. Look at what was found, and ask for what is still missing. Return only the query."
RELEVANT = "Does this source help to answer the question? Give a short reason, then the verdict."
SUPPORTED = "Is every fact in the answer stated in the sources? Give a short reason, then the verdict."
AGENT = ("You answer questions from a collection of documents. Use the search tool, as often as you need, and use only what it returns. When you know "
         "enough, stop searching and reply with the answer as a short phrase or one sentence. If the collection does not hold the answer, reply exactly: " + NONE)
TOOL = [{"type": "function", "function": {"name": "search", "description": "Searches the collection. Returns the best passages.",
         "parameters": {"type": "object", "required": ["query"], "properties": {"query": {"type": "string"}}}}}]


class Run:
    """One question through one flow. Keeps count of what it cost."""
    def __init__(self, S, llm, c): self.S, self.llm, self.c = S, llm, c; self.seen = set(); self.got, self.steps = [], []; self.calls = self.read = self.wrote = 0; self.seconds = 0.0; S.seconds = 0.0; self.errors = 0; self.cuts = []
    def count(self, x): self.calls += 1; self.read += x["read"]; self.wrote += x["wrote"]; self.seconds += x["seconds"]; self.errors += x["server_error"]; self.cuts += [x["text"]] if x["cut"] else []; return x
    def say(self, system, user, n=200, think=False): return self.count(self.llm.chat([{"role": "system", "content": system}, {"role": "user", "content": user}], n, think=think))["text"]
    def check(self, system, user, options):
        v, x = self.llm.verdict(system, user, options); self.count(x); self.steps.append(dict(verdict=v)); return v
    def find(self, q, budget):
        l = self.S(q); self.seen |= set(l); new = self.S.fill(l, budget, self.got); self.got += new; self.steps.append(dict(search=q, chunks=new)); return new
    def sources(self, ids=None): return "\n\n".join(f"[S{n}] {self.S.texts[i]}" for n, i in enumerate(self.got if ids is None else ids, 1))
    def answer(self, q, ids=None): return self.say(ANSWER, f"{self.sources(ids)}\n\nQuestion: {q}", think=bool(self.c.get("think")))

    def single(self, q): self.find(q, self.c["budget"]); return self.answer(q)
    def second(self, q):
        """A second search from the question and the start of the two best passages. No extra model call."""
        half = self.c["budget"] // 2; first = self.find(q, half)
        self.find(q + " " + " ".join(" ".join(self.S.texts[i].split()[:60]) for i in first[:2]), half); return self.answer(q)
    def crag(self, q):
        """The pattern of corrective RAG with a prompted grader. The original trains a small evaluator and corrects from the web."""
        self.find(q, self.c["budget"]); v = self.check(GRADE, f"{self.sources()}\n\nQuestion: {q}", ["correct", "ambiguous", "incorrect"])
        if v == "correct": return self.answer(q)
        new = self.say(REWORD, f"{self.sources()}\n\nQuestion: {q}", 80).split("\n")[0]
        if v == "incorrect": self.got = []                                   # nothing useful: start again from the new query
        self.find(new or q, self.c["budget"])
        if self.check(GRADE, f"{self.sources()}\n\nQuestion: {q}", ["correct", "ambiguous", "incorrect"]) == "incorrect": return NONE
        return self.answer(q)
    def selfrag(self, q):
        """The pattern of Self-RAG with prompts: judge each passage, answer, judge the answer. The original trains the model to write these judgements itself."""
        self.find(q, self.c["budget"])
        for attempt in range(2):
            keep = [i for i in self.got if self.check(RELEVANT, f"{self.S.texts[i]}\n\nQuestion: {q}", ["yes", "no"]) != "no"]
            if keep:
                a = self.answer(q, keep)
                if not refused(a) and self.check(SUPPORTED, f"{self.sources(keep)}\n\nQuestion: {q}\nAnswer: {a}", ["yes", "no"]) != "no": self.got = keep; return a
            if attempt == 0: self.find(self.say(REWORD, f"{self.sources()}\n\nQuestion: {q}", 80).split("\n")[0] or q, self.c["budget"])
        return NONE
    def rounds(self, q):
        """Three fixed rounds. Each searches with the question and the last draft."""
        draft = ""
        for _ in range(3): self.find(f"{q} {draft}".strip(), self.c["budget"] // 2); draft = self.answer(q)
        return draft
    def agent(self, q):
        m = [{"role": "system", "content": AGENT}, {"role": "user", "content": q}]
        for n in range(7):
            x = self.count(self.llm.chat(m, 400, tools=TOOL if n < 6 else None, think=bool(self.c.get("think")))); calls = x["message"].get("tool_calls") or []
            if not calls: return x["text"]
            m.append(x["message"])
            for t in calls:
                a = t["function"].get("arguments"); new = self.find(str((a.get("query") if isinstance(a, dict) else a) or q), self.c["budget"] // 2)
                m.append({"role": "tool", "tool_name": "search", "content": self.sources(new) or "Nothing new was found."})
        return x["text"]
    def closed(self, q): return self.say("Answer the question from what you know, as a short phrase or one sentence. If you do not know, reply exactly: I don't know.", q)
    def oracle(self, it, budget=4000):
        """The needed documents are handed over: the best chunk of each by keywords, then the second best of each, and so on, so that no
        document is crowded out. What is still wrong here is mostly not the search's fault. A fact that shares no words with the question can still be missing."""
        turns = []
        for d in it["docs"]:
            ids = [i for i, x in enumerate(self.S.chunks) if x["doc"] == d]
            if ids: l = [ids[j] for j in BM25([self.S.texts[i] for i in ids])([it["q"]], len(ids))[0]]; turns.append(l + [i for i in ids if i not in set(l)])
        if not turns: return NONE                                            # the document isn't in the collection: nothing to hand over
        self.got = self.S.fill([l[n] for n in range(max(map(len, turns))) for l in turns if n < len(l)], budget)
        return self.answer(it["q"])
    def oracle_long(self, it): return self.oracle(it, 12000)                 # for the question check: three times as much of the same documents



REFUSAL = r"(does|do|did)(n't| not) (contain|hold|mention|provide|say|state|specify|answer|include)|(do|does)(n't| not) know|no information|(is|are|was)(n't| not) (specified|mentioned|stated|given|provided)|cannot be (determined|answered)"
def refused(t):
    """The fixed sentence, which every setup is told to use. Other wordings count only in a short reply, because a long answer may just note a gap."""
    t = t.lower().replace("\u2019", "'"); return "not in the sources" in t or (len(t.split()) <= 30 and bool(re.search(REFUSAL, t)))


def evidence(it, got, C, chunks):
    """Share of the needed evidence that was handed over. With marked places: a chunk that overlaps the place and, for a lookup, holds an
    answer. Without marked places only the documents can be checked, which is weaker, and is reported apart."""
    if it["kind"] == "absent": return None, None
    docs = float(np.mean([any(chunks[i]["doc"] == d for i in got) for d in it["docs"]])); marks = it.get("marks") or []
    ans = [p for a in it["answers"] for p in a.split(" ; ")]
    def hit(m): return any(chunks[i]["doc"] == m["doc"] and chunks[i]["a"] < m["b"] and chunks[i]["b"] > m["a"]
                           and (it["kind"] != "lookup" or holds(C.docs[m["doc"]]["text"][chunks[i]["a"]:chunks[i]["b"]], ans)) for i in got)
    return docs, float(np.mean([hit(m) for m in marks])) if marks else None


def main():
    coll, model, *want = sys.argv[1:]
    names = [n for w in want for n in (ALL if w == "all" else [setup_name({})] + [setup_name(c) for c in CHANGES[w]] if w in CHANGES else [w])]
    C, llm = Collection(coll), LLM(model); searches = {}
    if os.environ.get("KINDS"): C.qs = [q for q in C.qs if q["kind"] in os.environ["KINDS"].split(",")]      # the question check needs the wide search for one kind only
    if os.environ.get("ONLY"): C.qs = [q for q in C.qs if q["id"] in {x["id"] for x in json.load(open(os.environ["ONLY"], encoding="utf-8"))}]
    llm.chat([{"role": "user", "content": "Say OK."}], 5)                     # loads the model, so that no question pays for it
    rec = record(coll, model, C.qs)
    for n in dict.fromkeys(names):
        c = ALL[n]; key = tuple(c[k] for k in ("chunker", "size", "title", "embedder", "search", "reranker"))
        f = path(coll, "answers", run_name(model), n.replace("=", "_") + ".jsonl"); done = {x["id"] for x in read(f)} if os.path.exists(f) else set()
        if key not in searches: searches = {key: Search(C, c)}                # one search in memory at a time
        S = searches[key]
        rec.start(n, c)
        with open(f, "a", encoding="utf-8") as out:
            for it in C.qs:
                if it["id"] in done: continue
                r = Run(S, llm, c); a = getattr(r, c["flow"])(it if c["flow"].startswith("oracle") else it["q"])
                d, m = evidence(it, r.got, C, S.chunks); cd, cm = evidence(it, r.seen, C, S.chunks)
                out.write(json.dumps(dict(id=it["id"], kind=it["kind"], setup=n, answer=a, refused=refused(a), docs_found=d, marks_found=m, docs_candidates=cd, marks_candidates=cm, passages=len(r.got),
                    tokens_handed=sum(S.chunks[i]["n"] for i in r.got), got=r.got, calls=r.calls, read=r.read, wrote=r.wrote, seconds=round(r.seconds, 3),
                    search_seconds=round(S.seconds, 3), errors=r.errors, cut=a in r.cuts, cut_replies=len(r.cuts), steps=r.steps), ensure_ascii=False) + "\n"); out.flush()
        rec.end(n, f); log("done", model, n)
    llm.unload()


if __name__ == "__main__": main()
