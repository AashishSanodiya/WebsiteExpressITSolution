from django.shortcuts import render, get_object_or_404
from django.http import JsonResponse
from django.views.decorators.http import require_http_methods
from django.views.decorators.csrf import csrf_exempt
import json
from google import genai
from portfolios.models import Portfolio, ProjectTechnology, ProjectResult, ProjectImage
from .utils import conversation_memory, rate_limiter, print_memory_stats
import os
import logging

logger = logging.getLogger(__name__)

# ===== GEMINI API SETUP =====
GEMINI_API_KEY = os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY") or "AIzaSyBjDb-TpvAUwlmLtURKSCZp2lRb-U35baE"

GEMINI_AVAILABLE = False
GEMINI_CLIENT = None

if GEMINI_API_KEY and GEMINI_API_KEY.startswith("AIzaSy"):
    try:
        GEMINI_CLIENT = genai.Client(api_key=GEMINI_API_KEY)
        GEMINI_AVAILABLE = True
        logger.info("[SUCCESS] Gemini API configured!")
        print("[SUCCESS] Gemini API configured!")
    except Exception as e:
        logger.error(f"[ERROR] Gemini config failed: {e}")
        print(f"[ERROR] Gemini config failed: {e}")
        GEMINI_AVAILABLE = False
        GEMINI_CLIENT = None
else:
    logger.warning("[WARNING] GEMINI_API_KEY not valid, will use enhanced LLM service!")
    print("[WARNING] GEMINI_API_KEY not valid, will use enhanced LLM service!")

# Try to import enhanced LLM service as fallback
try:
    import sys
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(__file__)), 'ai_core'))
    from ai_core.llm_service_enhanced import get_enhanced_llm_service
    ENHANCED_LLM_AVAILABLE = True
    logger.info("[SUCCESS] Enhanced LLM service available as fallback")
except ImportError as e:
    ENHANCED_LLM_AVAILABLE = False
    logger.warning(f"Enhanced LLM service not available: {e}")

# ===== WEBSITE DATA =====
WEBSITE_DATA = {
    "services": [
        {
            "name": "Website Development",
            "keywords": ["website", "web development", "webdev", "wordpress", "php", "react", "website banao"],
            "description": "Professional website design aur development",
            "price": "₹15,000 se shuru",
            "details": "WordPress, PHP, React - fast, responsive, SEO-friendly"
        },
        {
            "name": "SEO Services",
            "keywords": ["seo", "google ranking", "search engine", "optimization", "seo services"],
            "description": "Google pe #1 ranking paao",
            "price": "₹10,000/month se",
            "details": "On-page SEO, technical SEO, link building, keyword research"
        },
        {
            "name": "Mobile App Development",
            "keywords": ["mobile app", "app development", "ios", "android", "react native", "flutter", "app banao"],
            "description": "iOS aur Android apps",
            "price": "₹1,00,000 se",
            "details": "React Native, Flutter, native apps - high performance"
        },
        {
            "name": "Digital Marketing",
            "keywords": ["digital marketing", "marketing", "social media", "facebook", "instagram", "google ads", "content marketing"],
            "description": "Social media, Google Ads, Email marketing",
            "price": "₹15,000/month se",
            "details": "Facebook, Instagram, LinkedIn, Google Ads, Email marketing"
        },
        {
            "name": "E-Commerce Solutions",
            "keywords": ["ecommerce", "online store", "shopping cart", "payment gateway", "woocommerce"],
            "description": "Online store setup aur management",
            "price": "₹75,000 se",
            "details": "Shopping cart, payment gateway, inventory management, product listings"
        },
        {
            "name": "Business Development",
            "keywords": ["business development", "business growth", "consulting", "strategy", "business plan"],
            "description": "Business growth strategies aur consulting",
            "price": "Customized",
            "details": "Market research, lead generation, business strategy, client relationship"
        },
        {
            "name": "Cloud Hosting",
            "keywords": ["hosting", "cloud", "server", "aws", "deployment", "hosting service"],
            "description": "Cloud hosting aur server management",
            "price": "Customized",
            "details": "AWS, Google Cloud, secure hosting, 24/7 uptime guarantee"
        }
    ],
    "company": {
        "name": "WebsiteExpress IT Solution",
        "phone": "+91-7000748316",
        "email": "info@websiteexpress.in",
        "location": "Chhindwara, Madhya Pradesh & Indore",
        "website": "websiteexpress.in",
        "projects": "50+",
        "clients": "100+",
        "experience": "5+ years",
        "hours": "Mon-Sat 9 AM - 6 PM IST",
        "support": "24/7 Available",
        "about": "Leading IT company providing web development, mobile apps, SEO, digital marketing services in India and USA"
    }
}

