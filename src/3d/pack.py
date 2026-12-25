"""Пакует 3D-модель клуба для сайта: python3 src/3d/pack.py ПАПКА_СО_СТРАНИЦЕЙ_МОДЕЛИ
Берёт mesh.json, model.json и текстуры, кладёт в site/assets/3d: club.bin (gzip) и *.webp.
Площади и размеры комнат в файл не попадают: на сайте они не обещаны."""
import base64, glob, gzip, json, os, struct, sys
import numpy as np
from PIL import Image

src = sys.argv[1]
out = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "site", "assets", "3d")
os.makedirs(out, exist_ok=True)
d = json.load(open(os.path.join(src, "model.json")))
b = base64.b64decode(json.load(open(os.path.join(src, "mesh.json")))["base64"])
data = bytearray()


def put(a):
    while len(data) % 4:
        data.append(0)
    o = len(data)
    data.extend(a.tobytes())
    return o


def quant(a):  # float32 -> uint16 внутри границ куска, точность для здания около 0,3 мм
    lo = a.min(0)
    k = (a.max(0) - lo) / 65535
    q = np.round((a - lo) / np.where(k == 0, 1, k)).astype("<u2")
    return q, [round(float(x), 6) for x in lo], [float(f"{x:.9g}") for x in k]


batches = []
for x in d["batches"]:
    n = x["n"]
    y = {k: x[k] for k in "gmcni"}
    f = lambda k, w: np.frombuffer(b, "<f4", n * w, x[k]).reshape(-1, w)
    q, lo, k = quant(f("p", 3))
    # столбцами: так gzip сжимает заметно лучше
    y["p"], y["pl"], y["pk"] = put(q.T.copy()), lo, k
    y["q"] = put(np.frombuffer(b, "i1", n * 4, x["q"]).reshape(-1, 4)[:, :3].T.copy())
    ix = np.frombuffer(b, "<u4", x["i"], x["x"]).astype(np.int64)
    assert n < 65536
    y["x"] = put(np.diff(ix, prepend=0).astype("<i4").astype("<u2"))  # разности по модулю 65536
    for c in "uv":
        if c in x:
            q, lo, k = quant(f(c, 2))
            y[c], y[c + "l"], y[c + "k"] = put(q.T.copy()), lo, k
    if "k" in x:
        c = np.frombuffer(b, "<u2", n * 4, x["k"]).reshape(-1, 4)[:, :3] / 65535
        y["k"] = put(np.round(np.sqrt(c) * 255).astype("u1").T.copy())
    batches.append(y)
head = {k: d[k] for k in ("mats", "ML", "MS", "MV", "ZC", "corridor", "walls", "grid", "exposure")}
head["batches"] = batches
head["rooms"] = [{"id": r["id"], "b": r["b"]} for r in d["rooms"]]
j = json.dumps(head, ensure_ascii=False, separators=(",", ":")).encode()
j += b" " * (-len(j) % 4)
raw = struct.pack("<I", len(j)) + j + bytes(data)
open(os.path.join(out, "club.bin"), "wb").write(gzip.compress(raw, 9, mtime=0))
for f in glob.glob(os.path.join(src, "*.jpg")):
    n = os.path.basename(f)[:-4]
    Image.open(f).convert("RGB").save(os.path.join(out, n + ".webp"), quality=80 if n == "tex-turf" else 90, method=6)
print("модель", len(raw), "->", os.path.getsize(os.path.join(out, "club.bin")))
for f in sorted(os.listdir(out)):
    print(" ", os.path.getsize(os.path.join(out, f)), f)
