"""Local web app for extracting parts lists and labels from engineering PDFs."""

from functools import lru_cache
from pathlib import Path
from threading import Lock

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pymupdf import FileDataError
from rapidocr import RapidOCR

from pdf_components import inspect_pdf


ROOT = Path(__file__).resolve().parent
SAMPLES = {
    "cad": "flanged_bushing_cad_drawing.pdf",
    "scan": "flanged_bushing_ocr_demo.pdf",
}
ANALYSIS_LOCK = Lock()

app = FastAPI(title="CAD PDF OCR")
app.mount("/static", StaticFiles(directory=ROOT / "static"), name="static")


@lru_cache(maxsize=1)
def ocr_engine():
    return RapidOCR(params={"Global.log_level": "warning"})


def analyze(source: Path | bytes, use_ocr: bool, *, filename: str | None = None):
    # PyMuPDF and the cached OCR engine are shared by requests in this process.
    with ANALYSIS_LOCK:
        try:
            return inspect_pdf(source, ocr=ocr_engine() if use_ocr else None, filename=filename)
        except FileDataError as exc:
            raise HTTPException(status_code=422, detail="The file could not be opened as a PDF.") from exc
        except (ValueError, RuntimeError) as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc


def sample_path(sample: str) -> Path:
    if sample not in SAMPLES:
        raise HTTPException(status_code=404, detail="Sample not found.")
    return ROOT / "samples" / SAMPLES[sample]


@app.get("/", include_in_schema=False)
def home():
    return FileResponse(ROOT / "static" / "index.html")


@app.get("/samples/{sample}")
def show_sample(sample: str):
    path = sample_path(sample)
    return FileResponse(path, filename=path.name, media_type="application/pdf", content_disposition_type="inline")


@app.post("/api/samples/{sample}")
def analyze_sample(sample: str, ocr: bool = Form(True)):
    return analyze(sample_path(sample), ocr)


@app.post("/api/analyze")
def analyze_upload(pdf: UploadFile = File(...), ocr: bool = Form(True)):
    filename = (pdf.filename or "drawing.pdf").replace("\\", "/").rsplit("/", 1)[-1]
    if not filename.lower().endswith(".pdf"):
        raise HTTPException(status_code=415, detail="Choose a PDF file.")
    return analyze(pdf.file.read(), ocr, filename=filename)
