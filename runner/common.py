"""Shared by every step of the study: paths, a cached local model, search, reranking, and the paired bootstrap."""
import collections, hashlib, json, os, re, string, time, urllib.error, urllib.request
import numpy as np

WORK = os.environ.get("STUDY_WORK", os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "work"))
DEVICE = os.environ.get("DEVICE", "cuda")
URL = os.environ.get("OLLAMA_URL", "http://localhost:11434")
REPEAT = int(os.environ.get("REPEAT", 0))                          # 1, 2, ...: the same setup once more with another seed, to measure how much two runs differ
TEMPERATURE = float(os.environ.get("TEMPERATURE", 0))            # above 0 only to show how much sampling changes the answers; every comparison runs at 0
log = lambda *a: print(time.strftime("%H:%M:%S"), *a, flush=True)


def path(*p):
    q = os.path.join(WORK, *p); os.makedirs(os.path.dirname(q), exist_ok=True); return q
def run_name(model): return re.sub(r"[^\w.-]", "-", model) + (f"-t{TEMPERATURE:g}" if TEMPERATURE else "") + (f"-repeat{REPEAT}" if REPEAT else "")
def read(p): return [json.loads(l) for l in open(p, encoding="utf-8")]
def questions(coll):
    """The questions of one half. HALF=unseen is for the end of the study only. Before the split there are no halves, and all are returned."""
    h = os.environ.get("HALF", "working"); assert h in ("working", "unseen")
    return [q for q in read(path(coll, "questions.jsonl")) if q.get("half", h) == h]
def save(p, x):
    with open(p + ".part", "w", encoding="utf-8") as f: json.dump(x, f, ensure_ascii=False)
    os.replace(p + ".part", p)


# ---------- the generator ----------
class LLM:
    """A local model through Ollama. Every call is stored under a hash of everything that was sent, so a stopped run
    carries on, and two setups that hand over the same passages share one reply instead of differing by noise."""
    def __init__(self, model, ctx=16384):
        self.model, self.ctx = model, ctx; self.file = path("calls", run_name(model) + ".jsonl"); self.d = {}
        self.think = {"off": False, "on": True}.get(os.environ.get("THINK", "off"), os.environ.get("THINK")); self.room = int(os.environ.get("THINK_ROOM", 0))
        if os.path.exists(self.file): self.d = {x["key"]: x for x in read(self.file)}
        self.f = open(self.file, "a", encoding="utf-8")

    def send(self, body):
        req = urllib.request.Request(f"{URL}/api/chat", data=json.dumps(body).encode(), headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=900) as r: return json.loads(r.read())

    def unload(self):
        """Frees the card for the next step. Without it the next model may not fit beside this one."""
        self.send({"model": self.model, "messages": [], "stream": False, "keep_alive": 0})
    def chat(self, messages, n=200, schema=None, tools=None, think=False):
        body = {"model": self.model, "stream": False, "think": self.think, "keep_alive": "30m", "messages": messages,
                "options": {"num_ctx": self.ctx, "temperature": TEMPERATURE or 0, "seed": 1 + 100 * REPEAT, "num_predict": n + self.room}}
        if think: body["think"] = True; body["options"]["num_predict"] = n + 4000      # room for the thinking; a reply that runs into the limit counts as cut
        if schema: body["format"] = schema
        if tools: body["tools"] = tools
        key = hashlib.sha256(json.dumps(body, sort_keys=True).encode()).hexdigest()
        if key in self.d: return self.d[key]
        t0 = time.time(); error = False
        try: b = self.send(body)
        except urllib.error.HTTPError as e:                      # some models trip the server's parser: once more with another seed
            if e.code != 500: raise
            body["options"]["seed"] += 1
            try: b = self.send(body)
            except urllib.error.HTTPError: b, error = {"message": {"role": "assistant", "content": ""}}, True
        m = b["message"]; m.pop("thinking", None); m["content"] = re.sub(r"<think>.*?</think>", "", m.get("content") or "", flags=re.S).strip()
        x = dict(key=key, message=m, text=m["content"], seconds=round(time.time() - t0, 3), read=b.get("prompt_eval_count", 0), wrote=b.get("eval_count", 0),
                 cut=b.get("done_reason") == "length", server_error=error)
        self.f.write(json.dumps(x, ensure_ascii=False) + "\n"); self.f.flush(); self.d[key] = x
        return x

    def verdict(self, system, user, options, n=300):
        """One of the options, forced by a JSON form. None if the reply holds no verdict; those are counted, not guessed."""
        x = self.chat([{"role": "system", "content": system}, {"role": "user", "content": user}], n,
                      {"type": "object", "required": ["reason", "verdict"], "properties": {"reason": {"type": "string"}, "verdict": {"type": "string", "enum": options}}})
        try: v = json.loads(x["text"])["verdict"]
        except (ValueError, KeyError, TypeError): v = None
        return v if v in options else None, x


