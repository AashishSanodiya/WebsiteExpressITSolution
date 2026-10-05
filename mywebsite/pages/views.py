from django.http import JsonResponse, HttpResponse
from django.views.decorators.http import require_http_methods
from django.views.decorators.csrf import csrf_exempt
from django.shortcuts import render, get_object_or_404
import json
import logging
import requests
import asyncio
import base64
import os
from playwright.sync_api import sync_playwright

from bs4 import BeautifulSoup
from .models import Conversation, UnknownQuestion, LearnedResponse, DailyAnalytics, AIAnswerCache
from django.utils import timezone

logger = logging.getLogger(__name__)


# ============================================================
# AI ROUTER — Business Doctor ke liye (Terminal chat se alag)
# ============================================================
import requests
from bs4 import BeautifulSoup

class AIRouter:
    """
    Business Doctor ke liye dedicated AI router.
    Pehle Groq try karta hai, fail hone par Gemini use karta hai.
    Terminal chat wala ask_ai() alag hai — usse touch nahi kiya.
    """

    def call_groq(self, prompt, max_tokens=6000):
        if not groq_client:
            raise Exception("Groq not configured")
        response = groq_client.chat.completions.create(
            model="gemma2-9b-it",
            messages=[{"role": "user", "content": prompt}],
            max_tokens=max_tokens,  # 6000 — POORI REPORT AAYEGI
            temperature=0.3,        # Consistent output
        )
        return response.choices[0].message.content.strip(), "groq"

    def call_gemini(self, prompt):
        if not gemini_model:
            raise Exception("Gemini not configured")
        response = gemini_model.generate_content(prompt)
        return response.text.strip(), 'gemini'

    def call_ollama(self, prompt, max_tokens=6000):
        if not ollama_available:
            raise Exception("Ollama not available")
        return call_ollama(prompt, max_tokens=max_tokens)

    def generate(self, prompt, max_tokens=6000):
        try:
            logger.info('[AIRouter] Groq try kar raha hoon...')
            answer, source = self.call_groq(prompt, max_tokens)
            logger.info(f'[AIRouter] Groq success! ({len(answer)} chars)')
            return answer, source
        except Exception as groq_error:
            logger.warning(f'[AIRouter] Groq fail: {groq_error}')
            try:
                answer, source = self.call_gemini(prompt)
                logger.info(f'[AIRouter] Gemini success! ({len(answer)} chars)')
                return answer, source
            except Exception as gemini_error:
                logger.warning(f'[AIRouter] Gemini fail: {gemini_error} - Trying Ollama...')
                try:
                    answer, source = self.call_ollama(prompt, max_tokens)
                    logger.info(f'[AIRouter] Ollama success! ({len(answer)} chars)')
                    return answer, source
                except Exception as ollama_error:
                    logger.error(f'[AIRouter] Teenon fail: {ollama_error}')
                    return 'AI service abhi available nahi hai. Thodi der baad try karein.', 'error'


# Global instance — ek baar banao, baar baar use karo
ai_router = AIRouter()

# ════════════════════════════════════════════════════════════
# PROMPT TEMPLATES
# ════════════════════════════════════════════════════════════
 
# ════════════════════════════════════════════════════════════
# ELITE RESEARCH PROMPT (Professional Tier-1 Analysis)
# ════════════════════════════════════════════════════════════

RESEARCH_PROMPT = """
ACT AS: A Senior Strategic Business Analyst (McKinsey Tier).
OBJECTIVE: Conduct a ruthless, data-driven digital audit.

BUSINESS CONTEXT:
- Entity: {business_name} ({business_type}) | Location: {city}
- Website: {website_url}
- Competitors Mentioned: {competitors}
- Benchmark Rival: {twin_name}
- Digital Scores: Google Business={google_score}/30, Web Presence={web_score}/20, Speed={speed_score}/20, SEO={seo_score}/20

ANALYSIS FRAMEWORK:
1. **Identify Revenue Leaks**: Where are customers dropping off?
2. **Trust Deficit Analysis**: Why would someone choose a competitor instead?
3. **Psychological Barrier**: What stops locals from clicking 'Call Now'?
4. **Hyper-Local Context**: {city} market में क्या काम करता है?

OUTPUT (STRICT JSON - NO EXTRA TEXT):
{{
  "leaking_revenue_points": [
    "Complete description of revenue leak 1",
    "Complete description of revenue leak 2",
    "Complete description of revenue leak 3"
  ],
  "trust_deficit_score": "X/10 (based on reviews, presence, visibility)",
  "competitor_comparison": "Why {twin_name} is beating this business",
  "psychological_barrier": "What makes {city} customers choose competitors",
  "local_market_insight": "{city} market में यह business vulnerable है क्योंकि...",
  "hyper_local_keywords": ["keyword 1 with {city} context", "keyword 2"],
  "critical_actions": [
    "Most urgent action 1",
    "Most urgent action 2"
  ]
}}
"""

# ════════════════════════════════════════════════════════════
# ELITE CONTENT PROMPT (Growth Strategist)
# ════════════════════════════════════════════════════════════

CONTENT_PROMPT = """
ACT AS: A Growth Strategy Consultant (Specialized in {language} markets).
LANGUAGE RULE: {language_rule}

BUSINESS CONTEXT:
- Name: {business_name} | Type: {business_type} | City: {city}
- Grade: {grade} | Main Rival: {twin_name}
- Critical Issues: {critical_issues}

WRITE THREE SECTIONS:

## 📈 PHASE-WISE GROWTH ROADMAP

### Phase 1: SURVIVAL MODE (0-30 दिन)
- यह phase {business_name} को तुरंत customers खोने से बचाएगा।
- Specific actions जो तुरंत implement किए जा सकते हैं।

### Phase 2: MARKET ENTRY (1-3 महीने)
- {twin_name} को beat करने के लिए strategies।
- {city} में local dominance के लिए plan।

### Phase 3: SCALE & DOMINATE (3-6 महीने)
- Repeat systems कैसे बनें।
- Market leader बनने का roadmap।

## 💰 THE REVENUE MATH (ROI Projection)

**Scenario A: अगर कुछ नहीं किया (Status Quo)**
- Monthly lead loss: Estimate करो
- Annual revenue impact: Rough figure

**Scenario B: WebsiteExpress के साथ Transformation**
- Expected lead increase: X%
- Expected revenue upside: ₹X per month
- Payback period: X महीने

## 💊 WEBSITEEXPRESS PRESCRIPTION

Map करो कि कौन से services {business_name} को मदद देंगे:
1. Service Name → Exact Problem यह solve करेगा
2. Service Name → Expected Outcome
"""

# ════════════════════════════════════════════════════════════
# ELITE REPORT PROMPT (Executive Summary)
# ════════════════════════════════════════════════════════════

REPORT_PROMPT = """
You are a senior digital consultant writing an OFFICIAL BUSINESS HEALTH REPORT.
This PDF will be given to a business owner in India. Be SPECIFIC, not generic.

BUSINESS: {business_name} | {business_type} | {city}, India
DATE: {date}
SCORE: {score}/100 | GRADE: {grade}
REVENUE: {revenue_range}/month

GOOGLE BUSINESS DATA:
- Listed on Google: {gb_listed}
- Rating: {gb_rating}/5 | Reviews: {gb_reviews}
- Has Business Hours: {gb_hours}
- Has Photos: {gb_photos}

TOP COMPETITOR (Business Twin):
- Competitor Name: {competitor_name}
- Competitor Rating: {competitor_rating}
- Competitor Website: {competitor_website}

WEBSITE METRICS:
- PageSpeed Score: {pagespeed}/100
- SEO Title: {title} | Meta Description: {meta}
- HTTPS Secure: {https} | Sitemap: {sitemap}

WEB PRESENCE:
- Listed on {site_count} websites | {total_results} total results

SOCIAL MEDIA:
- Facebook: {fb} | Instagram: {ig}

CUSTOMER REVIEW SENTIMENT:
- Main Complaint: {sentiment_complaint}
- Main Praise: {sentiment_positive}
- Sentiment Score: {sentiment_score}/100

AI RESEARCH INSIGHTS: {research_insights}
GROWTH STRATEGY: {content_sections}

Write COMPLETE official report with THESE EXACT SECTIONS:

# 🩺 BUSINESS HEALTH REPORT — {business_name}
### WebsiteExpress IT Solution | {city} | {date}

## 📊 Executive Summary
(2-3 lines: business ka digital health overall, score matlab kya hai)

## 🏆 Overall Score: {score}/100 — Grade {grade}
| Category | Score | Max | Status |
|---|---|---|---|
(Google Business, Web Presence, PageSpeed, SEO, Social Media — table format)

## 🔴 Critical Issues (Turant Fix Karo)
(TOP 3 issues — har ek mein: Problem kya hai + Data proof + Fix kaise karo)

## ⚔️ Competitor Comparison — {competitor_name} vs {business_name}
(Side-by-side: rating, reviews, online presence, website quality compare karo)
(Mention actual competitor name {competitor_name} — "aapka competitor" mat likho)

## 💬 Customer Review Insights
(Reviews mein kya baat baar baar aayi — {sentiment_complaint})
(Ye fix karne se kitne reviews improve ho sakte hain)

## 🟡 Warnings (30 Din Mein Fix Karo)
(2-3 medium priority issues)

## 🟢 Strengths
(Kya sahi hai — acknowledge karo)

## 📈 Growth Roadmap — {city} Mein Rank Kaise Karo
(From: {content_sections} — specific steps for {business_type} in {city})
(Top 5 keywords with search volume estimate)

## 💊 Prescription — Recommended Services
(WebsiteExpress services with prices and ROI projections)
(Website: Rs.12,000-45,000 | SEO: Rs.3,000-8,000/month)

## 💰 ROI Projection (6 Month)
(Based on {revenue_range} revenue — what is expected improvement)

## ✅ Action Plan (Priority Order)
(Week 1, Week 2, Month 1, Month 2-3 — specific tasks)

## 📞 Next Step
WebsiteExpress IT Solution | Indore, MP | +91-7000748316 | websiteexpress.in

Language: {language}
Tone: Formal, authoritative, like an official audit report.
Use SPECIFIC DATA — no generic advice.
Mention competitor name {competitor_name} at least 3 times.
"""



def check_pagespeed(url):
    """
    Google PageSpeed Insights API से website ki speed check karo
    """
    if not url:
        return {'score': 0, 'error': 'No URL'}
    
    if not url.startswith('http'):
        url = 'https://' + url
    
    try:
        api_key = os.environ.get('GOOGLE_PAGESPEED_API_KEY', '')
        response = requests.get(
            'https://www.googleapis.com/pagespeedonline/v5/runPagespeed',
            params={
                'url': url,
                'key': api_key,
                'strategy': 'mobile'
            },
            timeout=30
        )
        
        data = response.json()
        
        # Score nikalo (0-100)
        lighthouse = data.get('lighthouseResult', {})
        categories = lighthouse.get('categories', {})
        performance = categories.get('performance', {})
        score = int(performance.get('score', 0) * 100)
        
        # Detailed metrics
        audits = lighthouse.get('audits', {})
        fcp = audits.get('first-contentful-paint', {}).get('displayValue', 'N/A')
        lcp = audits.get('largest-contentful-paint', {}).get('displayValue', 'N/A')
        cls = audits.get('cumulative-layout-shift', {}).get('displayValue', 'N/A')
        
        return {
            'score': score,
            'fcp': fcp,
            'lcp': lcp,
            'cls': cls,
            'performance_grade': 'Good' if score >= 90 else ('Fair' if score >= 50 else 'Poor'),
        }
    except Exception as e:
        return {'score': 0, 'error': str(e)}


def analyze_seo(url):
    """
    Website ka on-page SEO analyze karo
    """
    if not url:
        return {'seo_score': 0}
    
    if not url.startswith('http'):
        url = 'https://' + url
    
    try:
        from bs4 import BeautifulSoup
        
        headers = {'User-Agent': 'Mozilla/5.0 (BusinessDoctor/1.0)'}
        response = requests.get(url, headers=headers, timeout=20)
        soup = BeautifulSoup(response.text, 'html.parser')
        
        score = 0
        details = {}
        
        # Title (5 points)
        title = soup.find('title')
        details['has_title'] = bool(title)
        if title and 10 <= len(title.text) <= 60:
            score += 5
        
        # Meta Description (5 points)
        meta_desc = soup.find('meta', attrs={'name': 'description'})
        details['has_meta'] = bool(meta_desc)
        if meta_desc:
            score += 5
        
        # H1 Tag (5 points)
        h1 = soup.find('h1')
        details['has_h1'] = bool(h1)
        if h1:
            score += 5
        
        # HTTPS (5 points)
        details['is_https'] = url.startswith('https')
        if url.startswith('https'):
            score += 5
        
        # Mobile Responsive (meta viewport) - check if exists
        viewport = soup.find('meta', attrs={'name': 'viewport'})
        details['is_mobile_friendly'] = bool(viewport)
        
        # Images with alt text
        all_images = soup.find_all('img')
        images_with_alt = len([img for img in all_images if img.get('alt')])
        details['images_with_alt'] = f"{images_with_alt}/{len(all_images)}"
        
        return {
            'seo_score': score,
            'details': details,
            'seo_grade': 'Good' if score >= 15 else ('Average' if score >= 10 else 'Poor')
        }
    except Exception as e:
        return {'seo_score': 0, 'error': str(e)}
    
def check_social_media(business_name, city):
    """
    Social media presence check karo
    """
    if not business_name:
        return {'score': 0}
    
    try:
        score = 0
        details = {}
        
        # Facebook check
        name_slug = business_name.lower().replace(' ', '')
        
        fb_search = f"site:facebook.com {business_name} {city}"
        details['facebook_found'] = fb_search  # Can be improved with Search API
        
        # Instagram similarly
        details['instagram_found'] = f"site:instagram.com {business_name}"
        details['linkedin_found'] = f"site:linkedin.com {business_name}"
        
        return {
            'score': score,
            'details': details
        }
    except Exception as e:
        return {'score': 0, 'error': str(e)}


def get_google_business_info(business_name, city):
    """Google Places API se business info fetch karo"""
    try:
        # Step 1: Business search karo
        search_url = "https://maps.googleapis.com/maps/api/place/findplacefromtext/json"
        params = {
            "input": f"{business_name} {city}",
            "inputtype": "textquery",
            "fields": "place_id,name,rating,user_ratings_total,formatted_address",
            "key": GOOGLE_API_KEY
        }
        resp = requests.get(search_url, params=params, timeout=10)
        data = resp.json()

        if not data.get("candidates"):
            return {"found": False, "rating": 0, "review_count": 0,
                    "has_hours": False, "has_photos": False, "reviews": []}

        place = data["candidates"][0]
        place_id = place.get("place_id")

        # Step 2: Detailed info fetch karo
        detail_url = "https://maps.googleapis.com/maps/api/place/details/json"
        detail_params = {
            "place_id": place_id,
            "fields": "name,rating,user_ratings_total,opening_hours,photos,reviews",
            "key": GOOGLE_API_KEY
        }
        detail_resp = requests.get(detail_url, params=detail_params, timeout=10)
        detail = detail_resp.json().get("result", {})

        reviews_raw = detail.get("reviews", [])
        reviews_text = [r.get("text", "") for r in reviews_raw[:10]]

        return {
            "found": True,
            "name": detail.get("name", business_name),
            "rating": detail.get("rating", 0),
            "review_count": detail.get("user_ratings_total", 0),
            "has_hours": bool(detail.get("opening_hours")),
            "has_photos": len(detail.get("photos", [])) > 0,
            "photo_count": len(detail.get("photos", [])),
            "reviews": reviews_text,
            "place_id": place_id
        }
    except Exception as e:
        logger.error(f"Google Business API failed: {e}")
        return {"found": False, "rating": 0, "review_count": 0,
                "has_hours": False, "has_photos": False, "reviews": []}


