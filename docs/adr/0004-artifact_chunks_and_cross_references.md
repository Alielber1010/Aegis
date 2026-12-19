# 0004 — Artifacts are the chunks, and text links to the figures it mentions

- **Status:** proposed (needs the test below before it is accepted)
- **Date:** 2026-12-18

## Context
Aegis must answer with the exact table, floor plan or figure, cited by page, and show it.
Plain RAG cuts text every N tokens. That splits a door schedule across two chunks and throws away drawings,
because a floor plan's meaning is in its pixels, not its text.

Construction text also points at pictures by name: "see Figure 3", "refer to Table 4", "Sheet A-201",
"detail 5/A-501". If the paragraph comes back without the figure it mentions, the answer is half there.

ADR-002 already gives us artifacts with a type, page and bbox. This ADR decides how they are searched and linked.

## Decision (proposed)

### 1. One artifact = one chunk (structure-aware chunking)
- Cut along what the page contains: one text block, one table, or one picture is one chunk. No fixed-size cutting.
- Big tables and schedules: split by rows, and **repeat the header row** on every piece, so each piece makes sense alone.
- Every chunk keeps `document_id`, `pages`, `bbox` and `type`, so answers can cite the page and draw the box.

### 2. Images are not embedded; their text card is
- The crop is saved as a PNG (`storage_uri`) and returned with the hit, so the AI or the user can look at it.
- What gets embedded is a text card: type, label, caption, drawing number, page, plus the real text inside the
  picture (room labels, via `traverse_pictures=True`).
- A short vision-model description is **not** in v1. It gets added only if the eval shows label-only cards miss
  questions like "the plan with the kitchen island".

### 3. Cross-references: link text to the artifacts it names
At ingestion:
1. **Give every picture and table a label.** From its caption ("Figure 3", "Table 4", which Docling pairs with the
   picture), or from its title block (drawing number, ADR-002 rule). New fields: `Artifact.label`, `Artifact.caption`.
2. **Find mentions in every text chunk.** Simple patterns: `Fig. 3`, `Figure 3-2`, `Figures 3 and 4`, `Table 4`,
   sheet numbers like `A-201` or `A1.01`, and details like `5/A-501`. Normalise them (`A-201` = `A201`).
3. **Resolve only inside the same document** (figure numbers restart in every document).
   A mention that matches no artifact is dropped and counted. That makes loose patterns safe: a false match
   such as `C150` in "ASTM C150" goes nowhere unless a sheet is really called C150.
4. **Store the links both ways:** `Chunk.references` and `Artifact.related_chunks` (see section 4).

At question time:
- When a text chunk is retrieved, follow its links and attach those artifacts (crop + page), capped at 3,
  so the AI gets the paragraph and the figure together.

### 4. How the linking runs: two passes, label to find, ID to keep
A text chunk can mention a floor plan that hasn't been saved yet (the schedule is on page 2, the plan on page 9).
So linking runs **after** every artifact in the document exists:

```mermaid
flowchart LR
  subgraph P1["Pass 1: save every artifact first"]
    direction LR
    A["Read document<br/>all pages"] --> B["Save artifacts<br/>crop + text"] --> C["Give ID + label<br/>art_57, A-102"]
    C --> T[("Label → ID table<br/>A-102 → art_57<br/>A-201 → art_58")]
  end
  subgraph P2["Pass 2: link the text to those IDs"]
    direction LR
    D["Scan text<br/>schedule chunk"] --> E["Spot a name<br/>'see A-102'"] --> F["Look up label<br/>same document"] --> G["Save the ID<br/>references: art_57"]
  end
  F -. reads .-> T
  P1 --> P2
```

```mermaid
flowchart LR
  Q["Question"] --> S["Search finds<br/>schedule chunk_12"] --> R["Read references<br/>art_57"] --> L["Fetch art_57 by ID<br/>no second search"] --> V["Show A-102 crop<br/>+ page 9"]
```

**Pass 1: save every artifact.** Go through the whole document. Save each artifact with its system ID and its label,
and build a lookup table for that document: `label → artifact_id` (e.g. `A-102 → art_57`).

**Pass 2: link the text.** Scan each text chunk for mentions ("see A-102"), normalise them, look each one up in that
document's table, and write the matching ID into the chunk's `references`. A mention with no match is dropped and counted.

Two different things, never mixed:

| Field | Example | What it is |
|---|---|---|
| `artifact_id` | `art_57` | System key. Unique, made by Aegis. **The only thing links store.** |
| `label` | `A-102` | Name printed on the drawing or caption. Not unique (every project has an A-102). Used **only** in pass 2 to find the match. |
| `references` (on a chunk) | `["art_57"]` | List of `artifact_id`s this chunk mentions. |
| `related_chunks` (on an artifact) | `["chunk_12"]` | The reverse link, filled in the same pass. |

At question time the label is never used. The chunk comes back from search, its `references` give `art_57`,
and the floor plan is fetched by ID: a direct lookup, no second search, milliseconds.

Example:
```
Floor plan artifact:  {artifact_id: "art_57", label: "A-102", type: "floorplan", page: [9], storage_uri: "…/a102.png"}
Schedule chunk:       {chunk_id: "chunk_12", text: "…fire rating per A-102…", references: ["art_57"]}
```

## Options considered

| Option | Why not (for now) |
|---|---|
| Fixed-size text chunks | Splits tables, loses drawings. The baseline to beat, not the design. |
| Embed the images (multimodal embeddings, ColPali-style page retrieval) | Heavier index and GPU-hungry. Revisit if text cards miss visual questions. |
| LLM reads each chunk and extracts the links | Slow and costly on CPU, not reproducible. Patterns cover the common forms. |
| No links: rely on search to also find the figure | The figure's text card rarely shares words with the paragraph, so it often won't come back. |

## Test before accepting
On the benchmark pages plus 2–3 spec/report documents with numbered figures:
1. **Label coverage:** % of pictures and tables that get a label. Target ≥ 90% where a caption or title block exists.
2. **Link quality:** hand-mark about 30 real mentions. Measure precision (links that are right) and recall
   (mentions that got linked). Target precision ≥ 95%, recall ≥ 80%.
3. **End to end:** add 5 eval questions whose answer needs a figure or sheet. Check the figure comes back with the answer.

## Consequences
- `Artifact` gets `label` and `caption`. `Chunk` gets `references`. Both are ingestion v1 models (task 1).
- New ingestion step after chunking: `crossref.py` (find mentions, resolve, store links).
- The patterns follow this corpus's conventions. A new document type with other naming needs new patterns.
- Mentions across documents ("see drawing A-201" inside the spec) are **not** linked in v1. Only same-document links.

## Revisit when
- Cross-document references show up in eval failures: link spec text to sheets in the drawing set by drawing number.
- Label-only text cards miss visual questions: add the vision-model description.
