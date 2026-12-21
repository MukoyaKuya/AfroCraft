from django import forms
from django.contrib.auth.password_validation import validate_password

from users.models import User


class BaseRegistrationForm(forms.ModelForm):
    password = forms.CharField(widget=forms.PasswordInput)
    password2 = forms.CharField(widget=forms.PasswordInput)
    website = forms.CharField(required=False, widget=forms.HiddenInput, label="Website")

    class Meta:
        model = User
        fields = ["first_name", "last_name", "username", "email", "password"]

    def clean_username(self):
        username = self.cleaned_data.get("username", "").strip()
        if User.objects.filter(username__iexact=username).exists():
            raise forms.ValidationError("Username already taken.")
        return username

    def clean_email(self):
        email = self.cleaned_data.get("email", "").strip().lower()
        if User.objects.filter(email__iexact=email).exists():
            raise forms.ValidationError("Email already registered.")
        return email

    def clean(self):
        cleaned_data = super().clean()

        if cleaned_data.get("website"):
            raise forms.ValidationError("Bot detected.")

        password = cleaned_data.get("password")
        password2 = cleaned_data.get("password2")

        if password and password2 and password != password2:
            self.add_error("password2", "Passwords do not match")
        if password:
            validate_password(password)
        return cleaned_data

    def save(self, commit=True):
        user = super().save(commit=False)
        user.set_password(self.cleaned_data["password"])
        if commit:
            user.save()
        return user


class ClientRegistrationForm(BaseRegistrationForm):
    pass


class CreatorRegistrationForm(BaseRegistrationForm):
    pass


# Domain Alias for Digital Marketplace (AfroCraft)