# ===== PORTFOLIO VIEWS =====

@require_http_methods(["GET"])
def portfolio_list(request):
    """Portfolio list page - sab portfolios dikhata hai"""
    try:
        portfolios = Portfolio.objects.filter(is_active=True).order_by('-year', '-created_at')
        return render(request, 'pages/portfolio_detail.html', {
            'portfolios': portfolios
        })
    except Exception as e:
        logger.error(f"Portfolio list error: {e}")
        return render(request, 'pages/portfolio_detail.html', {
            'portfolios': [],
            'error': str(e)
        })


@require_http_methods(["GET"])
def portfolio_api(request):
    """✅ Portfolio List API - JSON format mein sab portfolios"""
    try:
        print('[API] Fetching portfolio data...')
        
        portfolios = Portfolio.objects.filter(is_active=True).order_by('-year', '-created_at')
        
        print(f'[API] Found {portfolios.count()} portfolios')
        
        portfolio_list = []
        for portfolio in portfolios:
            technologies = list(portfolio.technologies.all().values_list('name', flat=True))
            results = list(portfolio.results.all().values('metric', 'label'))
            
            featured_image_url = None
            if portfolio.featured_image:
                try:
                    featured_image_url = request.build_absolute_uri(portfolio.featured_image.url)
                except:
                    featured_image_url = portfolio.featured_image.url
            
            portfolio_data = {
                'id': portfolio.id,
                'title': portfolio.title,
                'slug': portfolio.slug,
                'category': portfolio.category,
                'project_type': portfolio.project_type,
                'year': portfolio.year,
                'featured_image': featured_image_url,
                'short_description': portfolio.short_description,
                'full_description': portfolio.full_description,
                'project_link': portfolio.project_link,
                'video_url': portfolio.video_url,
                'technologies': technologies,
                'results': results,
                'is_featured': portfolio.is_featured,
            }
            portfolio_list.append(portfolio_data)
        
        print(f'[API] Returning {len(portfolio_list)} portfolios')
        
        return JsonResponse({
            'success': True,
            'status': 'ok',
            'count': len(portfolio_list),
            'data': portfolio_list,
            'results': portfolio_list
        })
        
    except Exception as e:
        print(f'[ERROR] Portfolio API: {str(e)}')
        import traceback
        traceback.print_exc()
        
        return JsonResponse({
            'success': False,
            'error': str(e)
        }, status=500)


@require_http_methods(["GET"])
def portfolio_detail_api(request, id):
    """✅ Individual Portfolio Detail API"""
    try:
        portfolio = Portfolio.objects.prefetch_related(
            'technologies',
            'results',
            'gallery_images'
        ).get(id=id, is_active=True)
        
        # Image URL banana
        image_url = ""
        if portfolio.featured_image:
            try:
                image_url = request.build_absolute_uri(portfolio.featured_image.url)
            except:
                image_url = portfolio.featured_image.url if portfolio.featured_image else ""
        
        # Tech Stack nikalo
        tech_stack = list(portfolio.technologies.all().values_list('name', flat=True))
        
        # Results nikalo
        results = [
            {'metric': r.metric, 'label': r.label}
            for r in portfolio.results.all()
        ]
        
        # Gallery images nikalo
        gallery_images = [
            {
                'image': request.build_absolute_uri(img.image.url) if img.image else '',
                'caption': img.caption
            }
            for img in portfolio.gallery_images.all()
        ]
        
        # Data JSON mein return karo
        data = {
            'success': True,
            'portfolio': {
                'id': portfolio.id,
                'title': portfolio.title,
                'slug': portfolio.slug,
                'category': portfolio.category,
                'project_type': portfolio.project_type,
                'year': portfolio.year,
                'featured_image': image_url,
                'short_description': portfolio.short_description,
                'full_description': portfolio.full_description,
                'project_link': portfolio.project_link or '',
                'video_url': portfolio.video_url or '',
            },
            'technologies': tech_stack,
            'results': results,
            'gallery_images': gallery_images,
        }
        
        return JsonResponse(data)
    
    except Portfolio.DoesNotExist:
        return JsonResponse({
            'success': False,
            'error': 'Portfolio not found'
        }, status=404)
    except Exception as e:
        logger.error(f"Portfolio detail API error: {e}")
        return JsonResponse({
            'success': False,
            'error': str(e)
        }, status=500)


