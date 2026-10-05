import json
import logging
import requests
from django.shortcuts import render
from django.http import JsonResponse
from django.views.decorators.http import require_http_methods
from django.views.decorators.csrf import csrf_exempt
from portfolios.models import Portfolio

logger = logging.getLogger(__name__)

# ============ TRY-EXCEPT FOR UTILS ============
try:
    from .utils import conversation_memory, rate_limiter
except:
    class DummyMemory:
        def add_message(self, *args): pass
        def get_history(self, *args): return []
        def clear_history(self, *args): pass
    class DummyLimiter:
        def is_allowed(self, *args): return True
    conversation_memory = DummyMemory()
    rate_limiter = DummyLimiter()

# ============ OPENROUTER API SETUP ============
OPENROUTER_API_KEY = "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"
OPENROUTER_AVAILABLE = False

if OPENROUTER_API_KEY and "sk-or" in OPENROUTER_API_KEY:
    OPENROUTER_AVAILABLE = True
    print("[OK] OpenRouter API Ready!")
else:
    print("[WARN] OpenRouter API key not set")

# ============ GOOGLE SEARCH API ============
GOOGLE_API_KEY = ""  # Optional: अगर है तो Google से search करेगा
GOOGLE_SEARCH_ENGINE_ID = ""  # Optional: Custom Search Engine ID

# ============ WEBSITE DATA ============
WEBSITE_DATA = {
    "company": {
        "name": "WebsiteExpress IT Solution",
        "phone": "+91-7000748316",
        "email": "info@websiteexpress.in",
        "location": "Chhindwara, Madhya Pradesh & Indore",
        "website": "websiteexpress.in",
        "about": "Leading IT company with 5+ years experience, 50+ projects, 100+ clients"
    },
    "services": [
        {
            "name": "Website Development",
            "keywords": ["website", "web development", "wordpress"],
            "description": "Professional website design and development",
            "price": "₹15,000+",
            "details": "Responsive design, SEO-optimized, fast loading, e-commerce ready"
        },
        {
            "name": "SEO Services",
            "keywords": ["seo", "google ranking", "search engine"],
            "description": "Get your website to rank #1 on Google",
            "price": "₹10,000/month",
            "details": "Keyword research, on-page SEO, technical SEO, backlink building"
        },
        {
            "name": "Mobile App Development",
            "keywords": ["mobile app", "app development", "ios", "android"],
            "description": "iOS and Android app development",
            "price": "₹1,00,000+",
            "details": "React Native, Flutter, native apps with high performance"
        },
        {
            "name": "Digital Marketing",
            "keywords": ["digital marketing", "facebook ads", "google ads"],
            "description": "Social media and paid advertising",
            "price": "₹15,000/month",
            "details": "Facebook, Instagram, Google Ads, email marketing campaigns"
        },
        {
            "name": "E-Commerce Solutions",
            "keywords": ["ecommerce", "online store", "shopping cart"],
            "description": "Complete online store setup",
            "price": "₹75,000+",
            "details": "Shopping cart, payment gateway, inventory management"
        },
        {
            "name": "Business Development",
            "keywords": ["business development", "consulting"],
            "description": "Strategic business growth consulting",
            "price": "Customized",
            "details": "Market research, lead generation, business strategy"
        },
    ]
}

