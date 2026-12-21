from django import forms

from documents.models import Document
from documents.validators import validate_document_file


class VaultDocumentUploadForm(forms.ModelForm):
    class Meta:
        model = Document
        fields = ["title", "file", "category", "description"]
        widgets = {
            "title": forms.TextInput(attrs={
                "class": "w-full px-4 py-3 border border-gray-200 rounded-xl focus:ring-2 focus:ring-[#0A66C2] focus:border-transparent outline-none transition-all"
            }),
            "file": forms.FileInput(attrs={
                "class": "w-full px-4 py-3 border border-gray-200 rounded-xl focus:ring-2 focus:ring-[#0A66C2] focus:border-transparent outline-none transition-all"
            }),
            "category": forms.Select(attrs={
                "class": "w-full px-4 py-3 border border-gray-200 rounded-xl focus:ring-2 focus:ring-[#0A66C2] focus:border-transparent outline-none transition-all"
            }),
            "description": forms.Textarea(attrs={
                "rows": 3,
                "class": "w-full px-4 py-3 border border-gray-200 rounded-xl focus:ring-2 focus:ring-[#0A66C2] focus:border-transparent outline-none transition-all",
                "placeholder": "Optional details about this document...",
            }),
        }

    def clean_file(self):
        file_obj = self.cleaned_data["file"]
        validate_document_file(file_obj)
        return file_obj


class DocumentUploadForm(VaultDocumentUploadForm):
    """Compatibility name for older document-upload form imports."""

    pass



class VaultDocumentRenameForm(forms.Form):
    title = forms.CharField(max_length=255, strip=True)


class VaultDocumentShareForm(forms.Form):
    confirm = forms.BooleanField(required=False)


class VaultDocumentDeleteForm(forms.Form):
    confirm = forms.BooleanField(required=False)
