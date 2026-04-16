from django.db import models
from django.utils import timezone
import json

# ============================================================
# TABLE 1: CONVERSATION LOG (Terminal Chat History)
# ============================================================

class Conversation(models.Model):
    LANGUAGE_CHOICES = [
        ('en', 'English'),
        ('hi', 'Hindi'),
    ]

    user_message = models.TextField(verbose_name="User Message")
    ai_response = models.TextField(verbose_name="AI Response")
    intent = models.CharField(max_length=100, default='general', verbose_name="Detected Intent")
    language = models.CharField(max_length=5, choices=LANGUAGE_CHOICES, default='en')
    understood = models.BooleanField(default=True, verbose_name="AI Understood?")
    user_ip = models.GenericIPAddressField(null=True, blank=True)
    created_at = models.DateTimeField(default=timezone.now)

    class Meta:
        verbose_name = "Conversation"
        verbose_name_plural = "Conversations"
        ordering = ['-created_at']

    def __str__(self):
        return f"[{self.created_at.strftime('%d/%m %H:%M')}] {self.user_message[:50]}"


# ============================================================
# TABLE 2: UNKNOWN QUESTIONS (AI Learning)
# ============================================================

class UnknownQuestion(models.Model):
    question = models.TextField(verbose_name="Unknown Question")
    frequency = models.IntegerField(default=1)
    is_answered = models.BooleanField(default=False)
    answer_en = models.TextField(blank=True, null=True)
    answer_hi = models.TextField(blank=True, null=True)
    first_asked = models.DateTimeField(default=timezone.now)
    last_asked = models.DateTimeField(default=timezone.now)

    class Meta:
        verbose_name = "Unknown Question"
        verbose_name_plural = "Unknown Questions"
        ordering = ['-frequency']

    def __str__(self):
        status = "✅" if self.is_answered else "❌"
        return f"{status} ({self.frequency}x) {self.question[:60]}"


# ============================================================
# TABLE 3: LEARNED RESPONSES (Admin Custom Answers)
# ============================================================

class LearnedResponse(models.Model):
    PRIORITY_CHOICES = [(1, 'Low'), (2, 'Medium'), (3, 'High'), (4, 'Critical')]

    name = models.CharField(max_length=200)
    keywords = models.TextField(help_text="Comma separated: price,cost,budget")
    response_en = models.TextField()
    response_hi = models.TextField()
    priority = models.IntegerField(choices=PRIORITY_CHOICES, default=2)
    is_active = models.BooleanField(default=True)
    use_count = models.IntegerField(default=0)
    created_at = models.DateTimeField(default=timezone.now)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Learned Response"
        verbose_name_plural = "Learned Responses"
        ordering = ['-priority', '-use_count']

    def __str__(self):
        status = "✅" if self.is_active else "❌"
        return f"{status} [{self.priority}] {self.name}"


# ============================================================
# TABLE 4: DAILY ANALYTICS
# ============================================================

class DailyAnalytics(models.Model):
    date = models.DateField(unique=True)
    total_conversations = models.IntegerField(default=0)
    understood_count = models.IntegerField(default=0)
    not_understood_count = models.IntegerField(default=0)
    top_intent = models.CharField(max_length=100, blank=True)
    hindi_users = models.IntegerField(default=0)
    english_users = models.IntegerField(default=0)

    class Meta:
        verbose_name = "Daily Analytics"
        verbose_name_plural = "Analytics"
        ordering = ['-date']

    def __str__(self):
        return f"{self.date} | {self.total_conversations} chats | {self.understanding_rate}%"

    @property
    def understanding_rate(self):
        if self.total_conversations == 0:
            return 0
        return round((self.understood_count / self.total_conversations) * 100, 1)


# ============================================================
# TABLE 5: AI ANSWER CACHE (Groq responses with verification)
# ============================================================

class AIAnswerCache(models.Model):
    STATUS_CHOICES = [
        ('unverified', '⚠️ Unverified'),
        ('verified', '✅ Verified'),
        ('rejected', '❌ Rejected'),
    ]

    question = models.TextField()
    answer = models.TextField()
    language = models.CharField(max_length=5, default='en')
    source = models.CharField(max_length=20, default='groq')
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='unverified')
    use_count = models.IntegerField(default=0)
    created_at = models.DateTimeField(default=timezone.now)

    class Meta:
        verbose_name = "AI Answer Cache"
        verbose_name_plural = "AI Answers"
        ordering = ['-created_at']

    def __str__(self):
        emoji = {'verified': '✅', 'unverified': '⚠️', 'rejected': '❌'}.get(self.status, '?')
        return f"{emoji} {self.question[:60]}"