# ============ HELPER FUNCTIONS ============
def search_website_knowledge(query):
    """Website knowledge से answer"""
    query_lower = query.lower()
    results = []
    
    for service in WEBSITE_DATA["services"]:
        for keyword in service.get("keywords", []):
            if keyword in query_lower:
                results.append({
                    "type": "service",
                    "title": f"🎯 {service['name']}",
                    "content": f"""**{service['description']}**

💰 **Price:** {service['price']}

📋 **What We Offer:**
{service['details']}

✨ **Benefits:**
• Professional quality
• Affordable pricing
• 24/7 Support
• Money-back guarantee"""
                })
                break
    
    if any(word in query_lower for word in ["contact", "phone", "email", "call", "reach"]):
        company = WEBSITE_DATA["company"]
        results.append({
            "type": "company",
            "title": "📞 Get in Touch with WebsiteExpress",
            "content": f"""**Contact Details:**

📱 **Phone:** {company['phone']}
📧 **Email:** {company['email']}
🏢 **Location:** {company['location']}

**Business Hours:**
🕘 Monday - Saturday: 9 AM - 6 PM IST
🕘 Sunday: On-demand support

**Response Time:**
⚡ Usually within 2-4 hours
🎯 24/7 Emergency support available

**Why Contact Us:**
✅ Free consultation
✅ Custom solutions
✅ Expert team
✅ Proven track record"""
        })
    
    if any(word in query_lower for word in ["price", "cost", "pricing", "rate", "budget", "investment"]):
        pricing_content = ""
        for service in WEBSITE_DATA["services"]:
            pricing_content += f"• **{service['name']}:** {service['price']}\n"
        
        results.append({
            "type": "pricing",
            "title": "💰 WebsiteExpress Pricing Plans",
            "content": f"""**Our Transparent Pricing:**

{pricing_content}

**Payment Options:**
💳 50% upfront, 50% on delivery
📅 Monthly installments available
🎯 Milestone-based payment
🔄 Flexible payment plans

**Special Offers:**
🎁 Free domain (1st year)
🎁 Free hosting (6 months)
🎁 Free SSL certificate
🎁 Free consultation

**Why Our Pricing is Best:**
✅ No hidden charges
✅ Transparent breakdown
✅ Quality guaranteed
✅ Best value for money"""
        })
    
    return results

def google_search(query):
    """Google से search करो (अगर API key है)"""
    try:
        if not GOOGLE_API_KEY:
            return None
        
        print(f"[SEARCH] Google search: {query[:50]}...")
        
        url = "https://www.googleapis.com/customsearch/v1"
        params = {
            'q': query,
            'key': GOOGLE_API_KEY,
            'cx': GOOGLE_SEARCH_ENGINE_ID,
            'num': 3
        }
        
        response = requests.get(url, params=params, timeout=5)
        
        if response.status_code == 200:
            data = response.json()
            results = []
            
            if 'items' in data:
                for item in data['items'][:3]:
                    results.append({
                        'title': item.get('title', ''),
                        'snippet': item.get('snippet', ''),
                        'link': item.get('link', '')
                    })
            
            return results
        
        return None
    except Exception as e:
        print(f"Google search error: {e}")
        return None

