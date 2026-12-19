# 0003 — Run OCR only on pages that need it

- **Status:** proposed (needs the OCR-off test below before it is accepted)
- **Date:** 2026-11-24

## Context
Parsing is s,093 s, 3 cores).
That puts an 800-page building code at about 3–6low: about 78 s per page on CPU (ADR-002 benchmark, 14 pages, 1 h and a 45-sheet drawing set at about 1–1.5 h.

### Where the time goes (measured, `data/floorplan_eval/docling.json` → `timing`)

| Docling stage | Time (14 pages) | Share | What drives it |
|---|---|---|---|
| **OCR** | **762 s** | **~70%** | Runs on every page |
| Table structure | 111 s | ~10% | Only pages with tables (p9: 77 s, p40: 35 s) |
| Reading order | 83 s | ~8% | Number of text items on dense sheets (p11: 53 s) |
| Layout | ~76 s | ~7% | Roughly fixed, 4–10 s per page |
| Picture classifier (`doc_enrich`) | ~0.6 s per page | < 1% | — |

**A smaller custom classifier won't speed things up.** It would replace only `doc_enrich`, which costs under 1%.
The floor-plan model (parked project) is worth building for accuracy, not speed.

### OCR is mostly wasted on our drawings (measured with PyMuPDF on the same pages)

| Page | Text chars in PDF | Raster image cover | OCR time spent |
|---|---|---|---|
| Drawings20 p9, 11, 12, 13, 15 | 2,266–4,191 | 0.00 | 52–81 s each |
| Drawings20 p40, 42 | 4,286 / 2,344 | 0.01 (logo) | 67 / 44 s |
| Ravenwood p23 | 1,215 | 0.00 | 78 s |
| UMBC p13 (text page) | 3,029 | 0.01 | 7 s |
| Drawings20 p5 | 2,424 | 0.08 | 153 s |
| Ravenwood p6 | 1,636 | 0.38 | 38 s |
| UMBC p1 / p22, San Miguel p6 | 238–1,766 | 0.21–0.73 | 11–40 s |
| Ravenwood p1 | **0** | **0.00** | not in the benchmark |

The CAD floor plans and drawings are **vector line work plus a real text layer**. There's nothing for OCR to read,
because the room labels are already text. So the rule isn't "drawing → OCR". It's "**pixels without text → OCR**".
Ravenwood p1 has no text and no raster image. That most likely means its text was converted to outlines,
which only full-page OCR can read.

## Decision (proposed)
Before Docling runs, check each page with PyMuPDF (`get_text`, `get_images`, `get_image_rects`) and route it:

| Page check | Route |
|---|---|
| Has text, raster cover < 5% | **Docling with OCR off** |
| Raster cover ≥ 5% (photos, scanned inserts) | Docling with OCR on (bitmap areas) |
| Almost no text (< 50 chars) | Docling with **full-page OCR** (scan or outlined text) |

The 5% and 50-char thresholds are first guesses, set from the table above. They get tuned in the test.
Check the < 50 chars rule **first**: a scanned page has almost no text *and* is mostly image, so it must route to full OCR, not "pictures".

**Why the middle route exists (decided 2026-12-19, keep 3 routes):** a page can have a good text layer *and* embedded
bitmaps. Site photos usually contain no text, so OCR on them finds nothing. But a scanned letter, a stamped page or a
pasted screenshot inside a report does contain text, and only this route reads it. It's cheap because OCR runs on the
picture areas only, not the whole page (this matches Docling's default `bitmap_area_threshold` of 5%).
Seen in the benchmark: San Miguel p6 (site photo), Ravenwood p6, UMBC p1/p22, Drawings20 p5.
No fourth route until a measured page needs one.

**First measurements (2026-12-19, PyMuPDF):** Drawings20 p11 = 2,329 chars, 0.00 cover → off.
Ravenwood p1 = 0 chars, 0.00 cover → full.

**Cost of the check:** 30–70 ms per page measured, with one outlier at 1.2 s (Ravenwood p6, many images).
That's negligible next to 45–200 s of Docling time.

**Expected saving (ceiling, not measured):** on the 14 benchmark pages, 9 would route to OCR off.
Their OCR time was 498 s of 1,093 s, so up to **~45%** less total time. Drawing sheets with no raster
would drop from ~95 s to ~25–40 s per page.

## Test before accepting
Run `floorplan_bench.py docling` on the same 14 pages with `do_ocr=False` on the "OCR off" pages, and check:
1. Wall time per page (the real saving).
2. The same text comes out: room labels on p11, the schedule on p40, sheet numbers (`A1.01`, `E0.01`).
3. Floor-plan rule results (ADR-002) are unchanged.
4. Ravenwood p1: full-page OCR actually recovers its text.

## Consequences
- Ingestion adds a cheap PyMuPDF pre-check per page, and Docling runs per page with the routed options
  (already one page per call, per ADR-002).
- Small logos and stamps on "OCR off" pages lose their text. That's accepted: they're `image` artifacts and not embedded.
- An outlined-text page with a few real text items (e.g. only a title block) would be missed by the < 50 chars rule.
  We need a better signal (e.g. vector paths but little text) if that shows up.
- Table structure (~10%) and reading order (~8%) remain the next costs, and they're not touched here.

## Revisit when
- Scanned documents (Merced, FIDIC Civil Works 4th, Dubai Soil Testing) are tested: they should route to full-page OCR.
- A GPU host is available. OCR cost may then stop mattering.
