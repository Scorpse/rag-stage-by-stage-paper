"""A local model reads every distinct answer beside the expected one. It isn't told which setup wrote it, and the order is shuffled.

Usage: python judge.py COLLECTION JUDGE     Writes WORK/COLLECTION/grades/JUDGE.json: {question id: {answer: verdict}}
"""
import glob, os, random, re, sys
from common import *

GRADE_ALL = os.environ.get("GRADE_ALL") == "1"                  # the question check also grades answers to questions that should be declined
RULE = ("You grade answers from a question-answering system against an expected answer.\n"
        "right: gives the expected fact, in any wording, at least as exact as the question asks. Extra correct detail is fine.\n"
        "partly: gives some of what was asked, or the right fact beside a wrong claim, or a less exact fact than the question asks for.\n"
        "wrong: another fact, no fact, or a refusal.\nGive a short reason, then the verdict.")


def grade(llm, q, answers, a, rule=RULE):
    return llm.verdict(rule, f"Question: {q}\n\nExpected answer (any one of these):\n" + "\n".join(answers) + f"\n\nAnswer to grade:\n{a}", ["right", "partly", "wrong"])[0]


def main():
    coll, model = sys.argv[1:]; Q = {q["id"]: q for q in read(path(coll, "questions.jsonl"))}; llm = LLM(model, 8192)
    pairs = {(x["id"], bare(x["answer"])) for f in glob.glob(path(coll, "answers", "*", "*.jsonl")) for x in read(f) if not x["refused"] and (Q[x["id"]]["kind"] != "absent" or GRADE_ALL)}
    pairs = sorted(pairs); random.Random(5).shuffle(pairs); G = {}
    for q, a in pairs:
        v = grade(llm, Q[q]["q"], Q[q]["answers"], a)
        G.setdefault(q, {})[a] = v
    save(path(coll, "grades", re.sub(r"[^\w.-]", "-", model) + ".json"), G); log(len(pairs), "distinct answers graded,", sum(v is None for g in G.values() for v in g.values()), "without a verdict"); llm.unload()


def bare(t): return re.sub(r"\s*(?:[\[【(]\s*S\d+(\s*[,;]\s*S?\d+)*\s*[\]】)]|\[\s*\d{1,2}(\s*[,;]\s*\d{1,2})*\s*\])", "", t).strip()
if __name__ == "__main__": main()