# ============================================================
# ============================================================
# BUSINESS DOCTOR FEATURE — NEW TABLES
# ============================================================
# ============================================================

class BusinessDiagnosis(models.Model):
    """
    Complete business analysis with scores from 5 different APIs
    """
    GRADE_CHOICES = [
        ('A+', 'Excellent'),
        ('A', 'Very Good'),
        ('B', 'Good'),
        ('C', 'Average'),
        ('D', 'Poor'),
        ('F', 'Critical'),
    ]

    # ─── Business Information ────────────────────────────
    business_name = models.CharField(max_length=200)
    business_type = models.CharField(max_length=100)  # Restaurant, IT Company, etc.
    website_url = models.CharField(max_length=500, blank=True, null=True)
    city = models.CharField(max_length=100)
    revenue_range = models.CharField(max_length=100, blank=True, null=True)  # ₹1-5L, etc.
    language = models.CharField(max_length=10, default='en')  # en, hi, mix

    # ─── Competitor Information ──────────────────────────
    competitors = models.TextField(blank=True, null=True)  # JSON list of competitors
    
    # ─── API Data Collection ──────────────────────────
    api_data = models.JSONField(default=dict)  # All raw API responses
    """
    Structure:
    {
        'pagespeed': {...},
        'seo': {...},
        'social': {...},
        'google_business': {...},
        'web_presence': {...},
        'search_console': {...}
    }
    """

    # ─── Score Components (Individual) ────────────────────
    google_business_score = models.IntegerField(default=0)  # 0-30
    web_presence_score = models.IntegerField(default=0)  # 0-20
    website_speed_score = models.IntegerField(default=0)  # 0-20
    seo_score = models.IntegerField(default=0)  # 0-20
    social_media_score = models.IntegerField(default=0)  # 0-10

    # ─── Overall Score ───────────────────────────────────
    overall_score = models.IntegerField(default=0)  # 0-100
    grade = models.CharField(max_length=5, choices=GRADE_CHOICES, default='F')

    # ─── Report Generation ───────────────────────────────
    generated_report = models.TextField(blank=True, null=True)
    """
    Full structured report with:
    - Executive Summary
    - Score Breakdown
    - Critical Issues 🔴
    - Warnings 🟡
    - Strengths 🟢
    - Opportunities
    - Growth Roadmap
    - Prescription (Services)
    - ROI Projection
    """
    
    # ─── Analysis Details ─────────────────────────────────
    analysis_details = models.JSONField(default=dict)  # Detailed analysis breakdown
    """
    {
        'critical_issues': [...],
        'warnings': [...],
        'opportunities': [...],
        'quick_wins': [...],
        'keywords': [...],
        'content': '...',
        'roi_projection': {...}
    }
    """

    # ─── Meta Information ────────────────────────────────
    user_ip = models.GenericIPAddressField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    analysis_duration_seconds = models.IntegerField(default=0)

    class Meta:
        ordering = ['-created_at']
        verbose_name = 'Business Diagnosis'
        verbose_name_plural = 'Business Diagnoses'
        indexes = [
            models.Index(fields=['-created_at']),
            models.Index(fields=['grade']),
        ]

    def __str__(self):
        return f'{self.business_name} ({self.city}) - {self.overall_score}/100 [{self.grade}]'

    @property
    def is_critical(self):
        return self.grade in ['D', 'F']

    @property
    def score_percentage(self):
        return round((self.overall_score / 100) * 100, 1)


