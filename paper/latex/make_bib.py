"""Writes refs.bib from saved arXiv abstract pages, so that no title or author is typed by hand. Usage: python make_bib.py FOLDER_OF_PAGES"""
import html, os, re, sys, unicodedata
KEYS = {"2005.11401": "lewis2020rag", "2107.05720": "formal2021splade", "2210.03629": "yao2023react", "2212.10509": "trivedi2023ircot", "2306.05685": "zheng2023judge",
        "2307.03172": "liu2024lost", "2309.15217": "es2024ragas", "2310.11511": "asai2024selfrag", "2401.05856": "barnett2024seven", "2401.15391": "tang2024multihop",
        "2401.15884": "yan2024crag", "2402.03216": "chen2024bgem3", "2403.09040": "hsia2024ragged", "2403.14403": "jeong2024adaptive", "2407.01219": "wang2024best",
        "2409.12941": "krishna2025frames", "2410.12248": "liu2024cofe", "2410.20878": "kim2024autorag", "2412.15529": "zhang2024xrag", "2501.07391": "li2025best",
        "2505.03970": "zheng2025legal", "2505.09388": "qwen2025qwen3", "2506.05176": "zhang2025qwenembed", "2508.10925": "openai2025gptoss", "2508.21085": "awasthy2025granite",
        "2601.12991": "tian2026ragexplorer", "2603.10765": "li2026ragperf", "2605.05253": "sun2026enterprise", "2605.30029": "chen2026raise", "2607.02770": "gemma2026gemma4",
        "2608.03860": "apurba2026sciret", "2609.05760": "feric2026ragmark", "2610.21184": "wei2026beyond", "2610.29722": "levy2026lasagna", "2612.26285": "stobieniecka2026causal",
        "2612.35738": "kumar2026audit"}
TEAM = {"2508.10925": "{OpenAI}", "2607.02770": "{Gemma Team}"}
COMBINING = {"\u0301": "'", "\u0300": "`", "\u0308": '"', "\u0302": "^", "\u0303": "~", "\u030c": "v", "\u0327": "c", "\u0306": "u", "\u030a": "r", "\u0328": "k", "\u0307": ".", "\u0304": "=", "\u0326": "c"}
SPECIAL = {"ł": r"{\l}", "Ł": r"{\L}", "ø": r"{\o}", "ß": r"{\ss}", "ı": r"{\i}", "&": r"\&", "’": "'"}


def tex(s):
    out = ""
    for c in s:
        if c in SPECIAL: out += SPECIAL[c]; continue
        d = unicodedata.normalize("NFD", c)
        out += "{\\%s{%s}}" % (COMBINING[d[1]], d[0]) if len(d) == 2 else c
    assert out.isascii(), out
    return out


out = []
for number, key in KEYS.items():
    t = open(os.path.join(sys.argv[1], number + ".html"), encoding="utf-8").read(); g = lambda k: [html.unescape(x) for x in re.findall(r'name="citation_%s" content="([^"]*)"' % k, t)]
    a = [TEAM[number]] if number in TEAM else [tex(x) for x in g("author")]
    out.append("@misc{%s,\n  title = {{%s}},\n  author = {%s},\n  year = {%s},\n  howpublished = {arXiv:%s},\n  url = {https://arxiv.org/abs/%s}\n}\n"
               % (key, tex(g("title")[0]), " and ".join(a[:10]) + (" and others" if len(a) > 10 else ""), g("date")[0][:4], number, number))
out.append(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "refs_other.bib"), encoding="ascii").read())
open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "refs.bib"), "w", encoding="ascii").write("\n".join(out))
