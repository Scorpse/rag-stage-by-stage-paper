"""Downloads the public files behind the main collection, at fixed versions, and checks each one.   Usage: python download.py FOLDER"""
import hashlib, os, sys, urllib.request
HF = "https://huggingface.co/datasets/"
FILES = {
    "nq0.parquet": ("google-research-datasets/natural_questions/resolve/e8103d566bef4154c2c12b17c6095ec5275840cc/default/validation-00000-of-00007.parquet", "6566a5b9ac5dbe569f77cd7e565908a4194b538353d5dcd6243d7ea15e8e29fa"),
    "nq1.parquet": ("google-research-datasets/natural_questions/resolve/e8103d566bef4154c2c12b17c6095ec5275840cc/default/validation-00001-of-00007.parquet", "b919537b9fb8bd4a2cfa3dd4e80d330efd699bae29f0b5d82dd52107949c71bb"),
    "fw.parquet": ("parasail-ai/frames-benchmark-wikipedia/resolve/7aae7084416224f1530aaae5b6fda673787f4122/data/train-00000-of-00001.parquet", "90a3b5bcec47a4f10ffbbe884844e191b83f8c610a3cfcab4793f5beff8f680b"),
    "frames.tsv": ("google/frames-benchmark/resolve/01448f9500f3a1d19d442c74b5c0f18b63bc7abc/test.tsv", "5a793c82a5fd400ffbed7cc1ccd25f5d2214246d8bf6d63a6c8eb82e4b73e92e")}
out = sys.argv[1]; os.makedirs(out, exist_ok=True)
for name, (url, want) in FILES.items():
    f = os.path.join(out, name)
    if not os.path.exists(f): urllib.request.urlretrieve(HF + url, f + ".part"); os.replace(f + ".part", f)
    got = hashlib.sha256(open(f, "rb").read()).hexdigest()
    if got != want: sys.exit(f"{name}: not the version this study used ({got})")
    print("ok", name)
