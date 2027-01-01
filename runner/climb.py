"""Runs the rounds one after another by the rules in METHOD.md, without waiting for anyone. Every decision goes to climb.jsonl.

Usage: HOURS=7 python climb.py COLLECTION GENERATOR JUDGE
It starts by judging the last round that was run. It stops after two rounds without a gain, after six rounds, when the hours are used up, when nothing
is left to try, or when the only methods that help one kind of question clearly hurt another, because that needs a person's decision.
"""
import importlib, os, subprocess, sys, time
from common import *
import setups

STAGES = {   # causes that point to the stage, the methods tried there, and one improvement elsewhere
    "ranking": (("ranked too low",), [dict(reranker="granite-rr"), dict(reranker="bge-v2-m3"), dict(budget=3000)], dict(search="dense+splade-pp")),
    "finding": (("not found",), [dict(flow="second"), dict(flow="rounds")], dict(budget=3000)),
    "answering": (("wrong with the evidence there", "declined with the evidence there", "answered but should decline"), [dict(think=True), dict(flow="crag"), dict(flow="selfrag")], dict(search="dense+splade-pp")),
}
KINDS = ("lookup", "chained", "absent")


def decide(out, tried, right):
    """The method to keep, or None. right(name) gives the right answers question by question, in one order."""
    ok, mixed = [], []
    for n in tried:
        a = {k: out[n][k]["against_baseline"] for k in KINDS}
        if not any(a[k]["low"] > 0 and a[k]["p_holm"] < 0.05 for k in KINDS): continue
        (mixed if any(a[k]["high"] < 0 for k in KINDS) else ok).append(n)
    if not ok: return (mixed[0], "helps one kind and hurts another") if mixed else (None, "no gain")
    top = max(ok, key=lambda n: sum(right(n)))
    ties = [n for n in ok if n == top or boot(right(n), right(top))["low"] <= 0]          # not clearly worse than the best
    return min(ties, key=lambda n: out[n]["seconds"]), "gain"


def main():
    coll, model, judge = sys.argv[1:]; t0 = time.time(); hours = float(os.environ["HOURS"]); f = path(coll, "climb.jsonl"); s = lambda m: re.sub(r"[^\w.-]", "-", m)
    past = read(f) if os.path.exists(f) else []; run = lambda *a: subprocess.run([sys.executable, *a], check=True)
    def table(tried=()):
        os.environ["TRIED"] = " ".join(tried); run("judge.py", coll, judge); run("report.py", coll, model, judge)
        return json.load(open(path(coll, "report", s(model) + "-working.json"), encoding="utf-8"))
    def right(n):
        G = json.load(open(path(coll, "grades", s(judge) + ".json"), encoding="utf-8")); from judge import bare
        A = sorted(read(path(coll, "answers", s(model), n.replace("=", "_") + ".jsonl")), key=lambda x: x["id"]); half = {q["id"] for q in questions(coll)}
        return [float(x["refused"]) if x["kind"] == "absent" else float(not x["refused"] and G.get(x["id"], {}).get(bare(x["answer"])) == "right") for x in A if x["id"] in half]
    def note(**x):
        past.append(x)
        with open(f, "a", encoding="utf-8") as o: o.write(json.dumps(x, ensure_ascii=False) + "\n")
        log(x)
    stage, tried = ("ranking", [setups.name(c) for c in STAGES["ranking"][1] + [STAGES["ranking"][2]]]) if not past else (None, None)     # round 1 was run by run sheet 4
    while True:
        base = setups.name({})
        if stage:
            out = table(tried); keep, why = decide(out, tried, right)
            change = [c for st in STAGES.values() for c in st[1] + [st[2]] if setups.name(c) == keep][:1]; stop = why.startswith("helps")
            if change and not stop: save(path(coll, "kept.json"), setups.KEPT + [[f"round {len(past) + 1}", change[0]]])
            note(round=len(past) + 1, base=base, stage=stage, tried=tried, keep=keep, why=why, at=time.strftime("%F %T"),
                 results={n: {k: out[n][k]["against_baseline"] for k in KINDS} | {"seconds": out[n]["seconds"]} for n in tried}, lost={k: out[base][k]["lost"] for k in KINDS})
            if stop: return log("stopped: a person has to decide")
            importlib.reload(setups); base = setups.name({})
        if len(past) >= 6 or [x["why"] for x in past[-2:]] == ["no gain"] * 2: return log("stopped: end of the rounds")
        if time.time() - t0 > hours * 3600: return log("stopped: hours used up; the same command goes on")
        run("pipeline.py", coll, model, base); out = table(); lost = {st: sum(out[base][k]["lost"][c] for k in KINDS for c in STAGES[st][0]) for st in STAGES}
        used = {x["stage"] for x in past if x["base"] == base}; stage = None
        for st in sorted(lost, key=lost.get, reverse=True):
            # a flow can only replace the flow that is kept, and that stack was already measured in an earlier round
            new = lambda c: any(setups.BASE.get(k) != v for k, v in c.items()) and not ("flow" in c and setups.BASE.get("flow", "single") != "single")
            todo = [c for c in STAGES[st][1] if new(c)]
            if st not in used and todo: stage = st; tried = [setups.name(c) for c in todo + [STAGES[st][2]] if new(c)]; break
        if not stage: return log("stopped: nothing left to try")
        log(f"round {len(past) + 1} on {base}: {stage}, because of lost answers {lost}; trying {tried}")
        run("pipeline.py", coll, model, *tried)


if __name__ == "__main__": main()
