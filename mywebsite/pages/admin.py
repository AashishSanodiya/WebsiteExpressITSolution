from django.contrib import admin
from .models import Conversation, UnknownQuestion, LearnedResponse, DailyAnalytics, AIAnswerCache
from .models import (
    Conversation, UnknownQuestion, LearnedResponse, DailyAnalytics, AIAnswerCache,
    BusinessDiagnosis, BusinessLead, MonthlyReport, OwnerNotification,
    CompetitorAnalysis, ReportSection, APICallLog
)
from .models import CompetitorAnalysis # Upar imports mein isko add karna na bhoolein agar nahi hai


# ═══════════════════════════════════════════════════════════
# EXISTING TABLES (बाकी सब पुराने जैसे ही रहेंगे)
# ═══════════════════════════════════════════════════════════

@admin.register(Conversation)
class ConversationAdmin(admin.ModelAdmin):
    list_display = ['user_message', 'intent', 'language', 'understood', 'created_at']
    list_filter = ['understood', 'language', 'intent', 'created_at']
    search_fields = ['user_message']
    readonly_fields = ['created_at']
    ordering = ['-created_at']

@admin.register(UnknownQuestion)
class UnknownQuestionAdmin(admin.ModelAdmin):
    list_display = ['question', 'frequency', 'is_answered', 'first_asked']
    list_filter = ['is_answered']
    search_fields = ['question']
    ordering = ['-frequency']

@admin.register(LearnedResponse)
class LearnedResponseAdmin(admin.ModelAdmin):
    list_display = ['name', 'priority', 'is_active', 'use_count']
    list_filter = ['is_active', 'priority']
    search_fields = ['name', 'keywords']
    ordering = ['-priority', '-use_count']

@admin.register(DailyAnalytics)
class DailyAnalyticsAdmin(admin.ModelAdmin):
    list_display = ['date', 'total_conversations', 'understanding_rate']
    list_filter = ['date']
    ordering = ['-date']

@admin.register(AIAnswerCache)
class AIAnswerCacheAdmin(admin.ModelAdmin):
    list_display = ['question', 'status', 'source', 'use_count', 'created_at']
    list_filter = ['status', 'source']
    search_fields = ['question']
    list_editable = ['status']
    readonly_fields = ['created_at']
    ordering = ['-created_at']

@admin.register(BusinessDiagnosis)
class BusinessDiagnosisAdmin(admin.ModelAdmin):
    list_display = ['business_name', 'city', 'overall_score', 'grade', 'created_at']
    list_filter = ['grade', 'created_at', 'city', 'business_type']
    search_fields = ['business_name', 'city', 'website_url']
    readonly_fields = ['created_at', 'overall_score', 'grade', 'api_data']
    
    fieldsets = (
        ('Business Information', {
            'fields': ('business_name', 'business_type', 'website_url', 'city', 'language')
        }),
        ('Scores (Individual)', {
            'fields': ('google_business_score', 'web_presence_score', 'website_speed_score', 'seo_score', 'social_media_score')
        }),
        ('Overall Score', {
            'fields': ('overall_score', 'grade')
        }),
        ('Analysis Data', {
            'fields': ('api_data', 'analysis_details', 'generated_report'),
            'classes': ('collapse',)
        }),
        ('Meta', {
            'fields': ('created_at', 'user_ip', 'analysis_duration_seconds'),
            'classes': ('collapse',)
        }),
    )
    
    ordering = ['-created_at']

@admin.register(BusinessLead)
class BusinessLeadAdmin(admin.ModelAdmin):
    list_display = ['name', 'phone', 'diagnosis', 'action_taken', 'created_at']
    list_filter = ['action_taken', 'created_at', 'notified_owner']
    search_fields = ['name', 'phone', 'email', 'diagnosis__business_name']
    readonly_fields = ['created_at', 'last_activity']
    
    fieldsets = (
        ('Contact Info', {
            'fields': ('diagnosis', 'name', 'phone', 'email')
        }),
        ('Status', {
            'fields': ('action_taken', 'notified_owner', 'notes')
        }),
        ('Timestamps', {
            'fields': ('created_at', 'last_activity'),
            'classes': ('collapse',)
        }),
    )
    
    ordering = ['-created_at']

