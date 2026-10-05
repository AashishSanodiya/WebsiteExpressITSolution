from django.shortcuts import render, get_object_or_404
from django.http import JsonResponse
from django.views.decorators.http import require_http_methods
from django.views.decorators.csrf import csrf_exempt
import json
import google.generativeai as genai
from portfolios.models import Portfolio, ProjectTechnology, ProjectResult, ProjectImage
from .utils import conversation_memory, rate_limiter, print_memory_stats
import os
import logging

logger = logging.getLogger(__name__)

# ===== GEMINI API SETUP =====
import os
from dotenv import load_dotenv

load_dotenv()

GEMINI_API_KEY = os.getenv('GEMINI_API_KEY')

GEMINI_AVAILABLE = False

if GEMINI_API_KEY and GEMINI_API_KEY.startswith("AIzaSy"):
    try:
        genai.configure(api_key=GEMINI_API_KEY)
        GEMINI_AVAILABLE = True
        logger.info("[SUCCESS] Gemini API configured!")
        print("[SUCCESS] Gemini API configured!")
    except Exception as e:
        logger.error(f"[ERROR] Gemini config failed: {e}")
        print(f"[ERROR] Gemini config failed: {e}")
        GEMINI_AVAILABLE = False
else:
    logger.warning("[WARNING] GEMINI_API_KEY not valid!")
    print("[WARNING] GEMINI_API_KEY not valid!")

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
        if not GEMINI_AVAILABLE:
            logger.error("❌ Gemini not configured!")
            print("❌ Gemini not configured!")
            return None
        
        print(f"📡 [GEMINI] Initializing model...")
        
        model = None
        
        try:
            model = genai.GenerativeModel('gemini-2.5-flash')
            print("✅ Using gemini-2.5-flash")
        except Exception as e:
            print(f"⚠️ gemini-2.5-flash failed: {e}")
            try:
                model = genai.GenerativeModel('gemini-2.0-flash')
                print("✅ Using gemini-2.0-flash")
            except Exception as e2:
                print(f"⚠️ gemini-2.0-flash failed: {e2}")
                try:
                    model = genai.GenerativeModel('gemini-pro-latest')
                    print("✅ Using gemini-pro-latest")
                except Exception as e3:
                    logger.error(f"❌ All models failed: {e3}")
                    print(f"❌ All models failed: {e3}")
                    return None
        
        if not model:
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
        
        response = model.generate_content(
            full_prompt,
            generation_config=genai.types.GenerationConfig(
                temperature=0.7,
                max_output_tokens=2048,
            )
        )
        
        if response and response.text and len(response.text.strip()) > 10:
            print(f"✅ [GEMINI] Got response: {response.text[:60]}...")
            return response.text
        else:
            print("❌ [GEMINI] Empty response")
            return None
            
    except Exception as e:
        logger.error(f"❌ Gemini Exception: {str(e)}")
        print(f"❌ Gemini Exception: {str(e)}")
        import traceback
        traceback.print_exc()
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
                'error': '⏱️ Thoda wait karo! Boht jaldi questions pooch rahe ho 😊'
            }, status=429)
        
        print("✅ Rate limit OK")
        
        print("\n[STEP 1] Searching website knowledge...")
        website_results = search_website_knowledge(user_message)
        
        if website_results:
            print(f"✅ Found {len(website_results)} match(es)!")
            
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
        
        print("⚠️ No website match, going to Gemini AI...")
        
        print("\n[STEP 2] Loading conversation history...")
        conversation_history = conversation_memory.get_history(session_id)
        print(f"✅ Got {len(conversation_history)} previous messages")
        
        print("\n[STEP 3] Calling Gemini AI...")
        ai_response = get_gemini_response(user_message, conversation_history)
        
        if ai_response and len(ai_response.strip()) > 10:
            print("✅ [STEP 3] Got valid response!")
            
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
            print("❌ [STEP 3] Invalid/empty response from Gemini")
            return JsonResponse({
                'ok': False,
                'error': '❌ Kuch error hua! Phir se try karo 🤖'
            }, status=500)
        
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
            print(f"✅ [CLEAR CHAT] Cleared history for {session_id}")
        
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