class BusinessLead(models.Model):
    """
    Contact information of business owners who viewed their diagnosis
    """
    diagnosis = models.OneToOneField(
        BusinessDiagnosis,
        on_delete=models.CASCADE,
        related_name='lead'
    )

    # ─── Contact Information ─────────────────────────────
    name = models.CharField(max_length=200)
    phone = models.CharField(max_length=20)  # WhatsApp number
    email = models.EmailField(blank=True, null=True)

    # ─── Status & Actions ────────────────────────────────
    action_taken = models.CharField(
        max_length=100,
        default='none',
        choices=[
            ('none', 'No Action'),
            ('viewed', 'Report Viewed'),
            ('shared', 'Shared via WhatsApp'),
            ('downloaded', 'Downloaded PDF'),
            ('contacted', 'Contacted Us'),
            ('service_inquired', 'Service Inquiry'),
        ]
    )
    notified_owner = models.BooleanField(default=False)
    
    # ─── Notes ───────────────────────────────────────────
    notes = models.TextField(blank=True, null=True)

    # ─── Timestamps ──────────────────────────────────────
    created_at = models.DateTimeField(auto_now_add=True)
    last_activity = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-created_at']
        verbose_name = 'Business Lead'
        verbose_name_plural = 'Business Leads'

    def __str__(self):
        return f'{self.name} ({self.phone}) - {self.diagnosis.business_name}'


class MonthlyReport(models.Model):
    """
    Automated monthly follow-up reports for leads
    """
    lead = models.ForeignKey(
        BusinessLead,
        on_delete=models.CASCADE,
        related_name='monthly_reports'
    )

    # ─── Report Details ──────────────────────────────────
    month = models.CharField(max_length=20)  # 2026-01
    year = models.IntegerField()
    
    # ─── Scores ──────────────────────────────────────────
    current_score = models.IntegerField(default=0)
    previous_score = models.IntegerField(default=0)
    score_improvement = models.IntegerField(default=0)  # Auto-calculated
    
    # ─── Report Content ──────────────────────────────────
    report_text = models.TextField(blank=True, null=True)
    recommendations = models.TextField(blank=True, null=True)

    # ─── Status ──────────────────────────────────────────
    is_generated = models.BooleanField(default=False)
    is_sent = models.BooleanField(default=False)
    sent_via = models.CharField(
        max_length=50,
        choices=[('email', 'Email'), ('whatsapp', 'WhatsApp'), ('both', 'Both')],
        blank=True
    )

    # ─── Timestamps ──────────────────────────────────────
    generated_at = models.DateTimeField(null=True, blank=True)
    sent_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        unique_together = ['lead', 'month', 'year']
        ordering = ['-year', '-month']
        verbose_name = 'Monthly Report'
        verbose_name_plural = 'Monthly Reports'

    def __str__(self):
        improvement = f"↑{self.score_improvement}" if self.score_improvement > 0 else f"↓{abs(self.score_improvement)}"
        return f'{self.lead.name} - {self.month} ({improvement})'

    def save(self, *args, **kwargs):
        self.score_improvement = self.current_score - self.previous_score
        super().save(*args, **kwargs)


class OwnerNotification(models.Model):
    """
    Notifications sent to WebsiteExpress owner about new leads
    """
    lead = models.ForeignKey(
        BusinessLead,
        on_delete=models.CASCADE,
        related_name='notifications'
    )

    # ─── Notification Details ────────────────────────────
    message = models.TextField()
    notification_type = models.CharField(
        max_length=50,
        choices=[
            ('new_lead', 'New Lead'),
            ('report_viewed', 'Report Viewed'),
            ('contacted', 'Client Contacted'),
            ('service_inquiry', 'Service Inquiry'),
        ],
        default='new_lead'
    )

    # ─── Contact URLs ────────────────────────────────────
    whatsapp_url = models.CharField(max_length=500, blank=True, null=True)
    email_url = models.CharField(max_length=500, blank=True, null=True)

    # ─── Delivery Status ─────────────────────────────────
    email_sent = models.BooleanField(default=False)
    whatsapp_sent = models.BooleanField(default=False)
    email_open = models.BooleanField(default=False)
    whatsapp_click = models.BooleanField(default=False)

    # ─── Timestamps ──────────────────────────────────────
    created_at = models.DateTimeField(auto_now_add=True)
    sent_at = models.DateTimeField(null=True, blank=True)
    opened_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ['-created_at']
        verbose_name = 'Owner Notification'
        verbose_name_plural = 'Owner Notifications'

    def __str__(self):
        return f'🔔 {self.notification_type} - {self.lead.name} ({self.created_at.strftime("%d/%m")})'