# ═══════════════════════════════════════════════════════════
# MONTHLY REPORT ADMIN (FIXED FIELD NAMES!)
# ═══════════════════════════════════════════════════════════

@admin.register(MonthlyReport)
class MonthlyReportAdmin(admin.ModelAdmin):
    # FIXED: 'score' → 'current_score', 'prev_score' → 'previous_score', 'created_at' → 'generated_at'
    list_display = ['lead', 'month', 'year', 'current_score', 'previous_score', 'is_sent', 'generated_at']
    list_filter = ['is_sent', 'month', 'year']
    search_fields = ['lead__name', 'lead__phone']
    readonly_fields = ['generated_at', 'sent_at']
    
    fieldsets = (
        ('Report Period', {
            'fields': ('lead', 'month', 'year')
        }),
        ('Scores', {
            'fields': ('current_score', 'previous_score', 'score_improvement')
        }),
        ('Content', {
            'fields': ('report_text', 'recommendations')
        }),
        ('Delivery', {
            'fields': ('is_generated', 'is_sent', 'sent_via', 'generated_at', 'sent_at')
        }),
    )
    
    # FIXED: ordering अब correct fields use कर रहा है
    ordering = ['-year', '-month']


# ═══════════════════════════════════════════════════════════
# REPORT SECTION ADMIN
# ═══════════════════════════════════════════════════════════
@admin.register(ReportSection)
class ReportSectionAdmin(admin.ModelAdmin):
    list_display = ['emoji', 'title', 'section_type', 'diagnosis', 'is_visible']
    list_filter = ['section_type', 'is_visible', 'is_critical']
    search_fields = ['title', 'diagnosis__business_name']
    readonly_fields = ['created_at'] if hasattr(ReportSection, 'created_at') else []
    
    ordering = ['diagnosis', 'display_order']

# ═══════════════════════════════════════════════════════════
# COMPETITOR ANALYSIS ADMIN (FIXED!)
# ═══════════════════════════════════════════════════════════

@admin.register(CompetitorAnalysis)
class CompetitorAnalysisAdmin(admin.ModelAdmin):
    # FIXED: 'year' और 'month' हटाए, 'analyzed_at' और 'gap_score' use किए
    list_display = ['competitor_name', 'diagnosis', 'gap_score', 'competitor_ranking', 'analyzed_at']
    list_filter = ['analyzed_at', 'gap_score']
    search_fields = ['competitor_name', 'diagnosis__business_name']
    readonly_fields = ['analyzed_at', 'last_updated']
    
    # FIXED: ordering अब valid fields use कर रहा है
    ordering = ['-gap_score', '-analyzed_at']
 

# ═══════════════════════════════════════════════════════════
# OWNER NOTIFICATION ADMIN
# ═══════════════════════════════════════════════════════════

@admin.register(OwnerNotification)
class OwnerNotificationAdmin(admin.ModelAdmin):
    list_display = ['lead', 'notification_type', 'email_sent', 'whatsapp_sent', 'created_at']
    list_filter = ['notification_type', 'email_sent', 'whatsapp_sent', 'created_at']
    search_fields = ['lead__name', 'message']
    readonly_fields = ['created_at', 'sent_at', 'opened_at']
    
    ordering = ['-created_at']

# ═══════════════════════════════════════════════════════════
# API CALL LOG ADMIN
# ═══════════════════════════════════════════════════════════

@admin.register(APICallLog)
class APICallLogAdmin(admin.ModelAdmin):
    list_display = ['api_name', 'status_code', 'response_time_ms', 'called_at']
    list_filter = ['api_name', 'status_code', 'called_at']
    search_fields = ['endpoint', 'error_message']
    readonly_fields = ['called_at']
    
    ordering = ['-called_at']