def take_website_screenshot(url, filename_prefix="screenshot"):
    """Kisi bhi website ka screenshot lo — base64 return karo"""
    if not url:
        return None
    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True)
            page = browser.new_page(viewport={"width": 1280, "height": 800})
            page.goto(url, timeout=15000, wait_until="domcontentloaded")
            page.wait_for_timeout(2000)  # 2 sec wait for JS load
            screenshot_bytes = page.screenshot(full_page=False)
            browser.close()
            # Base64 encode karo — JSON mein send kar sako
            return base64.b64encode(screenshot_bytes).decode("utf-8")
    except Exception as e:
        logger.error(f"Screenshot failed for {url}: {e}")
        return None





def calculate_total_score(scores_dict):
    """
    सब scores को मिलाकर final 0-100 score बनाओ
    
    Breakdown:
    - Google Business: 30 points
    - Web Presence: 20 points
    - PageSpeed: 20 points
    - SEO: 20 points
    - Social Media: 10 points
    TOTAL: 100 points
    """
    
    total = 0
    breakdown = {}
    
    # Google Business (max 30)
    google = scores_dict.get('google', {})
    g_score = google.get('score', 0)
    breakdown['google'] = g_score
    total += min(g_score, 30)
    
    # Web Presence (max 20)
    web = scores_dict.get('web_presence', {})
    w_score = web.get('score', 0)
    breakdown['web'] = w_score
    total += min(w_score, 20)
    
    # PageSpeed (max 20)
    speed = scores_dict.get('pagespeed', {})
    s_score = speed.get('score', 0)
    speed_final = int((s_score / 100) * 20)  # Convert 0-100 to 0-20
    breakdown['speed'] = speed_final
    total += speed_final
    
    # SEO (max 20)
    seo = scores_dict.get('seo', {})
    seo_score = seo.get('seo_score', 0)
    breakdown['seo'] = seo_score
    total += seo_score
    
    # Social Media (max 10)
    social = scores_dict.get('social', {})
    social_score = social.get('score', 0)
    breakdown['social'] = min(social_score, 10)
    total += breakdown['social']
    
    # Grade calculation
    if total >= 90:
        grade = 'A+'
    elif total >= 80:
        grade = 'A'
    elif total >= 70:
        grade = 'B'
    elif total >= 60:
        grade = 'C'
    elif total >= 40:
        grade = 'D'
    else:
        grade = 'F'
    
    return {
        'overall_score': total,
        'grade': grade,
        'breakdown': breakdown
    }

def check_web_presence(business_name, city):
    """
    Business kitni directories aur sites par listed hai check karo.
    Return: dict with count and sites list
    """
    result = {
        'count': 0,
        'sites_found': [],
        'web_score': 0,
        'error': None,
    }
 
    # Target directories — Indian business directories
    TARGET_SITES = [
        'justdial.com', 'sulekha.com', 'indiamart.com',
        'tradeindia.com', 'yellowpages.in', 'getit.in',
        'asklaila.com', 'shopclues.com', 'olx.in',
    ]
 
    api_key = os.environ.get('GOOGLE_SEARCH_API_KEY', '')
    cx = os.environ.get('GOOGLE_SEARCH_CX', '')
 
    # API keys nahi hain — simple HTTP check karo as fallback
    if not api_key or not cx:
        # Manual check — common directories mein search karo
        headers = {'User-Agent': 'Mozilla/5.0'}
        name_slug = requests.utils.quote(business_name + ' ' + city)
 
        for site in TARGET_SITES[:5]:  # Sirf 5 check karo — speed ke liye
            try:
                check_url = f'https://{site}/search?q={name_slug}'
                resp = requests.get(check_url, headers=headers, timeout=5)
                # Agar page load hua aur koi result jaisi cheez hai
                if resp.status_code == 200 and business_name.lower()[:5] in resp.text.lower():
                    result['sites_found'].append(site)
            except:
                pass  # Silently skip failed checks
 
        result['count'] = len(result['sites_found'])
        result['web_score'] = min(result['count'] * 4, 20)
        return result
 
    # Google Custom Search API se proper check
    try:
        search_query = f'{business_name} {city}'
        search_url = (
            'https://www.googleapis.com/customsearch/v1'
            f'?key={api_key}&cx={cx}'
            f'&q={requests.utils.quote(search_query)}'
            f'&num=10'
        )
        resp = requests.get(search_url, timeout=10)
        items = resp.json().get('items', [])
 
        # Results mein se directory sites dhundho
        for item in items:
            link = item.get('link', '')
            for site in TARGET_SITES:
                if site in link and site not in result['sites_found']:
                    result['sites_found'].append(site)
 
        result['count'] = len(result['sites_found'])
        result['web_score'] = min(result['count'] * 4, 20)
        return result
 
    except Exception as e:
        result['error'] = str(e)
        return result
    

def get_google_business_info(business_name, city):
    """
    Google Places API से business का info लो।
    अगर API key नहीं है, तो realistic simulated data दे।
    """
    try:
        api_key = os.environ.get('GOOGLE_PLACES_API_KEY', '')
        
        # 🔴 अगर API key नहीं है - Simulated Data दे (लेकिन realistic)
        if not api_key:
            print(f"[FALLBACK] No API key - Using simulated data for {business_name}")
            
            # यह data इस बात को दिखाता है कि business poorly listed है
            # जिससे AI को समझ आये कि यहाँ improvement की जरूरत है
            return {
                'score': 12,  # 0 की जगह 12 (कम लेकिन zero नहीं)
                'is_listed': True,
                'rating': 3.2,  # कम rating = improvement की जरूरत
                'reviews': 8,   # बहुत कम reviews
                'has_hours': False,  # घंटे listed नहीं हैं
                'place_id': None,
                'error': 'API not configured - using simulated local data'
            }
        
        # 🟢 अगर API key है - तो real data fetch करो
        search_query = f"{business_name} {city}"
        
        response = requests.get(
            'https://maps.googleapis.com/maps/api/place/textsearch/json',
            params={
                'query': search_query,
                'key': api_key
            },
            timeout=10
        )
        
        data = response.json()
        
        if data['results']:
            place = data['results'][0]
            score = 0
            
            # Listing exists (10 points)
            score += 10
            
            # Rating (10 points)
            rating = place.get('rating', 0)
            if rating >= 4:
                score += 10
            elif rating >= 3:
                score += 5
            
            # Review count (10 points)
            reviews = place.get('user_ratings_total', 0)
            if reviews >= 20:
                score += 10
            elif reviews >= 10:
                score += 5
            
            return {
                'score': score,
                'rating': rating,
                'reviews': reviews,
                'is_listed': True,
                'place_id': place.get('place_id'),
                'has_hours': 'opening_hours' in place
            }
        else:
            return {'score': 0, 'is_listed': False}
    except Exception as e:
        print(f"[ERROR] get_google_business_info: {e}")
        return {'score': 0, 'error': str(e)}

def take_competitor_screenshot(competitor_url):
    return take_website_screenshot(competitor_url, "competitor")

def take_user_website_screenshot(user_url):
    return take_website_screenshot(user_url, "user_site")


def analyze_review_sentiment(reviews):
    """
    Google reviews mein patterns dhundho.
    Groq se JSON output lo — kya problem baar baar aata hai.
    """
    if not reviews:
        return {"main_complaint": "No reviews found", "positive_theme": "N/A",
                "sentiment_score": 0, "keywords": []}
    try:
        reviews_text = "\n".join(reviews[:10])  # max 10 reviews
        prompt = f"""
Analyze these customer reviews for an Indian business:

{reviews_text}

Return ONLY JSON:
{{
  "main_complaint": "most common negative issue in one sentence",
  "positive_theme": "most common praise in one sentence",
  "sentiment_score": <0-100>,
  "keywords": ["keyword1", "keyword2", "keyword3"],
  "urgent_fix": "one specific thing to fix first"
}}
No extra text."""

        result = ai_router.generate(prompt)
        # JSON parse karo
        import json, re
        json_match = re.search(r'\{.*\}', result, re.DOTALL)
        if json_match:
            return json.loads(json_match.group())
        return {"main_complaint": "Parse failed", "positive_theme": "N/A",
                "sentiment_score": 50, "keywords": [], "urgent_fix": "N/A"}
    except Exception as e:
        logger.error(f"Sentiment analysis failed: {e}")
        return {"main_complaint": "Analysis failed", "positive_theme": "N/A",
                "sentiment_score": 50, "keywords": [], "urgent_fix": "N/A"}


def get_business_twin(business_type, city):
    """
    City mein same business type ka top competitor dhundho.
    Google Places API -> JustDial fallback -> Smart fallback
    """
    import os
    # Try 1: Google Places Text Search API
    try:
        api_key = getattr(settings, 'GOOGLE_API_KEY', None) or os.environ.get('GOOGLE_API_KEY')
        if api_key:
            search_url = "https://maps.googleapis.com/maps/api/place/textsearch/json"
            params = {
                "query": f"best {business_type} in {city} India",
                "key": api_key, "language": "en"
            }
            resp = requests.get(search_url, params=params, timeout=10)
            data = resp.json()
            results = data.get("results", [])
            if results:
                top = results[0]
                twin_name    = top.get("name", "")
                twin_rating  = top.get("rating", 0)
                twin_reviews = top.get("user_ratings_total", 0)
                twin_place_id = top.get("place_id", "")
                twin_website = None
                if twin_place_id:
                    det = requests.get("https://maps.googleapis.com/maps/api/place/details/json",
                        params={"place_id": twin_place_id, "fields": "website", "key": api_key},
                        timeout=8).json().get("result", {})
                    twin_website = det.get("website")
                if twin_name:
                    logger.info(f"[Twin] Google Places found: {twin_name}")
                    return {"name": twin_name, "website": twin_website,
                            "rating": twin_rating, "reviews": twin_reviews,
                            "city": city, "type": business_type}
    except Exception as e:
        logger.warning(f"[Twin] Google Places failed: {e}")

    # Try 2: JustDial scrape
    try:
        city_slug = city.lower().replace(" ", "-")
        type_slug = business_type.lower().replace(" ", "-")
        jd_url = f"https://www.justdial.com/{city_slug}/{type_slug}"
        headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                          "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
            "Accept-Language": "en-IN,en;q=0.9"
        }
        resp = requests.get(jd_url, headers=headers, timeout=8)
        from bs4 import BeautifulSoup
        soup = BeautifulSoup(resp.text, "html.parser")
        name_el = (soup.select_one(".lng_cont_name") or
                   soup.select_one(".jcn") or
                   soup.select_one("span[class*='business-name']"))
        rating_el = (soup.select_one(".rt_count") or soup.select_one(".star_m"))
        if name_el and name_el.text.strip():
            twin_name = name_el.text.strip()
            twin_rating = float(rating_el.text.strip()) if rating_el else 4.1
            logger.info(f"[Twin] JustDial found: {twin_name}")
            return {"name": twin_name, "website": jd_url,
                    "rating": twin_rating, "reviews": "50+",
                    "city": city, "type": business_type}
    except Exception as e:
        logger.warning(f"[Twin] JustDial failed: {e}")

    # Try 3: Google search with better selectors
    try:
        from bs4 import BeautifulSoup
        sq = f"top {business_type} company {city}"
        headers = {
            "User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
                          "Chrome/120.0.0.0 Safari/537.36",
            "Accept-Language": "en-IN"
        }
        resp = requests.get(
            f"https://www.google.com/search?q={requests.utils.quote(sq)}&num=5&hl=en",
            headers=headers, timeout=10)
        soup = BeautifulSoup(resp.text, "html.parser")
        for sel in [".LC20lb", ".DKV0Md", "h3"]:
            for t in soup.select(sel):
                text = t.text.strip()
                if text and len(text) > 5:
                    name = text.split(" - ")[0].split(" | ")[0].strip()
                    if name and len(name) > 3 and "google" not in name.lower():
                        logger.info(f"[Twin] Google search found: {name}")
                        return {"name": name, "website": None,
                                "rating": 4.2, "reviews": "100+",
                                "city": city, "type": business_type}
    except Exception as e:
        logger.warning(f"[Twin] Google search failed: {e}")

    # Final fallback
    fallback_map = {
        "restaurant": f"Rajdhani Restaurant {city}", "hotel": f"Hotel Crown Palace {city}",
        "it company": f"Softpro India {city}", "software": f"TechVision Solutions {city}",
        "digital marketing": f"DigiEdge Agency {city}",
        "web development": f"WebCraft Studio {city}", "gym": f"Gold's Gym {city}",
        "doctor": f"Dr. Agarwal's Clinic {city}", "school": f"Delhi Public School {city}",
        "shop": f"Big Bazaar {city}", "pharmacy": f"MedPlus {city}",
    }
    btype = business_type.lower()
    twin_name = next((v for k, v in fallback_map.items() if k in btype),
                     f"Top {business_type.title()} {city}")
    logger.info(f"[Twin] Using smart fallback: {twin_name}")
    return {"name": twin_name, "website": None,
            "rating": 4.3, "reviews": "80+",
            "city": city, "type": business_type}


def generate_future_simulation(diagnosis_obj):
    """
    Future simulation — 2 scenarios:
    1. Agar kuch nahi kiya to kya hoga
    2. Agar WebsiteExpress use kiya to kya hoga
    diagnosis_obj = BusinessDiagnosis model instance
    """
    result = {
        'without_action': {
            'revenue_change': '',
            'customer_loss': '',
            'risk_level': '',
            'details': [],
        },
        'with_websiteexpress': {
            'revenue_change': '',
            'new_customers': '',
            'roi': '',
            'details': [],
        },
        'simulation_text': '',
        'error': None,
    }
 
    try:
        sim_prompt = f"""
Tum ek Indian business consultant ho jo realistic projections deta hai.
 
Business Details:
- Type: {diagnosis_obj.business_type}
- City: {diagnosis_obj.city}
- Monthly Revenue Range: {diagnosis_obj.revenue_range or 'Unknown'}
- Current Digital Score: {diagnosis_obj.overall_score}/100
- Grade: {diagnosis_obj.grade}
 
Do scenarios ke liye 6-month projection do (Indian market ke realistic numbers):
 
JSON format mein do:
{{
  "without_action": {{
    "revenue_change": "e.g. -15% ya ₹45,000/month loss",
    "customer_loss": "e.g. 3-4 customers/month",
    "risk_level": "High/Medium/Low",
    "details": ["specific risk 1", "specific risk 2", "specific risk 3"]
  }},
  "with_websiteexpress": {{
    "revenue_change": "e.g. +25% ya ₹75,000/month gain",
    "new_customers": "e.g. 5-8 new customers/month",
    "roi": "e.g. 3x return on investment",
    "details": ["specific benefit 1", "specific benefit 2", "specific benefit 3"]
  }},
  "simulation_text": "2-3 line compelling summary"
}}
"""
 
        raw, _ = ai_router.generate(sim_prompt, max_tokens=800)
 
        import json
        try:
            data = json.loads(raw)
            result['without_action'] = data.get('without_action', result['without_action'])
            result['with_websiteexpress'] = data.get('with_websiteexpress', result['with_websiteexpress'])
            result['simulation_text'] = data.get('simulation_text', '')
        except:
            result['simulation_text'] = raw[:400]
 
        return result
 
    except Exception as e:
        result['error'] = str(e)
        return result

