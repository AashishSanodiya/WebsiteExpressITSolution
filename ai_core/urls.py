"""
Enhanced AI Core API URL Configuration
"""

from django.urls import path
from . import views_enhanced as views

urlpatterns = [
    # Main chat endpoint (supports both sync and streaming)
    path('chat/', views.ai_chat, name='ai_chat'),

    # Health check
    path('health/', views.terminal_health, name='ai_health'),

    # Model information
    path('models/', views.ai_models, name='ai_models'),

    # Feedback endpoints
    path('feedback/', views.ai_feedback, name='ai_feedback'),
    path('feedback/implicit/', views.ai_implicit_feedback, name='ai_implicit_feedback'),
    path('feedback/preference/', views.ai_preference, name='ai_preference'),
    path('feedback/correction/', views.ai_correction, name='ai_correction'),

    # Conversation management
    path('history/', views.ai_conversation_history, name='ai_history'),
    path('session/clear/', views.ai_clear_session, name='ai_clear_session'),

    # Analytics and learning
    path('analytics/', views.ai_analytics, name='ai_analytics'),
    path('learning/trigger/', views.ai_trigger_learning, name='ai_trigger_learning'),
    path('export-training/', views.ai_export_training_data, name='ai_export_training'),

    # Knowledge base
    path('knowledge/search/', views.ai_knowledge_search, name='ai_knowledge_search'),
    path('knowledge/stats/', views.ai_knowledge_stats, name='ai_knowledge_stats'),
    path('knowledge/reload/', views.ai_reload_knowledge, name='ai_reload_knowledge'),

    # Model comparison (A/B testing)
    path('compare/', views.ai_compare_models, name='ai_compare_models'),

    # System admin
    path('system/stats/', views.ai_system_stats, name='ai_system_stats'),
]