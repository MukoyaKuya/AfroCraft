from django import forms

from jobs.models import JobApplication


class JobApplicationForm(forms.ModelForm):
    class Meta:
        model = JobApplication
        fields = ["first_name", "last_name", "email", "phone", "cv", "cover_letter"]
        widgets = {
            "first_name": forms.TextInput(attrs={"class": "w-full px-4 py-3 border border-gray-200 rounded-xl focus:ring-2 focus:ring-[#0A66C2] focus:border-transparent outline-none transition-all"}),
            "last_name": forms.TextInput(attrs={"class": "w-full px-4 py-3 border border-gray-200 rounded-xl focus:ring-2 focus:ring-[#0A66C2] focus:border-transparent outline-none transition-all"}),
            "email": forms.EmailInput(attrs={"class": "w-full px-4 py-3 border border-gray-200 rounded-xl focus:ring-2 focus:ring-[#0A66C2] focus:border-transparent outline-none transition-all"}),
            "phone": forms.TextInput(attrs={"class": "w-full px-4 py-3 border border-gray-200 rounded-xl focus:ring-2 focus:ring-[#0A66C2] focus:border-transparent outline-none transition-all"}),
            "cv": forms.FileInput(attrs={"class": "w-full px-4 py-3 border border-gray-200 rounded-xl focus:ring-2 focus:ring-[#0A66C2] focus:border-transparent outline-none transition-all", "accept": ".pdf"}),
            "cover_letter": forms.Textarea(attrs={"rows": 5, "class": "w-full px-4 py-3 border border-gray-200 rounded-xl focus:ring-2 focus:ring-[#0A66C2] focus:border-transparent outline-none transition-all", "placeholder": "Tell us why you refer a good fit..."}),
        }
