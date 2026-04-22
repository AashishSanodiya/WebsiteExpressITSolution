# admin.py

from django.contrib import admin
from django.utils.html import format_html
from .models import Portfolio, ProjectTechnology, ProjectResult, ProjectImage, Service


class ProjectTechnologyInline(admin.TabularInline):
    model = ProjectTechnology
    extra = 2
    fields = ['name']


class ProjectResultInline(admin.TabularInline):
    model = ProjectResult
    extra = 1
    fields = ['metric', 'label']


class ProjectImageInline(admin.TabularInline):
    model = ProjectImage
    extra = 2
    fields = ['image', 'caption', 'order']
    ordering = ['order']


@admin.register(Portfolio)
class PortfolioAdmin(admin.ModelAdmin):
    list_display = ['title', 'category', 'year', 'featured_image_preview', 'is_featured', 'is_active', 'created_at']
    list_filter = ['category', 'year', 'is_featured', 'is_active', 'created_at']
    search_fields = ['title', 'short_description']
    readonly_fields = ['slug', 'created_at', 'updated_at', 'featured_image_preview_large']
    
    fieldsets = (
        ('Basic Information', {
            'fields': ('title', 'slug', 'category', 'project_type', 'year')
        }),
        ('Images & Media', {
            'fields': ('featured_image', 'featured_image_preview_large')
        }),
        ('Description', {
            'fields': ('short_description', 'full_description', 'content')
        }),
        ('Videos - Choose One Option', {
            'fields': ('video_url', 'video_file'),
            'description': '<strong>Option 1:</strong> YouTube/Vimeo embed URL (https://www.youtube.com/embed/...) OR <strong>Option 2:</strong> Upload MP4 video file from harddisk'
        }),
        ('Links', {
            'fields': ('project_link',),
            'classes': ('collapse',)
        }),
        ('Status', {
            'fields': ('is_featured', 'is_active', 'created_at', 'updated_at'),
            'classes': ('collapse',)
        }),
    )
    
    inlines = [ProjectTechnologyInline, ProjectResultInline, ProjectImageInline]
    
    def featured_image_preview(self, obj):
        if obj.featured_image:
            return format_html(
                '<img src="{}" width="50" height="50" style="border-radius: 4px;" />',
                obj.featured_image.url
            )
        return "No image"
    featured_image_preview.short_description = 'Preview'
    
    def featured_image_preview_large(self, obj):
        if obj.featured_image:
            return format_html(
                '<img src="{}" style="max-width: 300px; border-radius: 4px;" />',
                obj.featured_image.url
            )
        return "No image"
    featured_image_preview_large.short_description = 'Image Preview'


@admin.register(ProjectTechnology)
class ProjectTechnologyAdmin(admin.ModelAdmin):
    list_display = ['name', 'portfolio']
    list_filter = ['portfolio']
    search_fields = ['name', 'portfolio__title']


@admin.register(ProjectResult)
class ProjectResultAdmin(admin.ModelAdmin):
    list_display = ['metric', 'label', 'portfolio']
    list_filter = ['portfolio']
    search_fields = ['label', 'portfolio__title']


@admin.register(ProjectImage)
class ProjectImageAdmin(admin.ModelAdmin):
    list_display = ['portfolio', 'order', 'image_preview', 'caption']
    list_filter = ['portfolio']
    ordering = ['portfolio', 'order']
    
    def image_preview(self, obj):
        if obj.image:
            return format_html(
                '<img src="{}" width="50" height="50" style="border-radius: 4px;" />',
                obj.image.url
            )
        return "No image"
    image_preview.short_description = 'Preview'


@admin.register(Service)
class ServiceAdmin(admin.ModelAdmin):
    list_display = ['title', 'icon', 'image_preview', 'is_active', 'created_at']
    list_filter = ['is_active', 'created_at']
    search_fields = ['title', 'short_description']
    readonly_fields = ['slug', 'created_at', 'image_preview_large']
    
    fieldsets = (
        ('Basic Information', {
            'fields': ('icon', 'title', 'slug', 'short_description')
        }),
        ('Content', {
            'fields': ('full_description', 'highlights')
        }),
        ('Image', {
            'fields': ('image', 'image_preview_large')
        }),
        ('Status', {
            'fields': ('is_active', 'created_at'),
            'classes': ('collapse',)
        }),
    )
    
    def image_preview(self, obj):
        if obj.image:
            return format_html(
                '<img src="{}" width="50" height="50" style="border-radius: 4px;" />',
                obj.image.url
            )
        return "No image"
    image_preview.short_description = 'Preview'
    
    def image_preview_large(self, obj):
        if obj.image:
            return format_html(
                '<img src="{}" style="max-width: 300px; border-radius: 4px;" />',
                obj.image.url
            )
        return "No image"
    image_preview_large.short_description = 'Image Preview'