def portfolio_detail_view(request, id):
    """✅ Django Template View - Portfolio detail page render karta hai"""
    try:
        portfolio = Portfolio.objects.prefetch_related(
            'technologies',
            'results',
            'gallery_images'
        ).get(id=id, is_active=True)
        
        # Tech stack
        technologies = list(portfolio.technologies.all().values_list('name', flat=True))
        
        # Results
        results = list(portfolio.results.all().values('metric', 'label'))
        
        # Gallery images
        gallery_images = list(portfolio.gallery_images.all().values('image', 'caption'))
        
        context = {
            'portfolio': portfolio,
            'technologies': technologies,
            'results': results,
            'gallery_images': gallery_images,
        }
        
        return render(request, 'portfolios/portfolio_detail_view.html', context)
    
    except Portfolio.DoesNotExist:
        return render(request, 'pages/404.html', {
            'message': 'Portfolio not found'
        }, status=404)
    except Exception as e:
        logger.error(f"Portfolio detail view error: {e}")
        return render(request, 'pages/500.html', {
            'message': str(e)
        }, status=500)


# ===== SEARCH & KNOWLEDGE BASE =====

def get_fallback_response(user_message):
    """Fallback response when AI services fail"""
    msg = user_message.lower()
    
    if any(kw in msg for kw in ['price', 'cost', 'pricing', 'budget', 'quote', 'rate']):
        return """**WebsiteExpress IT Solution - Pricing Overview**

**Web Development:** Starting from ₹12,000 (Basic 2-3 weeks) to ₹45,000+ (E-Commerce 6-8 weeks)
**Mobile App Development:** ₹80,000 (Basic) to ₹3,50,000+ (Enterprise)
**E-Commerce Solutions:** ₹75,000 to custom pricing
**SEO Services:** ₹15,000/month (Strategy) to ₹35,000/month (Growth)
**Digital Marketing:** ₹18,000/month to ₹45,000/month
**UI/UX Design:** ₹15,000 to custom pricing
**Custom Software:** ₹25,000 to ₹1,00,000+
**Cloud & Hosting:** ₹25,000 setup
**Content Writing:** ₹25,000/month
**Website Maintenance:** ₹15,000/month
**Business Consultation:** ₹30,000
**Data Optimization:** ₹25,000/month

**Payment Terms:** 40% advance → 35% mid-project → 25% on delivery

For custom quotes: **Call +91-7000748316** or email **info@websiteexpress.in**"""
    
    elif any(kw in msg for kw in ['contact', 'phone', 'email', 'address', 'location']):
        return """**WebsiteExpress IT Solution - Contact Information**

**Phone:** +91-7000748316
**Email:** info@websiteexpress.in
**Website:** https://websiteexpress.in
**Location:** Chhindwara, Madhya Pradesh & Indore
**Hours:** Mon-Sat 9 AM - 6 PM IST
**Support:** 24/7 Available

**About Us:**
- 5+ years experience
- 50+ successful projects
- 100+ happy clients
- 95% client retention
- Serving India & USA markets"""
    
    elif any(kw in msg for kw in ['service', 'what do you do', 'offerings']):
        return """**WebsiteExpress IT Solution - Our Services**

**1. Website Development** - Full-stack, React/Next.js, Django, E-commerce
**2. Mobile App Development** - Flutter, React Native, iOS/Android
**3. Digital Marketing** - SEO, SEM, Social Media, Google Ads
**4. AI/ML Solutions** - Custom models, Predictive analytics, MLOps
**5. IoT & Data** - Hardware integration, Big data, BI dashboards
**6. Custom Software** - Enterprise SaaS, APIs, Cloud-native apps

**Contact:** +91-7000748316 | info@websiteexpress.in"""
    
    else:
        return """**Hello! I'm your AI assistant from WebsiteExpress IT Solution.**

I'm currently experiencing technical issues with my AI models, but I can still help you with:

🌐 **Web Development** - Websites from ₹12,000
📱 **Mobile Apps** - From ₹80,000
📊 **SEO & Marketing** - From ₹15,000/month
🤖 **AI/ML Solutions** - Custom models & analytics
🔧 **IoT & Data** - Hardware, Big data, BI

**Quick Contact:**
📞 **+91-7000748316**
📧 **info@websiteexpress.in**
🌐 **websiteexpress.in**

**Please try your question again or contact us directly!**"""


