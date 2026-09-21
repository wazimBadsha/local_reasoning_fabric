from __future__ import annotations

from pathlib import Path


def extract_pdf(path: str, max_pages: int = 50, max_chars_per_page: int = 12000) -> dict:
    target = Path(path).resolve()
    # Only allow PDFs under the configured current workspace by convention.
    if target.suffix.lower() != ".pdf":
        raise ValueError("path must end in .pdf")
    if not target.is_file():
        raise FileNotFoundError(path)
    try:
        import fitz  # PyMuPDF
    except ImportError as exc:
        raise RuntimeError("PyMuPDF is not installed") from exc

    document = fitz.open(target)
    pages = []
    for index in range(min(max_pages, document.page_count)):
        text = document.load_page(index).get_text("text")
        pages.append({"page": index + 1, "text": text[:max_chars_per_page]})
    return {"path": str(target), "page_count": document.page_count, "pages": pages}
