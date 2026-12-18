"""Shared vocabulary passed between every layer. One model per file.

Planned models: Document, Page, Chunk, Citation, Answer, Scope (tenant_id, group_ids, as_of).
Depends on nothing else in the package."""
from aegis.domain.artifact import Artifact

__all__ = ["Artifact"]
