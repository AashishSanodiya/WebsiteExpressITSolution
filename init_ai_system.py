#!/usr/bin/env python
"""
WebsiteExpress AI System Initialization Script
Run this once to set up the enhanced AI system:
    python init_ai_system.py

This will:
1. Create necessary directories
2. Initialize ChromaDB with company knowledge
3. Set up learning database
4. Verify all components work
"""

import os
import sys
import json
import logging
from pathlib import Path

# Add project to path
project_root = Path(__file__).parent
sys.path.insert(0, str(project_root))

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


def setup_directories():
    """Create necessary directories"""
    dirs = [
        "./chroma_db",
        "./learning_data",
        "./training_exports",
        "./logs"
    ]
    for d in dirs:
        Path(d).mkdir(parents=True, exist_ok=True)
        logger.info(f"✅ Created directory: {d}")


def check_dependencies():
    """Check if required packages are installed"""
    required = {
        'chromadb': 'chromadb',
        'sentence_transformers': 'sentence-transformers',
        'rank_bm25': 'rank-bm25',
        'numpy': 'numpy',
        'openai': 'openai',
        'groq': 'groq',
        'google.generativeai': 'google-generativeai',
    }

    missing = []
    for import_name, pip_name in required.items():
        try:
            __import__(import_name)
            logger.info(f"✅ {pip_name} available")
        except ImportError:
            missing.append(pip_name)
            logger.warning(f"❌ {pip_name} NOT installed")

    if missing:
        logger.error(f"\nMissing dependencies: {', '.join(missing)}")
        logger.error("Install with: pip install " + " ".join(missing))
        return False

    return True


def load_env():
    """Load environment variables from .env file"""
    env_path = project_root / ".env"
    if env_path.exists():
        from dotenv import load_dotenv
        load_dotenv(env_path)
        logger.info("✅ Loaded .env file")
    else:
        logger.warning("⚠️  No .env file found. Copy .env.example to .env and configure API keys.")
        logger.warning("   At least one LLM provider key is required (OPENROUTER_API_KEY, GROQ_API_KEY, or GEMINI_API_KEY)")


def init_vector_database():
    """Initialize ChromaDB with company knowledge"""
    logger.info("\n📚 Initializing Vector Database...")

    try:
        from ai_core.vector_db_enhanced import get_enhanced_vector_db, initialize_enhanced_vector_db
        from ai_core.company_knowledge import KNOWLEDGE_CHUNKS

        vector_db = get_enhanced_vector_db()

        # Initialize
        if not vector_db.initialize():
            logger.error("❌ Failed to initialize vector database")
            return False

        logger.info("✅ Vector database initialized")

        # Add knowledge chunks
        logger.info(f"📥 Adding {len(KNOWLEDGE_CHUNKS)} knowledge chunks...")
        count = vector_db.add_knowledge_chunks(KNOWLEDGE_CHUNKS)
        logger.info(f"✅ Added {count} chunks to vector database")

        # Verify with a test search
        results = vector_db.search("website development pricing", n_results=3)
        logger.info(f"✅ Test search returned {len(results)} results")
        for r in results:
            logger.info(f"   - {r.metadata.get('title', 'Unknown')} (score: {r.score:.3f})")

        return True

    except Exception as e:
        logger.error(f"❌ Vector database initialization failed: {e}", exc_info=True)
        return False


def init_learning_system():
    """Initialize the RLHF learning system"""
    logger.info("\n🧠 Initializing Learning System...")

    try:
        from ai_core.learning_system_enhanced import initialize_enhanced_learning_system

        db, pipeline, collector = initialize_enhanced_learning_system()
        logger.info("✅ Learning system initialized")

        # Check stats
        stats = db.get_stats()
        logger.info(f"📊 Learning DB stats: {json.dumps(stats, indent=2)}")

        return True

    except Exception as e:
        logger.error(f"❌ Learning system initialization failed: {e}", exc_info=True)
        return False