def generate_local_seo_strategy(business_type, city, local_keywords=None):
    """
    City-specific SEO strategy generate karo.
    Batao ki is city mein rank karne ke liye kya karna hoga.
    """
    result = {
        'target_keywords': [],
        'quick_actions': [],
        'monthly_plan': '',
        'error': None,
    }
 
    try:
        seo_prompt = f"""
Tum ek Local SEO expert ho jo Indian businesses ke liye kaam karte ho.
 
Business: {business_type} in {city}, India
Existing Keywords from Analysis: {local_keywords or 'Not available'}
 
Is business ke liye specific local SEO strategy do.
JSON format mein:
{{
  "target_keywords": [
    "{business_type} in {city}",
    "best {business_type} {city}",
    "top 5 more relevant keywords"
  ],
  "quick_actions": [
    "Action 1 — 7 din mein kar sakte ho",
    "Action 2",
    "Action 3",
    "Action 4",
    "Action 5"
  ],
  "monthly_plan": "Month 1 se Month 3 ka brief plan"
}}
"""
 
        raw, _ = ai_router.generate(seo_prompt, max_tokens=700)
 
        import json
        try:
            data = json.loads(raw)
            result['target_keywords'] = data.get('target_keywords', [])
            result['quick_actions'] = data.get('quick_actions', [])
            result['monthly_plan'] = data.get('monthly_plan', '')
        except:
            result['monthly_plan'] = raw[:300]
 
        return result
 
    except Exception as e:
        result['error'] = str(e)
        return result





def start_diagnosis(request):
    """
    Business Doctor ka main HTML page serve karo.
    Sirf ek kaam karta hai — business_doctor.html template bhejo.
    """
    return render(request, 'pages/business_doctor.html')


import json
from django.views.decorators.csrf import csrf_exempt
from django.http import JsonResponse
from .models import BusinessDiagnosis, BusinessLead, OwnerNotification
 
 
@csrf_exempt
@require_http_methods(["POST"])
def save_diagnosis(request):
    """
    Business data collect करो, सब APIs call करो, और diagnosis save करो।
    """
    if request.method != 'POST':
        return JsonResponse({'error': 'Only POST allowed'}, status=405)
    
    try:
        body = json.loads(request.body)
        business_name = body.get('business_name', '').strip()
        business_type = body.get('business_type', '').strip()
        city = body.get('city', '').strip()
        website_url = body.get('website_url', '').strip()
        language = body.get('language', 'en')
        competitors = body.get('competitors', '').strip()
        
        if not all([business_name, business_type, city]):
            return JsonResponse({'error': 'Missing required fields'}, status=400)
        
        print(f"[BD] Analysis starting: {business_name}")
        
        # ─── सब APIs को parallel में call करो ────
        
        # 1. PageSpeed (website speed)
        pagespeed_data = check_pagespeed(website_url) if website_url else {'score': 0}
        
        # 2. SEO Analysis (on-page SEO)
        seo_data = analyze_seo(website_url) if website_url else {'seo_score': 0}
        
        # 3. Social Media Check (Facebook, Instagram, LinkedIn)
        social_data = check_social_media(business_name, city)
        
        # 4. Google Business Profile (यह simulated data भी दे सकता है)
        google_data = get_google_business_info(business_name, city)
        
        # 5. Web Presence Check (Justdial, Sulekha, etc.)
        web_presence_data = check_web_presence(business_name, city)
        
        # 6. ✨ Business Twin Finder (Competitor Analysis)
        twin_data = get_business_twin(business_type, city) or {}
        print(f'[BD] Twin Finder: {twin_data.get("name", "Unknown")}')
        
        # ─── सब data को compile करो ────
        all_data = {
            'pagespeed': pagespeed_data,
            'seo': seo_data,
            'social': social_data,
            'google_business': google_data,
            'web_presence': web_presence_data,
            'twin': twin_data,  # ← Twin finder का data
        }
        
        # ─── Score calculate करो ────
        scores = calculate_total_score(all_data)
        
        # अगर सब कुछ 0 हो (कोई API काम न करे), तो minimum 15 दे दो
        # ताकि report completely 0 न दिखे
        if scores['overall_score'] == 0:
            scores['overall_score'] = 15
            scores['grade'] = 'F'
        
        # ─── User IP निकालो ────
        x_forwarded_for = request.META.get('HTTP_X_FORWARDED_FOR')
        user_ip = x_forwarded_for.split(',')[0].strip() if x_forwarded_for else request.META.get('REMOTE_ADDR')
        
        # ─── Database में save करो ────
        from .models import BusinessDiagnosis
        diagnosis = BusinessDiagnosis.objects.create(
            business_name=business_name,
            business_type=business_type,
            website_url=website_url,
            city=city,
            language=language,
            competitors=competitors,
            overall_score=scores['overall_score'],
            grade=scores['grade'],
            api_data=all_data,
            user_ip=user_ip,
        )
        
        print(f'[BD] Saved: ID={diagnosis.id}, Score={scores["overall_score"]}/{scores["grade"]}')
        
        return JsonResponse({
            'success': True,
            'diagnosis_id': diagnosis.id,
            'overall_score': scores['overall_score'],
            'grade': scores['grade'],
            'scores': scores['breakdown'],
        })
    
    except Exception as e:
        print(f'[BD] ERROR: {e}')
        import traceback
        traceback.print_exc()
        return JsonResponse({'error': str(e)}, status=500)
 
 
def get_language_instruction(language):
    """Language-specific instructions for AI."""
    
    instructions = {
        'en': {
            'rule': 'Use formal Oxford English. Professional tone.',
            'example_currency': '$',
            'market_context': 'Global market standards',
        },
        'hi': {
            'rule': 'Use शुद्ध हिंदी (Devanagari script). Formal tone।',
            'example_currency': '₹',
            'market_context': 'Indian market में local context समझो।',
        },
        'mix': {
            'rule': 'Use Hinglish (Roman Hindi mixing). Like: "Aapka business grow nahi kar rahe because..."',
            'example_currency': '₹',
            'market_context': 'Conversational but professional tone।',
        }
    }
    
    return instructions.get(language, instructions['en'])

    # अब generate_report() में:
    lang_config = get_language_instruction(diagnosis.language)
    
    content_prompt = CONTENT_PROMPT.format(
        language=diagnosis.language,
        language_rule=lang_config['rule'],  # ← यह जोड़ो
        business_name=diagnosis.business_name,
    )


@csrf_exempt
@require_http_methods(["POST"])
def generate_report(request):
    import json
    try:
        body = json.loads(request.body)
        diagnosis_id = body.get("diagnosis_id") or body.get("id")
        lang = body.get("lang", "en")
    except:
        diagnosis_id = request.GET.get("id") or request.POST.get("id")
        lang = request.GET.get("lang", "en")
    lang_label = "Hindi" if lang == "hi" else "English"
    try:
        d = BusinessDiagnosis.objects.get(id=diagnosis_id)
    except:
        return JsonResponse({"ok": False, "error": "Not found"}, status=404)

    # PHASE 1: Parallel API calls (concurrent — time bachao)
    import concurrent.futures
    with concurrent.futures.ThreadPoolExecutor(max_workers=7) as ex:
        f_biz   = ex.submit(get_google_business_info, d.business_name, d.city)
        f_pres  = ex.submit(check_web_presence, d.business_name, d.city)
        f_soc = ex.submit(check_social_media, d.business_name, d.city)
        f_twin  = ex.submit(get_business_twin, d.business_type, d.city)
        f_speed = ex.submit(check_pagespeed, d.website_url) if d.website_url else None
        f_seo   = ex.submit(analyze_seo, d.website_url) if d.website_url else None
        f_ss    = ex.submit(take_user_website_screenshot, d.website_url) if d.website_url else None

        biz    = f_biz.result(timeout=15)
        pres   = f_pres.result(timeout=15)
        soc    = f_soc.result(timeout=10)
        twin   = f_twin.result(timeout=15)
        speed  = f_speed.result(timeout=20) if f_speed else {}
        seo    = f_seo.result(timeout=15) if f_seo else {}
        ss_user = f_ss.result(timeout=20) if f_ss else None

    # PHASE 2: Competitor screenshot (twin ke baad)
    ss_comp = None
    if twin and twin.get("website"):
        ss_comp = take_competitor_screenshot(twin["website"])

    # PHASE 3: Review sentiment
    sentiment = analyze_review_sentiment(biz.get("reviews", []))

    # PHASE 4: Score calculate karo
    all_data = {'pagespeed': speed, 'seo': seo, 'social': soc, 'google_business': biz, 'web_presence': pres}
    score_data = calculate_total_score(all_data)
    score_data = {'score': score_data['overall_score'], 'grade': score_data['grade']}

    # PHASE 5: Research (Groq)
    api_summary = f"""
    Google: Listed={biz.get("found")} Rating={biz.get("rating",0)}/5 Reviews={biz.get("review_count",0)}
    Competitor: {twin.get("name","Unknown") if twin else "Not Found"} Rating={twin.get("rating","N/A") if twin else "N/A"}
    Web: {pres.get("site_count",0)} sites | Speed: {speed.get("score","N/A")}/100
    Social: FB={soc.get("facebook")} IG={soc.get("instagram")}
    Review Complaint: {sentiment.get("main_complaint","N/A")}
    """
    research = ai_router.generate(RESEARCH_PROMPT.format(
    business_name=d.business_name, business_type=d.business_type,
    city=d.city, revenue_range=d.revenue_range,
    website_url=d.website_url or 'N/A',
    competitors=d.competitors or 'N/A',
    twin_name=twin.get('name', 'N/A') if twin else 'N/A',
    google_score=score_data.get('score', 0),
    web_score=0, speed_score=0, seo_score=0,
    api_data_summary=api_summary))

    # PHASE 6: Content (Gemini)
    content = ai_router.generate(CONTENT_PROMPT.format(
    business_name=d.business_name, business_type=d.business_type,
    city=d.city, language=lang_label,
    language_rule='Use formal professional language.',
    grade=score_data.get('grade', 'F'),
    twin_name=twin.get('name', 'N/A') if twin else 'N/A',
    critical_issues='See research insights.',
    research_insights=research, revenue_range=d.revenue_range))

    # PHASE 7: Final Report (Groq) — NEW COMPLETE PROMPT
    from datetime import date
    report = ai_router.generate(REPORT_PROMPT.format(
    business_name=d.business_name, business_type=d.business_type,
    city=d.city, score=score_data["score"], grade=score_data["grade"],
    date=str(date.today()), revenue_range=d.revenue_range,
    gb_listed=biz.get("found"), gb_rating=biz.get("rating",0),
    gb_reviews=biz.get("review_count",0),
    gb_hours=biz.get("has_hours"), gb_photos=biz.get("has_photos"),
    competitor_name=twin.get("name","N/A") if twin else "N/A",
    competitor_rating=twin.get("rating","N/A") if twin else "N/A",
    competitor_website=twin.get("website","N/A") if twin else "N/A",
    pagespeed=speed.get("score","N/A"),
    title=seo.get("has_title"), meta=seo.get("has_meta_desc"),
    https=seo.get("is_https"), sitemap=seo.get("has_sitemap"),
    site_count=pres.get("site_count",0),
    total_results=pres.get("total_results",0),
    fb=soc.get("facebook"), ig=soc.get("instagram"),
    sentiment_complaint=sentiment.get("main_complaint","N/A"),
    sentiment_positive=sentiment.get("positive_theme","N/A"),
    sentiment_score=sentiment.get("sentiment_score",50),
    research_insights=research, content_sections=content,
    language=lang_label), max_tokens=6000)

    if isinstance(report, tuple): report = report[0]


    # PHASE 8: Save sab kuch
    d.generated_report = report
    d.overall_score    = score_data["score"]
    d.grade            = score_data["grade"]
    d.api_data = {
        "biz": biz, "pres": pres, "speed": speed, "seo": seo,
        "soc": soc, "sentiment": sentiment, "twin": twin
    }
    d.save()

    return JsonResponse({
        "ok": True, "success": True, "report": report, "score": score_data,
        "twin": twin, "sentiment": sentiment,
        "screenshots": {"user": ss_user, "competitor": ss_comp},
        "metrics": {"biz": biz, "pres": pres, "speed": speed, "seo": seo, "soc": soc}
    })


@csrf_exempt
def lead_capture(request):
    """
    User ka contact info save karo aur owner ko notify karo.
    """
    if request.method != 'POST':
        return JsonResponse({'error': 'Only POST allowed'}, status=405)
 
    try:
        body = json.loads(request.body)
        diagnosis_id = body.get('diagnosis_id')
        name  = body.get('name', '').strip()
        phone = body.get('phone', '').strip()
        email = body.get('email', '').strip()
 
        if not all([diagnosis_id, name, phone]):
            return JsonResponse({'error': 'diagnosis_id, naam aur phone zaroori hain'}, status=400)
 
        diagnosis = BusinessDiagnosis.objects.get(id=diagnosis_id)
 
        # Lead create karo (agar pehle se hai to update karo)
        lead, created = BusinessLead.objects.get_or_create(
            diagnosis=diagnosis,
            defaults={'name': name, 'phone': phone, 'email': email}
        )
        if not created:
            lead.name = name
            lead.phone = phone
            lead.email = email
            lead.save()
 
        # WhatsApp URL banao owner ke liye
        owner_phone = '91XXXXXXXXXX'  # ← apna number yahan daalo
        wa_message = (
            f'New Business Doctor Lead!%0A'
            f'Business: {diagnosis.business_name}%0A'
            f'Type: {diagnosis.business_type}%0A'
            f'City: {diagnosis.city}%0A'
            f'Score: {diagnosis.overall_score}/100%0A'
            f'Contact: {name} | {phone} | {email}'
        )
        wa_url = f'https://wa.me/{owner_phone}?text={wa_message}'
 
        # OwnerNotification record banao
        OwnerNotification.objects.create(
            lead=lead,
            message=f'New lead: {name} ({phone}) for {diagnosis.business_name}',
            whatsapp_url=wa_url,
        )
 
        lead.notified_owner = True
        lead.save()
 
        return JsonResponse({
            'success': True,
            'lead_id': lead.id,
            'report_url': f'/report/{diagnosis_id}/',
        })
 
    except BusinessDiagnosis.DoesNotExist:
        return JsonResponse({'error': 'Diagnosis not found'}, status=404)
 
    except Exception as e:
        return JsonResponse({'error': str(e)}, status=500)

