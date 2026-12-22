from pathlib import Path
from tempfile import TemporaryDirectory

from services.document_service import DocumentService


def test_document_service():

    with TemporaryDirectory() as tmp:

        source = Path(tmp) / "notes.txt"

        source.write_text(
            (
                "Newton's second law states that "
                "force equals mass multiplied by acceleration. "
                "It is commonly written as F = ma."
            ),
            encoding="utf-8"
        )

        workspace = Path(tmp) / "workspace"

        workspace.mkdir()

        service = DocumentService()

        result = service.ingest(
            str(source),
            str(workspace)
        )

        assert result["filename"] == "notes.txt"
        assert result["chunks"] > 0
        assert result["indexed"] > 0