def search_website_knowledge(query):
    """Website ke data mein se answer dhundo"""
    query_lower = query.lower()
    results = []
    
    # Service search
    for service in WEBSITE_DATA["services"]:
        for keyword in service.get("keywords", []):
            if keyword in query_lower:
                results.append({
                    "type": "service",
                    "title": service["name"],
                    "content": f"**{service['description']}**\n\n**Price:** {service['price']}\n\n**Details:** {service['details']}"
                })
                break
    
    # Company info search
    if any(word in query_lower for word in ["contact", "phone", "email", "address", "location", "websiteexpress", "chhindwara", "hours", "support", "about us"]):
        company = WEBSITE_DATA["company"]
        results.append({
            "type": "company",
            "title": "📞 Contact Information",
            "content": f"""**Company:** {company['name']}
**Phone:** {company['phone']}
**Email:** {company['email']}
**Location:** {company['location']}
**Website:** {company['website']}

**About:**
- Projects: {company['projects']}
- Clients: {company['clients']}
- Experience: {company['experience']}
- Support Hours: {company['hours']}
- Emergency Support: {company['support']}

**Description:** {company['about']}"""
        })
    
    # Pricing search
    if any(word in query_lower for word in ["price", "cost", "pricing", "rate", "budget", "charges", "investment"]):
        pricing_content = "**WebsiteExpress Pricing:**\n\n"
        for service in WEBSITE_DATA["services"]:
            pricing_content += f"• {service['name']}: {service['price']}\n"
        results.append({
            "type": "pricing",
            "title": "💰 Pricing Information",
            "content": pricing_content + "\n*For custom quotes, contact us at +91-7000748316*"
        })
    
    return results


