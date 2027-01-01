"""The question check, before any setup is measured.

Usage: python check_questions.py COLLECTION prepare            questions.jsonl = every candidate that nobody has left out yet
       python check_questions.py COLLECTION list JUDGE MODEL…  after pipeline.py and judge.py: which questions a person must read
       python check_questions.py COLLECTION split              after the reading: fixes the set and gives each question its half
A question that no model gets right, even with its own articles in front of it, may be broken. A question without an answer in the
collection that some model answers right may have one after all. Both are listed for reading; nothing is removed here.
"""
import sys
from common import *
from judge import bare

HERE = os.path.dirname(os.path.abspath(__file__)); SETUPS = ("base0+flow=oracle", "base0+flow=oracle_long", "base0+budget=8000")


def main():
    coll, what, *rest = sys.argv[1:]
    if what == "prepare":
        out = json.load(open(os.path.join(HERE, "questions_left_out.json"), encoding="utf-8"))["left_out"]; Q = [x for x in read(path(coll, "candidates.jsonl")) if x["id"] not in out]
        for x in Q:
            if x.get("span") and not x.get("marks"): x["marks"] = [dict(doc=x["docs"][0], a=x["span"][0], b=x["span"][1])]
        with open(path(coll, "questions.jsonl"), "w", encoding="utf-8") as f: f.writelines(json.dumps(x, ensure_ascii=False) + "\n" for x in Q)
        return log(len(Q), "questions")
    if what == "split":
        import random
        out = json.load(open(os.path.join(HERE, "questions_left_out.json"), encoding="utf-8"))["left_out"]; Q = [x for x in read(path(coll, "questions.jsonl")) if x["id"] not in out]; keep = []
        if any("half" in x for x in Q): sys.exit("already split")
        for k, most in (("lookup", 240), ("chained", 400), ("absent", 160)):
            l = sorted((x for x in Q if x["kind"] == k), key=lambda x: x["id"]); random.Random(17).shuffle(l); l = l[:min(most, len(l) // 2 * 2)]
            for n, x in enumerate(l): x["half"] = "working" if n % 2 == 0 else "unseen"
            keep += l; log(k, len(l) // 2, "in each half")
        with open(path(coll, "questions.jsonl"), "w", encoding="utf-8") as f: f.writelines(json.dumps(x, ensure_ascii=False) + "\n" for x in keep)
        return
    judge, *models = rest; G = json.load(open(path(coll, "grades", run_name(judge) + ".json"), encoding="utf-8")); Q = {x["id"]: x for x in read(path(coll, "questions.jsonl"))}; right, said = {}, {}
    for m in models:
        for s in SETUPS:
            f = path(coll, "answers", run_name(m), s.replace("=", "_") + ".jsonl")
            for x in read(f) if os.path.exists(f) else []:
                said.setdefault(x["id"], {})[f"{m} {s}"] = x["answer"]
                if G.get(x["id"], {}).get(bare(x["answer"])) == "right": right.setdefault(x["id"], set()).add(m)
    L = [dict(id=i, kind=q["kind"], q=q["q"], expected=q["answers"], docs=q["docs"], answers=said[i]) for i, q in Q.items() if (i in right) == (q["kind"] == "absent")]
    save(path(coll, "to_read.json"), L); log({k: f"{sum(x['kind'] == k for x in L)} of {sum(q['kind'] == k for q in Q.values())} to read" for k in ("lookup", "chained", "absent")})


if __name__ == "__main__": main()
