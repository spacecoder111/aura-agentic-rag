
"""
Text splitting strategies for book processing.
"""

from typing import List
import re

from langchain_text_splitters import (
    RecursiveCharacterTextSplitter,
    MarkdownTextSplitter
)

from langchain_core.documents import Document


class BookTextSplitterV2:

    def __init__(
        self,
        chunk_size: int = 1000,
        chunk_overlap: int = 200
    ):

        self.chunk_size = chunk_size
        self.chunk_overlap = chunk_overlap

        self.splitter = RecursiveCharacterTextSplitter(
            chunk_size=chunk_size,
            chunk_overlap=chunk_overlap,
            length_function=len,
            separators=[
                "\n\n\n",
                "\n\n",
                "\n",
                ". ",
                "! ",
                "? ",
                "; ",
                ", ",
                " ",
                ""
            ]
        )

    # --------------------------------------------------
    # Split documents
    # --------------------------------------------------

    def split_documents(
        self,
        documents: List[Document]
    ) -> List[Document]:

        chunks = self.splitter.split_documents(
            documents
        )

        for i, chunk in enumerate(chunks):

            chunk.metadata["chunk_index"] = i
            chunk.metadata["total_chunks"] = len(chunks)

        return chunks

    # --------------------------------------------------
    # Split raw text
    # --------------------------------------------------

    def split_book(
        self,
        text: str
    ) -> List[Document]:

        return self.splitter.create_documents(
            [text]
        )

    # --------------------------------------------------
    # Context-aware splitting
    # --------------------------------------------------

    def split_with_context(
        self,
        text: str,
        context_window: int = 50
    ) -> List[Document]:

        base_chunks = self.splitter.create_documents(
            [text]
        )

        enhanced_chunks = []

        for i, chunk in enumerate(base_chunks):

            context = ""

            if i > 0:

                previous = base_chunks[
                    i - 1
                ].page_content

                context += (
                    f"[Previous context: "
                    f"{previous[-context_window:]}]\n\n"
                )

            if i < len(base_chunks) - 1:

                next_text = base_chunks[
                    i + 1
                ].page_content

                context += (
                    f"[Next context: "
                    f"{next_text[:context_window]}]"
                )

            enhanced_chunks.append(
                Document(
                    page_content=chunk.page_content,
                    metadata={
                        **chunk.metadata,
                        "context": context,
                        "chunk_index": i,
                        "total_chunks": len(base_chunks)
                    }
                )
            )

        return enhanced_chunks

    # --------------------------------------------------
    # Structure-aware splitting
    # --------------------------------------------------

    def detect_and_split_by_structure(
        self,
        text: str
    ) -> List[Document]:

        if re.search(
            r"^#+ ",
            text,
            re.MULTILINE
        ):

            splitter = MarkdownTextSplitter(
                chunk_size=self.chunk_size,
                chunk_overlap=self.chunk_overlap
            )

            return splitter.create_documents(
                [text]
            )

        return self.split_book(text)

