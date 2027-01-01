"""Writes down each run while it happens: the full setup and its hash, model files, library versions, seed, question set, times, and the card."""
import hashlib, importlib.metadata as im, os, platform, subprocess, urllib.request
from common import *

LIBS = ("torch", "transformers", "sentence-transformers", "tokenizers", "bm25s", "PyStemmer", "numpy", "scipy")
CARD = "name,driver_version,memory.used,memory.total,temperature.gpu,clocks.sm,power.draw,clocks_event_reasons.active"
sha = lambda x: hashlib.sha256(x if isinstance(x, bytes) else json.dumps(x, sort_keys=True).encode()).hexdigest()
now = lambda: time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


def card():
    try: return subprocess.run(["nvidia-smi", f"--query-gpu={CARD}", "--format=csv,noheader"], capture_output=True, text=True, timeout=20).stdout.strip()
    except (OSError, subprocess.TimeoutExpired): return None
def ollama(what):
    with urllib.request.urlopen(f"{URL}/api/{what}", timeout=20) as r: return json.loads(r.read())
def weights():
    """The commit of each of the study's models in the Hugging Face cache. Other models on the machine are not listed."""
    from huggingface_hub import scan_cache_dir
    ours = {e["id"] for e in EMBEDDERS.values()} | set(SPARSE.values()) | set(RERANKERS.values())
    return {r.repo_id: sorted(v.commit_hash for v in r.revisions) for r in scan_cache_dir().repos if r.repo_id in ours}


class record:
    def __init__(self, coll, model, questions):
        tag = next((m for m in ollama("tags")["models"] if m["name"] == model), {})
        self.head = dict(collection=coll, documents=sha(open(path(coll, "docs.jsonl"), "rb").read()), questions=sha(open(path(coll, "questions.jsonl"), "rb").read()),
            n_questions=len(questions), generator=dict(name=model, digest=tag.get("digest"), **tag.get("details", {})), ollama=ollama("version")["version"],
            seed=1 + 100 * REPEAT, temperature=TEMPERATURE, thinking=os.environ.get("THINK", "off"), device=DEVICE, python=platform.python_version(),
            libraries={l: im.version(l) for l in LIBS}, code={f: sha(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), f), "rb").read())[:16]
            for f in ("common.py", "pipeline.py", "chunkers.py", "setups.py")}); self.model = model
    def start(self, name, setup): self.run = dict(self.head, setup=name, configuration=setup, configuration_hash=sha(setup)[:16], started=now(), card_before=card())
    def end(self, name, answers):
        self.run.update(ended=now(), card_after=card(), weights=weights(), answers=sha(open(answers, "rb").read()))
        with open(path(self.head["collection"], "runs", run_name(self.model) + ".jsonl"), "a", encoding="utf-8") as f: f.write(json.dumps(self.run, ensure_ascii=False) + "\n")
