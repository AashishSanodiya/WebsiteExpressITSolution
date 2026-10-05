"""
Company Knowledge Base for WebsiteExpress IT Solution
Structured data for RAG retrieval and LLM context injection
"""

COMPANY_PROFILE = {
    "name": "WebsiteExpress IT Solution",
    "tagline": "Your Digital Transformation Partner",
    "founded": 2019,
    "locations": [
        {"city": "Chhindwara", "state": "Madhya Pradesh", "country": "India", "type": "headquarters"},
        {"city": "Indore", "state": "Madhya Pradesh", "country": "India", "type": "branch"},
        {"city": "Remote", "country": "USA", "type": "service_coverage"}
    ],
    "contact": {
        "phone": "+91-7000748316",
        "email": "info@websiteexpress.in",
        "website": "https://websiteexpress.in",
        "whatsapp": "https://wa.me/917000748316",
        "hours": "Mon-Sat 9AM-6PM IST, Emergency 24/7"
    },
    "stats": {
        "years_experience": "5+",
        "projects_delivered": "50+",
        "happy_clients": "100+",
        "team_size": "15+",
        "client_retention": "95%",
        "on_time_delivery": "98%"
    },
    "certifications": ["ISO 9001:2015", "Google Partner", "Meta Business Partner", "AWS Select Partner"],
    "tech_stack": {
        "frontend": ["React", "Next.js", "Vue.js", "TypeScript", "Tailwind CSS", "HTML5/CSS3", "Three.js"],
        "backend": ["Node.js/Express", "Python/Django", "Python/FastAPI", "PHP/Laravel", "Java/Spring Boot", "Go"],
        "mobile": ["React Native", "Flutter", "Swift", "Kotlin", "Expo"],
        "database": ["PostgreSQL", "MongoDB", "MySQL", "Redis", "Firebase", "Supabase"],
        "cloud": ["AWS", "Google Cloud", "Azure", "DigitalOcean", "Vercel", "Netlify"],
        "devops": ["Docker", "Kubernetes", "CI/CD", "GitHub Actions", "Terraform", "Nginx"],
        "ai_ml": ["PyTorch", "TensorFlow", "LangChain", "OpenAI API", "Hugging Face", "scikit-learn"],
        "analytics": ["Google Analytics 4", "Mixpanel", "PostHog", "Custom BI Dashboards"]
    }
}

