"""Extract the text of a source PDF.

Cleaning is deliberately minimal for now (whitespace only): we look at the real
extracted text before deciding whether more is needed.
"""

import re
from pathlib import Path

from pypdf import PdfReader


def extract_text_from_pdf(pdf_path: Path) -> str:
    """Extract and lightly clean the text of every page of a PDF.

    Args:
        pdf_path: Path to the PDF file.

    Returns:
        The cleaned text, pages separated by a blank line.

    Raises:
        FileNotFoundError: If the file does not exist.
        ValueError: If no text can be extracted, e.g. a scanned PDF without a text
            layer. Failing here is intended: an empty document must not be indexed.
    """
    reader = PdfReader(pdf_path)
    page_texts = [page.extract_text() or "" for page in reader.pages]
    text = clean_extracted_text("\n\n".join(page_texts))
    if not text:
        raise ValueError(f"No text could be extracted from '{pdf_path.name}'.")
    return text


def clean_extracted_text(text: str) -> str:
    """Normalise whitespace in extracted text.

    PDF extraction leaves runs of spaces, trailing spaces at line ends and many
    blank lines. They carry no meaning and only add tokens.

    Args:
        text: Raw extracted text.

    Returns:
        The text with single spaces, no trailing spaces, at most one blank line in a
        row, and no leading or trailing whitespace.
    """
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r" *\n *", "\n", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()