class CompetitorAnalysis(models.Model):
    """
    Twin Finder - Competitor tracking for each diagnosis
    """
    diagnosis = models.ForeignKey(
        BusinessDiagnosis,
        on_delete=models.CASCADE,
        related_name='competitors_analyzed'
    )

    # ─── Competitor Information ──────────────────────────
    competitor_name = models.CharField(max_length=200)
    competitor_website = models.CharField(max_length=500, blank=True, null=True)
    competitor_ranking = models.IntegerField(default=0)  # Google ranking position
    competitor_score = models.IntegerField(default=0)  # 0-100 estimated

    # ─── Comparison Data ─────────────────────────────────
    comparison_data = models.JSONField(default=dict)
    """
    {
        'domain_authority': X,
        'backlinks': X,
        'traffic_estimate': X,
        'keyword_overlap': [...],
        'social_followers': {...},
        'google_rating': X.X,
        'review_count': X
    }
    """

    # ─── Gap Analysis ────────────────────────────────────
    gap_analysis = models.TextField()  # What we're better/worse at
    gap_score = models.IntegerField(default=0)  # How far ahead/behind

    # ─── Timestamps ──────────────────────────────────────
    analyzed_at = models.DateTimeField(auto_now_add=True)
    last_updated = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-gap_score']
        verbose_name = 'Competitor Analysis'
        verbose_name_plural = 'Competitor Analysis'

    def __str__(self):
        gap = f"+{self.gap_score}" if self.gap_score > 0 else f"{self.gap_score}"
        return f'{self.competitor_name} ({gap}) vs {self.diagnosis.business_name}'


class ReportSection(models.Model):
    """
    Structured report sections - allows customization per diagnosis
    """
    diagnosis = models.ForeignKey(
        BusinessDiagnosis,
        on_delete=models.CASCADE,
        related_name='report_sections'
    )

    # ─── Section Type ────────────────────────────────────
    section_type = models.CharField(
        max_length=50,
        choices=[
            ('executive_summary', 'Executive Summary'),
            ('score_breakdown', 'Score Breakdown'),
            ('critical_issues', 'Critical Issues 🔴'),
            ('warnings', 'Warnings 🟡'),
            ('strengths', 'Strengths 🟢'),
            ('opportunities', 'Opportunities'),
            ('growth_roadmap', 'Growth Roadmap'),
            ('prescription', 'Prescription (Services)'),
            ('roi_projection', 'ROI Projection'),
            ('action_plan', 'Next 7 Days Action Plan'),
        ]
    )

    # ─── Content ─────────────────────────────────────────
    title = models.CharField(max_length=200)
    content = models.TextField()
    
    # ─── Formatting ──────────────────────────────────────
    emoji = models.CharField(max_length=10, blank=True)
    display_order = models.IntegerField(default=0)
    is_critical = models.BooleanField(default=False)

    # ─── Data ────────────────────────────────────────────
    section_data = models.JSONField(default=dict)  # Flexible data for each section

    # ─── Status ──────────────────────────────────────────
    is_visible = models.BooleanField(default=True)
    is_customized = models.BooleanField(default=False)

    class Meta:
        ordering = ['display_order']
        verbose_name = 'Report Section'
        verbose_name_plural = 'Report Sections'

    def __str__(self):
        return f'{self.emoji} {self.title} ({self.diagnosis.business_name})'


class APICallLog(models.Model):
    """
    Track all API calls for debugging and quota management
    """
    diagnosis = models.ForeignKey(
        BusinessDiagnosis,
        on_delete=models.CASCADE,
        related_name='api_calls'
    )

    # ─── API Information ─────────────────────────────────
    api_name = models.CharField(max_length=100)  # PageSpeed, Google Places, etc.
    endpoint = models.CharField(max_length=500)
    method = models.CharField(max_length=10, default='GET')

    # ─── Response Details ────────────────────────────────
    status_code = models.IntegerField(default=0)
    response_time_ms = models.IntegerField(default=0)
    error_message = models.TextField(blank=True, null=True)
    
    # ─── Quota Information ───────────────────────────────
    api_quota_remaining = models.IntegerField(null=True, blank=True)
    api_quota_daily = models.IntegerField(null=True, blank=True)

    # ─── Timestamps ──────────────────────────────────────
    called_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-called_at']
        verbose_name = 'API Call Log'
        verbose_name_plural = 'API Call Logs'

    def __str__(self):
        status = "✅" if self.status_code == 200 else "❌"
        return f'{status} {self.api_name} ({self.status_code}) - {self.response_time_ms}ms'