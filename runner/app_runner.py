"""Asks an installed setup the study's questions over HTTP, and writes the same lines as pipeline.py, so that judge.py and report.py read both.

Usage: python app_runner.py COLLECTION SETUP load      (sends every document, waits until all are indexed)
       python app_runner.py COLLECTION SETUP wait      (after an interruption once all were sent: only waits, sends nothing twice)
       python app_runner.py COLLECTION SETUP speed     (times ten keyword searches, and stops with an error if they are slow)
       python app_runner.py COLLECTION SETUP ask       (every question: the answer, then the 40 candidates behind it)
Needs STUDY_BASE_URL and STUDY_API_KEY, which install.sh writes into runner.env. MODE is hybrid (default), vector or keyword.
REPEAT=1 asks the same setup once more and writes SETUP-repeat1.jsonl. The app has no seed to change, so this shows how steady it is.
Writes WORK/COLLECTION/answers/app/SETUP.jsonl and WORK/COLLECTION/runs/app.jsonl
"""
import re, sys, urllib.error, uuid
from datetime import datetime
from common import *
from pipeline import evidence, refused
from record import card, now, sha

BASE, KEY, MODE = os.environ["STUDY_BASE_URL"], os.environ["STUDY_API_KEY"], os.environ.get("MODE", "hybrid")
PASSAGES, CANDIDATES = int(os.environ.get("PASSAGES", 5)), 40             # the request overrides the setup: PASSAGES=10 for p1-ten-passages
FROM = os.environ.get("CANDIDATES_FROM")                                 # l5-granite-crag would judge 40 candidates at once: take those of r3-granite, whose first search is the same
LONGEST = 1024                                                         # the length limit of the first setups, whose reply gives no finish reason, only a token count


def is_cut(x):
    u = x.get("usage") or {}; why = x.get("finish_reason") or u.get("finish_reason"); return why == "length" if why else (u.get("output_tokens") or 0) >= LONGEST


def call(method, url, body=None, kind="application/json"):
    req = urllib.request.Request(url, data=body, method=method, headers={"Authorization": f"Bearer {KEY}", "Content-Type": kind})
    with urllib.request.urlopen(req, timeout=1800) as r: return json.loads(r.read())
def post(what, q, k): return call("POST", f"{BASE}/{what}", json.dumps({"query": q, "top_k": k, "mode": MODE}).encode())


def ask(it):
    """The answer and the candidates. The app may refuse a request, for example when an agent's reply isn't a word it expects. Tried twice, then recorded as an error and counted as not right."""
    note = ""
    for _ in range(2):
        t0 = time.time()
        try: x = post("query", it["q"], PASSAGES); s = time.time() - t0; return x, dict(results=[]) if FROM else post("search", it["q"], CANDIDATES), s, note
        except urllib.error.HTTPError as e: note = f"HTTP {e.code}: {e.read().decode(errors='replace')[:500]}"
    return dict(answer="", results=[]), dict(results=[]), time.time() - t0, note


def names(docs):
    """A file name for each document. The app shows it as the title, so it stays readable. Two titles may give one name; the second gets a number."""
    out = {}
    for d in docs:
        n = base = re.sub(r'[\\/:*?"<>|\x00-\x1f]', "_", d["title"])[:150].strip(" ."); i = 2
        while n.lower() in out: n, i = f"{base} ({i})", i + 1
        out[n.lower()] = d["id"], n
    return {f"{n}.txt": i for i, n in out.values()}


def slowing(jobs):
    """True if batches take much longer as the collection grows. Checked after 6 batches of 50, where the first loading had doubled, and after 20. None while it's too early."""
    t = lambda x: datetime.fromisoformat(x.replace("Z", "+00:00")).timestamp()
    done = sorted((t(j["started_at"]), t(j["completed_at"])) for j in jobs if j["status"] == "completed" and j.get("total", 0) > 1 and j.get("started_at") and j.get("completed_at"))   # not the installation's one-page samples
    s = [b - a for a, b in done][:20]
    if len(s) >= 6 and np.median(s[3:6]) > 1.8 * s[1]: log("seconds for the first batches of 50:", [round(x) for x in s[:6]]); return True
    if len(s) < 20: return None
    early, late = float(np.median(s[1:6])), float(np.median(s[15:20])); log(f"seconds for a batch of 50: early {early:.0f}, after 1,000 documents {late:.0f}"); return late > 1.5 * early


