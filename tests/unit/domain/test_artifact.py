import pytest
from pydantic import ValidationError

from aegis.domain import Artifact


def test_floorplan_artifact_from_drawings20_p11():
    a = Artifact(
        artifact_id="art_001",
        tenant_id="dev",
        type="floorplan",
        document_id="Anchorage_SD_Drawings20",
        page=[11],
        bbox=(0.05, 0.10, 0.85, 0.90),
        storage_uri="data/processed/Anchorage_SD_Drawings20/p11_0.png",
        drawing_number="A1.01",
        classified_by="rule:floor_title",
    )
    assert a.type == "floorplan"
    assert a.related_chunks == []      # default works
    assert a.section is None           # optional works

def test_rejects_unknown_type():
    with pytest.raises(ValidationError):
        Artifact(artifact_id="x", tenant_id="dev", type="photo", document_id="d",
         page=[1], bbox=(0, 0, 1, 1), storage_uri="x.png", classified_by="classifier")