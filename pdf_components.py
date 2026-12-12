"""Extract parts lists and inspect visible engineering diagrams in a PDF."""

import argparse
from contextlib import redirect_stdout
import json
from pathlib import Path
import re
import sys

import pymupdf


BOM_HEADERS = {
    "item": {"item", "item no", "item number", "find no", "position", "pos"},
    "part_number": {"part no", "part number", "part id", "p n", "pn", "component code", "stock no"},
    "description": {"description", "part name", "part description", "component", "component name", "designation"},
    "quantity": {"qty", "quantity", "qty reqd", "qty required", "qty per assy"},
    "material": {"material", "matl"},
}


def normalize_header(value):
    return re.sub(r"[^a-z0-9]+", " ", (value or "").lower()).strip()


def bom_columns(header):
    columns = {}
    for column, value in enumerate(header):
        label = normalize_header(value)
        for field, aliases in BOM_HEADERS.items():
            if label in aliases:
                columns.setdefault(field, column)
    if "description" in columns and ({"item", "part_number"} & columns.keys()):
        return columns
    return {}


def bom_row(row, columns):
    values = {field: " ".join((row[i] or "").split()) or None for field, i in columns.items()}
    if (values["description"] and (values.get("item") or values.get("part_number"))
            and normalize_header(values["description"]) not in BOM_HEADERS["description"]):
        return values
    return None


def extract_bom(page):
    components = []
    for table in page.find_tables().tables:
        rows = table.extract()
        header_rows = [table.header.names, *rows[:3]] if table.header.external else rows[:3]
        for index, header in enumerate(header_rows):
            if columns := bom_columns(header):
                start = index if table.header.external else index + 1
                for row in rows[start:]:
                    if values := bom_row(row, columns):
                        components.append(values)
                break
    return components


def extract_ocr_bom(text_boxes):
    def center_y(box):
        return (box["bbox"][1] + box["bbox"][3]) / 2

    rows = []
    for box in sorted(text_boxes, key=center_y):
        height = box["bbox"][3] - box["bbox"][1]
        if not rows or center_y(box) - center_y(rows[-1][0]) > height / 2:
            rows.append([])
        rows[-1].append(box)
    for row in rows:
        row.sort(key=lambda box: box["bbox"][0])

    components = []
    for index, header in enumerate(rows):
        if not (detected := bom_columns([box["text"] for box in header])):
            continue
        fields = sorted(detected, key=detected.get)
        columns = {field: col for col, field in enumerate(fields)}
        header_boxes = [header[detected[field]]["bbox"] for field in fields]
        boundaries = [(left[2] + right[0]) / 2 for left, right in zip(header_boxes, header_boxes[1:])]
        last_y = center_y(header[0])
        line_height = max(box[3] - box[1] for box in header_boxes)
        for row in rows[index + 1:]:
            row_y = center_y(row[0])
            if row_y - last_y > 4 * line_height:
                break
            cells = [""] * len(fields)
            for box in row:
                x = box["bbox"][0]
                if header_boxes[0][0] - line_height <= x <= header_boxes[-1][2] + line_height:
                    column = sum(x >= boundary for boundary in boundaries)
                    cells[column] = f"{cells[column]} {box['text']}".strip()
            values = bom_row(cells, columns)
            if not values or ("quantity" in columns and not re.fullmatch(r"\d+(?:[.,]\d+)?", values["quantity"] or "")):
                break
            components.append(values)
            last_y = row_y
    return components


def read_ocr(engine, image):
    result = engine(image)
    if result.boxes is None:
        return {"text": [], "bom_components": []}
    boxes = []
    for points, text, score in zip(result.boxes, result.txts, result.scores):
        xs, ys = points.T
        bounds = [int(round(value)) for value in (min(xs), min(ys), max(xs), max(ys))]
        boxes.append({"text": text, "confidence": round(float(score), 3), "bbox": bounds})
    return {"text": boxes, "bom_components": extract_ocr_bom(boxes)}


def inspect_pdf(source: Path | bytes, render_dir=None, ocr=None, *, filename=None):
    pages = []
    name = filename or (source.name if isinstance(source, Path) else "drawing.pdf")
    if isinstance(source, Path):
        document = pymupdf.open(source)
    else:
        document = pymupdf.open(stream=source, filetype="pdf")
    with document:
        if not document.is_pdf or document.needs_pass:
            raise ValueError("Provide a readable PDF without password protection.")
        if render_dir is not None:
            render_dir.mkdir(parents=True, exist_ok=True)
        for page in document:
            bom = extract_bom(page)
            page_report = {
                "page": page.number + 1,
                "bom_components": bom,
                "interactive_3d_annotation": any(
                    document.xref_get_key(xref, "Subtype") == ("name", "/3D")
                    for xref, *_ in page.annot_xrefs()
                ),
            }
            if render_dir is not None or ocr is not None:
                scale = min(4, 4000 / max(page.rect.width, page.rect.height)) if ocr is not None else min(
                    3, 3000 / max(page.rect.width, page.rect.height)
                )
                image = page.get_pixmap(matrix=pymupdf.Matrix(scale, scale)).tobytes("png")
                if render_dir is not None:
                    preview = render_dir / f"{Path(name).stem}-page-{page.number + 1:03}.png"
                    preview.write_bytes(image)
                    page_report["rendered_image"] = str(preview)
                if ocr is not None:
                    page_report["ocr"] = read_ocr(ocr, image)
            pages.append(page_report)
    return {"source": name, "pages": pages}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pdf", type=Path, help="Input PDF file")
    parser.add_argument("--render-dir", type=Path, help="Save a PNG preview for each page")
    parser.add_argument("--ocr", action="store_true", help="Read printed labels and scanned parts lists locally with RapidOCR")
    args = parser.parse_args()

    try:
        # Keep library diagnostics outside the JSON written to standard output.
        pymupdf.set_messages(stream=sys.stderr)
        with redirect_stdout(sys.stderr):
            ocr = None
            if args.ocr:
                from rapidocr import RapidOCR

                ocr = RapidOCR()
            report = inspect_pdf(args.pdf, args.render_dir, ocr)
    except ImportError:
        parser.exit(2, "Install the dependencies in requirements.txt to run OCR.\n")
    except (OSError, ValueError, RuntimeError) as exc:
        parser.exit(2, f"{exc}\n")

    print(json.dumps(report, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
