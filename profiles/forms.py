from django import forms

from profiles.models import CreatorProfile, Review


class CreatorProfileForm(forms.ModelForm):
    class Meta:
        model = CreatorProfile
        fields = [
            "profile_image",
            "bio",
            "city",
            "skill_category",
            "years_of_experience",
            "projects_completed",
            "hourly_rate",
            "phone",
            "languages",
            "education",
            "website_url",
            "linkedin_url",
        ]
        widgets = {
            "bio": forms.Textarea(attrs={"rows": 4, "class": "w-full px-4 py-3 border border-gray-200 rounded-xl focus:ring-2 focus:ring-[#0A66C2] focus:border-transparent outline-none transition-all", "placeholder": "Tell clients about your experience and expertise..."}),
            "city": forms.Select(attrs={"class": "w-full px-4 py-3 border border-gray-200 rounded-xl focus:ring-2 focus:ring-[#0A66C2] focus:border-transparent outline-none transition-all"}),
            "skill_category": forms.Select(attrs={"class": "w-full px-4 py-3 border border-gray-200 rounded-xl focus:ring-2 focus:ring-[#0A66C2] focus:border-transparent outline-none transition-all"}),
            "phone": forms.TextInput(attrs={"class": "w-full px-4 py-3 border border-gray-200 rounded-xl focus:ring-2 focus:ring-[#0A66C2] focus:border-transparent outline-none transition-all"}),
            "education": forms.TextInput(attrs={"class": "w-full px-4 py-3 border border-gray-200 rounded-xl focus:ring-2 focus:ring-[#0A66C2] focus:border-transparent outline-none transition-all"}),
            "languages": forms.TextInput(attrs={"class": "w-full px-4 py-3 border border-gray-200 rounded-xl focus:ring-2 focus:ring-[#0A66C2] focus:border-transparent outline-none transition-all"}),
            "website_url": forms.URLInput(attrs={"class": "w-full px-4 py-3 border border-gray-200 rounded-xl focus:ring-2 focus:ring-[#0A66C2] focus:border-transparent outline-none transition-all", "placeholder": "https://yourwebsite.com"}),
            "linkedin_url": forms.URLInput(attrs={"class": "w-full px-4 py-3 border border-gray-200 rounded-xl focus:ring-2 focus:ring-[#0A66C2] focus:border-transparent outline-none transition-all", "placeholder": "https://linkedin.com/in/yourprofile"}),
            "years_of_experience": forms.NumberInput(attrs={"class": "w-full px-4 py-3 border border-gray-200 rounded-xl focus:ring-2 focus:ring-[#0A66C2] focus:border-transparent outline-none transition-all"}),
            "projects_completed": forms.NumberInput(attrs={"class": "w-full px-4 py-3 border border-gray-200 rounded-xl focus:ring-2 focus:ring-[#0A66C2] focus:border-transparent outline-none transition-all"}),
            "hourly_rate": forms.NumberInput(attrs={"class": "w-full px-4 py-3 border border-gray-200 rounded-xl focus:ring-2 focus:ring-[#0A66C2] focus:border-transparent outline-none transition-all"}),
        }


class ReviewForm(forms.ModelForm):
    class Meta:
        model = Review
        fields = ["rating", "comment"]
        widgets = {
            "rating": forms.NumberInput(attrs={"min": 1, "max": 5, "class": "w-20 px-4 py-3 border border-gray-200 rounded-xl focus:ring-2 focus:ring-[#0A66C2] focus:border-transparent outline-none transition-all"}),
            "comment": forms.Textarea(attrs={"rows": 3, "class": "w-full px-4 py-3 border border-gray-200 rounded-xl focus:ring-2 focus:ring-[#0A66C2] focus:border-transparent outline-none transition-all", "placeholder": "Write your review here..."}),
        }
