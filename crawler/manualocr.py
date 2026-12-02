"""Panel-aware OCR for scanned / outlined multi-panel maker manuals (r14 A2-docs). Pure local tools: pdftoppm + PIL + tesseract, no network.

Why: Baseus user manuals are one big sheet per product (4-6 language/section panels side by side, text outlined to vector paths, no text layer).
tesseract --psm 3 on the whole sheet at 200-400 dpi interleaves the panels and misreads digits ("10000mAn/7.4V/TAWh", "5 Ve3A"). Reading
each panel on its own at ~500 dpi, psm 6, reads the same specification block cleanly.

ocr_pdf(path) -> {extractor, page_texts: [{n, text, lines: [[[word, conf]]], panels, dpi, passes}]}
  1. render the page (pdftoppm, grayscale) at the highest dpi that keeps the longest side <= MAX_SIDE px (cap MAX_DPI);
  2. a raster page (the scan case) is deskewed first: the angle in +-DESKEW_MAX degrees that maximises the row-projection variance;
  3. the sheet is cut into panels by a recursive XY-cut at blank gaps (frame / cut lines count as blank); a sheet with no gap is one panel;
  4. every panel is Otsu-like thresholded (histogram valley), upscaled to >= MIN_PANEL_W px, and read twice: tesseract psm 6 and psm 4
     (two layout analyses). `passes` carries both texts so a consumer can require that they AGREE on a value (a disagreement = unresolved).
Extractor id manualocr@1: any change here is a new id.
"""
import re, subprocess, sys, tempfile
from pathlib import Path

EXTRACTOR = "manualocr@1"
MAX_SIDE, MAX_DPI, MIN_DPI = 9000, 500, 200
GAP_FRAC = 0.005           # blank vertical run (fraction of page width) between two side-by-side panels
MIN_BAND_FRAC = 0.15       # a row of panels is at least this fraction of the page height
BAND_FRAC = 0.03           # blank horizontal run (fraction of page height) between two rows of panels
MIN_PANEL_W = 900
DESKEW_MAX = 3.0


def _render(pdf, td, page):
    info = subprocess.run(["pdfinfo", "-f", str(page), "-l", str(page), str(pdf)], capture_output=True, text=True).stdout
    m = re.search(rf"Page\s+{page}\s+size:\s+([\d.]+) x ([\d.]+) pts", info) or re.search(r"Page size:\s+([\d.]+) x ([\d.]+) pts", info)
    side_in = max(float(m[1]), float(m[2])) / 72 if m else 11
    dpi = int(max(MIN_DPI, min(MAX_DPI, MAX_SIDE / side_in)))
    subprocess.run(["pdftoppm", "-q", "-r", str(dpi), "-gray", "-f", str(page), "-l", str(page), "-png", str(pdf), f"{td}/pg"],
                   capture_output=True, timeout=600)
    out = sorted(Path(td).glob("pg*.png"))
    return (out[0] if out else None), dpi


def _is_raster(pdf, page):
    r = subprocess.run(["pdfimages", "-list", "-f", str(page), "-l", str(page), str(pdf)], capture_output=True, text=True).stdout.splitlines()[2:]
    return bool(r)


def deskew(im):
    """Angle (degrees) in [-DESKEW_MAX, DESKEW_MAX] maximising row-projection variance on a small copy; rotated copy returned (white fill)."""
    from PIL import Image
    small = im.copy()
    small.thumbnail((900, 900))
    best, ang = -1.0, 0.0
    a = -DESKEW_MAX
    while a <= DESKEW_MAX + 1e-9:
        r = small.rotate(a, resample=Image.BILINEAR, fillcolor=255).point(lambda v: 255 if v > 160 else 0)
        rows = list(r.resize((1, r.height), Image.BOX).getdata())
        mean = sum(rows) / len(rows)
        var = sum((x - mean) ** 2 for x in rows) / len(rows)
        if var > best:
            best, ang = var, a
        a += 0.5
    return (im.rotate(ang, resample=Image.BICUBIC, fillcolor=255, expand=False) if abs(ang) >= 0.5 else im), ang


def _threshold(im):
    """Binarise at the valley between the two histogram modes (Otsu)."""
    h = im.histogram()[:256]
    total = sum(h)
    sum_all = sum(i * v for i, v in enumerate(h))
    wb = sb = 0
    best, thr = -1.0, 128
    for t in range(256):
        wb += h[t]
        if not wb:
            continue
        wf = total - wb
        if not wf:
            break
        sb += t * h[t]
        mb, mf = sb / wb, (sum_all - sb) / wf
        v = wb * wf * (mb - mf) ** 2
        if v > best:
            best, thr = v, t
    return im.point(lambda p, thr=thr: 255 if p > thr else 0)


def _runs(profile, gap, line_frac=0.9, ink_min=1.5):
    """profile = mean ink (0..255) per column/row -> [(a, b)] spans of ink separated by blank runs >= gap. A column/row whose ink exceeds
    line_frac of the full scale is a frame or cut LINE, never text: it counts as blank."""
    ink = [ink_min < v < 255 * line_frac for v in profile]
    spans, start, last = [], None, None
    for x, v in enumerate(ink):
        if v:
            if start is None:
                start = x
            elif x - last > gap:
                spans.append((start, last + 1)); start = x
            last = x
    if start is not None:
        spans.append((start, last + 1))
    return spans