SERVICES = {
    "website_development": {
        "id": "website_development",
        "name": "Website Development",
        "short_description": "Custom, high-performance websites and web applications built with modern tech stacks",
        "detailed_description": "We build custom websites and web applications that are fast, secure, and scalable. From marketing sites to complex web apps, we use modern frameworks like React, Next.js, Vue.js with TypeScript for maintainable codebases. Every project follows responsive design principles, accessibility standards (WCAG 2.1), and performance optimization (Core Web Vitals).",
        "sub_services": [
            {
                "name": "Custom Web Applications",
                "description": "Full-stack web apps with user auth, dashboards, real-time features, payment integration",
                "tech_stack": ["React/Next.js", "Node.js/FastAPI", "PostgreSQL", "Redis"],
                "timeline": "8-16 weeks",
                "price_range": "₹2,00,000 - ₹15,00,000+"
            },
            {
                "name": "E-Commerce Platforms",
                "description": "Complete online stores with inventory, payments, orders, multi-vendor support",
                "tech_stack": ["Next.js", "Shopify/Headless", "Stripe/Razorpay", "PostgreSQL"],
                "timeline": "6-12 weeks",
                "price_range": "₹1,50,000 - ₹10,00,000+"
            },
            {
                "name": "Corporate & Marketing Websites",
                "description": "High-converting landing pages, company sites, blogs with CMS",
                "tech_stack": ["Next.js", "Tailwind", "Contentful/Sanity", "Vercel"],
                "timeline": "3-6 weeks",
                "price_range": "₹50,000 - ₹3,00,000"
            },
            {
                "name": "Progressive Web Apps (PWA)",
                "description": "App-like web experiences with offline support, push notifications, installable",
                "tech_stack": ["React", "Workbox", "IndexedDB", "Web Push API"],
                "timeline": "6-10 weeks",
                "price_range": "₹1,50,000 - ₹5,00,000"
            },
            {
                "name": "Website Maintenance & Support",
                "description": "Updates, security patches, performance monitoring, 99.9% uptime SLA",
                "tech_stack": ["Monitoring", "Automated Backups", "CDN", "WAF"],
                "timeline": "Ongoing",
                "price_range": "₹10,000 - ₹50,000/month"
            }
        ],
        "technologies": ["React", "Next.js", "TypeScript", "Tailwind CSS", "Node.js", "PostgreSQL", "Docker", "AWS"],
        "deliverables": ["Source code repository", "Documentation", "Deployment guide", "Admin training", "30-day free support"],
        "process": [
            "Discovery & Requirements Analysis",
            "Architecture Design & Tech Stack Selection",
            "UI/UX Design & Prototyping",
            "Development (Agile Sprints)",
            "Testing (Unit, Integration, E2E)",
            "Deployment & CI/CD Setup",
            "Performance Optimization",
            "Launch & Monitoring",
            "Knowledge Transfer & Documentation"
        ],
        "case_studies": [
            {
                "client": "E-commerce Startup (Stealth)",
                "project": "Multi-vendor marketplace with real-time inventory",
                "result": "₹50L+ GMV in first 6 months, 99.9% uptime",
                "tech": ["Next.js", "Node.js", "PostgreSQL", "Redis", "Stripe"]
            },
            {
                "client": "Manufacturing Company",
                "project": "B2B portal with quote management, ERP integration",
                "result": "40% reduction in quote-to-order time",
                "tech": ["React", "FastAPI", "PostgreSQL", "SAP Integration"]
            }
        ],
        "faq": [
            {"q": "Do you provide hosting?", "a": "We deploy on Vercel, AWS, or your preferred cloud. We don't resell hosting but set up optimal infrastructure."},
            {"q": "Can you redesign my existing site?", "a": "Yes. We audit current site, preserve SEO value, migrate content, and rebuild with modern stack."},
            {"q": "What about SEO?", "a": "Every site we build includes technical SEO foundation: semantic HTML, schema markup, sitemaps, robots.txt, Core Web Vitals optimization."}
        ]
    },
    
    "software_development": {
        "id": "software_development",
        "name": "Software Development",
        "short_description": "Enterprise-grade custom software, SaaS platforms, APIs, and scalable architectures",
        "detailed_description": "We engineer custom software solutions for businesses needing more than off-the-shelf tools. From desktop applications to cloud-native microservices, we apply software engineering best practices: clean architecture, domain-driven design, comprehensive testing, and observable systems. Our solutions handle scale, security, and maintainability from day one.",
        "sub_services": [
            {
                "name": "Enterprise Software & ERPs",
                "description": "Custom ERPs, CRMs, inventory systems, HRMS tailored to your workflows",
                "tech_stack": ["React", "Python/Django", "PostgreSQL", "Docker", "Kubernetes"],
                "timeline": "16-40 weeks",
                "price_range": "₹10,00,000 - ₹1,00,00,000+"
            },
            {
                "name": "SaaS Product Development",
                "description": "Multi-tenant SaaS with billing, subscriptions, admin panel, analytics",
                "tech_stack": ["Next.js", "FastAPI", "PostgreSQL", "Stripe", "AWS"],
                "timeline": "12-24 weeks",
                "price_range": "₹5,00,000 - ₹50,00,000+"
            },
            {
                "name": "API Development & Integration",
                "description": "REST/GraphQL APIs, third-party integrations, webhook systems, rate limiting",
                "tech_stack": ["FastAPI", "Node.js", "PostgreSQL", "Redis", "OpenAPI/Swagger"],
                "timeline": "4-12 weeks",
                "price_range": "₹1,00,000 - ₹10,00,000+"
            },
            {
                "name": "Legacy Modernization",
                "description": "Refactor monoliths to microservices, cloud migration, tech stack upgrades",
                "tech_stack": ["Docker", "Kubernetes", "Event-driven", "Strangler Fig Pattern"],
                "timeline": "12-36 weeks",
                "price_range": "₹5,00,000 - ₹1,00,00,000+"
            }
        ],
        "technologies": ["Python", "FastAPI", "Django", "Node.js", "PostgreSQL", "Redis", "Docker", "Kubernetes", "AWS", "GraphQL"],
        "deliverables": ["Source code", "API documentation (OpenAPI)", "Architecture diagrams", "Deployment manifests", "Load test reports"],
        "process": [
            "Requirements Engineering & Domain Modeling",
            "Architecture Design (Monolith vs Microservices)",
            "Database Design & API Contracts",
            "Core Development (TDD/BDD)",
            "Integration & Contract Testing",
            "Security Audit & Penetration Testing",
            "CI/CD Pipeline & Infrastructure as Code",
            "Production Deployment & Observability Setup",
            "Runbook Documentation & Team Training"
        ],
        "case_studies": [
            {
                "client": "FinTech Startup",
                "project": "Loan origination system with rule engine",
                "result": "Processed ₹100Cr+ loans, 99.99% accuracy",
                "tech": ["Python", "FastAPI", "PostgreSQL", "Drools", "Kubernetes"]
            },
            {
                "client": "Logistics Company",
                "project": "Fleet management SaaS with real-time tracking",
                "result": "500+ vehicles tracked, 30% fuel savings",
                "tech": ["React", "Node.js", "MongoDB", "WebSockets", "AWS IoT"]
            }
        ],
        "faq": [
            {"q": "Do you sign NDAs?", "a": "Absolutely. We sign mutual NDAs before any technical discussion. Your IP remains yours."},
            {"q": "Can you work with our existing team?", "a": "Yes. We augment teams, do code reviews, pair programming, and knowledge transfer."},
            {"q": "What's your testing approach?", "a": "We use TDD: unit tests (80%+ coverage), integration tests, contract tests, E2E tests with Playwright/Cypress."}
        ]
    },
    
    "digital_marketing": {
        "id": "digital_marketing",
        "name": "Digital Marketing",
        "short_description": "Data-driven marketing strategies: SEO, SEM, Social Media, Content, CRO",
        "detailed_description": "We don't just run ads — we build growth engines. Our approach combines technical SEO, conversion rate optimization, paid media management, and content strategy. Every campaign is tracked with proper attribution, tested rigorously, and optimized for ROI, not vanity metrics. We focus on Customer Acquisition Cost (CAC), Lifetime Value (LTV), and sustainable growth.",
        "sub_services": [
            {
                "name": "Search Engine Optimization (SEO)",
                "description": "Technical SEO, content strategy, link building, programmatic SEO, local SEO",
                "tech_stack": ["Ahrefs", "Semrush", "Screaming Frog", "Google Search Console", "Schema.org"],
                "timeline": "3-12 months for results",
                "price_range": "₹25,000 - ₹2,00,000/month"
            },
            {
                "name": "Performance Marketing (PPC)",
                "description": "Google Ads, Meta Ads, LinkedIn Ads, YouTube Ads with full funnel tracking",
                "tech_stack": ["Google Ads", "Meta Ads Manager", "GA4", "GTM", "Looker Studio"],
                "timeline": "Immediate start, 2-3 months optimization",
                "price_range": "₹20,000 - ₹5,00,000/month (ad spend separate)"
            },
            {
                "name": "Social Media Marketing",
                "description": "Content creation, community management, influencer campaigns, social commerce",
                "tech_stack": ["Meta Business Suite", "LinkedIn Campaign Manager", "Buffer/Hootsuite", "Canva/Figma"],
                "timeline": "Ongoing",
                "price_range": "₹25,000 - ₹1,50,000/month"
            },
            {
                "name": "Conversion Rate Optimization (CRO)",
                "description": "A/B testing, heatmaps, user recordings, funnel analysis, landing page optimization",
                "tech_stack": ["VWO/Optimizely", "Hotjar/Mouseflow", "GA4", "Custom Analytics"],
                "timeline": "2-6 months per cycle",
                "price_range": "₹50,000 - ₹3,00,000/month"
            },
            {
                "name": "Content Marketing & Strategy",
                "description": "Blog strategy, pillar content, video scripts, case studies, whitepapers, newsletters",
                "tech_stack": ["Contentful", "Notion", "Figma", "Descript", "Email platforms"],
                "timeline": "Ongoing",
                "price_range": "₹30,000 - ₹2,00,000/month"
            }
        ],
        "technologies": ["GA4", "GTM", "Looker Studio", "Ahrefs", "Semrush", "Meta Ads", "Google Ads", "VWO", "Hotjar"],
        "deliverables": ["Monthly performance reports", "Strategy documents", "Creative assets", "Test results & insights", "ROI dashboards"],
        "process": [
            "Audit & Baseline Measurement",
            "Strategy & KPI Definition",
            "Technical Setup (Tracking, Pixels, Events)",
            "Campaign Structure & Creative Development",
            "Launch & Learning Phase",
            "Optimization Cycles (Weekly/Bi-weekly)",
            "Scale Winning Campaigns",
            "Reporting & Strategic Reviews"
        ],
        "case_studies": [
            {
                "client": "EdTech Company",
                "project": "Full-funnel digital marketing for course sales",
                "result": "₹2Cr revenue in 6 months, CAC ₹800, ROAS 8.5x",
                "tech": ["Meta Ads", "Google Ads", "Email Automation", "CRO"]
            },
            {
                "client": "B2B SaaS",
                "project": "LinkedIn + Google Ads for demo bookings",
                "result": "50 qualified demos/month, ₹15,000 CPL",
                "tech": ["LinkedIn Ads", "Google Search", "Retargeting", "HubSpot"]
            }
        ],
        "faq": [
            {"q": "How long for SEO results?", "a": "Technical fixes show in 2-4 weeks. Ranking improvements typically 3-6 months. Competitive keywords 6-12 months. We set realistic expectations upfront."},
            {"q": "Do you guarantee ROI?", "a": "We guarantee transparent reporting and continuous optimization. Marketing has variables; we commit to process excellence and honest communication."},
            {"q": "What's your reporting frequency?", "a": "Weekly dashboards (live), detailed monthly reports with insights and next month's plan."}
        ]
    },
    
    "ml_ai": {
        "id": "ml_ai",
        "name": "Machine Learning & AI Solutions",
        "short_description": "Custom ML models, LLM applications, computer vision, predictive analytics, MLOps",
        "detailed_description": "We build production ML systems, not just notebooks. From custom model training to LLM fine-tuning and RAG applications, we handle the full lifecycle: data engineering, experimentation, model deployment, monitoring, and retraining pipelines. We specialize in taking ML from prototype to production with proper MLOps.",
        "sub_services": [
            {
                "name": "Custom LLM Applications & RAG",
                "description": "Chatbots, document Q&A, code assistants, knowledge bases with your private data",
                "tech_stack": ["LangChain", "LlamaIndex", "Vector DBs", "OpenAI/Anthropic/Local LLMs", "FastAPI"],
                "timeline": "6-14 weeks",
                "price_range": "₹3,00,000 - ₹25,00,000+"
            },
            {
                "name": "Predictive Analytics & Forecasting",
                "description": "Demand forecasting, churn prediction, price optimization, anomaly detection",
                "tech_stack": ["Python", "XGBoost/LightGBM", "Prophet", "MLflow", "Feast", "Airflow"],
                "timeline": "8-16 weeks",
                "price_range": "₹2,00,000 - ₹15,00,000+"
            },
            {
                "name": "Computer Vision",
                "description": "Object detection, segmentation, classification, OCR, quality inspection",
                "tech_stack": ["PyTorch", "YOLO", "Detectron2", "OpenCV", "ONNX", "TensorRT"],
                "timeline": "10-20 weeks",
                "price_range": "₹5,00,000 - ₹50,00,000+"
            },
            {
                "name": "MLOps & Model Deployment",
                "description": "CI/CD for ML, feature stores, model registry, monitoring, automated retraining",
                "tech_stack": ["MLflow", "Kubeflow", "Feast", "Prometheus/Grafana", "Docker", "Kubernetes"],
                "timeline": "6-12 weeks",
                "price_range": "₹3,00,000 - ₹20,00,000+"
            },
            {
                "name": "Recommendation Systems",
                "description": "Collaborative filtering, content-based, hybrid recommenders for e-commerce/content",
                "tech_stack": ["Implicit", "LightFM", "TensorFlow Recommenders", "Redis", "Faiss"],
                "timeline": "8-14 weeks",
                "price_range": "₹3,00,000 - ₹20,00,000+"
            }
        ],
        "technologies": ["PyTorch", "TensorFlow", "LangChain", "Hugging Face", "MLflow", "Kubeflow", "Docker", "Kubernetes", "Vector DBs", "Feature Stores"],
        "deliverables": ["Trained models + weights", "Inference API", "Training pipeline code", "Monitoring dashboards", "Documentation", "Retraining automation"],
        "process": [
            "Problem Definition & Success Metrics",
            "Data Audit & Preparation Strategy",
            "Baseline Models & Experimentation",
            "Model Selection & Hyperparameter Tuning",
            "Validation & Bias/Fairness Testing",
            "MLOps Pipeline & Deployment",
            "A/B Testing & Gradual Rollout",
            "Monitoring & Alerting Setup",
            "Retraining Schedule & Feedback Loops"
        ],
        "case_studies": [
            {
                "client": "E-commerce Platform",
                "project": "Personalized product recommendations",
                "result": "23% increase in AOV, 15% higher conversion",
                "tech": ["TensorFlow", "Two-Tower Model", "Redis", "Kubernetes"]
            },
            {
                "client": "Manufacturing",
                "project": "Visual defect detection on assembly line",
                "result": "99.2% accuracy, 80% reduction in manual inspection",
                "tech": ["YOLOv8", "TensorRT", "Edge Deployment", "ONNX"]
            },
            {
                "client": "Legal Tech",
                "project": "Contract analysis RAG system",
                "result": "90% time savings for lawyers, 95% citation accuracy",
                "tech": ["LangChain", "ChromaDB", "GPT-4", "FastAPI"]
            }
        ],
        "faq": [
            {"q": "Do you use our data to train models for others?", "a": "Never. Your data stays in your infrastructure. We sign strict data processing agreements."},
            {"q": "Can you work with on-premise GPUs?", "a": "Yes. We deploy on your hardware or cloud. We support air-gapped environments."},
            {"q": "What about model explainability?", "a": "We implement SHAP, LIME, attention visualization, and feature importance for regulated industries."}
        ]
    },
    
    "iot": {
        "id": "iot",
        "name": "IoT (Internet of Things) Solutions",
        "short_description": "End-to-end IoT: device firmware, connectivity, cloud ingestion, edge computing, dashboards",
        "detailed_description": "We build complete IoT ecosystems from sensor to insight. Whether it's industrial monitoring, smart agriculture, asset tracking, or connected products — we handle hardware integration, firmware development, secure connectivity (MQTT, CoAP, HTTPS), cloud ingestion at scale, edge computing, and real-time visualization.",
        "sub_services": [
            {
                "name": "Industrial IoT (IIoT)",
                "description": "Predictive maintenance, condition monitoring, OEE tracking, digital twins",
                "tech_stack": ["ESP32/STM32", "FreeRTOS/Zephyr", "MQTT", "InfluxDB", "Grafana", "AWS IoT Core"],
                "timeline": "12-24 weeks",
                "price_range": "₹5,00,000 - ₹50,00,000+"
            },
            {
                "name": "Smart Agriculture & Environmental Monitoring",
                "description": "Soil sensors, weather stations, irrigation control, crop health monitoring",
                "tech_stack": ["LoRaWAN", "NB-IoT", "Solar-powered nodes", "InfluxDB", "Custom Dashboards"],
                "timeline": "8-16 weeks",
                "price_range": "₹3,00,000 - ₹25,00,000+"
            },
            {
                "name": "Asset Tracking & Logistics IoT",
                "description": "GPS/BLE tracking, temperature monitoring, geofencing, fleet optimization",
                "tech_stack": ["GPS/GNSS", "BLE 5.0", "LTE-M/NB-IoT", "PostGIS", "Real-time Maps"],
                "timeline": "10-18 weeks",
                "price_range": "₹4,00,000 - ₹30,00,000+"
            },
            {
                "name": "Connected Product Development",
                "description": "Consumer IoT: app-controlled devices, OTA updates, provisioning, analytics",
                "tech_stack": ["ESP32", "Matter/Thread", "Bluetooth", "Mobile Apps", "Firebase/AWS"],
                "timeline": "14-28 weeks",
                "price_range": "₹10,00,000 - ₹1,00,00,000+"
            }
        ],
        "technologies": ["ESP32", "STM32", "FreeRTOS", "Zephyr", "MQTT", "CoAP", "LoRaWAN", "LTE-M", "InfluxDB", "TimescaleDB", "Grafana", "AWS IoT", "Azure IoT"],
        "deliverables": ["Firmware source", "Hardware schematics (if designed)", "Cloud architecture", "Mobile app", "Dashboard", "OTA update system"],
        "process": [
            "Requirements & Hardware Selection",
            "Communication Protocol Design",
            "Firmware Development & Testing",
            "Cloud Ingestion & Data Pipeline",
            "Edge Computing Logic",
            "Dashboard & Alerting",
            "Field Testing & Certification",
            "Production Deployment & Monitoring",
            "OTA Update Pipeline"
        ],
        "case_studies": [
            {
                "client": "Cold Chain Logistics",
                "project": "Real-time temperature tracking for pharmaceuticals",
                "result": "Zero temperature excursions, regulatory compliance automated",
                "tech": ["Nordic nRF52", "LTE-M", "AWS IoT", "React Dashboard"]
            },
            {
                "client": "Smart Factory",
                "project": "Vibration-based predictive maintenance for CNC machines",
                "result": "45% reduction in unplanned downtime",
                "tech": ["STM32", "Edge ML", "MQTT", "InfluxDB", "Grafana"]
            }
        ],
        "faq": [
            {"q": "Do you design custom PCBs?", "a": "We partner with hardware design firms for custom PCBs. We focus on firmware, connectivity, and cloud software."},
            {"q": "What about device provisioning at scale?", "a": "We build zero-touch provisioning with certificate-based auth, JITR, and fleet management."},
            {"q": "How do you handle connectivity failures?", "a": "Edge buffering, store-and-forward, local inference, automatic reconnection with exponential backoff."}
        ]
    },
    
    "data_analysis": {
        "id": "data_analysis",
        "name": "Data Analysis & Business Intelligence",
        "short_description": "Data pipelines, warehouses, BI dashboards, advanced analytics, actionable insights",
        "detailed_description": "We turn raw data into decisions. From building modern data stacks (ELT, warehouses, transformation) to creating executive dashboards and running advanced statistical analyses — we help organizations become truly data-driven. We focus on data quality, governance, and making insights accessible to every stakeholder.",
        "sub_services": [
            {
                "name": "Modern Data Stack Implementation",
                "description": "Data warehouse, ELT pipelines, dbt models, data catalog, governance",
                "tech_stack": ["Snowflake/BigQuery/Redshift", "dbt", "Airbyte/Fivetran", "Airflow", "DataHub"],
                "timeline": "8-16 weeks",
                "price_range": "₹3,00,000 - ₹25,00,000+"
            },
            {
                "name": "Business Intelligence & Dashboards",
                "description": "Executive dashboards, self-serve analytics, embedded analytics, alerting",
                "tech_stack": ["Metabase", "Superset", "Looker", "Power BI", "Custom React Dashboards"],
                "timeline": "4-10 weeks",
                "price_range": "₹1,50,000 - ₹10,00,000+"
            },
            {
                "name": "Advanced Analytics & Statistical Modeling",
                "description": "Cohort analysis, retention modeling, attribution, experimentation framework",
                "tech_stack": ["Python", "R", "StatsModels", "PyMC", "CausalInference", "Jupyter"],
                "timeline": "6-14 weeks",
                "price_range": "₹2,00,000 - ₹15,00,000+"
            },
            {
                "name": "Data Engineering & Pipeline Development",
                "description": "Real-time streaming, batch processing, data quality, schema management",
                "tech_stack": ["Kafka", "Flink/Spark", "dbt", "Great Expectations", "Delta Lake"],
                "timeline": "8-20 weeks",
                "price_range": "₹3,00,000 - ₹30,00,000+"
            }
        ],
        "technologies": ["Snowflake", "BigQuery", "dbt", "Airflow", "Kafka", "Spark", "Metabase", "Superset", "Python", "R", "Great Expectations"],
        "deliverables": ["Data warehouse", "Documented models", "Dashboards", "Data dictionary", "Quality tests", "Runbooks"],
        "process": [
            "Data Audit & Current State Assessment",
            "Architecture Design (Warehouse, Lakehouse, Mesh)",
            "Ingestion Layer (Batch + Streaming)",
            "Transformation Layer (dbt/SQL/Python)",
            "Semantic Layer & Metrics Definitions",
            "Dashboard Development & UX",
            "Data Quality & Observability",
            "Access Control & Governance",
            "Training & Enablement"
        ],
        "case_studies": [
            {
                "client": "D2C Brand",
                "project": "Customer 360 + attribution dashboard",
                "result": "Unified view across 8 data sources, 40% faster reporting",
                "tech": ["BigQuery", "dbt", "Airbyte", "Metabase", "GA4"]
            },
            {
                "client": "FinTech",
                "project": "Real-time fraud analytics pipeline",
                "result": "Sub-second fraud scoring, 99.5% precision",
                "tech": ["Kafka", "Flink", "Redis", "ClickHouse", "Custom Dashboard"]
            }
        ],
        "faq": [
            {"q": "Can you migrate from our current BI tool?", "a": "Yes. We migrate dashboards, semantic layers, and train your team on the new platform."},
            {"q": "What about data privacy (GDPR/PDPB)?", "a": "We implement data classification, retention policies, right-to-delete pipelines, and audit logs."},
            {"q": "Do you provide ongoing data team support?", "a": "Yes. Retainer models for dashboard maintenance, new model requests, and data quality monitoring."}
        ]
    }
}