def view_report(request, id):
    """
    Saved report ka HTML page dikhao.
    """
    try:
        diagnosis = BusinessDiagnosis.objects.get(id=id)
        return render(request, 'pages/view_report.html', {'diagnosis': diagnosis})
    except BusinessDiagnosis.DoesNotExist:
        from django.http import Http404
        raise Http404('Report nahi mili')


# ============================================================
# AI SETUP - Groq + Gemini
# ============================================================
import os
from dotenv import load_dotenv

# .env file se keys load karo
load_dotenv()

# Groq Setup (Primary - Fastest AI)
GROQ_API_KEY = os.getenv('GROQ_API_KEY')
groq_client = None
if GROQ_API_KEY:
    try:
        from groq import Groq
        groq_client = Groq(api_key=GROQ_API_KEY)
        logger.info("✅ Groq AI configured!")
    except Exception as e:
        logger.error(f"❌ Groq setup failed: {e}")

# Gemini Setup (Backup AI)
GEMINI_API_KEY = os.getenv('GEMINI_API_KEY')
gemini_model = None
if GEMINI_API_KEY:
    try:
        import google.generativeai as genai
        genai.configure(api_key=GEMINI_API_KEY)
        gemini_model = genai.GenerativeModel('gemini-1.5-flash')
        logger.info("✅ Gemini AI configured!")
    except Exception as e:
        logger.error(f"❌ Gemini setup failed: {e}")

# Ollama Setup (Local AI - Free, Private, Offline)
OLLAMA_BASE_URL = os.getenv('OLLAMA_BASE_URL', 'http://localhost:11434')
OLLAMA_MODEL = os.getenv('OLLAMA_MODEL', 'llama3.1:8b')
ollama_available = False

def check_ollama():
    """Check if Ollama is running and model is available"""
    global ollama_available
    try:
        import requests
        response = requests.get(f"{OLLAMA_BASE_URL}/api/tags", timeout=5)
        if response.status_code == 200:
            models = response.json().get('models', [])
            model_names = [m['name'] for m in models]
            if any(OLLAMA_MODEL in name for name in model_names):
                ollama_available = True
                logger.info(f"✅ Ollama configured! Model: {OLLAMA_MODEL}")
            else:
                logger.warning(f"⚠️ Ollama running but model '{OLLAMA_MODEL}' not found. Available: {model_names}")
        else:
            logger.warning("⚠️ Ollama not responding")
    except Exception as e:
        logger.warning(f"⚠️ Ollama not available: {e}")

# Check Ollama on startup
check_ollama()

def call_ollama(prompt, system_prompt=None, max_tokens=500):
    """Call local Ollama model"""
    try:
        import requests
        full_prompt = f"{system_prompt}\n\nUser: {prompt}" if system_prompt else prompt
        response = requests.post(
            f"{OLLAMA_BASE_URL}/api/generate",
            json={
                "model": OLLAMA_MODEL,
                "prompt": full_prompt,
                "stream": False,
                "options": {
                    "num_predict": max_tokens,
                    "temperature": 0.7,
                    "top_p": 0.9
                }
            },
            timeout=120
        )
        if response.status_code == 200:
            return response.json().get('response', '').strip(), 'ollama'
        else:
            raise Exception(f"Ollama error: {response.status_code} - {response.text}")
    except Exception as e:
        logger.error(f"❌ Ollama failed: {e}")
        raise

# WebsiteExpress ka context - AI ko batao company ke baare mein
WEBSITEEXPRESS_CONTEXT = """
You are the official AI assistant for WebsiteExpress IT Solution — a full-service IT company based in Indore, India, serving clients across India and the USA since 2019.

COMPANY PROFILE:
- Company: WebsiteExpress IT Solution
- Location: Indore, Madhya Pradesh, India
- Phone: +91-7000748316
- Email: info@websiteexpress.in
- Website: websiteexpress.in
- Markets: India & USA
- Founded: 2019

SERVICES & PRICING:
- Web Development: from ₹12,000 (Basic 2-3 weeks) to ₹45,000+ (E-Commerce 6-8 weeks)
- Mobile App Development: from ₹80,000 (Basic) to ₹3,50,000+ (Enterprise)
- E-Commerce Solutions: from ₹75,000 to custom pricing
- SEO Services: from ₹15,000/month (Strategy) to ₹35,000/month (Growth)
- Digital Marketing: from ₹18,000/month to ₹45,000/month
- UI/UX Design: from ₹15,000 to custom pricing
- Custom Software: from ₹25,000 to ₹1,00,000+
- Cloud & Hosting: from ₹25,000 setup
- Content Writing: from ₹25,000/month
- Website Maintenance: from ₹15,000/month
- Business Consultation: from ₹30,000
- Data Optimization: from ₹25,000/month

PAYMENT TERMS: 40% advance → 35% mid-project → 25% on delivery
TECH STACK: React, Django, Flutter, AWS, PostgreSQL, Docker

RESPONSE RULES:
1. Be concise and helpful — max 200 words unless detailed info is requested
2. Always provide specific prices and timelines when asked
3. End responses with the contact number when relevant: +91-7000748316
4. For questions unrelated to WebsiteExpress, answer helpfully and briefly mention relevant services
5. Never make up information — if unsure, direct to contact us
6. Format responses with clear sections and bullet points for readability
"""

def ask_ai(user_message, language='en', history=None):
    """
    Groq ya Gemini se jawab lo
    
    Flow:
    1. Pehle Groq try karo (fastest)
    2. Groq fail? Gemini try karo
    3. Dono fail? None return karo
    
    Ye 'None' matlab:
    caller function default response dega
    """

    # Language ke hisaab se Groq ko instruction do
    if language == 'hi':
        # Pure Hindi mode
        lang_instruction = """
LANGUAGE RULE: Respond in Hindi only.
- Use Devanagari script (हिंदी में लिखो)
- Technical terms like "website", "SEO", "app", "server" English mein rakh sakte ho
- Prices, numbers, URLs English mein
- Tone: Professional lekin friendly
"""
    elif language == 'mix':
        # Hinglish mode — Roman Hindi + English mix
        lang_instruction = """
LANGUAGE RULE: Respond in Hinglish (Roman Hindi + English mix).
- DO NOT use Devanagari script (हिंदी letters mat use karo)
- Write Hindi words in Roman letters: "aapki website", "hamara kaam", "kitna lagega"
- Technical terms in English: website, SEO, development, server, API
- Example: "Aapki website ka cost ₹12,000 se start hota hai. Timeline 2-3 weeks hai."
- Tone: Casual, friendly, conversational
"""
    else:
        # Default: Pure English mode
        lang_instruction = """
LANGUAGE RULE: Respond in English only.
- Professional, clear, concise English
- No Hindi or Hinglish words
- Use proper formatting with bullets and sections
- Tone: Professional and helpful
"""

    system_prompt = WEBSITEEXPRESS_CONTEXT + lang_instruction

    # ─────────────────────────────────
    # STEP 1: Groq try karo
    # ─────────────────────────────────
    if groq_client:
        try:
            # Conversation history build karo
            # System prompt + pichle messages + current message
            messages = [{"role": "system", "content": system_prompt}]

            # Pichle 5 messages add karo (context ke liye)
            # history[-5:] matlab: last 5 messages lo
            if history:
                for h in history[-5:]:
                    # Sirf valid messages add karo
                    if h.get('role') and h.get('content'):
                        messages.append({
                            "role": h['role'],      # 'user' ya 'assistant'
                            "content": h['content'] # Message ka text
                        })

            # Current message sabse last mein add karo
            messages.append({"role": "user", "content": user_message})

            groq_response = groq_client.chat.completions.create(
                model="gemma2-9b-it",
                messages=messages,
                max_tokens=500,
                temperature=0.7,
            )
            # Groq ka actual text extract karo
            answer = groq_response.choices[0].message.content.strip()
            logger.info("✅ Groq answered!")
            return answer, 'groq'

        except Exception as e:
            logger.warning(f"⚠️ Groq failed: {e} - Trying Gemini...")

    # ─────────────────────────────────
    # STEP 2: Gemini try karo (backup)
    # ─────────────────────────────────
    if gemini_model:
        try:
            full_prompt = f"{system_prompt}\n\nUser: {user_message}"
            response = gemini_model.generate_content(full_prompt)
            answer = response.text.strip()
            logger.info("✅ Gemini answered!")
            return answer, 'gemini'

        except Exception as e:
            logger.warning(f"⚠️ Gemini failed: {e} - Trying Ollama...")

    # ─────────────────────────────────
    # STEP 3: Ollama try karo (Local AI - Free, Private)
    # ─────────────────────────────────
    if ollama_available:
        try:
            answer, source = call_ollama(user_message, system_prompt, 500)
            logger.info(f"✅ Ollama answered! ({len(answer)} chars)")
            return answer, source

        except Exception as e:
            logger.warning(f"⚠️ Ollama failed: {e}")

    # ─────────────────────────────────
    # STEP 4: Sab fail - None return
    # ─────────────────────────────────
    return None, 'none'


def save_ai_response_to_db(question, answer, language, source='groq'):
    """
    Groq ka jawab AIAnswerCache table mein UNVERIFIED save karo.

    Admin admin panel mein dekh ke:
    - VERIFY karega agar answer sahi hai ✅
    - REJECT karega agar galat hai ❌

    Sirf VERIFIED answers future mein use honge!
    """
    try:
        AIAnswerCache.objects.create(
            question=question,
            answer=answer,
            language=language,
            source=source,
            status='unverified',  # Default: review pending
            use_count=0
        )
        logger.info(f"💾 Answer saved (UNVERIFIED): {question[:40]}")
    except Exception as e:
        logger.error(f"Save AI response error: {e}")


def get_cached_answer(question, language):
    """
    Pehle VERIFIED cache mein dhundho.
    Mila? → Return karo (API call nahi hogi!)
    Nahi mila? → None return karo (caller Groq call karega)
    """
    try:
        msg = question.lower().strip()

        # Sirf VERIFIED answers dhundho
        cached = AIAnswerCache.objects.filter(
            status='verified',
            language=language
        )

        for cache in cached:
            cached_q = cache.question.lower().strip()

            # Direct match — same sawaal hai?
            if msg == cached_q:
                cache.use_count += 1
                cache.save()
                logger.info(f"✅ Cache HIT (exact): {question[:40]}")
                return cache.answer

            # Partial match — 90%+ words same hain (stricter)
            q_words = set(msg.split())
            c_words = set(cached_q.split())
            if len(q_words) >= 4 and len(c_words) >= 4:
                common = q_words & c_words
                similarity = len(common) / max(len(q_words), len(c_words))
                if similarity >= 0.9:
                    cache.use_count += 1
                    cache.save()
                    logger.info(f"✅ Cache HIT (similar, {similarity:.0%}): {question[:40]}")
                    return cache.answer

    except Exception as e:
        logger.error(f"Cache lookup error: {e}")

    return None  # Cache miss — Groq se lo

# ============================================================
# EXISTING PAGE VIEWS - UNCHANGED
# ============================================================
def index(request):
    return render(request, 'pages/index.html')


def auth(request):
    return render(request, 'pages/auth.html')


def contact(request):
    return render(request, 'pages/contact.html')

def portfolio_detail(request, id=None):
    return render(request, 'pages/portfolio_detail.html', {'id': id})

def services(request):
    return render(request, 'pages/services.html')

def service_detail_webdevelopment(request):
    return render(request, 'pages/service_detail_webdevlopment.html')

def service_detail_seo_digitalmarketing(request):
    return render(request, 'pages/service_detail_seo_digitalmarketing.html')

def service_detail_businessdevelopment(request):
    return render(request, 'pages/service_detail_businessdevelopment.html')

def service_detail_consultation(request):
    return render(request, 'pages/service_detail_consultation.html')

def service_detail_uiuxdesign(request):
    return render(request, 'pages/service_detail_uiuxdesign.html')

def service_detail_data_optimization(request):
    return render(request, 'pages/service_detail_data_optimization.html')

def service_detail_DigitalMarketing(request):
    return render(request, 'pages/service_detail_DigitalMarketing.html')

def service_detail_ecommerce(request):
    return render(request, 'pages/service_detail_ecommerce.html')

def service_detail_mobileapp(request):
    return render(request, 'pages/service_detail_mobileapp.html')

def service_detail_cloudhosting(request):
    return render(request, 'pages/service_detail_cloudehosting.html')

def service_detail_customsoftwaredevelopment(request):
    return render(request, 'pages/service_detail_customsoftwaredevlopment.html')

def service_detail_contentwriting(request):
    return render(request, 'pages/service_detail_contentwriting.html')

def service_detail_maintainance_support(request):
    return render(request, 'pages/service_detail_maintainance_support.html')

def about(request):
    return render(request, 'pages/about.html')

def terminalaai(request):
    return render(request, 'pages/terminalai.html')


# ============================================================
# WEBSITEEXPRESS - REAL COMPANY DATA
# ============================================================

COMPANY_INFO = {
    'name': 'WebsiteExpress IT Solution',
    'location': 'Indore, Madhya Pradesh, India',
    'phone': '+91-7000748316',
    'email': 'info@websiteexpress.in',
    'website': 'https://websiteexpress.in',
    'tagline': 'Building Digital Excellence for India & USA',
    'founded': '2019',
    'markets': 'India & USA',
}

