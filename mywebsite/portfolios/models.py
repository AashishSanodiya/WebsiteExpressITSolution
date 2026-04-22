# models.py

from django.db import models
from django.utils.text import slugify
from django.core.validators import FileExtensionValidator

class Portfolio(models.Model):
    CATEGORY_CHOICES = [
        ('website', 'Website Development'),
        ('app', 'Mobile App'),
        ('seo', 'SEO & Marketing'),
        ('ecommerce', 'E-Commerce'),
        ('other', 'Other'),
    ]

    # Basic Information
    title = models.CharField(max_length=200, help_text="Project title")
    slug = models.SlugField(unique=True, blank=True)
    category = models.CharField(max_length=20, choices=CATEGORY_CHOICES)
    project_type = models.CharField(max_length=100, help_text="e.g., Website Development")
    year = models.IntegerField()
    
    # Images & Media
    featured_image = models.ImageField(upload_to='portfolio/featured/', help_text="Main project image (600x400)")
    
    # Description
    short_description = models.CharField(max_length=300, help_text="Short description for card")
    full_description = models.TextField(help_text="Detailed project description")
    
    # Additional Content
    content = models.TextField(blank=True, help_text="Full project content (HTML allowed)")
    project_link = models.URLField(blank=True, help_text="Live project URL")
    
    # Video
    video_url = models.URLField(blank=True, help_text="YouTube/Vimeo embed URL")
    video_file = models.FileField(
    upload_to='portfolio/videos/', 
    blank=True, 
    help_text="Upload MP4/WebM video (Max 500MB)",
    validators=[FileExtensionValidator(allowed_extensions=['mp4', 'webm', 'avi', 'mov'])]
    )
    
    # Metadata
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    is_featured = models.BooleanField(default=False)
    is_active = models.BooleanField(default=True)
    
    class Meta:
        ordering = ['-year', '-created_at']
    
    def __str__(self):
        return self.title
    
    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = slugify(self.title)
        super().save(*args, **kwargs)


class ProjectTechnology(models.Model):
    """Technologies/Tools used in the project"""
    portfolio = models.ForeignKey(Portfolio, on_delete=models.CASCADE, related_name='technologies')
    name = models.CharField(max_length=100)
    
    class Meta:
        unique_together = ['portfolio', 'name']
    
    def __str__(self):
        return f"{self.portfolio.title} - {self.name}"


class ProjectResult(models.Model):
    """Results/Metrics achieved in the project"""
    portfolio = models.ForeignKey(Portfolio, on_delete=models.CASCADE, related_name='results')
    metric = models.CharField(max_length=50, help_text="e.g., 150%")
    label = models.CharField(max_length=100, help_text="e.g., Traffic Increase")
    
    class Meta:
        unique_together = ['portfolio', 'label']
    
    def __str__(self):
        return f"{self.portfolio.title} - {self.metric} {self.label}"


class ProjectImage(models.Model):
    """Gallery images for project detail"""
    portfolio = models.ForeignKey(Portfolio, on_delete=models.CASCADE, related_name='gallery_images')
    image = models.ImageField(upload_to='portfolio/gallery/')
    caption = models.CharField(max_length=200, blank=True)
    order = models.IntegerField(default=0)
    
    class Meta:
        ordering = ['order']
    
    def __str__(self):
        return f"{self.portfolio.title} - Image {self.order}"


class Service(models.Model):
    """Services offered"""
    icon = models.CharField(max_length=10, help_text="Emoji or icon")
    title = models.CharField(max_length=100)
    slug = models.SlugField(unique=True, blank=True)
    short_description = models.CharField(max_length=200)
    full_description = models.TextField()
    image = models.ImageField(upload_to='services/')
    
    highlights = models.TextField(help_text="Highlights - one per line")
    
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    
    def __str__(self):
        return self.title
    
    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = slugify(self.title)
        super().save(*args, **kwargs)
    
    def get_highlights_list(self):
        return [h.strip() for h in self.highlights.split('\n') if h.strip()]