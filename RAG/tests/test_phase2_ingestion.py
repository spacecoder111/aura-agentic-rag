from pathlib import Path

from ingestion.document_loader import (
    UniversalDocumentLoader
)

from ingestion.document_chunker import (
    DocumentChunker
)


def test_supported_formats():

    assert UniversalDocumentLoader.supports(
        "book.pdf"
    )

    assert UniversalDocumentLoader.supports(
        "notes.docx"
    )

    assert UniversalDocumentLoader.supports(
        "notes.txt"
    )

    assert UniversalDocumentLoader.supports(
        "notes.md"
    )

    assert UniversalDocumentLoader.supports("image.png")
    assert UniversalDocumentLoader.supports("scan.jpg")
    assert not UniversalDocumentLoader.supports("malware.exe")


def test_text_ingestion():

    loader = UniversalDocumentLoader()

    test_file = Path(
        "tests/sample.txt"
    )

    test_file.write_text(
        """
        Number theory studies properties
        of integers and their relationships.

        Prime numbers are fundamental objects
        in elementary number theory.
        """,
        encoding="utf-8"
    )

    try:

        documents = loader.load(
            str(test_file)
        )

        assert len(documents) == 1

        assert (
            "Number theory"
            in documents[0].page_content
        )

        assert (
            documents[0].metadata[
                "filename"
            ]
            == "sample.txt"
        )

    finally:

        test_file.unlink(
            missing_ok=True
        )


def test_chunking():

    loader = UniversalDocumentLoader()

    test_file = Path(
        "tests/sample.txt"
    )

    test_file.write_text(
        "Number theory. " * 300,
        encoding="utf-8"
    )

    try:

        documents = loader.load(
            str(test_file)
        )

        chunker = DocumentChunker(
            chunk_size=200,
            chunk_overlap=50
        )

        chunks = chunker.split(
            documents
        )

        assert len(chunks) > 1

        assert all(
            "filename" in chunk.metadata
            for chunk in chunks
        )

        assert all(
            "global_chunk_index"
            in chunk.metadata
            for chunk in chunks
        )

    finally:

        test_file.unlink(
            missing_ok=True
        )