"""
Main AI API Views - Integrates LLM Service, RAG, Vector DB, and Learning System
"""

import json
import logging
import time
import uuid
from django.http import JsonResponse, StreamingHttpResponse
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_http_methods
from django.utils.decorators import method_decorator
from django.views import View

logger = logging.getLogger(__name__)

# Import our AI core modules
import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(__file__)), 'ai_core'))

try:
    from ai_core.llm_service import get_llm_service, initialize_llm_service
    from ai_core.vector_db import get_vector_db, initialize_vector_db
    from ai_core.learning_system import (
        get_feedback_db, get_learning_pipeline, get_feedback_collector,
        initialize_learning_system, FeedbackType
    )
    from ai_core.company_knowledge import KNOWLEDGE_CHUNKS, COMPANY_PROFILE, SERVICES
    AI_CORE_AVAILABLE = True
except ImportError as e:
    logger.error(f"AI Core modules not available: {e}")
    AI_CORE_AVAILABLE = False

# Global initialization flag
_initialized = False

def ensure_initialized():
    """Ensure all AI systems are initialized"""
    global _initialized
    if not _initialized and AI_CORE_AVAILABLE:
        try:
            # Initialize vector database
            vector_db = get_vector_db()
            vector_db.initialize()
            vector_db.add_knowledge_chunks(KNOWLEDGE_CHUNKS)
            
            # Initialize LLM service with vector DB
            llm_service = get_llm_service()
            llm_service.set_vector_db(vector_db)
            
            # Initialize learning system
            initialize_learning_system()
            
            _initialized = True
            logger.info("✅ AI Core systems initialized successfully")
        except Exception as e:
            logger.error(f"❌ AI Core initialization failed: {e}")

@csrf_exempt
@require_http_methods(["POST"])
def ai_chat(request):
    """
    Main AI chat endpoint with streaming support.
    POST /api/ai-chat/
    Body: {
        "message": "user message",
        "session_id": "optional-session-id",
        "model": "optional-model-name",
        "stream": false,
        "temperature": 0.7,
        "max_tokens": 4096,
        "use_rag": true
    }
    """
    ensure_initialized()
    
    if not AI_CORE_AVAILABLE:
        return JsonResponse({
            'ok': False,
            'error': 'AI core systems not available. Please install dependencies.'
        }, status=503)
    
    try:
        data = json.loads(request.body)
    except json.JSONDecodeError:
        return JsonResponse({'ok': False, 'error': 'Invalid JSON'}, status=400)
    
    user_message = data.get('message', '').strip()
    session_id = data.get('session_id', f"session_{uuid.uuid4().hex[:12]}")
    model_name = data.get('model')
    stream = data.get('stream', False)
    temperature = data.get('temperature')
    max_tokens = data.get('max_tokens')
    use_rag = data.get('use_rag', True)
    
    if not user_message:
        return JsonResponse({'ok': False, 'error': 'Message cannot be empty'}, status=400)
    
    try:
        llm_service = get_llm_service()
        
        if stream:
            return _stream_response(
                llm_service, user_message, session_id, model_name,
                temperature, max_tokens, use_rag
            )
        else:
            return _sync_response(
                llm_service, user_message, session_id, model_name,
                temperature, max_tokens, use_rag
            )
            
    except Exception as e:
        logger.error(f"AI chat error: {e}")
        return JsonResponse({
            'ok': False,
            'error': str(e),
            'message': 'I encountered an error processing your request. Please try again.'
        }, status=500)


def _sync_response(llm_service, user_message, session_id, model_name, temperature, max_tokens, use_rag):
    """Handle synchronous (non-streaming) response"""
    import asyncio
    
    async def get_response():
        return await llm_service.generate_response(
            user_message=user_message,
            session_id=session_id,
            model_name=model_name,
            stream=False,
            use_rag=use_rag,
            temperature=temperature,
            max_tokens=max_tokens
        )
    
    # Run async in event loop
    try:
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        response = loop.run_until_complete(get_response())
        loop.close()
    except RuntimeError:
        # If loop already running
        response = asyncio.run(get_response())
    
    # Prepare response data
    response_data = {
        'ok': True,
        'reply': response.content,
        'session_id': session_id,
        'model': response.model,
        'provider': response.provider.value,
        'latency_ms': response.latency_ms,
        'usage': response.usage,
        'sources': response.metadata.get('rag_sources', [])
    }
    
    return JsonResponse(response_data)