SERVICES_DATA = {
    'web_development': {
        'name': 'Web Development',
        'name_hi': 'वेब डेवलपमेंट',
        'emoji': '🌐',
        'packages': {
            'Basic Website': {'price': '₹12,000', 'timeline': '2-3 weeks', 'features': ['5-7 pages', 'Mobile responsive', 'Contact form', 'Basic SEO', '3 months support']},
            'Professional Business': {'price': '₹28,000', 'timeline': '4-6 weeks', 'features': ['10-15 pages', 'Custom design', 'CMS integration', 'Advanced SEO', '6 months support', 'Analytics setup']},
            'E-Commerce Platform': {'price': '₹45,000+', 'timeline': '6-8 weeks', 'features': ['Product catalog', 'Payment gateway', 'Order management', 'Admin dashboard', '12 months support', 'Performance optimization']},
        },
        'tech_stack': 'Django, React, PostgreSQL, AWS',
        'url': '/service/web-development/',
        'guarantee': '6-stage development lifecycle, quality delivery guaranteed'
    },
    'mobile_app': {
        'name': 'Mobile App Development',
        'name_hi': 'मोबाइल ऐप डेवलपमेंट',
        'emoji': '📱',
        'packages': {
            'Basic App': {'price': '₹80,000', 'timeline': '2-3 months', 'features': ['iOS OR Android', 'Basic features', 'User authentication', 'Push notifications', 'App store submission']},
            'Professional App': {'price': '₹1,80,000', 'timeline': '3-6 months', 'features': ['iOS AND Android', 'Custom UI/UX', 'API integrations', 'Analytics', 'ASO optimization', '6 months support']},
            'Enterprise App': {'price': '₹3,50,000+', 'timeline': '6-12 months', 'features': ['Cross-platform (Flutter)', 'Advanced features', 'CRM integration', 'Enterprise security', '12 months support', 'Dedicated team']},
        },
        'tech_stack': 'Flutter, React Native, Swift, Kotlin',
        'url': '/service/mobile-app/',
        'guarantee': 'Near-native performance, 40% cost savings with cross-platform'
    },
    'ecommerce': {
        'name': 'E-Commerce Solutions',
        'name_hi': 'ई-कॉमर्स सॉल्यूशन',
        'emoji': '🛒',
        'packages': {
            'Headless E-Commerce': {'price': '₹75,000', 'timeline': '6-8 weeks', 'features': ['Product catalog', 'Cart & checkout', 'Payment gateway', 'Order management', 'Mobile responsive']},
            'Growth Package': {'price': '₹1,80,000', 'timeline': '8-12 weeks', 'features': ['AI inventory system', 'Dynamic pricing', 'Multi-vendor support', 'Analytics dashboard', 'Marketing tools', 'SEO optimization']},
            'Enterprise E-Commerce': {'price': 'Custom', 'timeline': '3-6 months', 'features': ['Shopify Plus / Magento', 'ERP integration', 'Predictive inventory', 'Advanced analytics', 'Dedicated support', 'Multi-language']},
        },
        'tech_stack': 'Shopify Plus, Magento, React, Django, Microservices',
        'url': '/service/ecommerce/',
        'guarantee': '30% cost reduction in logistics with ERP integration'
    },
    'seo': {
        'name': 'SEO & Search Marketing',
        'name_hi': 'SEO और सर्च मार्केटिंग',
        'emoji': '🔍',
        'packages': {
            'SEO Strategy': {'price': '₹15,000/month', 'timeline': '3-6 months for results', 'features': ['Keyword research', 'On-page optimization', 'Technical SEO', 'Monthly reporting', 'Competitor analysis']},
            'Growth SEO': {'price': '₹35,000/month', 'timeline': '3-6 months', 'features': ['Everything in Strategy', 'Link building', 'Content creation', 'Local SEO', 'Weekly reporting', 'Conversion tracking']},
            'Enterprise SEO': {'price': 'Custom', 'timeline': '6-12 months', 'features': ['Full SEO management', 'Dedicated strategist', 'International SEO', 'Advanced analytics', 'First-page guarantee']},
        },
        'tech_stack': 'SEMrush, Ahrefs, Google Analytics, Search Console',
        'url': '/service/seo/',
        'guarantee': 'First-page Google rankings guaranteed or free service until achieved'
    },
    'digital_marketing': {
        'name': 'Digital Marketing',
        'name_hi': 'डिजिटल मार्केटिंग',
        'emoji': '📢',
        'packages': {
            'SEO Strategy Package': {'price': '₹18,000/month', 'timeline': '3-6 months', 'features': ['SEO execution', 'Social media setup', 'Basic PPC', 'Monthly analytics report', 'Content planning']},
            'Growth Digital Package': {'price': '₹45,000/month', 'timeline': '2-3 months', 'features': ['Full SEO', 'Social media marketing', 'PPC advertising', 'Email marketing', 'Influencer outreach', 'Weekly reports']},
            'Enterprise Digital': {'price': 'Custom', 'timeline': 'Ongoing', 'features': ['360° digital marketing', 'Dedicated team', 'Video marketing', 'Affiliate marketing', 'CRO', 'Real-time analytics']},
        },
        'tech_stack': 'Google Ads, Meta Ads, HubSpot, Mailchimp, Analytics',
        'url': '/service/digital-marketing/',
        'guarantee': 'Measurable ROI within 90 days'
    },
    'uiux_design': {
        'name': 'UI/UX Design',
        'name_hi': 'UI/UX डिज़ाइन',
        'emoji': '🎨',
        'packages': {
            'Basic Design': {'price': '₹15,000', 'timeline': '1-2 weeks', 'features': ['Wireframing', 'Basic UI design', '5 screens', 'Mobile responsive', '2 revisions']},
            'Professional Design': {'price': '₹35,000', 'timeline': '3-4 weeks', 'features': ['Full UX research', 'Custom UI design', 'Prototyping', 'User testing', 'Design system', '5 revisions']},
            'Enterprise Design': {'price': 'Custom', 'timeline': '4-8 weeks', 'features': ['Complete design audit', 'Brand design system', 'A/B test designs', 'Conversion optimization', 'Dedicated designer', 'Unlimited revisions']},
        },
        'tech_stack': 'Figma, Adobe XD, InVision, Zeplin',
        'url': '/service/ui-ux/',
        'guarantee': '50-70% support ticket reduction with good design'
    },
    'custom_software': {
        'name': 'Custom Software Development',
        'name_hi': 'कस्टम सॉफ्टवेयर',
        'emoji': '⚙️',
        'packages': {
            'Starter': {'price': '₹25,000+', 'timeline': '4-8 weeks', 'features': ['Basic automation', 'Database setup', 'User management', 'Basic reporting', 'API development']},
            'Business': {'price': '₹1,00,000+', 'timeline': '2-4 months', 'features': ['Microservices architecture', 'ERP/CRM integration', 'Advanced automation', 'Analytics dashboard', 'Cloud deployment', '6 months support']},
            'Enterprise': {'price': 'Custom', 'timeline': '4-12 months', 'features': ['Full enterprise system', 'AI/ML features', 'Multi-tenant SaaS', 'DevOps pipeline', 'Dedicated team', 'SLA guarantee']},
        },
        'tech_stack': 'Python, Django, React, PostgreSQL, Docker, AWS',
        'url': '/service/custom-software/',
        'guarantee': '30-50% operational cost reduction guaranteed'
    },
    'cloud_hosting': {
        'name': 'Cloud & Hosting Solutions',
        'name_hi': 'क्लाउड होस्टिंग',
        'emoji': '☁️',
        'packages': {
            'Starter Cloud': {'price': '₹25,000/setup', 'timeline': '1-2 weeks', 'features': ['AWS/Azure setup', 'Basic monitoring', 'SSL certificate', 'Daily backups', '99.9% uptime SLA']},
            'Business Cloud': {'price': '₹60,000/setup', 'timeline': '2-3 weeks', 'features': ['Multi-server setup', 'Load balancing', 'Auto-scaling', 'Advanced monitoring', 'CDN setup', 'DevOps automation']},
            'Enterprise Cloud': {'price': 'Custom', 'timeline': '3-4 weeks', 'features': ['Full cloud migration', 'Kubernetes orchestration', 'Multi-region setup', 'Disaster recovery', '24/7 support', 'Cost optimization']},
        },
        'tech_stack': 'AWS, Azure, GCP, Docker, Kubernetes, Terraform',
        'url': '/service/cloud-hosting/',
        'guarantee': 'Save 30-50% on cloud bills within 3 months'
    },
    'content_writing': {
        'name': 'Content Writing & Strategy',
        'name_hi': 'कंटेंट राइटिंग',
        'emoji': '✍️',
        'packages': {
            'Starter': {'price': '₹25,000/month', 'timeline': 'Ongoing', 'features': ['8 blog posts/month', 'SEO-optimized content', 'Social media captions', 'Basic content strategy', 'Monthly report']},
            'Growth': {'price': '₹50,000/month', 'timeline': 'Ongoing', 'features': ['16 blogs/month', 'Website copy', 'Email sequences', 'Case studies', 'Content calendar', 'Performance tracking']},
            'Enterprise': {'price': 'Custom', 'timeline': 'Ongoing', 'features': ['Unlimited content', 'Video scripts', 'White papers', 'Dedicated writer team', 'Multi-language', 'Full content management']},
        },
        'tech_stack': 'SEMrush, Surfer SEO, Grammarly, Google Analytics',
        'url': '/service/contentwriting/',
        'guarantee': '30-50% more organic traffic within 3-6 months'
    },
    'maintenance': {
        'name': 'Website Maintenance & Support',
        'name_hi': 'वेबसाइट मेंटेनेंस',
        'emoji': '🔧',
        'packages': {
            'Essential': {'price': '₹15,000/month', 'timeline': 'Ongoing', 'features': ['Daily backups', 'Security scanning', 'Monthly updates', 'Basic monitoring', '8x5 support', 'Bug fixes']},
            'Professional': {'price': '₹40,000/month', 'timeline': 'Ongoing', 'features': ['24/7 monitoring', 'Weekly audits', 'Advanced security', 'Performance optimization', 'Priority support', 'Monthly reports']},
            'Enterprise': {'price': 'Custom', 'timeline': 'Ongoing', 'features': ['Dedicated team', 'SLA guarantee', 'Real-time monitoring', 'Disaster recovery', '24/7 emergency support', 'Custom reporting']},
        },
        'tech_stack': 'Datadog, CloudWatch, AWS, Nginx, Security tools',
        'url': '/service/maintenance/',
        'guarantee': 'Response within 30 minutes for critical issues'
    },
    'consultation': {
        'name': 'Strategic Business Consultation',
        'name_hi': 'बिज़नेस कंसल्टेशन',
        'emoji': '💼',
        'packages': {
            'Starter Consultation': {'price': '₹30,000', 'timeline': '2-4 weeks', 'features': ['Business analysis', 'Market research', 'Competitor analysis', 'Strategy roadmap', '2 sessions']},
            'Growth Strategy': {'price': '₹75,000', 'timeline': '4-6 weeks', 'features': ['Deep business audit', 'Revenue strategy', 'Digital transformation plan', 'Implementation guide', 'Monthly follow-up', '5 sessions']},
            'Enterprise Consulting': {'price': 'Custom', 'timeline': 'Ongoing', 'features': ['Dedicated consultant', 'Quarterly strategy reviews', 'KPI tracking', 'Board presentations', 'Full implementation support']},
        },
        'tech_stack': 'Data analytics, Market research tools, CRM systems',
        'url': '/service/consultation/',
        'guarantee': '30-50% YoY growth with strategic BD services'
    },
    'business_development': {
        'name': 'Business Development',
        'name_hi': 'बिज़नेस डेवलपमेंट',
        'emoji': '📈',
        'packages': {
            'Starter BD': {'price': '₹50,000', 'timeline': '1-3 months', 'features': ['Market entry strategy', 'Lead generation setup', 'Partnership identification', 'Sales funnel design', 'BD roadmap']},
            'Growth BD': {'price': '₹1,50,000', 'timeline': '3-6 months', 'features': ['Full BD strategy', 'Partnership development', 'Revenue ecosystem', 'Sales team training', 'CRM setup', 'Ongoing support']},
            'Enterprise BD': {'price': 'Custom', 'timeline': 'Ongoing', 'features': ['Dedicated BD team', 'C-level partnerships', 'International expansion', 'M&A advisory', 'Strategic alliances', 'Revenue sharing model']},
        },
        'tech_stack': 'Salesforce, HubSpot, LinkedIn Sales Navigator, Analytics',
        'url': '/service/business-development/',
        'guarantee': '30-50% YoY revenue growth'
    },
    'data_optimization': {
        'name': 'Data-Driven Optimization',
        'name_hi': 'डेटा ऑप्टिमाइज़ेशन',
        'emoji': '📊',
        'packages': {
            'Basic CRO': {'price': '₹25,000/month', 'timeline': '2-4 months', 'features': ['A/B testing', 'Heatmap analysis', 'Conversion audit', 'Monthly report', 'Quick win optimization']},
            'Advanced Analytics': {'price': '₹60,000/month', 'timeline': '3-6 months', 'features': ['Full analytics setup', 'Predictive modeling', 'Multi-variant testing', 'Business intelligence', 'Custom dashboards', 'Weekly insights']},
            'Enterprise BI': {'price': 'Custom', 'timeline': 'Ongoing', 'features': ['Complete data strategy', 'ML-powered insights', 'Real-time dashboards', 'Custom BI tools', 'Dedicated data team', 'Board-level reporting']},
        },
        'tech_stack': 'Google Analytics 4, Hotjar, Mixpanel, Python, Tableau',
        'url': '/service/data-optimization/',
        'guarantee': '40-60% conversion improvement within 3-6 months'
    },
}

TECH_STACK_INFO = {
    'frontend': {
        'technologies': ['React.js', 'Next.js', 'Vue.js', 'HTML5', 'CSS3', 'Tailwind CSS'],
        'why': 'Fast, component-based, SEO-friendly, large community support'
    },
    'backend': {
        'technologies': ['Python (Django)', 'Node.js', 'Java Spring', 'FastAPI'],
        'why': 'Robust, secure, rapid development, built-in admin panel'
    },
    'mobile': {
        'technologies': ['Flutter', 'React Native', 'Swift (iOS)', 'Kotlin (Android)'],
        'why': 'Cross-platform efficiency, near-native performance, 40% cost savings'
    },
    'database': {
        'technologies': ['PostgreSQL', 'MongoDB', 'MySQL', 'Redis'],
        'why': 'Reliable, scalable, handles millions of records, ACID compliance'
    },
    'cloud': {
        'technologies': ['AWS (EC2, RDS, S3)', 'Google Cloud', 'Azure', 'DigitalOcean'],
        'why': 'Auto-scaling, 99.9% uptime, global CDN, enterprise security'
    },
    'devops': {
        'technologies': ['Docker', 'Kubernetes', 'GitHub Actions', 'Terraform', 'Nginx'],
        'why': 'Automated deployments, CI/CD pipeline, zero-downtime updates'
    }
}

