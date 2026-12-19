from pathlib import Path

import pymupdf
import pytest

from aegis.ingestion.ocr_route import choose_ocr_route, route_page

DRAWINGS_DIR = Path("data/raw/02_drawings")


def test_text_and_no_pictures_means_ocr_off():
    assert choose_ocr_route(text_characters=2329, picture_cover=0.0) == "off"


def test_text_and_big_pictures_means_ocr_on_pictures():
    assert choose_ocr_route(text_characters=1636, picture_cover=0.38) == "pictures"


def test_no_text_means_full_ocr():
    assert choose_ocr_route(text_characters=0, picture_cover=0.0) == "full"


def test_scan_is_full_even_when_covered_by_a_picture():
    # A scanned page is one big image with no text: the scan check must win.
    assert choose_ocr_route(text_characters=0, picture_cover=1.0) == "full"


@pytest.mark.parametrize(
    "file_name, page_number, expected_route",
    [
        ("Anchorage_SD_Drawings20.pdf", 11, "off"),
        ("Anchorage_SD_Ravenwood_Drawings.pdf", 1, "full"),
    ],
)
def test_real_pages(file_name, page_number, expected_route):
    pdf_path = DRAWINGS_DIR / file_name
    if not pdf_path.exists():
        pytest.skip("corpus is local only")
    with pymupdf.open(pdf_path) as document:
        page = document[page_number - 1]
        assert route_page(page) == expected_route
