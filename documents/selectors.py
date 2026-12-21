from django.shortcuts import get_object_or_404

from documents.models import Document


def get_owned_document_or_404(user, doc_id):
    return get_object_or_404(Document, id=doc_id, user=user)


def get_shared_document_or_404(doc_id):
    return get_object_or_404(Document, id=doc_id, is_shared=True)