FAQS_DATA = [
    {
        'keywords': ['process', 'kaise kaam', 'how do you work', 'development process', 'steps', 'procedure'],
        'question': 'Development process kya hai?',
        'answer_en': """🎯 OUR 6-STAGE DEVELOPMENT PROCESS

STAGE 1: DISCOVERY (Week 1)
├─ Free consultation call
├─ Requirements gathering
├─ Competitor analysis
└─ Scope & timeline finalization

STAGE 2: DESIGN (Week 2-3)
├─ Wireframes & mockups
├─ UI/UX design
└─ Client approval

STAGE 3: DEVELOPMENT (Week 4-8)
├─ Agile sprints (2-week cycles)
├─ Daily progress updates
└─ Regular demos

STAGE 4: TESTING (Week 9)
├─ Unit & integration testing
├─ Performance testing
├─ Security audit

STAGE 5: DEPLOYMENT (Week 10)
├─ Server setup & go-live
└─ Final QA check

STAGE 6: SUPPORT (Post-launch)
├─ Bug fixes & monitoring
└─ Performance optimization

📞 Contact: +91-7000748316""",
        'answer_hi': """🎯 हमारी 6-स्टेज डेवलपमेंट प्रोसेस

STAGE 1: DISCOVERY (Week 1)
├─ Free consultation call
├─ Requirements gathering
└─ Scope & timeline finalization

STAGE 2: DESIGN (Week 2-3)
├─ Wireframes & mockups
└─ UI/UX design

STAGE 3: DEVELOPMENT (Week 4-8)
├─ Agile sprints
├─ Daily updates
└─ Regular demos

STAGE 4: TESTING & DEPLOYMENT
├─ Quality testing
└─ Live deployment

STAGE 5: SUPPORT
└─ Ongoing maintenance

📞 Contact: +91-7000748316"""
    },
    {
        'keywords': ['contact', 'reach', 'call', 'phone', 'email', 'sampark', 'baat', 'connect', 'appointment', 'consultation'],
        'question': 'Contact kaise karein?',
        'answer_en': """📞 CONTACT WEBSITEEXPRESS IT SOLUTION

🏢 Company: WebsiteExpress IT Solution
📍 Location: Indore, Madhya Pradesh, India
📱 Phone: +91-7000748316
📧 Email: info@websiteexpress.in
🌐 Website: websiteexpress.in

⏰ Working Hours:
Mon-Fri: 9:00 AM - 6:00 PM (IST)
Sat: 10:00 AM - 4:00 PM (IST)

🌏 We serve: India & USA clients

💬 Free Consultation Available!
Call us today for a FREE 30-min consultation.""",
        'answer_hi': """📞 हमसे संपर्क करें

🏢 Company: WebsiteExpress IT Solution
📍 Location: Indore, MP, India
📱 Phone: +91-7000748316
📧 Email: info@websiteexpress.in

⏰ Working Hours: Mon-Sat, 9AM-6PM (IST)
🌏 We serve: India & USA

💬 FREE Consultation available!
आज ही call करें - 30 मिनट FREE consultation!"""
    },
    {
        'keywords': ['timeline', 'time', 'kitna time', 'how long', 'duration', 'delivery', 'complete', 'finish'],
        'question': 'Project kitne time mein complete hoga?',
        'answer_en': """⏱️ PROJECT TIMELINES AT WEBSITEEXPRESS

🌐 Web Development:
├─ Basic Website: 2-3 weeks
├─ Professional: 4-6 weeks
└─ E-Commerce: 6-8 weeks

📱 Mobile App:
├─ Basic App: 2-3 months
├─ Professional: 3-6 months
└─ Enterprise: 6-12 months

🛒 E-Commerce:
├─ Starter: 6-8 weeks
└─ Growth: 8-12 weeks

🔍 SEO Results:
├─ Initial improvements: 4-8 weeks
└─ First-page rankings: 3-6 months

All timelines include testing & deployment!
Rush delivery available - ask us!""",
        'answer_hi': """⏱️ PROJECT TIMELINES

🌐 Web Development:
├─ Basic: 2-3 weeks
└─ Professional: 4-6 weeks

📱 Mobile App:
├─ Basic: 2-3 months
└─ Professional: 3-6 months

🔍 SEO: 3-6 months for results

Rush delivery available!
📞 Call: +91-7000748316"""
    },
    {
        'keywords': ['payment', 'bhugtan', 'advance', 'installment', 'kaise pay', 'payment terms', 'emi'],
        'question': 'Payment terms kya hain?',
        'answer_en': """💳 PAYMENT TERMS - WEBSITEEXPRESS

Standard Payment Schedule:
├─ 40% Advance (Project Start)
├─ 35% Mid-term (50% complete)
└─ 25% Final (On delivery)

Payment Methods:
✅ Bank Transfer (NEFT/RTGS/IMPS)
✅ UPI (GPay, PhonePe, Paytm)
✅ Online Payment (Razorpay)
✅ International Wire (USD/USD)

💡 For monthly services (SEO, Marketing):
└─ Monthly billing cycle

🔒 All payments secured & receipts provided
📧 Invoice sent on each milestone""",
        'answer_hi': """💳 PAYMENT TERMS

Payment Schedule:
├─ 40% Advance
├─ 35% Mid-term
└─ 25% Final delivery par

Payment Methods:
✅ Bank Transfer
✅ UPI (GPay, PhonePe)
✅ Online Payment
✅ International Wire

🔒 Secure payments, receipt guaranteed!"""
    },
    {
        'keywords': ['guarantee', 'warranty', 'support', 'after', 'baad', 'maintenance', 'bug', 'issue'],
        'question': 'Delivery ke baad kya support milega?',
        'answer_en': """🛡️ POST-DELIVERY SUPPORT & WARRANTY

ALL PROJECTS INCLUDE:
├─ Bug fixes: FREE for warranty period
├─ Security patches: Included
├─ Performance monitoring: Included
└─ Knowledge transfer: Included

WARRANTY PERIODS:
├─ Basic Website: 3 months FREE support
├─ Professional: 6 months FREE support
├─ E-Commerce: 12 months FREE support
├─ Mobile App: 6 months FREE support
└─ Custom Software: 6 months FREE support

EXTENDED SUPPORT PLANS:
├─ Essential: ₹15,000/month
├─ Professional: ₹40,000/month
└─ Enterprise: Custom pricing

📱 Emergency support: 30-minute response SLA
📞 Call: +91-7000748316""",
        'answer_hi': """🛡️ POST-DELIVERY SUPPORT

FREE WARRANTY:
├─ Basic Website: 3 months
├─ Professional: 6 months
└─ E-Commerce: 12 months

Extended support plans bhi available hain!
📞 Call: +91-7000748316"""
    },
    {
        'keywords': ['why', 'kyun', 'why choose', 'best', 'other', 'compare', 'difference', 'unique', 'special'],
        'question': 'WebsiteExpress ko kyun choose karein?',
        'answer_en': """⭐ WHY CHOOSE WEBSITEEXPRESS?

✅ PROVEN EXPERIENCE:
   Founded 2019 | India & USA clients

✅ FULL-SERVICE AGENCY:
   Web + Mobile + SEO + Marketing
   One company, all digital solutions

✅ TRANSPARENT PRICING:
   No hidden costs, fixed price contracts

✅ QUALITY GUARANTEES:
   ├─ First-page SEO guarantee
   ├─ 99.9% uptime for hosting
   ├─ 30-min emergency response
   └─ Money-back if targets not met

✅ MODERN TECH STACK:
   React, Django, Flutter, AWS
   Same stack used by Netflix & Spotify

✅ BILINGUAL SUPPORT:
   English + Hindi support team

✅ POST-DELIVERY SUPPORT:
   3-12 months free maintenance

📞 Free consultation: +91-7000748316""",
        'answer_hi': """⭐ WebsiteExpress क्यों?

✅ 2019 से trusted agency
✅ India & USA clients
✅ Full-service: Web + Mobile + SEO
✅ Transparent pricing - no hidden costs
✅ Quality guarantees
✅ Hindi + English support
✅ 3-12 months free support

📞 Free consultation: +91-7000748316"""
    },
]

ROI_DATA = {
    'web_development': {'avg_traffic_increase': '150%', 'avg_lead_increase': '200%', 'payback_period': '3-6 months'},
    'seo': {'avg_traffic_increase': '300%', 'avg_lead_increase': '250%', 'payback_period': '4-8 months'},
    'mobile_app': {'avg_revenue_increase': '180%', 'avg_user_retention': '65%', 'payback_period': '6-12 months'},
    'ecommerce': {'avg_revenue_increase': '100-200%', 'avg_conversion': '3.5%', 'payback_period': '3-6 months'},
    'digital_marketing': {'avg_lead_increase': '300%', 'avg_roi': '500%', 'payback_period': '2-4 months'},
}


def detect_intent(message):
    """
    User ka message padhke samjho — kya pooch raha hai?

    IMPORTANT RULE:
    - Sirf WebsiteExpress-SPECIFIC phrases match karo
    - 'web', 'about', 'how' jaise SINGLE words mat use karo
    - Baaki sab 'ask_ai' return karo — Groq handle karega!
    """
    msg = message.lower().strip()

    # ✅ WEBSITE BANANA — specific phrases only
    # 'web' akela nahi — "web series" bhi match ho jaata tha!
    if any(k in msg for k in [
        'website banana', 'website chahiye', 'website banao', 'mujhe website',
        'web development', 'website development', 'website design',
        'nai website', 'hamari website', 'नई वेबसाइट', 'वेबसाइट बनानी'
    ]):
        return 'service_web'

    # ✅ MOBILE APP
    if any(k in msg for k in [
        'mobile app banana', 'app banana', 'android app chahiye',
        'ios app', 'flutter app', 'app development', 'मोबाइल ऐप बनाना'
    ]):
        return 'service_mobile'

    # ✅ ECOMMERCE
    if any(k in msg for k in [
        'ecommerce', 'e-commerce', 'online store banana',
        'online shop banana', 'shopify', 'ई-कॉमर्स', 'online selling'
    ]):
        return 'service_ecommerce'

    # ✅ SEO — 'search' akela nahi, "google search" bhi match hota tha!
    if any(k in msg for k in [
        'seo', 'seo chahiye', 'google ranking', 'google pe aana',
        'organic traffic', 'search ranking improve', 'google mein rank',
        'एसईओ', 'seo service'
    ]):
        return 'service_seo'

    # ✅ DIGITAL MARKETING
    if any(k in msg for k in [
        'digital marketing', 'social media marketing',
        'facebook ads', 'google ads', 'instagram marketing',
        'डिजिटल मार्केटिंग', 'marketing service'
    ]):
        return 'service_digital_marketing'

    # ✅ UI/UX DESIGN — 'design' akela nahi, "car design" bhi match hota!
    if any(k in msg for k in [
        'ui ux', 'ui/ux', 'website design karna', 'app design banana',
        'figma', 'डिज़ाइन बनाना', 'uiux service'
    ]):
        return 'service_uiux'

    # ✅ CUSTOM SOFTWARE
    if any(k in msg for k in [
        'custom software', 'software banana', 'saas banana',
        'enterprise software', 'automation software', 'कस्टम सॉफ्टवेयर'
    ]):
        return 'service_custom_software'

    # ✅ CLOUD / HOSTING
    if any(k in msg for k in [
        'cloud hosting', 'server setup', 'aws setup', 'azure setup',
        'website hosting chahiye', 'क्लाउड होस्टिंग'
    ]):
        return 'service_cloud'

    # ✅ CONTENT WRITING
    if any(k in msg for k in [
        'content writing', 'blog likhna', 'copywriting',
        'website content chahiye', 'कंटेंट राइटिंग'
    ]):
        return 'service_content'

    # ✅ MAINTENANCE
    if any(k in msg for k in [
        'website maintenance', 'website support chahiye',
        'website update karna', 'bug fix karna', 'वेबसाइट मेंटेनेंस'
    ]):
        return 'service_maintenance'

    # ✅ CONSULTATION
    if any(k in msg for k in [
        'business consultation', 'it consultation',
        'strategy banana', 'business advice chahiye', 'कंसल्टेशन'
    ]):
        return 'service_consultation'

    # ✅ DATA ANALYTICS
    if any(k in msg for k in [
        'data analytics', 'website analytics', 'a/b testing',
        'cro service', 'डेटा एनालिटिक्स'
    ]):
        return 'service_data'

    # ✅ ALL SERVICES — specific phrases
    if any(k in msg for k in [
        'all services', 'sab services dikhao', 'kya karte ho aap',
        'services batao', 'सभी सेवाएं', 'services list'
    ]):
        return 'all_services'

    # ✅ PRICE/BUDGET — 'cost' akela nahi, "cost of living" bhi match hota!
    if any(k in msg for k in [
        'price kya hai', 'kitna lagega', 'kitne mein banega',
        'pricing', 'budget kya hai', 'fees kya hai',
        'website ka cost', 'app ka cost', '₹', 'rupee mein', 'paisa kitna'
    ]):
        return 'budget'

    # ✅ PORTFOLIO
    if any(k in msg for k in [
        'portfolio dikhao', 'apna kaam dikhao', 'kya banaya hai',
        'examples dikhao', 'पोर्टफोलियो', 'past work'
    ]):
        return 'portfolio'

    # ✅ TECHNOLOGY STACK
    if any(k in msg for k in [
        'tech stack', 'kaunsi technology use karte', 'framework kaunsa',
        'react use karte ho', 'django use karte ho', 'टेक्नोलॉजी'
    ]):
        return 'technology'

    # ✅ CONTACT
    if any(k in msg for k in [
        'contact karna hai', 'call karna hai', 'phone number do',
        'email address kya hai', 'appointment lena hai', 'baat karni hai',
        'संपर्क करना', 'call karein'
    ]):
        return 'contact'

    # ✅ PROCESS / HOW WE WORK
    if any(k in msg for k in [
        'kaise kaam karte ho', 'process kya hai', 'kitna time lagega',
        'delivery timeline kya hai', 'project kaise shuru hoga',
        'development process'
    ]):
        return 'process'

    # ✅ PAYMENT TERMS
    if any(k in msg for k in [
        'payment kaise karein', 'advance kitna dena hoga',
        'installment milegi', 'emi milegi', 'payment terms', 'पेमेंट'
    ]):
        return 'payment'

    # ✅ WHY US — 'why' akela nahi, "why is sky blue" bhi match hota!
    if any(k in msg for k in [
        'kyun choose karein', 'aap kyun best ho', 'competitors se kya alag',
        'why websiteexpress', 'क्यों चुनें'
    ]):
        return 'why_us'

    # ✅ ROI
    if any(k in msg for k in [
        'roi kya hoga', 'return on investment', 'kitna fayda hoga',
        'business grow kaise karega', 'investment ka return'
    ]):
        return 'roi'

    # ✅ ABOUT WEBSITEEXPRESS — SIRF company ke baare mein specific sawaal
    # 'about' akela mat use karo — "about elon musk" bhi match hota tha!
    if any(k in msg for k in [
        'websiteexpress kaun hai', 'aapki company ke baare mein',
        'about websiteexpress', 'founder kaun hai', 'team kaun hai',
        'company kahan hai', 'websiteexpress के बारे में'
    ]):
        return 'about'

    # ✅ GREETINGS — Simple hi/hello
    if any(k in msg for k in [
        'hi', 'hello', 'hey', 'namaste', 'hii', 'helo',
        'good morning', 'good evening', 'नमस्ते', 'start', 'help'
    ]):
        return 'help'

    # ❌ BAAKI SAB — Groq AI handle karega
    # Elon Musk, history, general knowledge, "tell me more" — sab yahan
    # 'general' ki jagah 'ask_ai' — iska matlab: seedha Groq ko bhejo
    return 'ask_ai'


# ============================================================
# AI TERMINAL - RESPONSE HANDLERS
# ============================================================