def get_gemini_response(user_message, conversation_history):
    """Google Gemini API se response lo"""
    try:
        if not GEMINI_AVAILABLE or GEMINI_CLIENT is None:
            logger.error("[ERROR] Gemini not configured!")
            print("[ERROR] Gemini not configured!")
            return None
        
        print(f"[GEMINI] Initializing model...")
        
        model_name = 'gemini-2.5-flash'
        
        # Try models in order of preference
        for model_name in ['gemini-2.5-flash', 'gemini-2.0-flash', 'gemini-1.5-pro']:
            try:
                # Test if model works
                test_response = GEMINI_CLIENT.models.generate_content(
                    model=model_name,
                    contents="test"
                )
                print(f"[OK] Using {model_name}")
                break
            except Exception as e:
                print(f"[WARN] {model_name} failed: {e}")
                continue
        else:
            logger.error("[ERROR] All models failed")
            print("[ERROR] All models failed")
            return None
        
        system_prompt = """You are WebsiteExpress IT Solution's expert AI Assistant.

ABOUT WEBSITEEXPRESS:
- Located in Chhindwara, MP & Indore
- Serves India and USA markets
- 5+ years experience with 50+ projects and 100+ clients
- Services: Web Development, SEO, Digital Marketing, Mobile Apps, E-Commerce, Business Consulting
- Contact: +91-7000748316 | info@websiteexpress.in

YOUR ROLE:
1. Answer questions about web development, SEO, digital marketing, mobile apps
2. Provide accurate information about WebsiteExpress services and pricing
3. Give professional and friendly responses
4. Respond in both English and Hindi as needed
5. Be conversational and engaging
6. Provide detailed, well-structured answers with formatting

TONE: Professional yet friendly, helpful, informative"""
        
        conversation_text = ""
        if conversation_history and len(conversation_history) > 0:
            conversation_text = "\n\n--- PREVIOUS CONVERSATION CONTEXT ---\n"
            for msg in conversation_history[-10:]:
                role = "Customer" if msg.get("role") == "user" else "Assistant"
                content = msg.get('content', '')
                if len(content) > 300:
                    content = content[:300] + "..."
                conversation_text += f"\n{role}: {content}"
            conversation_text += "\n--- END CONTEXT ---\n"
        
        full_prompt = f"""{system_prompt}

{conversation_text}

Current Question: {user_message}

Provide a detailed and helpful answer."""
        
        print(f"📤 [GEMINI] Sending: {user_message[:50]}...")
        
        from google.genai import types
        
        response = GEMINI_CLIENT.models.generate_content(
            model=model_name,
            contents=full_prompt,
            config=types.GenerateContentConfig(
                temperature=0.7,
                max_output_tokens=2048,
            )
        )
        
        if response and response.text and len(response.text.strip()) > 10:
            print(f"[OK] [GEMINI] Got response: {response.text[:60]}...")
            return response.text
        else:
            print("[ERROR] [GEMINI] Empty response")
            return None
            
    except Exception as e:
        logger.error(f"[ERROR] Gemini Exception: {str(e)}")
        print(f"[ERROR] Gemini Exception: {str(e)}")
        import traceback
        traceback.print_exc()
        
        # Fallback to Enhanced LLM Service
        if ENHANCED_LLM_AVAILABLE:
            print("[FALLBACK] Trying Enhanced LLM Service...")
            try:
                import asyncio
                llm_service = get_enhanced_llm_service()
                
                # Build conversation history for enhanced service
                history = []
                if conversation_history:
                    for msg in conversation_history[-10:]:
                        role = "user" if msg.get("role") == "user" else "assistant"
                        history.append({"role": role, "content": msg.get("content", "")})
                
                async def get_enhanced_response():
                    response = await llm_service.generate_response(
                        user_message=user_message,
                        session_id="portfolio_chat",
                        stream=False,
                        use_rag=True,
                        temperature=0.7,
                        max_tokens=2048
                    )
                    return response.content
                
                loop = asyncio.new_event_loop()
                asyncio.set_event_loop(loop)
                try:
                    response_text = loop.run_until_complete(get_enhanced_response())
                    loop.close()
                except RuntimeError:
                    response_text = asyncio.run(get_enhanced_response())
                
                if response_text and len(response_text.strip()) > 10:
                    print(f"[OK] [ENHANCED LLM] Got response: {response_text[:60]}...")
                    return response_text
            except Exception as e2:
                logger.error(f"[ERROR] Enhanced LLM fallback failed: {e2}")
                print(f"[ERROR] Enhanced LLM fallback failed: {e2}")
        
        return None


# ===== PAGE VIEWS =====

def index(request):
    return render(request, 'pages/index.html')

def auth(request):
    return render(request, 'pages/auth.html')

def contact(request):
    if request.method == 'POST':
        try:
            data = json.loads(request.body)
            return JsonResponse({'status': 'success', 'message': 'Message received'})
        except Exception as e:
            return JsonResponse({'status': 'error', 'message': str(e)}, status=400)
    return render(request, 'pages/contact.html')

