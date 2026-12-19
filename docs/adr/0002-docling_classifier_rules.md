# 0002 — Main parsing method: Docling + picture classifier + rules

- **Status:** accepted
- **Date:** 2026-11-24

## Context
ADR-001 chose Docling as the parser. Out of the box, Docling labels every figure `picture`. It has no
`floorplan` type and doesn't read the drawing number from the title block. Aegis needs both, so that
floor plans become artifacts with the right metadata.

Benchmark: `evals/tools/floorplan_bench.py` ran on 14 pages (Anchorage Drawings20, Ravenwood,
UMBC and San Miguel geotech). That gave 57 pictures, hand-labelled in `data/floorplan_eval/labels.json`
as 3 floorplan, 13 drawing (elevation, section, detail, site or roof plan, diagram) and 41 image.
The results are in `data/floorplan_eval/results.json` and `report.html`.

## Options measured

| Option | Accuracy (3 classes) | Floor plans found | False floor plans | Extra time (14 pages) |
|---|---|---|---|---|
| 0 · Docling default | 72% | 0 / 3 | 0 | — |
| 1 · + picture classifier | 86% | 0 / 3 | 0 | ~0 s |
| **2 · + classifier + rules** | **95%** | **3 / 3** | **0** | **+45 s** |
| 3 · + rules + local VLM (SmolVLM-256M, unsure cases only) | 91% | 3 / 3 | 0 | +574 s |
| VLM alone (SmolVLM-256M) | 51% | 0 / 3 | 9 | +29,766 s |

Plain Docling took 1,093 s for the 14 pages on CPU (about 78 s per page).

## Decision
**Option 2 is the main parsing method.**

1. **Docling settings:** `PdfPipelineOptions(do_picture_classification=True, generate_picture_images=True, images_scale=1.0)`.
   Read the JSON with `iterate_items(traverse_pictures=True)`, not the markdown, so text inside pictures
   (room labels) is kept. Use `images_scale=1.0` because 34×22 in CAD sheets at 2× ran out of memory in a 5 GB VM.
   Convert one page per call so memory stays flat.
2. **Picture rules** (`opt2` in `floorplan_bench.py`), applied in this order:
   - Area < 1% of the page → `image` (logos, stamps, symbols).
   - Classifier says photo, logo, chart or map with confidence ≥ 0.8 → `image`.
   - Title text near the picture says "FLOOR PLAN" or "FIRST FLOOR" etc., and not ROOF/SITE/ELEVATION/SECTION/DETAIL → `floorplan`.
   - Level datums inside ("Level 1") → `drawing`. A non-floor title → `drawing`.
   - ≥ 3 room names inside and area ≥ 15% → `floorplan`.
   - Otherwise `drawing` if there's dense line work or text, else follow the classifier.
   - Nearby title text comes from a band under the picture, read with PyMuPDF, because sheet titles often sit outside Docling's box.
3. **Drawing-number rule** (`evals/tools/drawing_number.py`): take a sheet code (`A1.01`, `E-101`, `S0.06`)
   in the bottom-right title block (left ≥ 0.85, top ≥ 0.85 of the page), and keep the one in the largest font.
   Apply it **only to drawing sets**. Other documents (codes, specs, geotech reports) number their figures
   and sections differently and get their own rules.

The VLM was rejected: it was slower and less accurate than the rules.

## Consequences
- Rules depend on document type, so ingestion needs a `doc_type` before it runs them.
- PyMuPDF stays in the pipeline (title band, vector counts, page renders), next to Docling.
- Known misses:
  - UMBC p1: 4 cover photos merged into one picture.
  - Anchorage p40: a small consultant logo wasn't detected.
  - Ravenwood p23: the "PARTIAL FLOOR PLAN" title sits outside the picture box.
- Small test set: only 3 floor plans, and the drawing-number rule was checked on just 2 pages
  (Drawings20 p11 → `A1.01`, p40 → `E0.01`). Expand both before trusting the numbers.
- The code still lives in `evals/tools/`. It moves into `src/aegis/ingestion/` when ingestion is built.

## Revisit when
- Scanned drawings arrive (OCR path not yet tested on title blocks).
- The bigger gold set shows floor-plan precision or recall dropping below 90%.
- A new title-block layout breaks the bottom-right assumption.
