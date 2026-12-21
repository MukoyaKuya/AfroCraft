from django import forms

from security.models import UserReport


class UserReportForm(forms.ModelForm):
    """
    Form for reporting a user.
    """
    class Meta:
        model = UserReport
        fields = ['category', 'description', 'evidence_file']
        widgets = {
            'category': forms.Select(attrs={'class': 'w-full px-4 py-3 border border-gray-200 rounded-xl focus:ring-2 focus:ring-red-500 focus:border-transparent outline-none transition-all'}),
            'description': forms.Textarea(attrs={'rows': 4, 'class': 'w-full px-4 py-3 border border-gray-200 rounded-xl focus:ring-2 focus:ring-red-500 focus:border-transparent outline-none transition-all', 'placeholder': 'Describe the issue in detail...'}),
            'evidence_file': forms.FileInput(attrs={'class': 'w-full px-4 py-3 border border-gray-200 rounded-xl focus:ring-2 focus:ring-red-500 focus:border-transparent outline-none transition-all'}),
        }