def portfolio_detail(request, id=None):
    """
    Portfolio list page ya detail page
    /portfolio/ → List (sab portfolios)
    /portfolio/1/ → Detail (ek portfolio)
    """
    from portfolios.models import Portfolio
    import logging
    logger = logging.getLogger(__name__)
    
    if id:
        # ✅ DETAIL PAGE - ek specific portfolio
        try:
            portfolio = Portfolio.objects.prefetch_related(
                'technologies',
                'results',
                'gallery_images'
            ).get(id=id, is_active=True)
            
            # Technologies nikalo
            technologies = list(portfolio.technologies.all().values_list('name', flat=True))
            
            # Results nikalo
            results = list(portfolio.results.all().values('metric', 'label'))
            
            # Gallery images nikalo
            gallery_images = list(portfolio.gallery_images.all().values('image', 'caption'))
            
            context = {
                'portfolio': portfolio,
                'technologies': technologies,
                'results': results,
                'gallery_images': gallery_images,
            }
            
            # ✅ Use existing portfolio_detail.html template
            # (same template as list, but with id in context it shows detail view)
            return render(request, 'pages/portfolio_detail.html', context)
        
        except Portfolio.DoesNotExist:
            # Agar portfolio nahi mile
            context = {
                'error': 'Portfolio not found',
                'portfolios': []
            }
            return render(request, 'pages/portfolio_detail.html', context, status=404)
        
        except Exception as e:
            logger.error(f"Portfolio detail error: {e}")
            # Error case mein bhi same template use karo
            context = {
                'error': str(e),
                'portfolios': []
            }
            return render(request, 'pages/portfolio_detail.html', context, status=500)
    
    else:
        # ✅ LIST PAGE - sab portfolios
        try:
            portfolios = Portfolio.objects.filter(is_active=True).order_by('-year', '-created_at')
            context = {
                'portfolios': portfolios
            }
            return render(request, 'pages/portfolio_detail.html', context)
        
        except Exception as e:
            logger.error(f"Portfolio list error: {e}")
            context = {
                'error': str(e),
                'portfolios': []
            }
            return render(request, 'pages/portfolio_detail.html', context)

def services(request):
    return render(request, 'pages/services.html')

def about(request):
    return render(request, 'pages/about.html')

def service_detail_businessdevelopment(request):
    return render(request, 'pages/service_detail_businessdevelopment.html')

def service_detail_cloudhosting(request):
    return render(request, 'pages/service_detail_cloudehosting.html')

def service_detail_customsoftwaredevelopment(request):
    return render(request, 'pages/service_detail_customsoftwaredevlopment.html')

def service_detail_DigitalMarketing(request):
    return render(request, 'pages/service_detail_DigitalMarketing.html')

def service_detail_ecommerce(request):
    return render(request, 'pages/service_detail_ecommerce.html')

def service_detail_mobileapp(request):
    return render(request, 'pages/service_detail_mobileapp.html')

def service_detail_seo_digitalmarketing(request):
    return render(request, 'pages/service_detail_seo_digitalmarketing.html')

def service_detail_uiuxdesign(request):
    return render(request, 'pages/service_detail_uiuxdesign.html')

def service_detail_webdevelopment(request):
    return render(request, 'pages/service_detail_webdevlopment.html')

def service_detail_data_optimization(request):
    return render(request, 'pages/service_detail_data_optimization.html')

def service_detail_consultation(request):
    return render(request, 'pages/service_detail_consultation.html')

def service_detail_contentwriting(request):
    return render(request, 'pages/service_detail_contentwriting.html')

def service_detail_maintainance_support(request):
    return render(request, 'pages/service_detail_maintainance_support.html')

def terminalaai(request):
    return render(request, 'pages/terminalai.html')


# ===== AI TERMINAL ENDPOINTS =====