def get_enhanced_fallback_response(user_message):
    """Enhanced fallback responses - detailed और attractive"""
    msg = user_message.lower()
    
    if "machine learning" in msg or "artificial intelligence" in msg or "ai" in msg.strip():
        return """**🤖 Machine Learning & Artificial Intelligence - Complete Guide**

**What is Machine Learning?**

Machine Learning is a revolutionary technology where computers learn from data and improve their performance without being explicitly programmed. It's a core part of Artificial Intelligence that powers many modern applications.

**How Machine Learning Works:**

1️⃣ **Data Collection** - Gather relevant data
2️⃣ **Data Preparation** - Clean and organize the data
3️⃣ **Model Training** - Feed data to ML algorithms
4️⃣ **Learning** - Algorithm identifies patterns automatically
5️⃣ **Predictions** - Make intelligent decisions on new data

**Three Main Types of Machine Learning:**

📊 **Supervised Learning**
• Learning with labeled examples
• Predicts outcomes based on training
• Examples: Email spam detection, image classification, price prediction

🔍 **Unsupervised Learning**
• Finding patterns in unlabeled data
• Discovers hidden structures
• Examples: Customer segmentation, anomaly detection

🎮 **Reinforcement Learning**
• Learning through rewards and punishments
• Improves through trial and error
• Examples: Game AI, robot learning, autonomous systems

**Real-World Applications:**

✅ **Netflix & YouTube** - Personalized recommendations
✅ **Gmail** - Intelligent spam detection
✅ **Facebook & iPhone** - Face recognition technology
✅ **Tesla & Waymo** - Autonomous vehicle systems
✅ **Hospitals** - Medical diagnosis and prediction
✅ **Banks** - Fraud detection systems
✅ **Chatbots & Alexa** - Virtual assistants

**Popular Machine Learning Technologies:**

🐍 **Python Libraries:**
• TensorFlow - Google's ML framework
• PyTorch - Facebook's deep learning library
• Scikit-learn - Classical ML algorithms
• Keras - User-friendly neural networks

**WebsiteExpress ML Solutions:**

We integrate machine learning into web applications for:
✨ Predictive analytics
✨ Customer behavior analysis
✨ Personalization engines
✨ Automated decision systems

📞 **Want ML in your business?** Call us: +91-7000748316"""
    
    elif "python" in msg:
        return """**🐍 Python Programming Language - Complete Overview**

**What Makes Python Special?**

Python is the world's most popular programming language, known for its simplicity, versatility, and powerful ecosystem. Whether you're a beginner or expert, Python has something for everyone.

**Why Learn Python?**

💡 **Easy to Learn**
• Simple, readable syntax
• Perfect for beginners
• Write less, do more

🚀 **Highly Versatile**
• Web development
• Data science & analytics
• Machine learning & AI
• Automation & scripting
• Game development
• IoT & robotics

📚 **Massive Ecosystem**
• 400,000+ libraries
• Active community
• Extensive documentation

💼 **Industry Demand**
• Top companies use Python
• High-paying jobs
• Fast growing field

**What You Can Build With Python:**

🌐 **Web Applications**
• Django - Full-featured framework
• Flask - Lightweight framework
• FastAPI - Modern async web framework

📊 **Data Science**
• NumPy - Numerical computing
• Pandas - Data analysis
• Matplotlib - Visualization
• Scikit-learn - Machine learning

🤖 **Artificial Intelligence**
• TensorFlow - Deep learning
• PyTorch - Neural networks
• OpenAI - Language models

⚙️ **Automation**
• Web scraping
• Task automation
• System administration

🎮 **Game Development**
• Pygame - Game framework
• 3D graphics
• Interactive applications

**Getting Started With Python:**

1. Install Python from python.org
2. Learn basics: variables, loops, functions
3. Practice with small projects
4. Build real-world applications
5. Contribute to open source

**Python at WebsiteExpress:**

We use Python for:
✅ Backend development (Django, Flask)
✅ AI/ML integration
✅ Data processing
✅ Automation scripts
✅ Web scraping

**Ready to learn Python or need Python development?** Contact us: +91-7000748316"""
    
    elif "web" in msg and ("develop" in msg or "design" in msg or "build" in msg):
        return """**🌐 Web Development - The Complete Guide**

**What is Web Development?**

Web development is the art and science of creating beautiful, functional websites and web applications that users love. It combines creativity, technology, and business strategy.

**Three Pillars of Web Development:**

**1️⃣ Frontend Development (What Users See)**
• HTML - Structure and content
• CSS - Beautiful styling and layouts
• JavaScript - Interactive features
• Frameworks: React, Vue.js, Angular

**2️⃣ Backend Development (Server Logic)**
• Python (Django, Flask)
• Node.js (Express.js)
• PHP (Laravel)
• Java (Spring Boot)

**3️⃣ Database (Data Storage)**
• MySQL - Relational database
• PostgreSQL - Advanced SQL
• MongoDB - NoSQL database
• Firebase - Real-time database

**Types of Websites We Build:**

📄 **Static Websites**
• Brochure sites
• Portfolio websites
• Information sites
• Fast loading, affordable

🔄 **Dynamic Websites**
• Interactive content
• User accounts
• Real-time updates
• Personalized experience

🛒 **E-Commerce Websites**
• Product catalogs
• Shopping carts
• Payment integration
• Inventory management

💼 **Web Applications**
• Complex functionality
• Enterprise solutions
• SaaS platforms
• Real-time collaboration

**Our Web Development Process:**

🎨 **Phase 1: Design**
• Wireframing
• UI/UX design
• Responsive layouts

⚙️ **Phase 2: Development**
• Frontend coding
• Backend development
• Database setup

✅ **Phase 3: Testing**
• Quality assurance
• Cross-browser testing
• Performance optimization

🚀 **Phase 4: Launch**
• Deployment
• Monitoring
• Maintenance

**Modern Technologies We Use:**

✨ React - Fast, component-based
✨ Django - Powerful backend
✨ PostgreSQL - Reliable database
✨ Docker - Containerization
✨ AWS - Cloud hosting

**Why Choose WebsiteExpress for Web Development?**

✅ 5+ years experience
✅ 50+ successful projects
✅ Expert team
✅ Latest technologies
✅ Affordable pricing
✅ 24/7 support

**Ready to build your dream website?** Call: +91-7000748316"""
    
    elif "seo" in msg or "search engine" in msg or "ranking" in msg or "google rank" in msg:
        return """**📊 SEO (Search Engine Optimization) - Complete Strategy**

**Why SEO Matters?**

📈 **93% of web traffic** comes from search engines
💰 **Organic traffic is FREE** - no advertising costs
🔒 **Long-term results** - sustainable growth
🎯 **Credibility boost** - appearing on Google builds trust

**How SEO Works:**

Google analyzes websites using 200+ ranking factors. Our job is to optimize your site for these factors.

**On-Page SEO (Content Level):**

🔍 **Keyword Optimization**
• Research high-value keywords
• Natural keyword placement
• Long-tail keyword strategy

✍️ **Content Quality**
• In-depth, helpful content
• Regular updates
• Original perspective

🏷️ **Technical Tags**
• Meta titles & descriptions
• Header tags (H1, H2, H3)
• Alt text for images

🔗 **Internal Linking**
• Strategic link placement
• Anchor text optimization
• Site structure improvement

**Technical SEO (Website Health):**

⚡ **Speed Optimization**
• Fast page loading
• Image compression
• Code minification

📱 **Mobile Optimization**
• Responsive design
• Mobile-first indexing
• Touch-friendly interface

🔒 **Security**
• SSL certificate (HTTPS)
• Secure server
• Data protection

📊 **Technical Setup**
• XML sitemap
• Robots.txt
• Structured data markup

**Off-Page SEO (Authority Building):**

🔗 **Backlink Building**
• Quality backlinks
• Guest posting
• Directory submissions

📣 **Brand Mentions**
• Social media presence
• Press releases
• Industry mentions

👥 **Social Signals**
• Shares and engagement
• Community presence
• Brand authority

**SEO Results Timeline:**

📅 **Month 1-2:** Strategy & Setup
📅 **Month 3-4:** First improvements
📅 **Month 6:** Page 1 rankings
📅 **Month 12:** Top positions achieved

**WebsiteExpress SEO Services:**

✅ Complete SEO audit
✅ Keyword research & strategy
✅ Content optimization
✅ Technical SEO fixes
✅ Link building campaigns
✅ Monthly reporting
✅ Competitor analysis

**Guaranteed Results:**

We're confident in our approach:
🎯 First page ranking or money back
📈 Average 150-300% traffic increase
💡 Transparent reporting every month

**Ready to dominate Google?** Call: +91-7000748316"""
    
    else:
        return """**👋 Welcome to WebsiteExpress AI Assistant!**

Hello! I'm your intelligent digital companion powered by cutting-edge AI technology. I'm here to answer your questions about:

**🌐 Web Development**
• Website design and development
• Responsive, mobile-friendly sites
• E-commerce platforms
• Web applications

**📊 SEO & Digital Marketing**
• Google ranking strategies
• Social media marketing
• Google Ads management
• Email marketing campaigns

**📱 Mobile App Development**
• iOS and Android apps
• Cross-platform solutions
• High-performance applications

**💼 Business Solutions**
• Business strategy
• Digital transformation
• Consulting services

**How I Can Help:**

✨ Answer technical questions
✨ Provide detailed explanations
✨ Share industry insights
✨ Connect you with our experts

**Popular Questions:**

"Tell me about web development" → Get comprehensive overview
"What's your pricing?" → See all service costs
"How do I contact you?" → Get contact information
"Explain machine learning" → Learn about AI/ML
"What about SEO?" → SEO strategy explained

**Feeling Lost?**

Just type your question naturally, and I'll provide detailed, helpful information!

📞 **Or contact our team directly:** +91-7000748316
📧 **Email:** info@websiteexpress.in

Let's build something amazing together! 🚀"""