def _stream_response(llm_service, user_message, session_id, model_name, temperature, max_tokens, use_rag):
    """Handle streaming response via Server-Sent Events"""
    import asyncio
    
    async def generate_stream():
        async for chunk in llm_service.generate_response(
            user_message=user_message,
            session_id=session_id,
            model_name=model_name,
            stream=True,
            use_rag=use_rag,
            temperature=temperature,
            max_tokens=max_tokens
        ):
            yield f"data: {json.dumps({'chunk': chunk})}\n\n"
        
        # Send completion signal
        yield f"data: {json.dumps({'done': True, 'session_id': session_id})}\n\n"
    
    async def stream_wrapper():
        async for chunk in generate_stream():
            yield chunk
    
    def sync_generator():
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        try:
            async_gen = stream_wrapper()
            while True:
                try:
                    chunk = loop.run_until_complete(async_gen.__anext__())
                    yield chunk
                except StopAsyncIteration:
                    break
        finally:
            loop.close()
    
    response = StreamingHttpResponse(
        sync_generator(),
        content_type='text/event-stream'
    )
    response['Cache-Control'] = 'no-cache'
    response['X-Accel-Buffering'] = 'no'
    return response


@csrf_exempt
@require_http_methods(["GET"])
def terminal_health(request):
    """Health check endpoint for terminal"""
    ensure_initialized()
    
    if not AI_CORE_AVAILABLE:
        return JsonResponse({
            'status': 'degraded',
            'ai_available': False,
            'message': 'AI core not initialized',
            'services': {}
        })
    
    try:
        llm_service = get_llm_service()
        vector_db = get_vector_db()
        feedback_db = get_feedback_db()
        
        usage_stats = llm_service.get_usage_stats()
        vector_stats = vector_db.get_stats()
        learning_stats = feedback_db.get_stats()
        
        return JsonResponse({
            'status': 'healthy',
            'ai_available': True,
            'message': '🟢 WebsiteExpress Aura AI — FULLY OPERATIONAL',
            'models': usage_stats.get('models_available', []),
            'default_model': usage_stats.get('default_model'),
            'rag_enabled': usage_stats.get('rag_enabled', False),
            'vector_db': vector_stats,
            'learning_system': learning_stats,
            'total_tokens_used': usage_stats.get('total_tokens', 0),
            'estimated_cost': usage_stats.get('estimated_cost_usd', 0)
        })
    except Exception as e:
        logger.error(f"Health check error: {e}")
        return JsonResponse({
            'status': 'degraded',
            'ai_available': False,
            'error': str(e)
        }, status=500)