@csrf_exempt
@require_http_methods(["POST"])
def ai_terminal_response(request):
    """✅ MAIN ENDPOINT - /api/ai-reply"""
    try:
        data = json.loads(request.body)
        user_message = data.get('message', '').strip()
        session_id = data.get('session_id', '')
        
        print(f"\n{'='*60}")
        print(f"[REQUEST] Session: {session_id}")
        print(f"[MESSAGE] {user_message[:70]}...")
        print(f"{'='*60}")
        
        if not user_message:
            return JsonResponse({
                'ok': False, 
                'error': '❌ Message empty hai!'
            }, status=400)
        
        if not session_id:
            return JsonResponse({
                'ok': False, 
                'error': '❌ Session ID missing!'
            }, status=400)
        
        print("\n[STEP 0] Checking rate limit...")
        if not rate_limiter.is_allowed(session_id):
            logger.warning(f"Rate limit exceeded for {session_id}")
            return JsonResponse({
                'ok': False, 
                'error': 'Thoda wait karo! Boht jaldi questions pooch rahe ho :)'
            }, status=429)
        
        print("[OK] Rate limit OK")
        
        print("\n[STEP 1] Searching website knowledge...")
        website_results = search_website_knowledge(user_message)
        
        if website_results:
            print(f"[OK] Found {len(website_results)} match(es)!")
            
            response_text = "\n\n".join([
                f"**{result['title']}**\n{result['content']}" 
                for result in website_results
            ])
            
            conversation_memory.add_message(session_id, 'user', user_message)
            conversation_memory.add_message(session_id, 'assistant', response_text)
            
            print_memory_stats(session_id)
            
            return JsonResponse({
                'ok': True,
                'reply': response_text,
                'message': response_text,
                'source': 'website_knowledge'
            })
        
        print("[WARN] No website match, going to Gemini AI...")
        
        print("\n[STEP 2] Loading conversation history...")
        conversation_history = conversation_memory.get_history(session_id)
        print(f"[OK] Got {len(conversation_history)} previous messages")
        
        print("\n[STEP 3] Calling Gemini AI...")
        ai_response = get_gemini_response(user_message, conversation_history)
        
        if ai_response and len(ai_response.strip()) > 10:
            print("[OK] [STEP 3] Got valid response!")
            
            conversation_memory.add_message(session_id, 'user', user_message)
            conversation_memory.add_message(session_id, 'assistant', ai_response)
            
            print_memory_stats(session_id)
            
            return JsonResponse({
                'ok': True,
                'reply': ai_response,
                'message': ai_response,
                'source': 'gemini_ai'
            })
        else:
            print("[ERROR] [STEP 3] Invalid/empty response from Gemini")
            # Fallback response when AI fails
            fallback_response = get_fallback_response(user_message)
            conversation_memory.add_message(session_id, 'user', user_message)
            conversation_memory.add_message(session_id, 'assistant', fallback_response)
            
            return JsonResponse({
                'ok': True,
                'reply': fallback_response,
                'message': fallback_response,
                'source': 'fallback'
            })
        
    except json.JSONDecodeError as e:
        logger.error(f"JSON Decode Error: {e}")
        return JsonResponse({
            'ok': False, 
            'error': f'Invalid JSON: {str(e)}'
        }, status=400)
    
    except Exception as e:
        logger.error(f"Unexpected Error: {str(e)}")
        print(f"[ERROR] {str(e)}")
        import traceback
        traceback.print_exc()
        
        return JsonResponse({
            'ok': False, 
            'error': f'Server Error: {str(e)}'
        }, status=500)


@csrf_exempt
@require_http_methods(["POST"])
def clear_chat(request):
    """✅ CLEAR CHAT ENDPOINT - /api/clear-chat/"""
    try:
        data = json.loads(request.body)
        session_id = data.get('session_id', '')
        
        print(f"\n[CLEAR CHAT] Session: {session_id}")
        
        if session_id:
            conversation_memory.clear_history(session_id)
            print(f"[OK] [CLEAR CHAT] Cleared history for {session_id}")
        
        return JsonResponse({
            'ok': True,
            'message': '✅ Chat cleared successfully'
        })
    
    except json.JSONDecodeError:
        return JsonResponse({
            'ok': False,
            'error': 'Invalid JSON'
        }, status=400)
    
    except Exception as e:
        logger.error(f"Clear chat error: {str(e)}")
        return JsonResponse({
            'ok': False,
            'error': str(e)
        }, status=500)


@csrf_exempt
@require_http_methods(["GET"])
def terminal_health_check(request):
    """✅ HEALTH CHECK ENDPOINT - /api/terminal-health"""
    status = "✅ ONLINE" if GEMINI_AVAILABLE else "⚠️ OFFLINE"
    print(f"\n[HEALTH CHECK] {status}")
    
    return JsonResponse({
        'ok': True,
        'status': 'online' if GEMINI_AVAILABLE else 'offline',
        'message': f'WebsiteExpress AI Terminal {status}',
        'gemini_available': GEMINI_AVAILABLE,
        'api_key_set': bool(GEMINI_API_KEY and GEMINI_API_KEY.startswith("AIzaSy"))
    })