def init_llm_service():
    """Initialize LLM service and test model availability"""
    logger.info("\n🤖 Initializing LLM Service...")

    try:
        from ai_core.llm_service_enhanced import get_enhanced_llm_service

        llm_service = get_enhanced_llm_service()

        # Check available models
        models = list(llm_service.model_configs.keys())
        if not models:
            logger.warning("⚠️  No LLM models configured. Check your API keys in .env")
            logger.warning("   Required: OPENROUTER_API_KEY or GROQ_API_KEY or GEMINI_API_KEY")
            return False

        logger.info(f"✅ LLM Service initialized with {len(models)} models:")
        for model in models:
            config = llm_service.model_configs[model]
            logger.info(f"   - {model} ({config.provider.value}) - ${config.cost_per_1k_input:.4f}/${config.cost_per_1k_output:.4f} per 1K tokens")

        # Test default model
        default = llm_service.default_model
        if default:
            logger.info(f"🎯 Default model: {default}")

        return True

    except Exception as e:
        logger.error(f"❌ LLM service initialization failed: {e}", exc_info=True)
        return False


def run_integration_test():
    """Run a quick integration test"""
    logger.info("\n🧪 Running Integration Test...")

    try:
        import asyncio
        from ai_core.llm_service_enhanced import get_enhanced_llm_service
        from ai_core.vector_db_enhanced import get_enhanced_vector_db

        llm_service = get_enhanced_llm_service()
        vector_db = get_enhanced_vector_db()

        # Connect them
        llm_service.set_vector_db(vector_db)

        # Test query
        async def test_query():
            response = await llm_service.generate_response(
                user_message="What services does WebsiteExpress offer?",
                session_id="test_init_session",
                stream=False,
                use_rag=True,
                temperature=0.3,
                max_tokens=500
            )
            return response

        response = asyncio.run(test_query())

        logger.info(f"✅ Integration test successful!")
        logger.info(f"   Model: {response.model}")
        logger.info(f"   Latency: {response.latency_ms}ms")
        logger.info(f"   Tokens: {response.usage.get('total_tokens', 0)}")
        logger.info(f"   Sources: {len(response.metadata.get('rag_sources', []))}")
        logger.info(f"   Response preview: {response.content[:200]}...")

        return True

    except Exception as e:
        logger.error(f"❌ Integration test failed: {e}", exc_info=True)
        return False


def main():
    """Main initialization routine"""
    print("""
================================================================================
           WebsiteExpress AI System - Enhanced Initialization
                    Aura AI Assistant v2.0.0
================================================================================
    """)

    # Step 1: Setup directories
    logger.info("📁 Setting up directories...")
    setup_directories()

    # Step 2: Load environment
    logger.info("\n🔧 Loading environment...")
    load_env()

    # Step 3: Check dependencies
    logger.info("\n📦 Checking dependencies...")
    if not check_dependencies():
        logger.error("\n❌ Initialization failed: Missing dependencies")
        sys.exit(1)

    # Step 4: Initialize Vector Database
    if not init_vector_database():
        logger.error("\n❌ Initialization failed: Vector database")
        sys.exit(1)

    # Step 5: Initialize Learning System
    if not init_learning_system():
        logger.error("\n❌ Initialization failed: Learning system")
        sys.exit(1)

    # Step 6: Initialize LLM Service
    if not init_llm_service():
        logger.error("\n❌ Initialization failed: LLM service")
        sys.exit(1)

    # Step 7: Integration Test
    if not run_integration_test():
        logger.error("\n❌ Initialization failed: Integration test")
        sys.exit(1)

# Success!
    print("""
================================================================================
                         INITIALIZATION COMPLETE!
                                                                             
   WebsiteExpress Aura AI is ready to serve!                                 
                                                                             
   Next steps:                                                               
   1. Start Django: python manage.py runserver 8000                         
   2. Test chat:   curl -X POST http://localhost:8000/api/ai/chat/          
                    -H "Content-Type: application/json"                      
                    -d '{"message": "Hello Aura!", "stream": false}'        
   3. Health check: curl http://localhost:8000/api/ai/health/               
                                                                             
   API Endpoints:                                                            
   - POST /api/ai/chat/          - Main chat (streaming supported)          
   - GET  /api/ai/health/        - System health                            
   - GET  /api/ai/models/        - Available models                         
   - POST /api/ai/feedback/      - Submit feedback                          
   - POST /api/ai/preference/    - Record preference (A/B)                  
   - GET  /api/ai/analytics/     - Learning analytics                       
   - POST /api/ai/export-training/ - Export SFT/DPO/Reward data             
   - GET  /api/ai/knowledge/search/ - Search knowledge base                 
                                                                             
================================================================================
    """)


if __name__ == "__main__":
    main()