# ---------- search ----------
BGE = "Represent this sentence for searching relevant passages: "
ASK = "Instruct: Given a question, retrieve passages that answer the question\nQuery:"
EMBEDDERS = {"bge-small": dict(id="BAAI/bge-small-en-v1.5", q=BGE, batch=128, max_len=512),
             "bge-m3": dict(id="BAAI/bge-m3", q="", batch=32, max_len=1024),
             "qwen-0.6b": dict(id="Qwen/Qwen3-Embedding-0.6B", q=ASK, batch=32, max_len=1024, left=True),
             "qwen-4b": dict(id="Qwen/Qwen3-Embedding-4B", q=ASK, batch=16, max_len=1024, left=True)}
SPARSE = {"splade-pp": "prithivida/Splade_PP_en_v1", "os-v2": "opensearch-project/opensearch-neural-sparse-encoding-v2-distill",
          "granite-sparse": "ibm-granite/granite-embedding-30m-sparse"}
RERANKERS = {"minilm": "cross-encoder/ms-marco-MiniLM-L6-v2", "bge-v2-m3": "BAAI/bge-reranker-v2-m3",
             "granite-rr": "ibm-granite/granite-embedding-reranker-english-r2"}


def precision():
    import torch
    return {"dtype": torch.float32 if DEVICE == "cpu" else torch.bfloat16}


class Dense:
    def __init__(self, name):
        from sentence_transformers import SentenceTransformer
        self.c = EMBEDDERS[name]
        self.m = SentenceTransformer(self.c["id"], device=DEVICE, model_kwargs=precision(), processor_kwargs={"padding_side": "left"} if self.c.get("left") else {})
        self.m.max_seq_length = self.c["max_len"]
    def __call__(self, texts, query=False):
        return self.m.encode(texts, batch_size=self.c["batch"], prompt=self.c["q"] or None if query else None, normalize_embeddings=True,
                             convert_to_numpy=True, show_progress_bar=False).astype(np.float32)


class Sparse:
    """A learned sparse model. Returns scipy matrices, one row for each text."""
    def __init__(self, name):
        from sentence_transformers import SparseEncoder
        self.m = SparseEncoder(SPARSE[name], device=DEVICE); self.m.max_seq_length = 512
    def __call__(self, texts, query=False):
        import scipy.sparse as sp
        out = []
        for i in range(0, len(texts), 2048):
            t = (self.m.encode_query if query else self.m.encode_document)(texts[i:i + 2048], batch_size=16, convert_to_sparse_tensor=True, show_progress_bar=False).coalesce().cpu()
            j = t.indices().numpy(); out.append(sp.csr_matrix((t.values().float().numpy(), (j[0], j[1])), shape=tuple(t.shape)))
        return sp.vstack(out).tocsr()


class BM25:
    def __init__(self, texts):
        import bm25s, Stemmer
        self.b, self.stem = bm25s, Stemmer.Stemmer("english"); self.m = bm25s.BM25(); self.m.index(self.tok(texts), show_progress=False); self.n = len(texts)
    def tok(self, t): return self.b.tokenize(t, stopwords="en", stemmer=self.stem, show_progress=False)
    def __call__(self, queries, k):
        ids, sc = self.m.retrieve(self.tok(queries), k=min(k, self.n), show_progress=False)
        return [[int(i) for i, s in zip(a, b) if s > 0] for a, b in zip(ids, sc)]


class Reranker:
    def __init__(self, name):
        from sentence_transformers import CrossEncoder
        self.m = CrossEncoder(RERANKERS[name], device=DEVICE, max_length=512, model_kwargs=precision())
    def __call__(self, q, texts): return [float(x) for x in self.m.predict([(q, t) for t in texts], batch_size=32, show_progress_bar=False)] if texts else []


def best(scores, k):
    k = min(k, scores.shape[1]); part = np.argpartition(-scores, k - 1, axis=1)[:, :k]
    return [[int(i) for i in row[np.argsort(-scores[r, row], kind="stable")] if scores[r, i] > 0] for r, row in enumerate(part)]
def rrf(lists, k=60):
    s = collections.Counter()
    for l in lists:
        for r, i in enumerate(l, 1): s[i] += 1 / (k + r)
    return [i for i, _ in s.most_common()]


# ---------- scoring ----------
def normalize(s):
    s = "".join(c if c not in string.punctuation else " " for c in s.lower())
    return " ".join(re.sub(r"\b(a|an|the)\b", " ", s).split())
def holds(text, answers): return any(f" {normalize(a)} " in f" {normalize(text)} " for a in answers if normalize(a))


def boot(a, b, n=10_000, seed=7):
    """Mean of b - a over the same questions, with a 95% interval from resampling questions."""
    d = np.asarray(b, float) - np.asarray(a, float); rng = np.random.default_rng(seed)
    t = d[rng.integers(0, len(d), (n, len(d)))].mean(1); lo, hi = np.percentile(t, [2.5, 97.5])
    return dict(diff=round(float(d.mean()), 4), low=round(float(lo), 4), high=round(float(hi), 4), better=int((d > 0).sum()), worse=int((d < 0).sum()),
                p=round(float(min(1.0, 2 * min((t <= 0).mean(), (t >= 0).mean()) + 1 / n)), 4))
def holm(ps):
    """Holm's correction for a family of comparisons."""
    out, top = {}, 0.0
    for r, (k, p) in enumerate(sorted(ps.items(), key=lambda x: x[1])): top = max(top, min(1.0, p * (len(ps) - r))); out[k] = round(top, 4)
    return out
