"""Turn documents into the sources shown under an answer."""

from app.models import IndexedDocument, Source


def build_sources_for_documents(documents: list[IndexedDocument]) -> list[Source]:
    """Build one source per document, with the link the parent will follow.

    The link always points to the document's page on the society's website, which
    presents the content in context. For a PDF source, this is the page that links
    to the PDF, not the PDF file itself (D-035).

    Args:
        documents: The documents to cite, in the order to show them.

    Returns:
        One source per document. The links come from the corpus, never from
        the model, so they cannot be invented (D-006).
    """
    return [
        Source(
            title=document.title,
            publisher=document.publisher,
            url=document.page_url,
        )
        for document in documents
    ]
