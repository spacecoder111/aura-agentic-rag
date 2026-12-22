from __future__ import annotations

import re
from typing import List

from langchain_core.documents import Document

from text_splitting import BookTextSplitterV2

_HEADING_RE = re.compile(r"^(#{1,4})\s+(.+?)\s*$", re.MULTILINE)


class DocumentChunker:
    """Structure-aware chunker preserving headings, page references, and token counts."""

    def __init__(self, chunk_size: int = 900, chunk_overlap: int = 180):
        self.chunk_size = chunk_size
        self.chunk_overlap = chunk_overlap
        self.splitter = BookTextSplitterV2(
            chunk_size=chunk_size,
            chunk_overlap=chunk_overlap,
        )

    def split(self, documents: List[Document]) -> List[Document]:
        if not documents:
            raise ValueError("No documents provided.")

        all_chunks: List[Document] = []
        for doc in documents:
            text = doc.page_content or ""
            base_meta = dict(doc.metadata or {})
            sections = self._split_by_headings(text)

            if len(sections) > 1:
                for heading, body in sections:
                    sub_doc = Document(
                        page_content=body,
                        metadata={**base_meta, "heading": heading},
                    )
                    split_docs = self.splitter.split_documents([sub_doc])
                    all_chunks.extend(split_docs)
            else:
                heading = sections[0][0] if sections else None
                sub_doc = Document(
                    page_content=text,
                    metadata={**base_meta, "heading": heading},
                )
                all_chunks.extend(self.splitter.split_documents([sub_doc]))

        total = len(all_chunks)
        for global_index, chunk in enumerate(all_chunks):
            chunk.metadata["global_chunk_index"] = global_index
            chunk.metadata["chunk_index"] = global_index
            chunk.metadata["total_chunks"] = total
            chunk.metadata["token_count"] = max(1, int(len(chunk.page_content.split()) * 1.33))
        return all_chunks

    @staticmethod
    def _split_by_headings(text: str) -> list[tuple[str | None, str]]:
        matches = list(_HEADING_RE.finditer(text))
        if not matches:
            return [(None, text)]

        sections: list[tuple[str | None, str]] = []
        if matches[0].start() > 0:
            preamble = text[: matches[0].start()].strip()
            if preamble:
                sections.append(("Overview", preamble))

        for i, match in enumerate(matches):
            heading = match.group(2).strip()[:120]
            start = match.start()
            end = matches[i + 1].start() if i + 1 < len(matches) else len(text)
            body = text[start:end].strip()
            if body:
                sections.append((heading, body))
        return sections or [(None, text)]
