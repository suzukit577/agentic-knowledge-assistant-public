"""Create searchable PowerPoint slide profiles without additional dependencies."""

from langchain_core.documents import Document
from pptx import Presentation

from rag_app.workspace_models import DocumentRecord

MAX_SLIDE_CHARS = 20_000
MAX_SHAPE_CHARS = 5_000


def load_presentation_profiles(record: DocumentRecord) -> list[Document]:
    """Extract text and tables per slide and retain locators in search profiles."""

    presentation = Presentation(record.local_path)
    documents: list[Document] = []
    for slide_number, slide in enumerate(presentation.slides, start=1):
        lines = [f"Presentation: {record.title}", f"Slide: {slide_number}"]
        for shape in slide.shapes:
            text = " ".join(getattr(shape, "text", "").split())
            if text:
                lines.append(text[:MAX_SHAPE_CHARS])
            if getattr(shape, "has_table", False):
                for row in shape.table.rows:
                    # Preserve table row relationships and use specialist tools for exact checks after retrieval.
                    values = [" ".join(cell.text.split()) for cell in row.cells]
                    visible = " | ".join(value for value in values if value)
                    if visible:
                        lines.append(visible[:MAX_SHAPE_CHARS])
            if sum(len(line) + 1 for line in lines) >= MAX_SLIDE_CHARS:
                break
        content = "\n".join(lines)[:MAX_SLIDE_CHARS]
        if len(lines) > 2:
            documents.append(
                Document(
                    page_content=content,
                    metadata={"slide_number": slide_number},
                )
            )
    return documents


__all__ = ["load_presentation_profiles"]