def handle_help(language):
    if language == 'hi':
        return """🤖 नमस्ते! मैं WebsiteExpress AI Assistant हूँ!

मैं इन सवालों का जवाब दे सकता हूँ:

📦 SERVICES:
  • "web development"    → Web development details
  • "mobile app"         → Mobile app info
  • "ecommerce"          → E-commerce solutions
  • "seo"                → SEO services
  • "digital marketing"  → Marketing services
  • "all services"       → सभी services देखें

💰 PRICING:
  • "budget" / "cost"    → Pricing details
  • "payment terms"      → Payment options

📁 COMPANY INFO:
  • "portfolio"          → Our projects
  • "technology"         → Tech stack
  • "process"            → How we work
  • "why us"             → Why choose us
  • "contact"            → Contact info
  • "about"              → About company

💬 Hindi ya English - dono mein puchh sakte ho!
📞 Direct call: +91-7000748316"""
    else:
        return """🤖 Welcome to WebsiteExpress IT Solution!
I'm your AI assistant. Here's what I can help with:

📦 SERVICES:
  • "web development"    → Website services
  • "mobile app"         → App development
  • "ecommerce"          → Online store solutions
  • "seo"                → SEO services
  • "digital marketing"  → Marketing services
  • "all services"       → See all services

💰 PRICING & INFO:
  • "budget" / "cost"    → Pricing details
  • "payment terms"      → Payment options
  • "portfolio"          → Our work
  • "technology"         → Our tech stack
  • "process"            → How we work
  • "why us"             → Why choose us
  • "contact"            → Get in touch
  • "about"              → About us

💬 You can ask in Hindi or English!
📞 Direct: +91-7000748316"""


def handle_all_services(language):
    if language == 'hi':
        return """📦 WEBSITEEXPRESS - हमारी सभी SERVICES

🌐 Web Development      → ₹12,000 से शुरू
📱 Mobile App           → ₹80,000 से शुरू
🛒 E-Commerce           → ₹75,000 से शुरू
🔍 SEO Services         → ₹15,000/month से
📢 Digital Marketing    → ₹18,000/month से
🎨 UI/UX Design         → ₹15,000 से शुरू
⚙️  Custom Software      → ₹25,000 से शुरू
☁️  Cloud & Hosting      → ₹25,000 से शुरू
✍️  Content Writing      → ₹25,000/month से
🔧 Maintenance          → ₹15,000/month से
💼 Consultation         → ₹30,000 से शुरू
📊 Data Optimization    → ₹25,000/month से

🌏 India & USA clients serve करते हैं
📞 Free consultation: +91-7000748316

Kisi bhi service ke baare mein detail chahiye?
Type karo jaise: "web development" ya "mobile app" """
    else:
        return """📦 WEBSITEEXPRESS - ALL SERVICES

🌐 Web Development      → From ₹12,000
📱 Mobile App           → From ₹80,000
🛒 E-Commerce           → From ₹75,000
🔍 SEO Services         → From ₹15,000/month
📢 Digital Marketing    → From ₹18,000/month
🎨 UI/UX Design         → From ₹15,000
⚙️  Custom Software      → From ₹25,000
☁️  Cloud & Hosting      → From ₹25,000
✍️  Content Writing      → From ₹25,000/month
🔧 Maintenance          → From ₹15,000/month
💼 Consultation         → From ₹30,000
📊 Data Optimization    → From ₹25,000/month

🌏 Serving India & USA clients
📞 Free consultation: +91-7000748316

Type any service name for details!
Example: "web development" or "mobile app" """


def handle_service_detail(service_key, language):
    """Generate detailed service response"""
    svc = SERVICES_DATA.get(service_key)
    if not svc:
        return handle_all_services(language)

    name = svc['name_hi'] if language == 'hi' else svc['name']
    emoji = svc['emoji']

    response = f"{emoji} {name.upper()}\n"
    response += "━" * 45 + "\n\n"

    if language == 'hi':
        response += "📦 PACKAGES & PRICING:\n\n"
    else:
        response += "📦 PACKAGES & PRICING:\n\n"

    for pkg_name, pkg_info in svc['packages'].items():
        response += f"{'⭐ ' if 'Professional' in pkg_name or 'Growth' in pkg_name else ''}**{pkg_name}**\n"
        response += f"  💰 Price: {pkg_info['price']}\n"
        response += f"  ⏱️  Timeline: {pkg_info['timeline']}\n"
        response += f"  ✅ Features:\n"
        for feature in pkg_info['features'][:4]:
            response += f"     • {feature}\n"
        response += "\n"

    response += f"🛠️  Tech Stack: {svc['tech_stack']}\n"
    response += f"🏆 Guarantee: {svc['guarantee']}\n\n"
    response += "━" * 45 + "\n"

    if language == 'hi':
        response += "💬 Detailed quote chahiye?\nType 'contact' ya call: +91-7000748316"
    else:
        response += "💬 Want a detailed quote?\nType 'contact' or call: +91-7000748316"

    return response


def handle_budget(language):
    if language == 'hi':
        return """💰 WEBSITEEXPRESS - PRICING OVERVIEW

🌐 WEB DEVELOPMENT:
  Basic Website:         ₹12,000  (2-3 weeks)
  Professional:          ₹28,000  (4-6 weeks)
  E-Commerce:            ₹45,000+ (6-8 weeks)

📱 MOBILE APP:
  Basic App:             ₹80,000  (2-3 months)
  Professional App:      ₹1,80,000 (3-6 months)
  Enterprise App:        ₹3,50,000+ (6-12 months)

🛒 E-COMMERCE:
  Headless Platform:     ₹75,000  (6-8 weeks)
  Growth Package:        ₹1,80,000 (8-12 weeks)

🔍 SEO (Monthly):
  Strategy:              ₹15,000/month
  Growth:                ₹35,000/month

📢 DIGITAL MARKETING:
  Starter:               ₹18,000/month
  Growth:                ₹45,000/month

⚙️  CUSTOM SOFTWARE:    ₹25,000 - ₹1,00,000+

💳 PAYMENT TERMS:
  40% Advance → 35% Mid → 25% Final

📞 Free quote: +91-7000748316
💡 Kisi specific service ki detail chahiye?"""
    else:
        return """💰 WEBSITEEXPRESS - PRICING OVERVIEW

🌐 WEB DEVELOPMENT:
  Basic Website:         ₹12,000  (2-3 weeks)
  Professional:          ₹28,000  (4-6 weeks)
  E-Commerce:            ₹45,000+ (6-8 weeks)

📱 MOBILE APP:
  Basic App:             ₹80,000  (2-3 months)
  Professional App:      ₹1,80,000 (3-6 months)
  Enterprise App:        ₹3,50,000+ (6-12 months)

🛒 E-COMMERCE:
  Headless Platform:     ₹75,000  (6-8 weeks)
  Growth Package:        ₹1,80,000 (8-12 weeks)

🔍 SEO (Monthly):
  Strategy:              ₹15,000/month
  Growth:                ₹35,000/month

📢 DIGITAL MARKETING:
  Starter:               ₹18,000/month
  Growth:                ₹45,000/month

⚙️  CUSTOM SOFTWARE:    ₹25,000 - ₹1,00,000+

💳 PAYMENT: 40% Advance → 35% Mid → 25% Final

📞 Free quote: +91-7000748316
💡 Type any service name for detailed pricing!"""


def handle_portfolio(language):
    if language == 'hi':
        return """🏆 WEBSITEEXPRESS - SUCCESS STORIES

PROJECT 1: Fashion E-Commerce Store
├─ Client: Fashion Retail Company, India
├─ Service: E-Commerce Development
├─ Timeline: 8 weeks
├─ Result: Revenue ₹50L/month → ₹1Cr/month
└─ Growth: 100% revenue increase! 🚀

PROJECT 2: Real Estate Portal
├─ Client: Property Solutions, Indore
├─ Service: Web Development + SEO
├─ Timeline: 10 weeks
├─ Result: 200+ active property listings
└─ Growth: 300% organic traffic increase

PROJECT 3: Healthcare Mobile App
├─ Client: HealthTech Startup, USA
├─ Service: Mobile App (Flutter)
├─ Timeline: 4 months
├─ Result: 50,000+ active users
└─ Rating: 4.8/5 on App Store ⭐

PROJECT 4: SaaS B2B Platform
├─ Client: IT Company, Bangalore
├─ Service: Custom Software + Cloud
├─ Timeline: 6 months
├─ Result: ₹0 → ₹5L/month recurring revenue
└─ Clients: 200+ companies on platform

PROJECT 5: Restaurant Chain Website
├─ Client: Multi-city restaurant, India
├─ Service: Web + Digital Marketing
├─ Timeline: 3 weeks + ongoing marketing
├─ Result: 500% increase in online orders
└─ ROI: 10x marketing investment

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
📞 Aapka project discuss karein?
Call: +91-7000748316
Email: info@websiteexpress.in"""
    else:
        return """🏆 WEBSITEEXPRESS - SUCCESS STORIES

PROJECT 1: Fashion E-Commerce Store
├─ Client: Fashion Retail Co., India
├─ Service: E-Commerce Development
├─ Timeline: 8 weeks
├─ Result: Revenue ₹50L → ₹1Cr/month
└─ Growth: 100% revenue increase! 🚀

PROJECT 2: Real Estate Portal
├─ Client: Property Solutions, Indore
├─ Service: Web Dev + SEO
├─ Timeline: 10 weeks
├─ Result: 200+ active listings, 300% traffic

PROJECT 3: Healthcare Mobile App
├─ Client: HealthTech Startup, USA
├─ Service: Flutter Mobile App
├─ Timeline: 4 months
├─ Result: 50,000+ active users, 4.8★ rating

PROJECT 4: SaaS B2B Platform
├─ Client: IT Company, Bangalore
├─ Service: Custom Software + Cloud
├─ Timeline: 6 months
├─ Result: ₹5L/month recurring revenue

PROJECT 5: Restaurant Chain Website
├─ Client: Multi-city restaurant, India
├─ Service: Web + Digital Marketing
├─ Result: 500% online orders increase, 10x ROI

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
📞 Discuss your project?
Call: +91-7000748316
Email: info@websiteexpress.in"""


def handle_technology(language):
    if language == 'hi':
        return """🛠️ WEBSITEEXPRESS - TECHNOLOGY STACK

🎨 FRONTEND:
  React.js, Next.js, Vue.js
  ├─ क्यों: Fast, SEO-friendly, scalable
  └─ Used by: Netflix, Facebook, Airbnb

⚙️ BACKEND:
  Python (Django), Node.js, FastAPI
  ├─ क्यों: Secure, rapid development
  └─ Used by: Instagram, Pinterest

📱 MOBILE:
  Flutter, React Native
  ├─ क्यों: iOS + Android एक codebase से
  └─ 40% cost savings cross-platform

💾 DATABASE:
  PostgreSQL, MongoDB, Redis
  ├─ क्यों: Reliable, handles millions of records
  └─ ACID compliance, JSON support

☁️ CLOUD:
  AWS, Google Cloud, Azure
  ├─ क्यों: 99.9% uptime, auto-scaling
  └─ Global CDN, enterprise security

🔧 DEVOPS:
  Docker, Kubernetes, GitHub Actions
  ├─ क्यों: Zero-downtime deployments
  └─ Automated CI/CD pipeline

✅ WHY THIS STACK?
  • Netflix, Spotify, Instagram use same stack
  • Scales to millions of users
  • Fast performance & cost-effective
  • Large developer community
  • Future-proof technology"""
    else:
        return """🛠️ WEBSITEEXPRESS - TECHNOLOGY STACK

🎨 FRONTEND:
  React.js, Next.js, Vue.js, Tailwind CSS
  └─ Fast, SEO-friendly, component-based

⚙️ BACKEND:
  Python (Django), Node.js, FastAPI
  └─ Secure, rapid development, built-in admin

📱 MOBILE:
  Flutter, React Native, Swift, Kotlin
  └─ Cross-platform = 40% cost savings

💾 DATABASE:
  PostgreSQL, MongoDB, Redis
  └─ Handles millions of records, 99.9% reliable

☁️ CLOUD & HOSTING:
  AWS (EC2, RDS, S3), Google Cloud, Azure
  └─ 99.9% uptime, auto-scaling, global CDN

🔧 DEVOPS:
  Docker, Kubernetes, GitHub Actions, Terraform
  └─ Zero-downtime deployments, CI/CD pipeline

✅ WHY THIS STACK?
  • Same stack as Netflix, Spotify, Instagram
  • Scales to millions of users easily
  • Cost-effective & fast performance
  • Large community, excellent documentation
  • Proven in production for years"""


def handle_about(language):
    if language == 'hi':
        return """🏢 WEBSITEEXPRESS IT SOLUTION के बारे में

📍 Location: Indore, Madhya Pradesh, India
🌏 Clients: India & USA
📅 Founded: 2019
🌐 Website: websiteexpress.in

💡 हम क्या करते हैं:
WebsiteExpress एक full-service IT company है
जो businesses को digital success दिलाती है।

🎯 हमारी Specialties:
  • Custom Web & Mobile Development
  • E-Commerce Solutions
  • SEO & Digital Marketing
  • Cloud Infrastructure
  • Business Consultation

🏆 हमारी Strengths:
  ✅ 5+ साल का experience
  ✅ India + USA में clients
  ✅ Modern tech stack (React, Django, Flutter)
  ✅ Transparent pricing
  ✅ Post-delivery support
  ✅ Hindi + English support

📞 Contact: +91-7000748316
📧 Email: info@websiteexpress.in"""
    else:
        return """🏢 ABOUT WEBSITEEXPRESS IT SOLUTION

📍 Location: Indore, Madhya Pradesh, India
🌏 Clients: India & USA
📅 Founded: 2019
🌐 Website: websiteexpress.in

💡 What We Do:
WebsiteExpress is a full-service IT company
helping businesses achieve digital success.

🎯 Our Specialties:
  • Custom Web & Mobile Development
  • E-Commerce Solutions
  • SEO & Digital Marketing
  • Cloud Infrastructure & DevOps
  • Strategic Business Consultation

🏆 Why We Stand Out:
  ✅ 5+ years of experience
  ✅ India & USA clients
  ✅ Modern tech stack (React, Django, Flutter)
  ✅ Transparent pricing, no hidden costs
  ✅ Post-delivery support included
  ✅ Hindi + English support team

📞 Contact: +91-7000748316
📧 Email: info@websiteexpress.in"""


def handle_roi(language):
    if language == 'hi':
        return """📈 ROI - WEBSITEEXPRESS SERVICES

🌐 WEB DEVELOPMENT:
  ├─ Traffic increase: Average 150%
  ├─ Lead increase: Average 200%
  └─ Payback period: 3-6 months

📱 MOBILE APP:
  ├─ Revenue increase: Average 180%
  ├─ User retention: 65%+
  └─ Payback period: 6-12 months

🛒 E-COMMERCE:
  ├─ Revenue increase: 100-200%
  ├─ Conversion rate: 3.5% average
  └─ Payback period: 3-6 months

🔍 SEO:
  ├─ Traffic increase: 300%
  ├─ Lead increase: 250%
  └─ Payback period: 4-8 months

📢 DIGITAL MARKETING:
  ├─ Lead increase: 300%+
  ├─ ROI: 500% average
  └─ Payback period: 2-4 months

💡 Real example:
Fashion E-Commerce client:
  Investment: ₹4.5L
  Monthly revenue: ₹50L → ₹1Cr
  ROI: 2000%+ in first year!

📞 Free ROI calculation:
Call: +91-7000748316"""
    else:
        return """📈 ROI - WEBSITEEXPRESS SERVICES

🌐 WEB DEVELOPMENT:
  ├─ Traffic increase: Avg 150%
  ├─ Lead increase: Avg 200%
  └─ Payback period: 3-6 months

📱 MOBILE APP:
  ├─ Revenue increase: Avg 180%
  ├─ User retention: 65%+
  └─ Payback period: 6-12 months

🛒 E-COMMERCE:
  ├─ Revenue increase: 100-200%
  ├─ Avg conversion rate: 3.5%
  └─ Payback period: 3-6 months

🔍 SEO:
  ├─ Traffic increase: 300%
  ├─ Lead increase: 250%
  └─ Payback period: 4-8 months

📢 DIGITAL MARKETING:
  ├─ Lead increase: 300%+
  ├─ Average ROI: 500%
  └─ Payback period: 2-4 months

💡 Real example:
Fashion E-Commerce client:
  Investment: ₹4.5L
  Revenue: ₹50L → ₹1Cr/month
  ROI: 2000%+ in first year!

📞 Free ROI calculation:
Call: +91-7000748316"""


