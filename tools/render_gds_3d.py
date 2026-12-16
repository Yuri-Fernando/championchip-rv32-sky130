"""Vistas 3D do layout final (GDS) a partir dos poligonos reais do SKY130.

Gera, ao lado do GDS:
  <nome>_layout_3d.png       chip inteiro, camadas empilhadas (vista explodida isometrica)
  <nome>_layout_3d_zoom.png  regiao pequena em 3D real (poligonos extrudados)

Cada camada e rasterizada a partir das caixas dos poligonos do GDS (geometria
manhattan, entao a caixa coincide com o poligono na quase totalidade). As alturas
e espessuras sao aproximadas, so para visualizacao (ordem real do empilhamento
SKY130: difusao < poly < li1 < met1 < met2 < met3 < met4 < met5).

Uso: py -3.10 tools/render_gds_3d.py [docs/evidence/openlane/run_fase2/rv32_core.gds]
Requer: gdstk, numpy, matplotlib, Pillow.
"""
import sys
import time
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
GDS = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "docs/evidence/openlane/run_fase2/rv32_core.gds"
CACHE = ROOT / "build" / "gds3d" / (GDS.stem + "_boxes.npz")

# (gds layer, datatype, nome, cor RGB, z base (um, ilustrativo), espessura)
LAYERS = [
    (65, 20, "diff", (60, 160, 60), 0.00, 0.12),
    (66, 20, "poly", (200, 60, 60), 0.15, 0.18),
    (67, 20, "li1", (150, 110, 200), 0.45, 0.10),
    (68, 20, "met1", (70, 120, 230), 0.80, 0.36),
    (69, 20, "met2", (230, 150, 40), 1.50, 0.36),
    (70, 20, "met3", (40, 190, 200), 2.30, 0.85),
    (71, 20, "met4", (220, 80, 160), 3.60, 0.85),
    (72, 20, "met5", (200, 200, 70), 5.00, 1.26),
]


def load_boxes():
    if CACHE.exists() and CACHE.stat().st_mtime > GDS.stat().st_mtime:
        d = np.load(CACHE)
        return {k: d[k] for k in d.files}, tuple(d["__bbox"])
    import gdstk
    t0 = time.time()
    lib = gdstk.read_gds(str(GDS))
    top = lib.top_level()[0]
    (x0, y0), (x1, y1) = top.bounding_box()
    wanted = {(l, d): n for l, d, n, *_ in LAYERS}
    acc = {n: [] for n in wanted.values()}
    for p in top.get_polygons(include_paths=True):
        n = wanted.get((p.layer, p.datatype))
        if n:
            pts = p.points
            acc[n].append((pts[:, 0].min(), pts[:, 1].min(), pts[:, 0].max(), pts[:, 1].max()))
    boxes = {n: np.array(v, dtype=np.float32).reshape(-1, 4) for n, v in acc.items()}
    CACHE.parent.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(CACHE, __bbox=np.array([x0, y0, x1, y1]), **boxes)
    print(f"GDS lido em {time.time() - t0:.0f} s: " + ", ".join(f"{n}={len(b)}" for n, b in boxes.items()))
    return boxes, (x0, y0, x1, y1)


def rasterize(b, bbox, px):
    """Cobertura (bool) de um conjunto de caixas numa grade px x px (soma de prefixos 2D)."""
    x0, y0, x1, y1 = bbox
    s = px / max(x1 - x0, y1 - y0)
    if len(b) == 0:
        return np.zeros((px, px), bool)
    c0 = np.clip(((b[:, 0] - x0) * s).astype(int), 0, px - 1)
    r0 = np.clip(((b[:, 1] - y0) * s).astype(int), 0, px - 1)
    c1 = np.clip(np.ceil((b[:, 2] - x0) * s).astype(int), 1, px)
    r1 = np.clip(np.ceil((b[:, 3] - y0) * s).astype(int), 1, px)
    d = np.zeros((px + 1, px + 1), np.int32)
    np.add.at(d, (r0, c0), 1)
    np.add.at(d, (r0, c1), -1)
    np.add.at(d, (r1, c0), -1)
    np.add.at(d, (r1, c1), 1)
    return (d.cumsum(0).cumsum(1)[:px, :px] > 0)[::-1]  # y para cima


