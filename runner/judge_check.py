"""How often does a judge agree with answers that were read? Compares two rules and several models before the grading rule is fixed.

Usage: python judge_check.py COLLECTION MODEL [PERSON.json]
judge_check.json holds 150 answers of the question check with the verdict of a careful reading (right or not; null = open to debate, left out).
PERSON.json, if given, holds answers from an earlier test, graded by a person. Prints agreement and every disagreement; writes WORK/COLLECTION/judge_check-MODEL.json.
"""
import sys
from common import *
from judge import RULE, bare, grade

# Tried and not used: for the best judge it was no better than the first rule.
SECOND = ("You grade the answer to a question. The expected answer holds the fact that is wanted. It may also hold things the question doesn't ask for, such as a full name, a date or background.\n"
          "First see what the question asks. Then compare only that.\n"
          "right: gives every part the question asks for. A shorter or longer name for the same person, place or work, other wording, spelling, units, extra correct detail and source marks like [S1] make no difference.\n"
          "partly: gives some parts but not all, or something less exact than the question asks (a year when it asks for the date), or the right fact beside another fact that contradicts it.\n"
          "wrong: another fact, another number or date, no answer, or a refusal.\nGive a short reason, then the verdict.")


def main():
    coll, model, *person = sys.argv[1:]; Q = {x["id"]: x for x in read(path(coll, "candidates.jsonl"))}; llm = LLM(model, 8192); out = []
    sets = {"read": [dict(id=x["id"], q=Q[x["id"]]["q"], answers=Q[x["id"]]["answers"], answer=x["answer"], right=x["right"]) for x in json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "judge_check.json"), encoding="utf-8")) if x["right"] is not None]}
    if person: sets["person"] = json.load(open(person[0], encoding="utf-8"))
    for rule, text in (("old", RULE), ("new", SECOND)):
        for name, items in sets.items():
            v = [grade(llm, x["q"], x["answers"], bare(x["answer"]), text) for x in items]
            same = sum((g == "right") == x["right"] for g, x in zip(v, items)); harsh = sum(g != "right" and x["right"] for g, x in zip(v, items))
            print(f"{model} | {rule} rule | {name}: same {same} of {len(items)}, too strict {harsh}, too lenient {len(items) - same - harsh}, no verdict {v.count(None)}", flush=True)
            out += [dict(set=name, rule=rule, verdict=g, **x) for g, x in zip(v, items)]
    save(path(coll, f"judge_check-{run_name(model)}.json"), out); llm.unload()


if __name__ == "__main__": main()
