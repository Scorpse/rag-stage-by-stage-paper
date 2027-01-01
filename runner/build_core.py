"""Builds the one collection behind the end-to-end test, and its candidate questions.

Documents: whole Wikipedia articles from two public sets with licences that allow commercial use.
  FRAMES articles  2,524 pages behind Google's FRAMES questions, as text (parasail-ai/frames-benchmark-wikipedia, CC BY-SA)
  NQ articles      the pages of Google's Natural Questions, development part, as HTML (CC BY-SA)
Questions, before anyone has read them:
  lookup   Natural Questions: typed into a search engine by real people; at least 3 of 5 annotators marked a short answer
  chained  FRAMES: written by people, needs 2 to 4 articles; questions that need a table are left out, because the text
           copy of these articles has no tables
  absent   Natural Questions whose article is kept out of the collection
Usage: python build_core.py FOLDER_WITH_DOWNLOADS OUTPUT_FOLDER
Output: docs.jsonl (id, title, source, text), candidates.jsonl
"""
import ast, collections, csv, json, os, random, re, sys
from multiprocessing import Pool
import pyarrow.parquet as pq
from lxml import html as LH

IN, OUT = sys.argv[1], sys.argv[2]
END = {"references", "external links", "see also", "notes", "further reading", "bibliography", "sources", "footnotes", "citations"}
BLOCK = {"p", "li", "dd", "dt", "h1", "h2", "h3", "h4", "h5", "h6", "caption", "blockquote"}
clean = lambda s: re.sub(r"\s+", " ", re.sub(r"\[\s*(\d+|edit|citation needed)\s*\]", "", s)).strip()
norm = lambda s: " ".join(re.sub(r"[^\w]+", " ", s.lower()).split())


def lines(el):
    """One line for each paragraph, list item, heading and table row, in reading order."""
    if not isinstance(el.tag, str) or el.tag in ("style", "script", "sup"): return []
    if el.tag == "tr":
        cells = [clean(c.text_content()) for c in el if c.tag in ("td", "th")]
        return [" | ".join(c for c in cells if c)] if any(cells) else []
    if el.tag in BLOCK and not any(isinstance(d.tag, str) and d.tag in ("table", "ul", "ol") for d in el.iterdescendants()):
        t = clean(el.text_content())
        return [("## " + t if el.tag[0] == "h" and el.tag[1:].isdigit() else t)] if t else []
    out = [clean(el.text)] if el.tag in BLOCK and el.text and clean(el.text) else []
    for c in el: out += lines(c)
    return out


def article(raw):
    out = []
    for l in lines(LH.fromstring(raw)):
        if l.startswith("## ") and norm(l) in END: break
        out.append(l)
    return out


def nq(row):
    d, a = row["document"], row["annotations"]
    raw = d["html"].encode(); shorts, places = collections.Counter(), collections.Counter()
    for la, sa in zip(a["long_answer"], a["short_answers"]):
        if sa["text"] and la["start_byte"] >= 0:
            shorts[" ; ".join(sa["text"])] += 1; places[(la["start_byte"], la["end_byte"])] += 1
    text = article(d["html"])
    r = dict(title=clean(d["title"]), url=d["url"], text="\n".join(text), id="nq-" + row["id"], q=row["question"]["text"], agree=sum(shorts.values()))
    if r["agree"] >= 3:
        (s, e), n = places.most_common(1)[0]
        ev = "\n".join(lines(LH.fromstring(raw[s:e].decode())))
        at = r["text"].find(ev)
        r.update(answers=[k for k, _ in shorts.most_common()], place_agree=n, evidence=ev, at=at, form=re.match(rb"<(\w+)", raw[s:e]).group(1).decode().lower())
    return r


def main():
    os.makedirs(OUT, exist_ok=True); rng = random.Random(2028)
    # ---------- FRAMES ----------
    docs, by_q = {}, collections.defaultdict(list)
    for w in pq.read_table(f"{IN}/fw.parquet").to_pylist():
        t = w["text"].split("== References ==")[0].strip()
        if len(t.split()) < 50: continue
        k = w["title"].replace("_", " "); docs[k] = dict(id=k, title=k, source="FRAMES", url=w["link"], text="\n".join(clean(l) for l in t.split("\n") if clean(l)))
        for i in w["frames_prompt_id"]: by_q[i].append(k)
    cand = []
    for i, r in enumerate(csv.DictReader(open(f"{IN}/frames.tsv", encoding="utf-8"), delimiter="\t")):
        need = len(set(ast.literal_eval(r["wiki_links"])))
        if 2 <= need <= 4 and len(by_q[i]) >= need and "Tabular" not in r["reasoning_types"]:
            cand.append(dict(id=f"fr-{i}", kind="chained", q=clean(r["Prompt"]), answers=[clean(r["Answer"])], docs=by_q[i], types=r["reasoning_types"]))
    # ---------- Natural Questions ----------
    rows = []
    for f in sorted(x for x in os.listdir(IN) if re.match(r"nq\d+\.parquet", x)):
        P = pq.ParquetFile(f"{IN}/{f}")
        with Pool() as pool:
            for b in P.iter_batches(64, columns=["id", "document", "question", "annotations"]): rows += pool.map(nq, b.to_pylist(), 8)
    titles = {norm(k) for k in docs}; seen = set(); good = []; pages = []
    for r in rows:
        if norm(r["title"]) in titles or r["title"] in seen or not 80 <= len(r["text"].split()) <= 25000: continue
        seen.add(r["title"]); pages.append(r)
        if r["agree"] >= 3 and r["at"] >= 0 and r["place_agree"] >= 2 and len(r["evidence"].split()) <= 400: good.append(r)
    rng.shuffle(good); out = {r["title"] for r in good[:170]}                        # the articles that stay outside
    for r in pages:
        if r["title"] not in out: docs[r["title"]] = dict(id=r["title"], title=r["title"], source="NQ", url=r["url"], text=r["text"])
    for n, r in enumerate(good):
        cand.append(dict(id=r["id"], kind="absent" if n < 170 else "lookup", q=r["q"], answers=r["answers"], docs=[r["title"]], agree=r["agree"],
                         form=r["form"], evidence=r["evidence"], span=[r["at"], r["at"] + len(r["evidence"])]))
    with open(f"{OUT}/docs.jsonl", "w", encoding="utf-8") as f:
        for d in docs.values(): f.write(json.dumps(d, ensure_ascii=False) + "\n")
    with open(f"{OUT}/candidates.jsonl", "w", encoding="utf-8") as f:
        for c in cand: f.write(json.dumps(c, ensure_ascii=False) + "\n")
    print("articles", collections.Counter(d["source"] for d in docs.values()), "words", sum(len(d["text"].split()) for d in docs.values()))
    print("candidates", collections.Counter(c["kind"] for c in cand), "NQ rows", len(rows), "3+ agree", sum(r["agree"] >= 3 for r in rows),
          "evidence found", sum(r["agree"] >= 3 and r["at"] >= 0 for r in rows), collections.Counter(c.get("form") for c in cand))


if __name__ == "__main__": main()
