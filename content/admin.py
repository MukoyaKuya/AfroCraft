from django import forms
from django.contrib import admin
from django_ckeditor_5.widgets import CKEditor5Widget

from content.models import Advertisement, Article


class ArticleAdminForm(forms.ModelForm):
    author_name = forms.CharField(
        max_length=150,
        required=False,
        label="Author name",
        help_text="Type the public name that should appear as the article byline.",
        widget=forms.TextInput(attrs={
            "placeholder": "e.g. Ujuzi.Space Editorial Team or Jane Wanjiku",
        }),
    )
    author_title = forms.CharField(
        max_length=150,
        required=False,
        label="Writer title / occupation",
        help_text="The writer's professional title, role, or occupation.",
        widget=forms.TextInput(attrs={
            "placeholder": "e.g. Brand Designer, Product Manager, Lecturer, Journalist",
        }),
    )
    author_affiliation = forms.CharField(
        max_length=200,
        required=False,
        label="Organization / agency",
        help_text="Where the writer works, represents, or is affiliated.",
        widget=forms.TextInput(attrs={
            "placeholder": "e.g. Wanjiku & Co. Creators, University of Nairobi",
        }),
    )
    author_x_url = forms.URLField(
        required=False,
        label="X profile URL",
        widget=forms.URLInput(attrs={"placeholder": "https://x.com/username"}),
    )
    author_facebook_url = forms.URLField(
        required=False,
        label="Facebook profile URL",
        widget=forms.URLInput(attrs={"placeholder": "https://facebook.com/username"}),
    )

    class Meta:
        model = Article
        fields = "__all__"

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if "content" in self.fields:
            self.fields["content"].widget = CKEditor5Widget(
                attrs={"class": "django_ckeditor_5"},
                config_name="article",
            )
        if "image" in self.fields:
            self.fields["image"].label = "Featured article image"
            self.fields["image"].help_text = (
                "Shown on the /articles/ card and article detail hero. "
                "Upload the article thumbnail here."
            )
        if "author_image" in self.fields:
            self.fields["author_image"].label = "Writer photo"
            self.fields["author_image"].help_text = (
                "Optional byline/avatar photo for the writer. "
                "This is not used as the article card image."
            )
        if "author_name" in self.fields and not self.initial.get("author_name"):
            self.fields["author_name"].initial = Article._meta.get_field("author_name").default

    def clean_author_name(self):
        return self.cleaned_data.get("author_name") or Article._meta.get_field("author_name").default

    def clean_content(self):
        from common.html_sanitizer import sanitize_rich_html

        return sanitize_rich_html(self.cleaned_data.get("content"))


@admin.register(Article)
class ArticleAdmin(admin.ModelAdmin):
    """
    Admin for Articles with rich text editing and view tracking.
    """
    
    form = ArticleAdminForm
    list_display = ('title', 'author_name', 'author_affiliation', 'views', 'created_at')
    list_filter = ('category', 'is_published', 'created_at')
    search_fields = ('title', 'content', 'author_name', 'author_title', 'author_affiliation')
    prepopulated_fields = {'slug': ('title',)}
    readonly_fields = ('views', 'created_at', 'updated_at')
    exclude = ('author',)
    date_hierarchy = 'created_at'
    fieldsets = (
        ('Article content', {
            'fields': ('title', 'slug', 'content', 'image'),
            'description': 'Use the featured article image for the public article card and detail hero.',
        }),
        ('Writer byline', {
            'fields': (
                'author_name', 'author_title', 'author_affiliation',
                'author_image', 'author_x_url', 'author_facebook_url',
            ),
            'description': (
                'Public attribution shown beneath the article title. '
                'Writer photo and social profiles are optional and do not control the article card image.'
            ),
        }),
        ('Publishing', {
            'fields': ('category', 'meta_description', 'is_published'),
        }),
        ('Metrics and timestamps', {
            'fields': ('views', 'created_at', 'updated_at'),
            'classes': ('collapse',),
        }),
    )


@admin.register(Advertisement)
class AdvertisementAdmin(admin.ModelAdmin):
    list_display = ('title', 'advertiser', 'media_type', 'start_time', 'end_time', 'is_active', 'views', 'clicks')
    list_filter = ('is_active', 'media_type', 'start_time', 'end_time')
    search_fields = ('title', 'advertiser__username', 'advertiser__email')
    autocomplete_fields = ('advertiser',)
    readonly_fields = ('views', 'clicks', 'created_at')
    list_editable = ('is_active',)
    date_hierarchy = 'start_time'

    class Media:
        css = {
            'all': ('admin/css/custom_admin_fixes.css',)
        }
        js = ('admin/js/cropper_setup.js',)
