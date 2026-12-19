# ADR-001: PDF parser

Status: **accepted (2026-11-21)**

## Question
Which parser best extracts text, tables, images and floor plans, with metadata (page, bbox, section), from our construction documents?

## Benchmark (what "good" means)
- Text and tables: extracted cleanly, then embedded.
- Images and floor plans: kept as artifacts with metadata, but not embedded.
- Metadata on every piece:
  - type `[chunk, table, floorplan, image]`
  - tenant_id, document name, page, document_link
  - section/title, artifact_id

## Test set
5 pages chosen to hit every case:

| Doc | Page | Tests |
|---|---|---|
| San_Miguel_Fire_Geotechnical.pdf | 6 | Text + photo/figure, header/footer |
| | 31 | 2 bordered tables |
| | 38 | Boring log (hard, table-like) |
| Anchorage_SD_Drawings20.pdf (CAD export) | 11 | Floor plan with room labels |
| | 40 | Light-fixture schedule (table on a drawing) |

All parsers ran in Docker (Linux, CPU only, 3 cores and 5 GB), because torch and onnxruntime have no Intel Mac builds.
- Tool: `evals/tools/parser_viewer.py`
- Output: `data/parser_eval/compare.html` (page images with each parser's boxes)

## Evidence
| Parser | Time (5 pages) | Tables (p31) | Floor plan (p11) | Images | Verdict |
|---|---|---|---|---|---|
| PyMuPDF (baseline) | 82 s | 2, with junk `Col2/Col3` columns | Raw text only, no structure | Raw image blocks | Baseline only |
| **Docling** | 537 s | **2, clean** (`Parameter / Value`) | **Picture + 22 room labels with bboxes** | **Detected, labelled** | **Best** |
| Unstructured (hi_res) | 955 s* | 2, OK | Only some floor plans caught; labels inside images lost | Partial | No |
| Marker | 115 s | 1 | A mess: 11 fake "tables" on the plan | **0** | No |

\* A Docker build was running at the same time, so this time is inflated.

Review notes:
- **Docling**:
  - Floor plans stay one picture, and the labels inside it are kept (use the JSON with `traverse_pictures=True`, not the markdown).
  - Headers and footers are labelled, so they're easy to drop.
- **Unstructured**: about 2× slower than Docling. Most text comes out as `UncategorizedText`.
- **Marker**: invents tables (10 on the boring log, 11 on the floor plan) and finds no images. Its licence (GPL code, restricted model weights) also blocks commercial use.

## Decision
**Docling** is the ingestion parser. PyMuPDF stays as a fast fallback for page rendering and plain text.

## Trade-offs / what we gave up
- Speed: about 107 s per page on CPU, so ingestion runs as a batch job and never inline.
- No `floorplan` type out of the box: Docling returns `picture`. We add our own rule (a picture covering most of a large-format sheet = `floorplan`).
- Boring log (p38): no parser returned it as a table. Accepted for now; it is indexed as text.
- Light-fixture schedule (p40): found, but some columns are shifted.
- Heavy runtime (2.9 GB image, torch). It runs in Docker, not on the Mac.

## Revisit when
- The corpus already contains **scanned PDFs** (Merced, FIDIC Civil Works 4th, Dubai Soil Testing). Test Docling's OCR on them next.
- A GPU host is available, and speed matters again.
- Table accuracy on schedules or boring logs starts hurting retrieval in Week 2/3 evals.
