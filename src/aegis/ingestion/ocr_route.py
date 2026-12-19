"""Decide, per page, whether Docling needs OCR (ADR-003).

Three routes:
- "full"     : almost no real text (a scan, or CAD text turned into shapes) -> OCR the whole page
- "pictures" : real text plus embedded images (photos, scanned inserts)     -> OCR the images only
- "off"      : real text, no real images (most CAD drawings)                 -> no OCR
"""
import pymupdf

MIN_TEXT_CHARACTERS = 50  # fewer than this -> treat the page as a scan
MIN_PICTURE_COVER = 0.05  # images covering 5% of the page or more -> OCR them


def count_text_characters(page: pymupdf.Page) -> int:
    """Number of real (selectable) text characters on the page."""
    text = page.get_text()
    return len(text.strip())


def picture_cover_ratio(page: pymupdf.Page) -> float:
    """Share of the page covered by embedded images, from 0.0 to 1.0."""
    page_area = page.rect.width * page.rect.height
    pictures_area = 0.0
    for image in page.get_images():
        image_xref = image[0]
        for box in page.get_image_rects(image_xref):
            pictures_area += box.width * box.height
    return min(pictures_area / page_area, 1.0)


def choose_ocr_route(text_characters: int, picture_cover: float) -> str:
    """Pick the route from the two measurements. The scan check must come first."""
    if text_characters < MIN_TEXT_CHARACTERS:
        return "full"
    if picture_cover >= MIN_PICTURE_COVER:
        return "pictures"
    return "off"


def route_page(page: pymupdf.Page) -> str:
    """Measure the page and return "full", "pictures" or "off"."""
    text_characters = count_text_characters(page)
    picture_cover = picture_cover_ratio(page)
    return choose_ocr_route(text_characters, picture_cover)