def panels(im, depth=1):
    """XY-cut -> [(x0, y0, x1, y1)] text panels in reading order (row bands top to bottom, panels left to right). A band is cut at blank
    horizontal runs >= GAP_FRAC * the page height / 2, a row of panels at blank vertical runs >= GAP_FRAC * the page width. Frame and cut lines
    are blank (see _runs). A sheet with no gap is one panel."""
    from PIL import Image
    W, H = im.size
    ink = _threshold(im.convert("L")).point(lambda p: 255 if p < 128 else 0)
    def text_ink(img):          # ink in columns that are neither blank nor a frame / cut line
        return sum(v for v in img.resize((img.width, 1), Image.BOX).getdata() if 1.5 < v < 255 * 0.9) * img.height / 255
    gx, gy = max(8, int(W * GAP_FRAC)), max(8, int(H * BAND_FRAC))

    def band(x0, y0, x1, y1, axis):
        reg = ink.crop((x0, y0, x1, y1))
        if reg.width < 40 or reg.height < 40:
            return []
        if axis == "y":
            spans = _runs(list(reg.resize((1, reg.height), Image.BOX).getdata()), gy)
            return [(x0, y0 + a, x1, y0 + b) for a, b in spans]
        spans = _runs(list(reg.resize((reg.width, 1), Image.BOX).getdata()), gx)
        return [(x0 + a, y0, x0 + b, y1) for a, b in spans]

    def cut(x0, y0, x1, y1, d, axis):
        """Row bands first (y), then the panels of each band (x): two levels only (a manual sheet is a grid). A y-cut counts only when every band is
        a real row of panels (>= MIN_BAND_FRAC of the page height): paragraph gaps never cut a column into one-line strips."""
        boxes = band(x0, y0, x1, y1, axis)
        if axis == "x":
            keep = [b for b in boxes if b[2] - b[0] >= 40 and b[3] - b[1] >= 40]
            lost = text_ink(ink.crop((x0, y0, x1, y1))) - sum(text_ink(ink.crop(b)) for b in keep)
            return keep if keep and lost <= 0.06 * text_ink(ink.crop((x0, y0, x1, y1))) else [(x0, y0, x1, y1)]      # a cut that drops text: read the band whole
        if len(boxes) > 1 and any(b[3] - b[1] < MIN_BAND_FRAC * H for b in boxes):
            boxes = [(x0, y0, x1, y1)]
        out = []
        for bx in boxes or [(x0, y0, x1, y1)]:
            out += cut(*bx, d, "x")
        return out
    res = cut(0, 0, W, H, depth, "y")
    return res or [(0, 0, W, H)]


def _tess(img, psm):
    r = subprocess.run(["tesseract", str(img), "-", "-l", "eng", "--psm", str(psm), "tsv"], capture_output=True, timeout=600)
    rows = r.stdout.decode("utf-8", "replace").splitlines()[1:]
    from collections import defaultdict
    lines = defaultdict(list)
    for row in rows:
        f = row.split("\t")
        if len(f) < 12 or not f[11].strip():
            continue
        conf = float(f[10])
        if conf >= 0:
            lines[(int(f[2]), int(f[3]), int(f[4]))].append((f[11], round(conf, 1)))
    return [ws for _, ws in sorted(lines.items())]


def ocr_page(pdf, page=1):
    from PIL import Image
    Image.MAX_IMAGE_PIXELS = None
    with tempfile.TemporaryDirectory() as td:
        png, dpi = _render(pdf, td, page)
        if png is None:
            return {"n": page, "text": "", "lines": [], "panels": 0, "dpi": 0, "passes": {}}
        im = Image.open(png)
        im.load()
        im = im.convert("L")
        skew = None
        if _is_raster(pdf, page):
            im, skew = deskew(im)
        spans = panels(im)
        texts = {6: [], 4: []}
        lines6 = []
        for i, (x0, y0, x1, y1) in enumerate(spans):
            crop = im.crop((max(0, x0 - 12), max(0, y0 - 12), min(im.width, x1 + 12), min(im.height, y1 + 12)))
            if crop.width < MIN_PANEL_W:
                k = MIN_PANEL_W / crop.width
                crop = crop.resize((MIN_PANEL_W, int(crop.height * k)), Image.LANCZOS)
            crop = _threshold(crop)
            p = Path(td) / f"panel{i}.png"
            crop.save(p)
            for psm in (6, 4):
                ls = _tess(p, psm)
                texts[psm].append("\n".join(" ".join(w for w, _ in ws) for ws in ls))
                if psm == 6:
                    lines6.extend([[w, c] for w, c in ws] for ws in ls)
        return {"n": page, "text": "\n\n".join(texts[6]), "lines": lines6, "panels": len(spans), "dpi": dpi, "skew": skew,
                "passes": {"psm6": "\n\n".join(texts[6]), "psm4": "\n\n".join(texts[4])}}


def ocr_pdf(path, max_pages=2):
    n = 1
    info = subprocess.run(["pdfinfo", str(path)], capture_output=True, text=True).stdout
    m = re.search(r"Pages:\s+(\d+)", info)
    if m:
        n = int(m[1])
    return {"extractor": EXTRACTOR, "page_texts": [ocr_page(path, p) for p in range(1, min(n, max_pages) + 1)]}


if __name__ == "__main__":
    import json
    r = ocr_pdf(sys.argv[1])
    for p in r["page_texts"]:
        print(f"--- page {p['n']} panels={p['panels']} dpi={p['dpi']}")
        print(p["text"])