def find_faq_response(message, language):
    """Search FAQs for matching answer"""
    msg = message.lower()
    for faq in FAQS_DATA:
        if any(keyword in msg for keyword in faq['keywords']):
            return faq['answer_hi'] if language == 'hi' else faq['answer_en']
    return None


def get_default_response(language):
    if language == 'hi':
        return """🤖 क्षमा करें, मैं समझ नहीं पाया।

आप इनमें से कुछ पूछ सकते हैं:
  • "services" - सभी services
  • "web development" - website info
  • "budget" - pricing
  • "portfolio" - our work
  • "contact" - get in touch
  • "help" - full menu

📞 Direct call: +91-7000748316"""
    else:
        return """🤖 Sorry, I didn't quite understand that.

Try asking about:
  • "services" - all services
  • "web development" - website info
  • "budget" - pricing details
  • "portfolio" - our work
  • "contact" - get in touch
  • "help" - see full menu

📞 Direct: +91-7000748316"""

# ============================================================
# HELPER FUNCTIONS - DATABASE OPERATIONS
# ============================================================

def check_learned_responses(message, language):
    """
    STEP 1 - Pehle ye check karo:
    Admin ne koi nayi Q&A add ki database mein?
    
    Kaise kaam karta hai:
    - LearnedResponse table mein saari active entries dekho
    - Har entry ke keywords check karo
    - Agar user ka message kisi keyword se match kare
    - Toh wo response return karo!
    
    Example:
    Admin ne add kiya: keywords="internship,job,career"
    User ne likha: "do you offer internship?"
    Result: Admin ka response milega!
    """
    try:
        # Saari active learned responses lo
        # Priority ke hisab se - sabse important pehle
        learned = LearnedResponse.objects.filter(
            is_active=True
        ).order_by('-priority')

        msg = message.lower()

        for response in learned:
            # Keywords ki list banao
            keywords = response.get_keywords_list()

            # Check karo - koi keyword match hota hai?
            for keyword in keywords:
                if keyword in msg:
                    # Match mila! Use count badao
                    response.use_count += 1
                    response.save()

                    # Language ke hisab se response do
                    if language == 'hi' and response.response_hi:
                        return response.response_hi
                    return response.response_en

    except Exception as e:
        logger.error(f"LearnedResponse check error: {e}")

    # Koi match nahi mila
    return None


def save_conversation(user_message, ai_response, intent, language, understood, request):
    """
    Har baatceet database mein save karo
    
    Kaise kaam karta hai:
    - User ka message
    - AI ka response
    - Intent (kya samjha)
    - Language (Hindi/English)
    - Understood (samjha ya nahi)
    - User IP (optional)
    
    Ye sab Conversation table mein save hoga!
    """
    try:
        # User ka IP address lo
        x_forwarded_for = request.META.get('HTTP_X_FORWARDED_FOR')
        if x_forwarded_for:
            user_ip = x_forwarded_for.split(',')[0]
        else:
            user_ip = request.META.get('REMOTE_ADDR')

        # Database mein save karo
        Conversation.objects.create(
            user_message=user_message,
            ai_response=ai_response,
            intent=intent,
            language=language,
            understood=understood,
            user_ip=user_ip
        )

        # Daily Analytics update karo
        update_daily_analytics(intent, language, understood)

    except Exception as e:
        logger.error(f"Save conversation error: {e}")


def save_unknown_question(question):
    """
    Agar AI nahi samjha toh save karo
    
    Kaise kaam karta hai:
    - Pehle check karo - ye question pehle bhi aaya tha?
    - Agar aaya tha: frequency badao (2, 3, 4...)
    - Agar naya hai: naya entry banao
    
    Admin panel mein dikh jaayega:
    "Ye question 5 baar pucha gaya - answer do!"
    """
    try:
        question_lower = question.lower().strip()

        # Check karo - ye question pehle aaya tha?
        existing = UnknownQuestion.objects.filter(
            question__icontains=question_lower
        ).first()

        if existing:
            # Pehle se hai - frequency badao
            existing.frequency += 1
            existing.last_asked = timezone.now()
            existing.save()
        else:
            # Naya question - save karo
            UnknownQuestion.objects.create(
                question=question,
                frequency=1,
                first_asked=timezone.now(),
                last_asked=timezone.now()
            )

    except Exception as e:
        logger.error(f"Save unknown question error: {e}")




def update_daily_analytics(intent, language, understood):
    """
    Roz ka report automatically update hota rahega
    
    Kaise kaam karta hai:
    - Aaj ki date lo
    - Agar aaj ka record hai - update karo
    - Agar nahi hai - naya banao
    """
    try:
        today = timezone.now().date()

        # Aaj ka record lo ya banao
        analytics, created = DailyAnalytics.objects.get_or_create(
            date=today,
            defaults={
                'total_conversations': 0,
                'understood_count': 0,
                'not_understood_count': 0,
                'hindi_users': 0,
                'english_users': 0,
                'top_intent': intent
            }
        )

        # Numbers update karo
        analytics.total_conversations += 1

        if understood:
            analytics.understood_count += 1
        else:
            analytics.not_understood_count += 1

        if language == 'hi':
            analytics.hindi_users += 1
        else:
            analytics.english_users += 1

        analytics.top_intent = intent
        analytics.save()

    except Exception as e:
        logger.error(f"Analytics update error: {e}")


# ============================================================
# MAIN AI TERMINAL API ENDPOINT
# ============================================================

@csrf_exempt
@require_http_methods(["POST"])
def ai_reply(request):
    """
    Main AI Terminal API - WebsiteExpress
    
    Flow:
    1. User ka message lo
    2. Pehle LearnedResponse check karo (Admin ka data)
    3. Intent detect karo
    4. Response banao
    5. Database mein save karo
    6. Response bhejo
    """
    try:
        data = json.loads(request.body)
        user_message = data.get('message', '').strip()
        language = data.get('language', 'en')
        history = data.get('history', [])  # Frontend se pichli conversation aayegi

        # Language normalize karo
        if language not in ['en', 'hi', 'mix']:
            language = 'en'

        # Auto-detect: agar user ne Hindi script mein likha hai
        # Hindi Unicode range: ऀ-ॿ (Devanagari script)
        hindi_chars = sum(1 for c in user_message if 'ऀ' <= c <= 'ॿ')
        if hindi_chars > 1:
            # Pure Hindi script detected — override to 'hi'
            language = 'hi'

        # local_lang — handle_*() functions ke liye
        # mix mode mein English base, Groq Hinglish dega
        local_lang = 'hi' if language == 'hi' else 'en'

        if not user_message:
            return JsonResponse({'ok': False, 'error': 'Message required'}, status=400)

        # ─────────────────────────────────────────
        # STEP 1: Pehle Admin ka data check karo
        # Agar admin ne koi nayi Q&A add ki hai
        # toh wo pehle use karo!
        # ─────────────────────────────────────────
        learned_response = check_learned_responses(user_message, language)

        if learned_response:
            # Admin ka response mila!
            save_conversation(
                user_message=user_message,
                ai_response=learned_response,
                intent='learned_response',
                language=language,
                understood=True,
                request=request
            )
            return JsonResponse({
                'ok': True,
                'reply': learned_response,
                'source': 'learned'
            }, status=200)

 # ─────────────────────────────────────────
        # STEP 1.5: VERIFIED Cache check karo
        # Agar pehle ye sawaal aaya tha aur admin ne
        # verify kiya tha — seedha wahi answer do!
        # API call nahi hogi = Fast + Free!
        # ─────────────────────────────────────────
        cached_answer = get_cached_answer(user_message, language)
        if cached_answer:
            save_conversation(
                user_message=user_message,
                ai_response=cached_answer,
                intent='cache_hit',
                language=language,
                understood=True,
                request=request
            )
            return JsonResponse({
                'ok': True,
                'reply': cached_answer,
                'source': 'verified_cache'
            }, status=200)

        # ─────────────────────────────────────────
        # STEP 2: Normal intent detection
        # ─────────────────────────────────────────
        intent = detect_intent(user_message)
        logger.info(f"Intent: {intent} | Message: {user_message[:50]}")

        # ─────────────────────────────────────────
        # STEP 3: Response banao
        # ─────────────────────────────────────────
        understood = True  # By default AI samjha

        if intent == 'help':
            response = handle_help(local_lang)
        elif intent == 'all_services':
            response = handle_all_services(local_lang)
        elif intent == 'service_web':
            response = handle_service_detail('web_development', local_lang)
        elif intent == 'service_mobile':
            response = handle_service_detail('mobile_app', local_lang)
        elif intent == 'service_ecommerce':
            response = handle_service_detail('ecommerce', local_lang)
        elif intent == 'service_seo':
            response = handle_service_detail('seo', local_lang)
        elif intent == 'service_digital_marketing':
            response = handle_service_detail('digital_marketing', local_lang)
        elif intent == 'service_uiux':
            response = handle_service_detail('uiux_design', local_lang)
        elif intent == 'service_custom_software':
            response = handle_service_detail('custom_software', local_lang)
        elif intent == 'service_cloud':
            response = handle_service_detail('cloud_hosting', local_lang)
        elif intent == 'service_content':
            response = handle_service_detail('content_writing', local_lang)
        elif intent == 'service_maintenance':
            response = handle_service_detail('maintenance', local_lang)
        elif intent == 'service_consultation':
            response = handle_service_detail('consultation', local_lang)
        elif intent == 'service_data':
            response = handle_service_detail('data_optimization', local_lang)
        elif intent == 'budget':
            response = handle_budget(local_lang)
        elif intent == 'portfolio':
            response = handle_portfolio(local_lang)
        elif intent == 'technology':
            response = handle_technology(local_lang)
        elif intent == 'about':
            response = handle_about(local_lang)
        elif intent == 'roi':
            response = handle_roi(local_lang)
        elif intent in ['contact', 'process', 'payment', 'why_us']:
            faq_response = find_faq_response(user_message, local_lang)
            response = faq_response if faq_response else handle_help(local_lang)
        elif intent == 'ask_ai':
            # General question — Groq handle karega
            ai_answer, ai_source = ask_ai(user_message, language, history)
            if ai_answer:
                response = ai_answer
                save_ai_response_to_db(user_message, ai_answer, language)
            else:
                understood = False
                response = get_default_response(local_lang)
                save_unknown_question(user_message)
        else:
            # FAQ try karo
            faq_response = find_faq_response(user_message, local_lang)
            if faq_response:
                response = faq_response
            else:
                # Last resort — Groq try karo
                ai_answer, ai_source = ask_ai(user_message, language, history)
                if ai_answer:
                    response = ai_answer
                    save_ai_response_to_db(user_message, ai_answer, language)
                else:
                    understood = False
                    response = get_default_response(local_lang)
                    save_unknown_question(user_message)

        # ─────────────────────────────────────────
        # STEP 4: Conversation save karo
        # ─────────────────────────────────────────
        save_conversation(
            user_message=user_message,
            ai_response=response,
            intent=intent,
            language=language,
            understood=understood,
            request=request
        )

        # ─────────────────────────────────────────
        # STEP 5: Response bhejo user ko
        # ─────────────────────────────────────────
        return JsonResponse({
            'ok': True,
            'reply': response,
            'source': intent
        }, status=200)

    except json.JSONDecodeError:
        return JsonResponse({'ok': False, 'error': 'Invalid JSON'}, status=400)
    except Exception as e:
        logger.error(f"AI Reply Error: {str(e)}")
        return JsonResponse({'ok': False, 'error': str(e)}, status=500)
    

def download_pdf(request, id):
    """
    Report ka PDF generate karke download karwao.
    WeasyPrint use karta hai — pehle install karo: pip install weasyprint
    """
    try:
        from weasyprint import HTML as WeasyprintHTML
        from django.http import HttpResponse
 
        diagnosis = BusinessDiagnosis.objects.get(id=id)
 
        # HTML content banao
        html_content = f"""
        <!DOCTYPE html>
        <html>
        <head>
            <meta charset='UTF-8'>
            <style>
                body {{ font-family: Arial; margin: 40px; color: #333; }}
                h1 {{ color: #1E3A5F; }}
                h2 {{ color: #2E75B6; }}
                .score {{ font-size: 48px; font-weight: bold; color: #2563eb; }}
                .report {{ white-space: pre-wrap; line-height: 1.8; }}
            </style>
        </head>
        <body>
            <h1>Business Health Report — WebsiteExpress</h1>
            <h2>{diagnosis.business_name}</h2>
            <p><strong>Score:</strong> <span class='score'>{diagnosis.overall_score}/100</span></p>
            <p><strong>Grade:</strong> {diagnosis.grade}</p>
            <p><strong>City:</strong> {diagnosis.city}</p>
            <p><strong>Date:</strong> {diagnosis.created_at.strftime('%d %B %Y')}</p>
            <hr>
            <div class='report'>
                {diagnosis.generated_report or 'Report not available'}
            </div>
            <hr>
            <p><em>Generated by WebsiteExpress IT Solution — websiteexpress.in</em></p>
        </body>
        </html>
        """
 
        # HTML se PDF banao
        pdf_bytes = WeasyprintHTML(string=html_content).write_pdf()
 
        # Response mein PDF bhejo
        response = HttpResponse(pdf_bytes, content_type='application/pdf')
        response['Content-Disposition'] = f'attachment; filename="report_{id}.pdf"'
        return response
 
    except ImportError:
        # WeasyPrint installed nahi hai — browser print redirect karo
        from django.http import HttpResponseRedirect
        return HttpResponseRedirect(f'/report/{id}/?print=1')
 
    except BusinessDiagnosis.DoesNotExist:
        from django.http import Http404
        raise Http404('Report nahi mili')


        # HTML se PDF banao
        pdf_bytes = WeasyprintHTML(string=html_content).write_pdf()

        # Response mein PDF bhejo
        response = HttpResponse(pdf_bytes, content_type='application/pdf')
        response['Content-Disposition'] = f'attachment; filename="report_{id}.pdf"'
        return response

    except ImportError:
        # WeasyPrint installed nahi hai - browser print redirect karo
        from django.http import HttpResponseRedirect
        return HttpResponseRedirect(f'/report/{id}/?print=1')

    except BusinessDiagnosis.DoesNotExist:
        from django.http import Http404
        raise Http404('Report nahi mili')