def exploded_view(boxes, bbox, out, px=1400):
    from PIL import Image, ImageDraw, ImageFont
    layers = [L for L in LAYERS if len(boxes[L[2]])]
    gap = int(px * 0.16)                          # distancia vertical entre camadas
    iso_w, iso_h = int(px * 1.414), int(px * 0.707)
    W, H = iso_w + 420, iso_h + gap * (len(layers) - 1) + 140
    canvas = Image.new("RGBA", (W, H), (18, 22, 30, 255))
    font = ImageFont.load_default(size=28)
    draw = ImageDraw.Draw(canvas)
    for i, (_, _, name, rgb, *_r) in enumerate(layers):
        cov = rasterize(boxes[name], bbox, px)
        alpha = 215 if name.startswith("met") else 190
        im = np.zeros((px, px, 4), np.uint8)
        im[cov] = (*rgb, alpha)
        im[~cov] = (255, 255, 255, 10)               # contorno leve do die
        img = Image.fromarray(im).rotate(45, expand=True, resample=Image.NEAREST)
        img = img.resize((iso_w, iso_h), Image.NEAREST)
        y = H - 80 - iso_h - i * gap
        canvas.alpha_composite(img, (40, y))
        draw.text((iso_w + 70, y + iso_h // 2 - 14), name, fill=(*rgb, 255), font=font)
    draw.text((40, 24), f"{GDS.stem} - SKY130 - vista explodida das camadas (GDS real, "
              f"{bbox[2] - bbox[0]:.0f} x {bbox[3] - bbox[1]:.0f} um)", fill=(230, 230, 230, 255), font=font)
    canvas.convert("RGB").save(out, optimize=True)


def zoom_3d(boxes, bbox, out, win=22.0):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from mpl_toolkits.mplot3d.art3d import Poly3DCollection
    cx, cy = (bbox[0] + bbox[2]) / 2, (bbox[1] + bbox[3]) / 2
    wx0, wy0, wx1, wy1 = cx - win / 2, cy - win / 2, cx + win / 2, cy + win / 2
    fig = plt.figure(figsize=(12, 9), dpi=150)
    ax = fig.add_subplot(projection="3d")
    for _, _, name, rgb, z, h in LAYERS:
        b = boxes[name]
        if not len(b):
            continue
        m = (b[:, 2] > wx0) & (b[:, 0] < wx1) & (b[:, 3] > wy0) & (b[:, 1] < wy1)
        faces = []
        for x0, y0, x1, y1 in b[m]:
            x0, y0, x1, y1 = max(x0, wx0), max(y0, wy0), min(x1, wx1), min(y1, wy1)
            p = [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
            faces.append([(x, y, z + h) for x, y in p])                     # topo
            for k in range(4):                                             # laterais
                (ax_, ay), (bx, by) = p[k], p[(k + 1) % 4]
                faces.append([(ax_, ay, z), (bx, by, z), (bx, by, z + h), (ax_, ay, z + h)])
        col = np.array(rgb) / 255
        ax.add_collection3d(Poly3DCollection(faces, facecolor=(*col, 0.85),
                                             edgecolor=(*(col * 0.6), 0.6), linewidth=0.15))
        ax.plot([], [], color=col, lw=8, label=name)
    ax.set_xlim(wx0, wx1); ax.set_ylim(wy0, wy1); ax.set_zlim(0, 7)
    ax.set_box_aspect((1, 1, 0.35))
    ax.view_init(elev=32, azim=-55)
    ax.set_xlabel("x (um)"); ax.set_ylabel("y (um)"); ax.set_zlabel("altura (ilustrativa)")
    ax.legend(loc="upper left", fontsize=9)
    ax.set_title(f"{GDS.stem}: regiao de {win:.0f} x {win:.0f} um no centro do die (poligonos reais do GDS)")
    fig.tight_layout()
    fig.savefig(out)


def main():
    boxes, bbox = load_boxes()
    base = GDS.with_name(GDS.stem + "_layout_3d")
    exploded_view(boxes, bbox, base.with_suffix(".png"))
    zoom_3d(boxes, bbox, GDS.with_name(GDS.stem + "_layout_3d_zoom.png"))
    print("ok:", base.with_suffix(".png").name, "e", GDS.stem + "_layout_3d_zoom.png")


if __name__ == "__main__":
    main()
