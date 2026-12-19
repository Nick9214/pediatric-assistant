"""Turn documents into the sources shown under an answer."""

from app.models import IndexedDocument, Source


def build_sources_for_documents(documents: list[IndexedDocument]) -> list[Source]:
    """Build one source per document, with the link the parent will follow.

    The link is the document's page on the society's website when there is one,
    otherwise the PDF itself. Which link to cite is reviewed with the citation
    format in step 5.

    Args:
        documents: The documents to cite, in the order to show them.

    Returns:
        One source per document. The links come from the document list, never from
        the model, so they cannot be invented (D-006).
    """
    return [
        Source(
            title=document.title,
            publisher=document.publisher,
            # The document list guarantees at least one of the two links.
            url=document.page_url or document.pdf_url,
        )
        for document in documents
    ]
