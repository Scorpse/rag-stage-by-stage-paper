"""Five ways to cut a document into chunks of at most MAX tokens.
Every chunker returns (start, end, text_to_embed) triples, so retrieved chunks
can be scored against the benchmark's character spans."""
import bisect, re

class Counter:
    """Token counts for any character range of one document, from one tokenizer pass."""
    def __init__(self, tok, text):
        enc = tok.encode(text, add_special_tokens=False)
        self.starts = [s for s, _ in enc.offsets]
        self.offsets = enc.offsets
    def count(self, a, b):
        return bisect.bisect_left(self.starts, b) - bisect.bisect_left(self.starts, a)

def trim(text, a, b):
    """Shrink a span so it doesn't start or end with whitespace."""
    while a < b and text[a].isspace(): a += 1
    while b > a and text[b - 1].isspace(): b -= 1
    return a, b

def fixed(text, c, max_tokens, overlap=30):
    """Every max_tokens tokens, with a small overlap. Blind to sentences and structure."""
    out, step, offs = [], max_tokens - overlap, c.offsets
    for i in range(0, len(offs), step):
        a, b = offs[i][0], offs[min(i + max_tokens, len(offs)) - 1][1]
        out.append((a, b, text[a:b]))
        if i + max_tokens >= len(offs): break
    return out

def _split_keep(text, a, b, sep):
    parts, pos = [], a
    while True:
        k = text.find(sep, pos, b)
        if k < 0:
            parts.append((pos, b)); return parts
        parts.append((pos, k + len(sep))); pos = k + len(sep)

def _merge(spans, c, max_tokens):
    out, cur = [], None
    for a, b in spans:
        if cur and c.count(cur[0], b) <= max_tokens:
            cur = (cur[0], b)
        else:
            if cur: out.append(cur)
            cur = (a, b)
    if cur: out.append(cur)
    return out

def recursive(text, c, max_tokens, seps=("\n\n", "\n", ". ", " ")):
    """Split on the largest separator that works, recurse on pieces still too big, then merge small neighbours."""
    def go(a, b, seps):
        if c.count(a, b) <= max_tokens: return [(a, b)]
        for i, sep in enumerate(seps):
            if text.find(sep, a, b) >= 0:
                pieces = []
                for pa, pb in _split_keep(text, a, b, sep):
                    pieces += go(pa, pb, seps[i + 1:])
                return _merge(pieces, c, max_tokens)
        return [(s, e) for s, e, _ in hard_split(a, b, c, max_tokens)]
    spans = [trim(text, a, b) for a, b in go(0, len(text), seps)]
    return [(a, b, text[a:b]) for a, b in spans if b > a]

SENTENCE = re.compile(r"(?<=[.!?;:])\s+(?=[\"'“(\[]?[A-Z0-9])|\n+")

def sentences(text):
    """Sentence spans: ends of sentences and line breaks. Abbreviations will fool it sometimes."""
    out, pos = [], 0
    for m in SENTENCE.finditer(text):
        a, b = trim(text, pos, m.start())
        if b > a: out.append((a, b))
        pos = m.end()
    a, b = trim(text, pos, len(text))
    if b > a: out.append((a, b))
    return out

def _group(spans, c, max_tokens, breaks=()):
    """Group consecutive spans up to max_tokens, also starting a new group at each index in breaks."""
    out, cur, breaks = [], None, set(breaks)
    for i, (a, b) in enumerate(spans):
        if cur and i not in breaks and c.count(cur[0], b) <= max_tokens:
            cur = (cur[0], b)
        else:
            if cur: out.append(cur)
            cur = (a, b)
    if cur: out.append(cur)
    res = []
    for a, b in out:                      # a single sentence longer than the limit
        res += [(a, b)] if c.count(a, b) <= max_tokens else [(s, e) for s, e, _ in hard_split(a, b, c, max_tokens)]
    return res

def hard_split(a, b, c, max_tokens):
    """Last resort for a piece with no usable separator: cut it every max_tokens tokens."""
    i, j = bisect.bisect_left(c.starts, a), bisect.bisect_left(c.starts, b)
    offs = c.offsets[i:j]
    return [(offs[k][0], offs[min(k + max_tokens, len(offs)) - 1][1], None) for k in range(0, len(offs), max_tokens)]

def sentence(text, c, max_tokens):
    """Whole sentences, grouped up to the limit."""
    return [(a, b, text[a:b]) for a, b in _group(sentences(text), c, max_tokens)]

def semantic(text, c, max_tokens, embed, percentile=95):
    """Embed each sentence and cut where the next sentence is least like the last one,
    at the doc's 95th-percentile distance, as the common implementations do by default."""
    import numpy as np
    sents = sentences(text)
    if len(sents) < 3: return sentence(text, c, max_tokens)
    v = embed([text[a:b] for a, b in sents])
    dist = 1 - (v[:-1] * v[1:]).sum(1)
    cut = np.percentile(dist, percentile)
    breaks = [i + 1 for i, d in enumerate(dist) if d > cut]
    return [(a, b, text[a:b]) for a, b in _group(sents, c, max_tokens, breaks)]

HEADING = re.compile(r"^(ARTICLE|Article|SECTION|Section)\s+[\dIVXLC]+\b|^\d+(\.\d+)*\.?\s+\S|^[A-Z][A-Z0-9 ,;&'\-]{5,}$")
SUBPOINT = re.compile(r"^\(?([a-z]|[ivx]+|\d+)\)\s")

def structure(text, c, max_tokens):
    """Cut at the document's own structure: a numbered section or a heading starts a new chunk,
    sub-points stay with their section, and a section too long for one chunk is split at line
    boundaries with its first line repeated in front of each piece for embedding."""
    lines = []
    for m in re.finditer(r"[^\n]+", text):
        a, b = trim(text, m.start(), m.end())
        if b > a: lines.append((a, b))
    blocks = []                                    # a line too long for one chunk becomes its sentences
    for a, b in lines:
        if c.count(a, b) <= max_tokens - 60:
            blocks.append((a, b))
        else:
            blocks += [(a + s, a + e) for s, e in sentences(text[a:b])]
    lines = blocks
    sections, cur = [], []
    for a, b in lines:
        line = text[a:b]
        if HEADING.match(line) and not SUBPOINT.match(line) and cur:
            sections.append(cur); cur = []
        cur.append((a, b))
    if cur: sections.append(cur)
    out, title = [], ""
    for sec in sections:
        first = text[sec[0][0]:sec[0][1]]
        if len(sec) == 1 and len(first) < 80 and first.isupper():
            title = first                          # a bare heading line: carry it as context
        head = first[:200]
        for a, b in _group(sec, c, max_tokens - 60):
            prefix = (title + "\n" if title else "") + (head + "\n" if a != sec[0][0] else "")
            out.append((a, b, prefix + text[a:b]))
    return out