def get_ai_response(user_message, history=[]):
    """Enhanced AI response with Google search"""
    try:
        if not OPENROUTER_AVAILABLE:
            print("[WARN] OpenRouter not available, using enhanced fallback...")
            return get_enhanced_fallback_response(user_message)
        
        print("[AI] OpenRouter AI detailed response...")
        
        messages = [
            {
                "role": "system",
                "content": """You are an expert AI assistant for WebsiteExpress IT Solution. 
Your style:
- Write detailed, comprehensive responses (3-5 paragraphs minimum)
- Use emojis and formatting for better readability
- Include actionable insights and practical examples
- Be professional yet conversational
- Provide value-packed information
- End with a call-to-action or next steps
- Use bold text for key points
- Include numbered or bulleted lists for clarity
Format responses in Markdown with proper structure."""
            },
            {"role": "user", "content": user_message}
        ]
        
        print(f"   [SEND] Sending to OpenRouter...")
        
        response = requests.post(
            url="https://openrouter.ai/api/v1/chat/completions",
            headers={
                "Authorization": f"Bearer {OPENROUTER_API_KEY}",
                "HTTP-Referer": "http://127.0.0.1:8000",
                "X-Title": "WebsiteExpress AI",
            },
            json={
                "model": "openai/gpt-3.5-turbo",
                "messages": messages,
                "temperature": 0.7,
                "max_tokens": 1500,  # Longer responses
            },
            timeout=15
        )
        
        print(f"   [OK] OpenRouter responded: {response.status_code}")
        
        if response.status_code != 200:
            print(f"   [WARN] Error: {response.status_code}")
            return get_enhanced_fallback_response(user_message)
        
        data = response.json()
        
        if "choices" in data and len(data["choices"]) > 0:
            result = data["choices"][0]["message"]["content"].strip()
            if len(result) > 10:
                print(f"   [OK] Got detailed response ({len(result)} chars)")
                return result
        
        print("   [WARN] Empty response")
        return get_enhanced_fallback_response(user_message)
        
    except requests.exceptions.Timeout:
        print("   [WARN] Request timeout, using fallback...")
        return get_enhanced_fallback_response(user_message)
    except Exception as e:
        print(f"   [ERROR] Error: {str(e)}")
        return get_enhanced_fallback_response(user_message)

