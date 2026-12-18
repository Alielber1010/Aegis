"""Artifact: a saved crop (floor plan, drawing, image, table) from a document page."""
from typing import Literal

from pydantic import BaseModel


class Artifact(BaseModel):
    artifact_id: str
    tenant_id: str
    type: Literal["floorplan", "drawing", "image", "table"]
    document_id: str
    page: list[int]
    bbox: tuple[float, float, float, float]
    storage_uri: str
    related_chunks: list[str] = []
    drawing_number: str | None = None
    section: str | None = None
    classified_by: str