def load(docs, send=True):
    files = names(docs); text = {d["id"]: d["text"] for d in docs}; todo = list(files); t0 = time.time(); level = None
    for k in range(0, len(todo) if send else 0, 50):
        b = uuid.uuid4().hex; body = b""
        for n in todo[k:k + 50]:
            body += f'--{b}\r\nContent-Disposition: form-data; name="files"; filename="{n}"\r\nContent-Type: text/plain; charset=utf-8\r\n\r\n'.encode() + text[files[n]].encode() + b"\r\n"
        call("POST", f"{BASE}/upload", body + f"--{b}--\r\n".encode(), f"multipart/form-data; boundary={b}")
    if send: log("all sent")
    while True:
        jobs = call("GET", f"{BASE}/jobs"); jobs = jobs.get("jobs", jobs) if isinstance(jobs, dict) else jobs; states = {}
        for j in jobs: states[j["status"]] = states.get(j["status"], 0) + 1
        log(states)
        if level is None and (level := slowing(jobs)): sys.exit("stopped waiting: loading slows down as the collection grows. Stop the setup and report")
        if set(states) <= {"completed", "failed", "cancelled"}: break
        time.sleep(15)
    h = call("GET", f"{BASE}/health"); log("health", json.dumps(h)[:600])
    if h["documents"] != len(todo): sys.exit(f"the app holds {h['documents']} documents, {len(todo)} were sent: look for failed jobs before asking anything")
    return dict(seconds=round(time.time() - t0), documents=len(todo), jobs=states)


def passages(results, files, text):
    """The app's results as places in the documents. Offsets are checked against the text; a passage that can't be placed is counted, not guessed."""
    out, lost = [], 0
    for r in results:
        d = files.get(r["title"]) or files.get(r["title"] + ".txt"); m = r.get("metadata") or {}; a, b = m.get("char_start"), m.get("char_end")
        if d is None: lost += 1; continue
        t = r["text"].strip()
        if a is None or text[d][a:b].strip() != t: a = text[d].find(t); b = a + len(t)
        if a < 0: lost += 1; continue
        out.append(dict(doc=d, a=a, b=b, score=r.get("score")))
    return out, lost


def main():
    coll, setup, what = sys.argv[1:]; setup += f"-repeat{REPEAT}" if REPEAT else ""; docs = read(path(coll, "docs.jsonl")); assert not any("\r" in d["text"] for d in docs); run = dict(setup=setup, step=what, mode=MODE, documents=sha(open(path(coll, "docs.jsonl"), "rb").read()), started=now(), card_before=card())
    if what == "speed":
        s = []
        for it in questions(coll)[:10]: t0 = time.time(); call("POST", f"{BASE}/search", json.dumps({"query": it["q"], "top_k": 5, "mode": "keyword"}).encode()); s.append(round(time.time() - t0, 2))
        log("seconds for ten keyword searches:", s); run.update(seconds=s)
        if float(np.median(s)) > 2: sys.exit("keyword search is slow: stop the setup and report")
    elif what in ("load", "wait"): run.update(load(docs, what == "load"))
    else:
        files = names(docs); qs = questions(coll); f = path(coll, "answers", "app", setup + ".jsonl"); done = {x["id"] for x in read(f)} if os.path.exists(f) else set()
        C = type("C", (), {"docs": {d["id"]: d for d in docs}}); text = {d["id"]: d["text"] for d in docs}; lost = errors = 0
        other = {x["id"]: x["candidates"] for x in read(path(coll, "answers", "app", FROM + ".jsonl"))} if FROM else {}; assert not FROM or set(other) >= {q["id"] for q in qs}
        post("query", "What is this collection about?", PASSAGES)              # loads the models, so that no question pays for it
        with open(f, "a", encoding="utf-8") as out:
            for it in qs:
                if it["id"] in done: continue
                x, y, s, note = ask(it); errors += bool(note)
                got, l1 = passages(x["results"], files, text); seen, l2 = passages(y["results"], files, text); seen += got + other[it["id"]] if FROM else []; lost += l1 + l2
                d, m = evidence(it, range(len(got)), C, got); cd, cm = evidence(it, range(len(seen)), C, seen); u = x.get("usage") or {}
                out.write(json.dumps(dict(id=it["id"], kind=it["kind"], setup=setup, answer=x["answer"], refused=refused(x["answer"]), docs_found=d, marks_found=m, docs_candidates=cd, marks_candidates=cm,
                    passages=len(got), got=got, candidates=seen, usage=u, cut=is_cut(x), seconds=round(s, 3), search_seconds=0, calls=None, read=None, errors=int(bool(note)), error=note, reply={k: v for k, v in x.items() if k != "results"}), ensure_ascii=False) + "\n"); out.flush()
        run.update(questions=sha(open(path(coll, "questions.jsonl"), "rb").read()), answers=sha(open(f, "rb").read()), passages_not_placed=lost, questions_with_errors=errors); log("done", setup, "passages not placed:", lost, "questions with errors:", errors)
    run.update(ended=now(), card_after=card())
    with open(path(coll, "runs", "app.jsonl"), "a", encoding="utf-8") as g: g.write(json.dumps(run, ensure_ascii=False) + "\n")


if __name__ == "__main__": main()