@csrf_exempt
@require_http_methods(["POST"])
def ai_feedback(request):
    """
    Submit feedback for a response.
    POST /api/ai-feedback/
    Body: {
        "session_id": "...",
        "turn_id": "...",
        "rating": 5,  // 1-5
        "comment": "optional comment",
        "feedback_type": "rating"  // rating, positive, negative, correction
    }
    """
    ensure_initialized()
    
    try:
        data = json.loads(request.body)
    except json.JSONDecodeError:
        return JsonResponse({'ok': False, 'error': 'Invalid JSON'}, status=400)
    
    session_id = data.get('session_id')
    turn_id = data.get('turn_id')
    rating = data.get('rating')
    comment = data.get('comment')
    feedback_type_str = data.get('feedback_type', 'rating')
    user_id = data.get('user_id')
    
    if not session_id or not turn_id:
        return JsonResponse({'ok': False, 'error': 'session_id and turn_id required'}, status=400)
    
    try:
        collector = get_feedback_collector()
        
        if rating is not None:
            success = collector.record_explicit_feedback(
                session_id=session_id,
                turn_id=turn_id,
                rating=rating,
                comment=comment,
                user_id=user_id
            )
        else:
            # Map feedback type string to enum
            type_map = {
                'positive': FeedbackType.POSITIVE,
                'negative': FeedbackType.NEGATIVE,
                'correction': FeedbackType.CORRECTION
            }
            feedback_type = type_map.get(feedback_type_str, FeedbackType.RATING)
            
            from ai_core.learning_system import FeedbackEntry
            from ai_core.learning_system import get_feedback_db
            
            feedback_db = get_feedback_db()
            feedback = FeedbackEntry(
                id=uuid.uuid4().hex[:16],
                session_id=session_id,
                turn_id=turn_id,
                feedback_type=feedback_type,
                rating=rating,
                comment=comment,
                timestamp=time.time(),
                user_id=user_id
            )
            success = feedback_db.save_feedback(feedback)
        
        if success:
            return JsonResponse({'ok': True, 'message': 'Feedback recorded'})
        else:
            return JsonResponse({'ok': False, 'error': 'Failed to save feedback'}, status=500)
            
    except Exception as e:
        logger.error(f"Feedback error: {e}")
        return JsonResponse({'ok': False, 'error': str(e)}, status=500)


@csrf_exempt
@require_http_methods(["POST"])
def ai_implicit_feedback(request):
    """
    Record implicit feedback signals.
    POST /api/ai-implicit-feedback/
    Body: {
        "session_id": "...",
        "turn_id": "...",
        "signal": "copy_code|scroll_to_bottom|quick_exit|regenerate|follow_up"
    }
    """
    ensure_initialized()
    
    try:
        data = json.loads(request.body)
    except json.JSONDecodeError:
        return JsonResponse({'ok': False, 'error': 'Invalid JSON'}, status=400)
    
    session_id = data.get('session_id')
    turn_id = data.get('turn_id')
    signal = data.get('signal')
    
    if not all([session_id, turn_id, signal]):
        return JsonResponse({'ok': False, 'error': 'Missing required fields'}, status=400)
    
    try:
        collector = get_feedback_collector()
        collector.record_implicit_feedback(session_id, turn_id, signal)
        return JsonResponse({'ok': True})
    except Exception as e:
        logger.error(f"Implicit feedback error: {e}")
        return JsonResponse({'ok': False, 'error': str(e)}, status=500)


@csrf_exempt
@require_http_methods(["GET"])
def ai_conversation_history(request):
    """Get conversation history for a session"""
    ensure_initialized()
    
    session_id = request.GET.get('session_id')
    if not session_id:
        return JsonResponse({'ok': False, 'error': 'session_id required'}, status=400)
    
    try:
        llm_service = get_llm_service()
        history = llm_service.get_conversation_history(session_id)
        
        return JsonResponse({
            'ok': True,
            'session_id': session_id,
            'history': history
        })
    except Exception as e:
        logger.error(f"History error: {e}")
        return JsonResponse({'ok': False, 'error': str(e)}, status=500)


@csrf_exempt
@require_http_methods(["POST"])
def ai_clear_session(request):
    """Clear conversation session"""
    ensure_initialized()
    
    try:
        data = json.loads(request.body)
        session_id = data.get('session_id')
    except:
        return JsonResponse({'ok': False, 'error': 'Invalid request'}, status=400)
    
    if not session_id:
        return JsonResponse({'ok': False, 'error': 'session_id required'}, status=400)
    
    try:
        llm_service = get_llm_service()
        llm_service.clear_memory(session_id)
        return JsonResponse({'ok': True, 'message': 'Session cleared'})
    except Exception as e:
        return JsonResponse({'ok': False, 'error': str(e)}, status=500)