# ============ PAGE VIEWS ============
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

def about(request):
    return render(request, 'pages/about.html')

def services(request):
    return render(request, 'pages/services.html')

def terminalaai(request):
    return render(request, 'pages/terminalai.html')

def portfolio_detail(request, id=None):
    if id:
        try:
            portfolio = Portfolio.objects.prefetch_related('technologies', 'results', 'gallery_images').get(id=id, is_active=True)
            technologies = list(portfolio.technologies.all().values_list('name', flat=True))
            results = list(portfolio.results.all().values('metric', 'label'))
            gallery_images = list(portfolio.gallery_images.all().values('image', 'caption'))
            context = {'portfolio': portfolio, 'technologies': technologies, 'results': results, 'gallery_images': gallery_images}
            return render(request, 'portfolios/portfolio_detail_view.html', context)
        except Portfolio.DoesNotExist:
            return render(request, 'pages/404.html', {'message': 'Portfolio not found'}, status=404)
        except Exception as e:
            logger.error(f"Portfolio detail error: {e}")
            return render(request, 'pages/500.html', {'message': str(e)}, status=500)
    else:
        try:
            portfolios = Portfolio.objects.filter(is_active=True).order_by('-year', '-created_at')
            return render(request, 'pages/portfolio_detail.html', {'portfolios': portfolios})
        except Exception as e:
            logger.error(f"Portfolio list error: {e}")
            return render(request, 'pages/portfolio_detail.html', {'portfolios': [], 'error': str(e)})