# Flattened knowledge chunks for vector embedding
KNOWLEDGE_CHUNKS = []

def build_knowledge_chunks():
    """Build retrievable knowledge chunks from structured data"""
    global KNOWLEDGE_CHUNKS
    
    # Company overview chunks
    KNOWLEDGE_CHUNKS.append({
        "id": "company_overview",
        "type": "company",
        "title": "Company Overview",
        "content": f"""WebsiteExpress IT Solution, founded in 2019, is a full-service IT solutions company headquartered in Chhindwara, Madhya Pradesh with a branch in Indore. We serve clients across India and USA. With 5+ years experience, 50+ projects delivered, 100+ happy clients, and 95% client retention rate. Core services: Website Development, Software Development, Digital Marketing, Machine Learning & AI, IoT Solutions, and Data Analysis & BI. Tech stack spans React/Next.js, Python/FastAPI/Django, React Native/Flutter, PostgreSQL/MongoDB, AWS/GCP/Azure, Docker/Kubernetes, and modern ML/AI tools. Contact: +91-7000748316, info@websiteexpress.in""",
        "tags": ["company", "overview", "services", "contact"],
        "priority": 10
    })
    
    # Service chunks
    for svc_id, svc in SERVICES.items():
        # Main service chunk
        KNOWLEDGE_CHUNKS.append({
            "id": f"service_{svc_id}_main",
            "type": "service",
            "title": f"Service: {svc['name']}",
            "content": f"""{svc['name']}: {svc['detailed_description']}
            
Sub-services:
{chr(10).join([f"- {sub['name']}: {sub['description']} (Timeline: {sub['timeline']}, Price: {sub['price_range']})" for sub in svc['sub_services']])}

Technologies: {', '.join(svc['technologies'])}
Process: {' -> '.join(svc['process'])}
Deliverables: {', '.join(svc['deliverables'])}""",
            "tags": ["service", svc_id, "pricing", "timeline", "tech_stack"],
            "priority": 8
        })
        
        # Sub-service chunks
        for sub in svc['sub_services']:
            KNOWLEDGE_CHUNKS.append({
                "id": f"service_{svc_id}_sub_{sub['name'].lower().replace(' ', '_').replace('&', '').replace('/', '_')}",
                "type": "sub_service",
                "title": f"{svc['name']} - {sub['name']}",
                "content": f"""{sub['name']} under {svc['name']}: {sub['description']}
Technology Stack: {', '.join(sub['tech_stack'])}
Typical Timeline: {sub['timeline']}
Price Range: {sub['price_range']}
Parent Service: {svc['name']}""",
                "tags": ["service", svc_id, "sub_service", "pricing", "timeline"],
                "priority": 6
            })
        
        # FAQ chunks
        for faq in svc.get('faq', []):
            KNOWLEDGE_CHUNKS.append({
                "id": f"service_{svc_id}_faq_{hash(faq['q']) % 10000}",
                "type": "faq",
                "title": f"FAQ: {faq['q']}",
                "content": f"Q: {faq['q']}\nA: {faq['a']}\nService: {svc['name']}",
                "tags": ["faq", svc_id, "common_questions"],
                "priority": 5
            })
        
        # Case study chunks
        for cs in svc.get('case_studies', []):
            KNOWLEDGE_CHUNKS.append({
                "id": f"service_{svc_id}_case_{hash(cs['client']) % 10000}",
                "type": "case_study",
                "title": f"Case Study: {cs['client']} - {cs['project']}",
                "content": f"Client: {cs['client']}\nProject: {cs['project']}\nResult: {cs['result']}\nTechnologies: {', '.join(cs['tech'])}\nService: {svc['name']}",
                "tags": ["case_study", svc_id, "results", "portfolio"],
                "priority": 7
            })
    
    # Technology expertise chunks
    for category, techs in COMPANY_PROFILE['tech_stack'].items():
        KNOWLEDGE_CHUNKS.append({
            "id": f"tech_stack_{category}",
            "type": "tech_stack",
            "title": f"Technology Expertise: {category.title()}",
            "content": f"WebsiteExpress has deep expertise in {category}: {', '.join(techs)}. We select the right tool for each project based on requirements, team expertise, scalability needs, and long-term maintainability.",
            "tags": ["technology", "tech_stack", category, "expertise"],
            "priority": 4
        })
    
    # Process methodology chunks
    KNOWLEDGE_CHUNKS.append({
        "id": "development_process",
        "type": "process",
        "title": "Our Development Process",
        "content": """Our standard development process follows Agile methodology with 2-week sprints:
1. Discovery & Requirements - Deep dive into business needs, user research, technical audit
2. Architecture & Design - System architecture, database design, API contracts, UI/UX prototypes
3. Development - Test-driven development, code reviews, continuous integration
4. Testing - Unit (80%+ coverage), integration, E2E, security, performance, accessibility
5. Deployment - CI/CD pipelines, infrastructure as code, blue-green deployments
6. Monitoring & Optimization - Observability, alerting, performance tuning
7. Knowledge Transfer - Documentation, runbooks, team training, 30-day support
We adapt this process per project: fixed-scope gets more upfront design, agile products get iterative delivery.""",
        "tags": ["process", "methodology", "agile", "development", "delivery"],
        "priority": 5
    })
    
    # Engagement models
    KNOWLEDGE_CHUNKS.append({
        "id": "engagement_models",
        "type": "business",
        "title": "Engagement Models",
        "content": """We offer flexible engagement models:
1. Fixed Price Projects - Clear scope, defined deliverables, fixed timeline and cost. Best for well-defined projects (marketing sites, specific features).
2. Dedicated Team - Monthly retainer for ongoing development. You get dedicated developers who integrate with your team. Best for long-term products, SaaS, continuous development.
3. Time & Materials - Hourly/daily rates for flexible scope. Best for R&D, exploration, maintenance, staff augmentation.
4. Outcome-Based - Milestone payments tied to business outcomes (e.g., % of revenue, leads generated, cost savings). Best for marketing, growth projects.
5. Consulting & Advisory - Architecture reviews, technical due diligence, strategy sessions. Hourly or daily rates.
All models include: Project manager, QA, DevOps, documentation, and 30-day post-launch support.""",
        "tags": ["business", "engagement", "pricing", "models", "contract"],
        "priority": 6
    })

# Build chunks on import
build_knowledge_chunks()

# Export for easy access
__all__ = ['COMPANY_PROFILE', 'SERVICES', 'KNOWLEDGE_CHUNKS', 'build_knowledge_chunks']