@csrf_exempt
@require_http_methods(["GET"])
def ai_models(request):
    """Get available models and their capabilities"""
    ensure_initialized()
    
    try:
        llm_service = get_llm_service()
        usage = llm_service.get_usage_stats()
        
        models_info = []
        for name, config in llm_service.model_configs.items():
            models_info.append({
                'name': name,
                'provider': config.provider.value,
                'max_tokens': config.max_tokens,
                'supports_streaming': config.supports_streaming,
                'cost_per_1k_input': config.cost_per_1k_input,
                'cost_per_1k_output': config.cost_per_1k_output,
                'is_default': name == usage.get('default_model')
            })
        
        return JsonResponse({
            'ok': True,
            'models': models_info,
            'default': usage.get('default_model'),
            'rag_enabled': usage.get('rag_enabled'),
            'usage_stats': usage
        })
    except Exception as e:
        return JsonResponse({'ok': False, 'error': str(e)}, status=500)


@csrf_exempt
@require_http_methods(["GET"])
def ai_analytics(request):
    """Get analytics and learning system stats"""
    ensure_initialized()
    
    try:
        feedback_db = get_feedback_db()
        learning_pipeline = get_learning_pipeline()
        llm_service = get_llm_service()
        
        # Overall stats
        learning_stats = feedback_db.get_stats()
        
        # Model performance
        model_performance = {}
        for model_name in llm_service.model_configs.keys():
            model_performance[model_name] = feedback_db.get_model_performance(model_name)
        
        # Recent learning examples
        recent_examples = feedback_db.get_learning_examples(limit=10)
        
        return JsonResponse({
            'ok': True,
            'learning_system': learning_stats,
            'model_performance': model_performance,
            'recent_learning_examples': [
                {
                    'id': ex.id,
                    'category': ex.category,
                    'quality_score': ex.quality_score,
                    'source': ex.source,
                    'validated': ex.validated,
                    'created_at': ex.created_at
                }
                for ex in recent_examples
            ]
        })
    except Exception as e:
        logger.error(f"Analytics error: {e}")
        return JsonResponse({'ok': False, 'error': str(e)}, status=500)


@csrf_exempt
@require_http_methods(["POST"])
def ai_export_training_data(request):
    """Export training data for fine-tuning"""
    ensure_initialized()
    
    try:
        data = json.loads(request.body)
        format_type = data.get('format', 'jsonl')
        min_quality = data.get('min_quality', 0.7)
    except:
        format_type = 'jsonl'
        min_quality = 0.7
    
    try:
        pipeline = get_learning_pipeline()
        
        # Auto-validate high quality examples first
        pipeline.auto_validate_high_quality(0.85)
        
        # Export
        output_path = f"./training_exports/training_data_{int(time.time())}.{format_type}"
        os.makedirs(os.path.dirname(output_path), exist_ok=True)
        
        count = pipeline.export_training_data(output_path, format_type, min_quality)
        
        return JsonResponse({
            'ok': True,
            'exported_count': count,
            'file_path': output_path,
            'format': format_type
        })
    except Exception as e:
        logger.error(f"Export error: {e}")
        return JsonResponse({'ok': False, 'error': str(e)}, status=500)


@csrf_exempt
@require_http_methods(["GET"])
def ai_knowledge_search(request):
    """Search company knowledge base directly"""
    ensure_initialized()
    
    query = request.GET.get('q', '')
    limit = int(request.GET.get('limit', 5))
    filter_type = request.GET.get('type')
    
    if not query:
        return JsonResponse({'ok': False, 'error': 'Query parameter "q" required'}, status=400)
    
    try:
        vector_db = get_vector_db()
        results = vector_db.search(query, n_results=limit, filter_type=filter_type)
        
        return JsonResponse({
            'ok': True,
            'query': query,
            'results': [
                {
                    'id': r.id,
                    'content': r.content[:500] + ('...' if len(r.content) > 500 else ''),
                    'metadata': r.metadata,
                    'score': r.score,
                    'distance': r.distance
                }
                for r in results
            ]
        })
    except Exception as e:
        logger.error(f"Knowledge search error: {e}")
        return JsonResponse({'ok': False, 'error': str(e)}, status=500)


# Initialize on module load
ensure_initialized()