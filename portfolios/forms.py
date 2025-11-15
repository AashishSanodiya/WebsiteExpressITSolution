# forms.py

from django import forms
from .models import Portfolio, ProjectTechnology, ProjectResult, ProjectImage, Service

class PortfolioForm(forms.ModelForm):
    class Meta:
        model = Portfolio
        fields = ['title', 'category', 'project_type', 'year', 'featured_image', 
                  'short_description', 'full_description', 'content', 'project_link', 
                  'video_url', 'is_featured', 'is_active']
        widgets = {
            'title': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Project Title'}),
            'category': forms.Select(attrs={'class': 'form-control'}),
            'project_type': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'e.g., Website Development'}),
            'year': forms.NumberInput(attrs={'class': 'form-control', 'type': 'number'}),
            'featured_image': forms.FileInput(attrs={'class': 'form-control', 'accept': 'image/*'}),
            'short_description': forms.Textarea(attrs={'class': 'form-control', 'rows': 3, 'placeholder': 'Short description for card'}),
            'full_description': forms.Textarea(attrs={'class': 'form-control', 'rows': 5, 'placeholder': 'Detailed project description'}),
            'content': forms.Textarea(attrs={'class': 'form-control', 'rows': 8, 'placeholder': 'Full project content (HTML allowed)'}),
            'project_link': forms.URLInput(attrs={'class': 'form-control', 'placeholder': 'https://...'}),
            'video_url': forms.URLInput(attrs={'class': 'form-control', 'placeholder': 'YouTube/Vimeo video URL'}),
            'is_featured': forms.CheckboxInput(attrs={'class': 'form-check-input'}),
            'is_active': forms.CheckboxInput(attrs={'class': 'form-check-input'}),
        }


class ProjectTechnologyForm(forms.ModelForm):
    class Meta:
        model = ProjectTechnology
        fields = ['name']
        widgets = {
            'name': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'e.g., React Native'}),
        }


class ProjectResultForm(forms.ModelForm):
    class Meta:
        model = ProjectResult
        fields = ['metric', 'label']
        widgets = {
            'metric': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'e.g., 150%'}),
            'label': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'e.g., Traffic Increase'}),
        }


class ProjectImageForm(forms.ModelForm):
    class Meta:
        model = ProjectImage
        fields = ['image', 'caption', 'order']
        widgets = {
            'image': forms.FileInput(attrs={'class': 'form-control', 'accept': 'image/*'}),
            'caption': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Image caption (optional)'}),
            'order': forms.NumberInput(attrs={'class': 'form-control', 'type': 'number'}),
        }


class ServiceForm(forms.ModelForm):
    class Meta:
        model = Service
        fields = ['icon', 'title', 'short_description', 'full_description', 'image', 'highlights', 'is_active']
        widgets = {
            'icon': forms.TextInput(attrs={'class': 'form-control', 'placeholder': '🌐', 'maxlength': '10'}),
            'title': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Service Title'}),
            'short_description': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Short description'}),
            'full_description': forms.Textarea(attrs={'class': 'form-control', 'rows': 5}),
            'image': forms.FileInput(attrs={'class': 'form-control', 'accept': 'image/*'}),
            'highlights': forms.Textarea(attrs={'class': 'form-control', 'rows': 6, 'placeholder': 'One highlight per line\nResponsive Design\nCustom CMS\nE-Commerce Ready'}),
            'is_active': forms.CheckboxInput(attrs={'class': 'form-check-input'}),
        }


# Formsets for inline editing
from django.forms import inlineformset_factory

TechnologyFormSet = inlineformset_factory(
    Portfolio, 
    ProjectTechnology, 
    form=ProjectTechnologyForm,
    extra=3,
    can_delete=True
)

ResultFormSet = inlineformset_factory(
    Portfolio, 
    ProjectResult, 
    form=ProjectResultForm,
    extra=2,
    can_delete=True
)

ImageFormSet = inlineformset_factory(
    Portfolio, 
    ProjectImage, 
    form=ProjectImageForm,
    extra=3,
    can_delete=True
)