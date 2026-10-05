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

    def get_keywords_list(self):
        """Return keywords as a list"""
        if self.keywords:
            return [k.strip().lower() for k in self.keywords.split(',') if k.strip()]
        return []


# ============================================================
# TABLE 4: DAILY ANALYTICS
# ============================================================

class DailyAnalytics(models.Model):
    date = models.DateField(unique=True)
    total_conversations = models.IntegerField(default=0)
    understood_count = models.IntegerField(default=0)
    not_understood_count = models.IntegerField(default=0)
    top_intent = models.CharField(max_length=100, blank=True, default='')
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
# BUSINESS DOCTOR FEATURE — NEW TABLES
# ============================================================

class BusinessDiagnosis(models.Model):
    GRADE_CHOICES = [
        ("A", "A-Excellent"),
        ("B", "B-Good"),
        ("C", "C-Average"),
        ("D", "D-Poor"),
        ("F", "F-Critical")
    ]
    business_name    = models.CharField(max_length=200, default='')
    business_type    = models.CharField(max_length=100, default='')
    website_url      = models.URLField(blank=True, null=True)
    city             = models.CharField(max_length=100, default='')
    revenue_range    = models.CharField(max_length=50, default='')
    competitors      = models.TextField(blank=True, default='')
    language         = models.CharField(max_length=5, default='en')
    overall_score    = models.IntegerField(default=0)
    grade            = models.CharField(max_length=12, choices=GRADE_CHOICES, default='F')
    api_data         = models.JSONField(default=dict, blank=True)
    generated_report = models.TextField(blank=True, default='')
    user_ip          = models.GenericIPAddressField(null=True, blank=True)
    created_at       = models.DateTimeField(default=timezone.now)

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
    ACTION_CHOICES = [("pdf", "PDF"), ("whatsapp", "WhatsApp"), ("email", "Email")]
    diagnosis      = models.OneToOneField(BusinessDiagnosis,
                         on_delete=models.CASCADE, related_name="lead")
    name           = models.CharField(max_length=200, default='')
    phone          = models.CharField(max_length=15, default='')
    email          = models.EmailField(blank=True, null=True)
    action_taken   = models.CharField(max_length=20, choices=ACTION_CHOICES, default='pdf')
    notified_owner = models.BooleanField(default=False)
    created_at     = models.DateTimeField(default=timezone.now)

    class Meta:
        ordering = ['-created_at']
        verbose_name = 'Business Lead'
        verbose_name_plural = 'Business Leads'

    def __str__(self):
        return f"🔥 {self.name} | {self.phone} | {self.diagnosis.business_name}"


class MonthlyReport(models.Model):
    lead        = models.ForeignKey(BusinessLead,
                      on_delete=models.CASCADE, related_name="monthly_reports")
    month       = models.CharField(max_length=20, default='')
    score       = models.IntegerField(default=0)
    prev_score  = models.IntegerField(default=0)
    report_text = models.TextField(default='')
    is_sent     = models.BooleanField(default=False)
    created_at  = models.DateTimeField(default=timezone.now)

    class Meta:
        unique_together = ["lead", "month"]
        ordering = ['-created_at']
        verbose_name = 'Monthly Report'
        verbose_name_plural = 'Monthly Reports'

    def __str__(self):
        return f'{self.lead.name} - {self.month} (Score: {self.score})'


class OwnerNotification(models.Model):
    lead         = models.ForeignKey(BusinessLead,
                       on_delete=models.CASCADE, related_name="notifications")
    message      = models.TextField(default='')
    whatsapp_url = models.URLField(blank=True, default='')
    email_sent   = models.BooleanField(default=False)
    sent_at      = models.DateTimeField(default=timezone.now)

    class Meta:
        ordering = ['-sent_at']
        verbose_name = 'Owner Notification'
        verbose_name_plural = 'Owner Notifications'

    def __str__(self):
        return f'🔔 {self.lead.name} ({self.sent_at.strftime("%d/%m")})'


class CompetitorAnalysis(models.Model):
    diagnosis          = models.ForeignKey(BusinessDiagnosis,
                             on_delete=models.CASCADE, related_name='competitors_analyzed')
    competitor_name    = models.CharField(max_length=200, default='')
    competitor_website = models.CharField(max_length=500, blank=True, null=True)
    competitor_ranking = models.IntegerField(default=0)
    competitor_score   = models.IntegerField(default=0)
    comparison_data    = models.JSONField(default=dict)
    gap_analysis       = models.TextField(default='')
    gap_score          = models.IntegerField(default=0)
    analyzed_at        = models.DateTimeField(auto_now_add=True)
    last_updated       = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-gap_score']
        verbose_name = 'Competitor Analysis'
        verbose_name_plural = 'Competitor Analysis'

    def __str__(self):
        gap = f"+{self.gap_score}" if self.gap_score > 0 else f"{self.gap_score}"
        return f'{self.competitor_name} ({gap}) vs {self.diagnosis.business_name}'


class ReportSection(models.Model):
    diagnosis = models.ForeignKey(BusinessDiagnosis,
                    on_delete=models.CASCADE, related_name='report_sections')
    section_type = models.CharField(
        max_length=50,
        default='executive_summary',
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
    title        = models.CharField(max_length=200, default='')
    content      = models.TextField(default='')
    emoji        = models.CharField(max_length=10, blank=True, default='')
    display_order = models.IntegerField(default=0)
    is_critical  = models.BooleanField(default=False)
    section_data = models.JSONField(default=dict)
    is_visible   = models.BooleanField(default=True)
    is_customized = models.BooleanField(default=False)

    class Meta:
        ordering = ['display_order']
        verbose_name = 'Report Section'
        verbose_name_plural = 'Report Sections'

    def __str__(self):
        return f'{self.emoji} {self.title} ({self.diagnosis.business_name})'


class APICallLog(models.Model):
    diagnosis         = models.ForeignKey(BusinessDiagnosis,
                            on_delete=models.CASCADE, related_name='api_calls')
    api_name          = models.CharField(max_length=100, default='')
    endpoint          = models.CharField(max_length=500, default='')
    method            = models.CharField(max_length=10, default='GET')
    status_code       = models.IntegerField(default=0)
    response_time_ms  = models.IntegerField(default=0)
    error_message     = models.TextField(blank=True, null=True)
    api_quota_remaining = models.IntegerField(null=True, blank=True)
    api_quota_daily   = models.IntegerField(null=True, blank=True)
    called_at         = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-called_at']
        verbose_name = 'API Call Log'
        verbose_name_plural = 'API Call Logs'

    def __str__(self):
        status = "✅" if self.status_code == 200 else "❌"
        return f'{status} {self.api_name} ({self.status_code}) - {self.response_time_ms}ms'