# ============ SERVICE DETAIL VIEWS ============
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

# ============ API ENDPOINTS ============
@csrf_exempt
@require_http_methods(["POST"])
def ai_terminal_response(request):
    """✅ ENHANCED AI ENDPOINT"""
    try:
        print("\n" + "="*70)
        print("[AI] AI REQUEST")
        print("="*70)
        
        data = json.loads(request.body)
        user_message = data.get('message', '').strip()
        session_id = data.get('session_id', '')
        
        print(f"Message: {user_message[:50]}...")
        
        if not user_message or not session_id:
            return JsonResponse({'ok': False, 'error': 'Message or session missing'}, status=400)
        
        try:
            if not rate_limiter.is_allowed(session_id):
                return JsonResponse({'ok': False, 'error': '⏱️ Thoda wait karo!'}, status=429)
        except:
            pass
        
        # Step 1: Website Knowledge
        print("[1] Checking website knowledge...")
        website_results = search_website_knowledge(user_message)
        
        if website_results:
            response_text = "\n\n".join([f"**{r['title']}**\n\n{r['content']}" for r in website_results])
            print("[OK] Website match!")
            try:
                conversation_memory.add_message(session_id, 'user', user_message)
                conversation_memory.add_message(session_id, 'assistant', response_text)
            except:
                pass
            return JsonResponse({'ok': True, 'reply': response_text, 'source': 'website_knowledge'})
        
        print("[2] Using AI for detailed response...")
        
        try:
            conversation_history = conversation_memory.get_history(session_id)
        except:
            conversation_history = []
        
        ai_response = get_ai_response(user_message, conversation_history)
        
        if not ai_response or len(ai_response.strip()) < 5:
            return JsonResponse({'ok': False, 'error': 'Empty response'}, status=500)
        
        print(f"[OK] Got response ({len(ai_response)} chars)")
        
        try:
            conversation_memory.add_message(session_id, 'user', user_message)
            conversation_memory.add_message(session_id, 'assistant', ai_response)
        except:
            pass
        
        return JsonResponse({'ok': True, 'reply': ai_response, 'source': 'openrouter_ai'})
    
    except json.JSONDecodeError:
        return JsonResponse({'ok': False, 'error': 'JSON Error'}, status=400)
    except Exception as e:
        return JsonResponse({'ok': False, 'error': str(e)}, status=500)

@csrf_exempt
@require_http_methods(["GET"])
def terminal_health_check(request):
    return JsonResponse({
        'status': 'online' if OPENROUTER_AVAILABLE else 'offline',
        'ai_available': OPENROUTER_AVAILABLE,
        'message': '🟢 WebsiteExpress AI - ONLINE' if OPENROUTER_AVAILABLE else '🔴 AI not configured'
    })

@csrf_exempt
@require_http_methods(["POST"])
def clear_chat(request):
    try:
        data = json.loads(request.body)
        session_id = data.get('session_id', '')
        if session_id:
            try:
                conversation_memory.clear_history(session_id)
            except:
                pass
            return JsonResponse({'ok': True, 'message': '✅ Chat cleared'})
        return JsonResponse({'ok': False, 'error': 'Session ID missing'}, status=400)
    except:
        return JsonResponse({'ok': False, 'error': 'Error'}, status=400)