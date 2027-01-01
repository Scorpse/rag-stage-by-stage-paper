"""The study's tables: each setup against the baseline, question by question.

Usage: python report.py COLLECTION GENERATOR JUDGE
A question counts as right if the judge said right; for a question whose answer isn't in the collection, if the system declined.
passes_on: of the evidence a changed setup finds more (or fewer) of, how much arrives in the answers.
"""
import glob, os, re, sys
from common import *
from judge import bare
from setups import name as setup_name

BASELINE = os.environ.get("BASELINE", setup_name({}))                  # for the installed setups: GENERATOR is app, and BASELINE=b0-baseline
CAUSES = ("not found", "ranked too low", "wrong with the evidence there", "declined with the evidence there", "answered but should decline", "the setup failed", "the reply was cut")


def cause(x):
    """The first stage where a question that wasn't answered right went wrong. None if it was right."""
    if x["right"]: return None
    if x["errors"] and not x["answer"]: return CAUSES[5]
    if x.get("cut"): return CAUSES[6]                            # stopped by the length limit: not the same as a wrong answer
    if x["kind"] == "absent": return CAUSES[4]
    m = lambda a, b: x[a] if x[a] is not None else x[b]
    if m("marks_found", "docs_found") < 1: return CAUSES[0] if m("marks_candidates", "docs_candidates") < 1 else CAUSES[1]
    return CAUSES[3] if x["refused"] else CAUSES[2]


def main():
    coll, gen, judge = sys.argv[1:]; s = lambda m: re.sub(r"[^\w.-]", "-", m); G = json.load(open(path(coll, "grades", s(judge) + ".json"), encoding="utf-8"))
    A = {}; half = {q["id"] for q in questions(coll)}
    for f in glob.glob(path(coll, "answers", s(gen), "*.jsonl")):
        for x in read(f):
            if x["id"] not in half: continue
            v = None if x["refused"] else G.get(x["id"], {}).get(bare(x["answer"]))
            x["right"] = float(x["refused"]) if x["kind"] == "absent" else float(v == "right"); x["no_verdict"] = x["kind"] != "absent" and not x["refused"] and v is None
            A.setdefault(x["setup"], {})[x["id"]] = x
    if gen != "app": A = {n: d for n, d in A.items() if re.fullmatch(r"base\d+", n) or n.startswith(BASELINE + "+") or "flow=closed" in n or "flow=oracle" in n}      # this round; earlier rounds are in climb.jsonl
    part = [n for n, d in A.items() if len(d) < len(A[BASELINE])]         # stopped in the middle; the next run of the pipeline goes on with them
    for n in part: print("left out, not every question has an answer yet:", n, len(A.pop(n)))
    ids = sorted(A[BASELINE]); kinds = sorted({A[BASELINE][i]["kind"] for i in ids}); out = {}
    mean = lambda xs: round(float(np.mean([x for x in xs if x is not None] or [0])), 3)
    found = lambda x: x["marks_found"] if x["marks_found"] is not None else x["docs_found"]
    for n, d in A.items():
        assert sorted(d) == ids, f"{n}: not every question has an answer"
        asked = [i for i in ids if d[i]["calls"] != 0]              # with the right documents, absent questions have nothing to hand over and aren't asked
        r = {"n": len(ids), "asked": len(asked), "seconds": mean([d[i]["seconds"] + d[i]["search_seconds"] for i in asked]), "calls": mean([d[i]["calls"] for i in asked]), "read": mean([d[i]["read"] for i in asked]),
             "no_verdict": sum(d[i]["no_verdict"] for i in ids), "server_errors": sum(d[i]["errors"] for i in ids),
             "cut_answers": sum(bool(d[i].get("cut")) for i in ids), "cut_replies": sum(d[i].get("cut_replies", 0) for i in ids)}
        for k in kinds:
            I = [i for i in ids if d[i]["kind"] == k]; r[k] = dict(n=len(I), right=int(sum(d[i]["right"] for i in I)), refused=sum(d[i]["refused"] for i in I))
            r[k]["lost"] = {c: sum(cause(d[i]) == c for i in I) for c in CAUSES}
            if k != "absent": r[k].update(all_evidence=sum(found(d[i]) == 1 for i in I), right_without_it=int(sum(d[i]["right"] for i in I if found(d[i]) < 1)))
            if n != BASELINE:
                b = A[BASELINE]; r[k]["against_baseline"] = boot([b[i]["right"] for i in I], [d[i]["right"] for i in I])
                if k != "absent":
                    e = boot([found(b[i]) == 1 for i in I], [found(d[i]) == 1 for i in I]); r[k]["evidence_against_baseline"] = e
                    r[k]["passes_on"] = round(r[k]["against_baseline"]["diff"] / e["diff"], 2) if abs(e["diff"]) >= 0.02 else None
        out[n] = r
    tried = [n for n in out if n != BASELINE and (gen == "app" or n.startswith(BASELINE)) and not n.endswith(("closed", "oracle", "oracle_long"))]
    if os.environ.get("TRIED"): tried = os.environ["TRIED"].split()   # only this round's methods: earlier rounds on the same stack had their own correction
    for k in kinds:                                              # one correction for every method tried in the round, whatever its stage; the limits aren't methods
        for n, p in holm({n: out[n][k]["against_baseline"]["p"] for n in tried}).items(): out[n][k]["against_baseline"]["p_holm"] = p
    save(path(coll, "report", s(gen) + "-" + os.environ.get("HALF", "working") + ".json"), out)
    print(f"{'setup':28}" + "".join(f"{k + ' right (evidence)':>28}" for k in kinds) + f"{'calls':>7}{'read':>8}{'sec':>7}")
    for n, r in out.items():
        print(f"{n:28}" + "".join(("not asked" if k == "absent" and "oracle" in n else f"{r[k]['right']}/{r[k]['n']}").rjust(20) + (f" ({r[k]['all_evidence']})" if k != 'absent' else "").ljust(8) for k in kinds) + f"{r['calls']:7.1f}{r['read']:8.0f}{r['seconds']:7.1f}")

    cut = {n: r["cut_answers"] for n, r in out.items() if r["cut_answers"]}
    if cut: print("\nanswers stopped by the length limit; raise the limit and run these again before comparing:", cut)
    print(f"\nagainst {BASELINE}: difference in right answers, 95% interval, better/worse, p after Holm")
    for n in out:
        if n == BASELINE: continue
        for k in kinds:
            if k == "absent" and "oracle" in n: continue         # not asked: there is nothing to hand over, so its column says nothing about the model
            b = out[n][k]["against_baseline"]; print(f"  {n:30}{k:9}{b['diff']:+.3f} ({b['low']:+.3f} to {b['high']:+.3f})  {b['better']}/{b['worse']}  {b.get('p_holm', '')}")
    print("\nwhere the current stack loses its answers")
    for k in kinds: print(f"  {k:10}", ", ".join(f"{c}: {v}" for c, v in out[BASELINE][k]["lost"].items() if v))


if __name__ == "__main__": main()
