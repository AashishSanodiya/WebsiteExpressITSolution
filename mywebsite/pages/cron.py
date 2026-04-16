# pages/cron.py
# Monthly report generation aur sending ka cron job
 
from django.core.mail import send_mail
from django.conf import settings
from datetime import datetime
from .models import BusinessLead, MonthlyReport
 
 
def send_monthly_reports():
    """
    Yeh function har mahine automatically chalega.
    Saare leads ko updated monthly report bhejega.
    django-crontab ise schedule karta hai.
    """
    # Current month (format: 'YYYY-MM')
    current_month = datetime.now().strftime('%Y-%m')
    print(f'[CRON] Monthly reports starting for {current_month}')
 
    # Saare leads lo
    all_leads = BusinessLead.objects.all()
    sent_count = 0
    error_count = 0
 
    for lead in all_leads:
        try:
            # Check — is mahine ki report pehle se bheji gayi hai?
            already_sent = MonthlyReport.objects.filter(
                lead=lead,
                month=current_month,
                is_sent=True
            ).exists()
 
            if already_sent:
                print(f'[CRON] Skip {lead.name} — already sent this month')
                continue
 
            # Diagnosis se data lo
            diagnosis = lead.diagnosis
 
            # Simple follow-up message banao
            report_text = _generate_monthly_message(lead, diagnosis, current_month)
 
            # MonthlyReport record banao
            monthly_report = MonthlyReport.objects.create(
                lead=lead,
                month=current_month,
                score=diagnosis.overall_score,
                prev_score=diagnosis.overall_score,  # Pehle mahine mein same
                report_text=report_text,
                is_sent=False,
            )
 
            # Email bhejo (agar email hai)
            if lead.email:
                success = _send_email(lead, report_text)
                if success:
                    monthly_report.is_sent = True
                    monthly_report.save()
                    sent_count += 1
                    print(f'[CRON] Email sent to {lead.email}')
            else:
                # Email nahi hai — just save the report
                monthly_report.is_sent = True
                monthly_report.save()
                sent_count += 1
 
        except Exception as e:
            error_count += 1
            print(f'[CRON] Error for {lead.name}: {e}')
 
    print(f'[CRON] Done! Sent: {sent_count}, Errors: {error_count}')
 
 
def _generate_monthly_message(lead, diagnosis, month):
    """
    Monthly follow-up message banao.
    Simple aur engaging hona chahiye.
    """
    return f"""
Namaste {lead.name} ji!
 
WebsiteExpress IT Solution ki taraf se {month} ka business update.
 
Aapka Business: {diagnosis.business_name}
Aapka Score (Jab Check Kiya Tha): {diagnosis.overall_score}/100 — Grade {diagnosis.grade}
 
Kya aapka score badha hai is mahine?
Pata nahi to dobara FREE check karein:
https://websiteexpress.in/business-doctor/
 
Hum aapki madad karne ke liye hamesha available hain.
 
Contact: +91-7000748316
Website: websiteexpress.in
 
WebsiteExpress IT Solution
Indore, MP, India
"""
 
 
def _send_email(lead, message):
    """
    Lead ko email bhejo.
    Return: True if success, False if failed
    """
    try:
        send_mail(
            subject=f'[WebsiteExpress] Aapka Monthly Business Update — {lead.diagnosis.business_name}',
            message=message,
            from_email=settings.DEFAULT_FROM_EMAIL,
            recipient_list=[lead.email],
            fail_silently=False,
        )
        return True
    except Exception as e:
        print(f'[CRON] Email failed for {lead.email}: {e}')
        return False
