"""
Enhanced AI API Views - Production-grade endpoints with:
- Full streaming support (SSE)
- Comprehensive error handling
- Context management
- RLHF feedback integration
- Model management
- Analytics & monitoring
"""

import json
import logging
import time
import uuid
import asyncio
from typing import Dict, Any, Optional, List
from django.http import JsonResponse, StreamingHttpResponse
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_http_methods
from django.utils.decorators import method_decorator
from django.views import View
from django.conf import settings

logger = logging.getLogger(__name__)

# Import enhanced AI core modules
import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(__file__)), 'ai_core'))

try:
    from ai_core.llm_service_enhanced import (
        get_enhanced_llm_service,
        initialize_enhanced_llm_service,
        EnhancedLLMService,
        ReasoningMode,
        QueryComplexity
    )
    from ai_core.vector_db_enhanced import (
        get_enhanced_vector_db,
        initialize_enhanced_vector_db,
        HybridVectorDatabase
    )
    from ai_core.learning_system_enhanced import (
        get_enhanced_feedback_db,
        get_rlhf_pipeline,
        get_feedback_collector,
        initialize_enhanced_learning_system,
        EnhancedFeedbackDatabase,
        RLHFPipeline,
        FeedbackCollector,
        FeedbackType,
        PreferenceLabel
    )
    from ai_core.company_knowledge import KNOWLEDGE_CHUNKS, COMPANY_PROFILE, SERVICES
    AI_CORE_AVAILABLE = True
except ImportError as e:
    logger.error(f"Enhanced AI Core modules not available: {e}")
    AI_CORE_AVAILABLE = False

# Global initialization flag
_initialized = False
_initialization_lock = asyncio.Lock()


async def ensure_initialized_async():
    """Ensure all AI systems are initialized (async version)"""
    global _initialized
    if not _initialized and AI_CORE_AVAILABLE:
        async with _initialization_lock:
            if not _initialized:  # Double-check after acquiring lock
                try:
                    # Initialize vector database
                    vector_db = get_enhanced_vector_db()
                    await asyncio.get_event_loop().run_in_executor(None, vector_db.initialize)
                    await asyncio.get_event_loop().run_in_executor(
                        None, vector_db.add_knowledge_chunks, KNOWLEDGE_CHUNKS
                    )

                    # Initialize LLM service with vector DB
                    llm_service = get_enhanced_llm_service()
                    llm_service.set_vector_db(vector_db)

                    # Initialize learning system
                    initialize_enhanced_learning_system(llm_service)

                    _initialized = True
                    logger.info("✅ Enhanced AI Core systems initialized successfully")
                except Exception as e:
                    logger.error(f"❌ Enhanced AI Core initialization failed: {e}")
                    raise


def ensure_initialized():
    """Synchronous initialization for non-async contexts"""
    global _initialized
    if not _initialized and AI_CORE_AVAILABLE:
        try:
            vector_db = get_enhanced_vector_db()
            vector_db.initialize()
            vector_db.add_knowledge_chunks(KNOWLEDGE_CHUNKS)

            llm_service = get_enhanced_llm_service()
            llm_service.set_vector_db(vector_db)

            initialize_enhanced_learning_system(llm_service)

            _initialized = True
            logger.info("✅ Enhanced AI Core systems initialized successfully")
        except Exception as e:
            logger.error(f"❌ Enhanced AI Core initialization failed: {e}")


# =============================================================================
# MAIN CHAT ENDPOINT
# =============================================================================

@csrf_exempt
@require_http_methods(["POST"])
def ai_chat(request):
    """
    Main AI chat endpoint with full streaming support.
    
    POST /api/ai-chat/
    Body: {
        "message": "user message",
        "session_id": "optional-session-id",
        "model": "optional-model-name",
        "stream": true/false,
        "temperature": 0.7,
        "max_tokens": 4096,
        "use_rag": true,
        "reasoning_mode": "direct|chain_of_thought|tree_of_thoughts",
        "metadata": {}
    }
    """
    ensure_initialized()

    if not AI_CORE_AVAILABLE:
        return JsonResponse({
            'ok': False,
            'error': 'AI core systems not available. Please install dependencies: pip install chromadb sentence-transformers rank-bm25 openai groq google-generativeai',
            'missing_deps': True
        }, status=503)

    try:
        data = json.loads(request.body)
    except json.JSONDecodeError:
        return JsonResponse({'ok': False, 'error': 'Invalid JSON'}, status=400)

    # Extract parameters
    user_message = data.get('message', '').strip()
    session_id = data.get('session_id', f"session_{uuid.uuid4().hex[:12]}")
    model_name = data.get('model')
    stream = data.get('stream', False)
    temperature = data.get('temperature')
    max_tokens = data.get('max_tokens')
    use_rag = data.get('use_rag', True)
    reasoning_mode_str = data.get('reasoning_mode', 'auto')
    request_metadata = data.get('metadata', {})

    if not user_message:
        return JsonResponse({'ok': False, 'error': 'Message cannot be empty'}, status=400)

    # Parse reasoning mode
    reasoning_mode = None
    if reasoning_mode_str != 'auto':
        try:
            reasoning_mode = ReasoningMode(reasoning_mode_str)
        except ValueError:
            return JsonResponse({
                'ok': False,
                'error': f'Invalid reasoning_mode. Options: direct, chain_of_thought, tree_of_thoughts'
            }, status=400)

    try:
        llm_service = get_enhanced_llm_service()

        if stream:
            return _stream_response(
                llm_service, user_message, session_id, model_name,
                temperature, max_tokens, use_rag, reasoning_mode, request_metadata
            )
        else:
            return _sync_response(
                llm_service, user_message, session_id, model_name,
                temperature, max_tokens, use_rag, reasoning_mode, request_metadata
            )

    except Exception as e:
        logger.error(f"AI chat error: {e}", exc_info=True)
        return JsonResponse({
            'ok': False,
            'error': str(e),
            'message': 'I encountered an error processing your request. Please try again.',
            'session_id': session_id
        }, status=500)


def _sync_response(
    llm_service: EnhancedLLMService,
    user_message: str,
    session_id: str,
    model_name: Optional[str],
    temperature: Optional[float],
    max_tokens: Optional[int],
    use_rag: bool,
    reasoning_mode: Optional[ReasoningMode],
    request_metadata: Dict
) -> JsonResponse:
    """Handle synchronous (non-streaming) response"""

    async def get_response():
        return await llm_service.generate_response(
            user_message=user_message,
            session_id=session_id,
            model_name=model_name,
            stream=False,
            use_rag=use_rag,
            temperature=temperature,
            max_tokens=max_tokens,
            reasoning_mode=reasoning_mode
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
        'sources': response.metadata.get('rag_sources', []),
        'reranked': response.metadata.get('reranked', False),
        'query_analysis': response.metadata.get('query_analysis', {}),
        'reasoning_mode': response.metadata.get('reasoning_mode', 'direct'),
        'turn_id': response.metadata.get('turn_id', uuid.uuid4().hex[:16])
    }

    return JsonResponse(response_data)


def _stream_response(
    llm_service: EnhancedLLMService,
    user_message: str,
    session_id: str,
    model_name: Optional[str],
    temperature: Optional[float],
    max_tokens: Optional[int],
    use_rag: bool,
    reasoning_mode: Optional[ReasoningMode],
    request_metadata: Dict
) -> StreamingHttpResponse:
    """Handle streaming response via Server-Sent Events"""

    async def generate_stream():
        # First, send metadata
        yield f"data: {json.dumps({'type': 'metadata', 'session_id': session_id})}\n\n"

        full_content = []
        turn_id = uuid.uuid4().hex[:16]

        try:
            async for chunk in llm_service.generate_response(
                user_message=user_message,
                session_id=session_id,
                model_name=model_name,
                stream=True,
                use_rag=use_rag,
                temperature=temperature,
                max_tokens=max_tokens,
                reasoning_mode=reasoning_mode
            ):
                full_content.append(chunk)
                yield f"data: {json.dumps({'type': 'chunk', 'content': chunk, 'turn_id': turn_id})}\n\n"

            # Send completion with metadata
            complete_content = "".join(full_content)
            yield f"data: {json.dumps({'type': 'done', 'session_id': session_id, 'turn_id': turn_id, 'full_content': complete_content})}\n\n"

        except Exception as e:
            logger.error(f"Streaming error: {e}")
            yield f"data: {json.dumps({'type': 'error', 'error': str(e)})}\n\n"

    def sync_generator():
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        try:
            async_gen = generate_stream()
            while True:
                try:
                    chunk = loop.run_until_complete(async_gen.__anext__())
                    yield chunk
                except StopAsyncIteration:
                    break
        except Exception as e:
            logger.error(f"Stream generator error: {e}")
            yield f"data: {json.dumps({'type': 'error', 'error': str(e)})}\n\n"
        finally:
            loop.close()

    response = StreamingHttpResponse(
        sync_generator(),
        content_type='text/event-stream'
    )
    response['Cache-Control'] = 'no-cache'
    response['X-Accel-Buffering'] = 'no'
    response['Access-Control-Allow-Origin'] = '*'
    return response


# =============================================================================
# HEALTH & STATUS ENDPOINTS
# =============================================================================

@csrf_exempt
@require_http_methods(["GET"])
def terminal_health(request):
    """Comprehensive health check endpoint"""
    ensure_initialized()

    if not AI_CORE_AVAILABLE:
        return JsonResponse({
            'status': 'degraded',
            'ai_available': False,
            'message': 'AI core not initialized',
            'services': {},
            'timestamp': time.time()
        })

    try:
        llm_service = get_enhanced_llm_service()
        vector_db = get_enhanced_vector_db()
        feedback_db = get_enhanced_feedback_db()
        rlhf_pipeline = get_rlhf_pipeline()

        usage_stats = llm_service.get_usage_stats()
        vector_stats = vector_db.get_stats()
        learning_stats = feedback_db.get_stats()

        return JsonResponse({
            'status': 'healthy',
            'ai_available': True,
            'message': '🟢 WebsiteExpress Aura AI — FULLY OPERATIONAL',
            'version': '2.0.0-enhanced',
            'models': usage_stats.get('models_available', []),
            'default_model': usage_stats.get('default_model'),
            'rag_enabled': usage_stats.get('rag_enabled', False),
            'reranker_available': usage_stats.get('reranker_available', False),
            'vector_db': vector_stats,
            'learning_system': learning_stats,
            'usage': {
                'total_tokens': usage_stats.get('total_tokens', 0),
                'estimated_cost_usd': usage_stats.get('estimated_cost_usd', 0),
                'total_requests': usage_stats.get('total_requests', 0),
                'error_rate': usage_stats.get('error_rate', 0)
            },
            'capabilities': {
                'streaming': True,
                'rag': True,
                'hybrid_search': True,
                'reranking': True,
                'chain_of_thought': True,
                'model_routing': True,
                'conversation_summarization': True,
                'rlhf_learning': True,
                'preference_learning': True,
                'reward_modeling': True
            },
            'timestamp': time.time()
        })
    except Exception as e:
        logger.error(f"Health check error: {e}", exc_info=True)
        return JsonResponse({
            'status': 'degraded',
            'ai_available': False,
            'error': str(e),
            'timestamp': time.time()
        }, status=500)


@csrf_exempt
@require_http_methods(["GET"])
def ai_models(request):
    """Get available models with detailed capabilities"""
    ensure_initialized()

    try:
        llm_service = get_enhanced_llm_service()
        usage = llm_service.get_usage_stats()

        models_info = []
        for name, config in llm_service.model_configs.items():
            models_info.append({
                'name': name,
                'provider': config.provider.value,
                'max_tokens': config.max_tokens,
                'context_window': config.context_window,
                'supports_streaming': config.supports_streaming,
                'supports_tools': config.supports_tools,
                'cost_per_1k_input': config.cost_per_1k_input,
                'cost_per_1k_output': config.cost_per_1k_output,
                'best_for': [c.value for c in config.best_for],
                'reasoning_mode': config.reasoning_mode.value,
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


# =============================================================================
# CONVERSATION MANAGEMENT
# =============================================================================

@csrf_exempt
@require_http_methods(["GET"])
def ai_conversation_history(request):
    """Get conversation history for a session"""
    ensure_initialized()

    session_id = request.GET.get('session_id')
    limit = int(request.GET.get('limit', 50))
    include_reasoning = request.GET.get('include_reasoning', 'false').lower() == 'true'

    if not session_id:
        return JsonResponse({'ok': False, 'error': 'session_id required'}, status=400)

    try:
        llm_service = get_enhanced_llm_service()
        history = llm_service.get_conversation_history(session_id)
        summary = llm_service.get_conversation_summary(session_id)

        return JsonResponse({
            'ok': True,
            'session_id': session_id,
            'history': history[-limit:] if limit else history,
            'summary': summary,
            'total_turns': len(history)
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
        llm_service = get_enhanced_llm_service()
        llm_service.clear_memory(session_id)
        return JsonResponse({'ok': True, 'message': 'Session cleared'})
    except Exception as e:
        return JsonResponse({'ok': False, 'error': str(e)}, status=500)


# =============================================================================
# FEEDBACK & LEARNING ENDPOINTS
# =============================================================================

@csrf_exempt
@require_http_methods(["POST"])
def ai_feedback(request):
    """
    Submit explicit feedback for a response.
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
            type_map = {
                'positive': FeedbackType.POSITIVE,
                'negative': FeedbackType.NEGATIVE,
                'correction': FeedbackType.CORRECTION
            }
            feedback_type = type_map.get(feedback_type_str, FeedbackType.RATING)

            from ai_core.learning_system_enhanced import FeedbackEntry
            feedback_db = get_enhanced_feedback_db()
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
        "signal": "copy_code|scroll_to_bottom|quick_exit|regenerate|follow_up|share|export|thumbs_up|thumbs_down"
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
    metadata = data.get('metadata', {})

    if not all([session_id, turn_id, signal]):
        return JsonResponse({'ok': False, 'error': 'Missing required fields'}, status=400)

    try:
        collector = get_feedback_collector()
        collector.record_implicit_feedback(session_id, turn_id, signal, metadata)
        return JsonResponse({'ok': True})
    except Exception as e:
        logger.error(f"Implicit feedback error: {e}")
        return JsonResponse({'ok': False, 'error': str(e)}, status=500)


@csrf_exempt
@require_http_methods(["POST"])
def ai_preference(request):
    """
    Record explicit preference between two responses.
    POST /api/ai-preference/
    Body: {
        "session_id": "...",
        "prompt": "...",
        "response_a": "...",
        "response_b": "...",
        "model_a": "...",
        "model_b": "...",
        "preference": "a_better|b_better|equal|both_bad"
    }
    """
    ensure_initialized()

    try:
        data = json.loads(request.body)
    except json.JSONDecodeError:
        return JsonResponse({'ok': False, 'error': 'Invalid JSON'}, status=400)

    session_id = data.get('session_id')
    prompt = data.get('prompt')
    response_a = data.get('response_a')
    response_b = data.get('response_b')
    model_a = data.get('model_a')
    model_b = data.get('model_b')
    preference_str = data.get('preference')
    user_id = data.get('user_id')

    if not all([session_id, prompt, response_a, response_b, model_a, model_b, preference_str]):
        return JsonResponse({'ok': False, 'error': 'Missing required fields'}, status=400)

    try:
        preference = PreferenceLabel(preference_str)
    except ValueError:
        return JsonResponse({'ok': False, 'error': 'Invalid preference value'}, status=400)

    try:
        collector = get_feedback_collector()
        success = collector.record_preference(
            session_id=session_id,
            prompt=prompt,
            response_a=response_a,
            response_b=response_b,
            model_a=model_a,
            model_b=model_b,
            preference=preference,
            user_id=user_id
        )

        if success:
            return JsonResponse({'ok': True, 'message': 'Preference recorded'})
        else:
            return JsonResponse({'ok': False, 'error': 'Failed to save preference'}, status=500)
    except Exception as e:
        logger.error(f"Preference error: {e}")
        return JsonResponse({'ok': False, 'error': str(e)}, status=500)


@csrf_exempt
@require_http_methods(["POST"])
def ai_correction(request):
    """
    Record user correction to a response.
    POST /api/ai-correction/
    Body: {
        "session_id": "...",
        "turn_id": "...",
        "corrected_response": "..."
    }
    """
    ensure_initialized()

    try:
        data = json.loads(request.body)
    except json.JSONDecodeError:
        return JsonResponse({'ok': False, 'error': 'Invalid JSON'}, status=400)

    session_id = data.get('session_id')
    turn_id = data.get('turn_id')
    corrected_response = data.get('corrected_response')
    user_id = data.get('user_id')

    if not all([session_id, turn_id, corrected_response]):
        return JsonResponse({'ok': False, 'error': 'Missing required fields'}, status=400)

    try:
        collector = get_feedback_collector()
        success = collector.record_correction(
            session_id=session_id,
            turn_id=turn_id,
            corrected_response=corrected_response,
            user_id=user_id
        )

        if success:
            return JsonResponse({'ok': True, 'message': 'Correction recorded'})
        else:
            return JsonResponse({'ok': False, 'error': 'Failed to save correction'}, status=500)
    except Exception as e:
        logger.error(f"Correction error: {e}")
        return JsonResponse({'ok': False, 'error': str(e)}, status=500)


# =============================================================================
# ANALYTICS & LEARNING ENDPOINTS
# =============================================================================

@csrf_exempt
@require_http_methods(["GET"])
def ai_analytics(request):
    """Get comprehensive analytics and learning system stats"""
    ensure_initialized()

    try:
        feedback_db = get_enhanced_feedback_db()
        rlhf_pipeline = get_rlhf_pipeline()
        llm_service = get_enhanced_llm_service()

        # Overall stats
        learning_stats = feedback_db.get_stats()

        # Model performance
        model_performance = {}
        for model_name in llm_service.model_configs.keys():
            model_performance[model_name] = feedback_db.get_model_performance(model_name)

        # Recent learning examples
        recent_examples = feedback_db.get_learning_examples(limit=10)
        recent_preferences = feedback_db.get_preference_pairs(limit=10)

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
            ],
            'recent_preference_pairs': [
                {
                    'id': p.id,
                    'label': p.label.value,
                    'source': p.source,
                    'quality_a': p.quality_score_a,
                    'quality_b': p.quality_score_b,
                    'validated': p.validated,
                    'created_at': p.created_at
                }
                for p in recent_preferences
            ],
            'rlhf_pipeline_status': {
                'processing': rlhf_pipeline.processing,
                'auto_validate_threshold': rlhf_pipeline.auto_validate_threshold
            }
        })
    except Exception as e:
        logger.error(f"Analytics error: {e}")
        return JsonResponse({'ok': False, 'error': str(e)}, status=500)


@csrf_exempt
@require_http_methods(["POST"])
def ai_trigger_learning(request):
    """Manually trigger the RLHF learning pipeline"""
    ensure_initialized()

    try:
        rlhf_pipeline = get_rlhf_pipeline()
        results = rlhf_pipeline.process_feedback_loop()
        return JsonResponse({
            'ok': True,
            'message': 'Learning pipeline executed',
            'results': results
        })
    except Exception as e:
        logger.error(f"Trigger learning error: {e}")
        return JsonResponse({'ok': False, 'error': str(e)}, status=500)


@csrf_exempt
@require_http_methods(["POST"])
def ai_export_training_data(request):
    """Export training data for fine-tuning (SFT, DPO, Reward Model)"""
    ensure_initialized()

    try:
        data = json.loads(request.body)
        export_type = data.get('type', 'sft')  # 'sft', 'dpo', 'reward', 'all'
        format_type = data.get('format', 'jsonl')
        min_quality = data.get('min_quality', 0.7)
        validated_only = data.get('validated_only', True)
    except:
        export_type = 'sft'
        format_type = 'jsonl'
        min_quality = 0.7
        validated_only = True

    try:
        rlhf_pipeline = get_rlhf_pipeline()
        timestamp = int(time.time())
        results = {}

        if export_type in ['sft', 'all']:
            output_path = f"./training_exports/sft_{timestamp}.{format_type}"
            count = rlhf_pipeline.export_sft_data(output_path, format_type, min_quality, validated_only)
            results['sft'] = {'exported': count, 'path': output_path}

        if export_type in ['dpo', 'all']:
            output_path = f"./training_exports/dpo_{timestamp}.{format_type}"
            count = rlhf_pipeline.export_dpo_data(output_path, format_type, min_quality, validated_only)
            results['dpo'] = {'exported': count, 'path': output_path}

        if export_type in ['reward', 'all']:
            output_path = f"./training_exports/reward_{timestamp}.{format_type}"
            count = rlhf_pipeline.export_reward_model_data(output_path, format_type, validated_only)
            results['reward'] = {'exported': count, 'path': output_path}

        return JsonResponse({
            'ok': True,
            'exports': results
        })
    except Exception as e:
        logger.error(f"Export error: {e}")
        return JsonResponse({'ok': False, 'error': str(e)}, status=500)


# =============================================================================
# KNOWLEDGE BASE ENDPOINTS
# =============================================================================

@csrf_exempt
@require_http_methods(["GET"])
def ai_knowledge_search(request):
    """Search company knowledge base directly with hybrid search"""
    ensure_initialized()

    query = request.GET.get('q', '')
    limit = int(request.GET.get('limit', 10))
    filter_type = request.GET.get('type')
    use_hybrid = request.GET.get('hybrid', 'true').lower() == 'true'
    use_reranker = request.GET.get('rerank', 'true').lower() == 'true'

    if not query:
        return JsonResponse({'ok': False, 'error': 'Query parameter "q" required'}, status=400)

    try:
        vector_db = get_enhanced_vector_db()
        results = vector_db.search(
            query=query,
            n_results=limit,
            filter_type=filter_type,
            use_hybrid=use_hybrid,
            use_reranker=use_reranker
        )

        return JsonResponse({
            'ok': True,
            'query': query,
            'hybrid_search': use_hybrid,
            'reranked': use_reranker,
            'results': [
                {
                    'id': r.id,
                    'content': r.content[:500] + ('...' if len(r.content) > 500 else ''),
                    'metadata': r.metadata,
                    'score': r.score,
                    'vector_score': r.vector_score,
                    'bm25_score': r.bm25_score,
                    'rerank_score': r.rerank_score,
                    'distance': r.distance,
                    'chunk_index': r.chunk_index,
                    'parent_doc_id': r.parent_doc_id
                }
                for r in results
            ]
        })
    except Exception as e:
        logger.error(f"Knowledge search error: {e}")
        return JsonResponse({'ok': False, 'error': str(e)}, status=500)


@csrf_exempt
@require_http_methods(["GET"])
def ai_knowledge_stats(request):
    """Get knowledge base statistics"""
    ensure_initialized()

    try:
        vector_db = get_enhanced_vector_db()
        stats = vector_db.get_stats()
        return JsonResponse({'ok': True, 'stats': stats})
    except Exception as e:
        logger.error(f"Knowledge stats error: {e}")
        return JsonResponse({'ok': False, 'error': str(e)}, status=500)


@csrf_exempt
@require_http_methods(["POST"])
def ai_reload_knowledge(request):
    """Reload knowledge base from company_knowledge.py"""
    ensure_initialized()

    try:
        vector_db = get_enhanced_vector_db()
        vector_db.reset()
        count = vector_db.add_knowledge_chunks(KNOWLEDGE_CHUNKS)
        return JsonResponse({
            'ok': True,
            'message': f'Knowledge base reloaded with {count} chunks',
            'chunks_added': count
        })
    except Exception as e:
        logger.error(f"Reload knowledge error: {e}")
        return JsonResponse({'ok': False, 'error': str(e)}, status=500)


# =============================================================================
# MODEL COMPARISON (A/B TESTING)
# =============================================================================

@csrf_exempt
@require_http_methods(["POST"])
def ai_compare_models(request):
    """
    Compare two models on the same prompt.
    POST /api/ai-compare/
    Body: {
        "prompt": "...",
        "model_a": "model_name",
        "model_b": "model_name",
        "session_id": "optional",
        "use_rag": true
    }
    """
    ensure_initialized()

    try:
        data = json.loads(request.body)
    except json.JSONDecodeError:
        return JsonResponse({'ok': False, 'error': 'Invalid JSON'}, status=400)

    prompt = data.get('prompt', '').strip()
    model_a = data.get('model_a')
    model_b = data.get('model_b')
    session_id = data.get('session_id', f"compare_{uuid.uuid4().hex[:8]}")
    use_rag = data.get('use_rag', True)

    if not prompt or not model_a or not model_b:
        return JsonResponse({'ok': False, 'error': 'prompt, model_a, model_b required'}, status=400)

    try:
        llm_service = get_enhanced_llm_service()

        # Generate both responses
        response_a = asyncio.run(llm_service.generate_response(
            user_message=prompt,
            session_id=f"{session_id}_a",
            model_name=model_a,
            stream=False,
            use_rag=use_rag
        ))

        response_b = asyncio.run(llm_service.generate_response(
            user_message=prompt,
            session_id=f"{session_id}_b",
            model_name=model_b,
            stream=False,
            use_rag=use_rag
        ))

        comparison_id = uuid.uuid4().hex[:16]
        comparison = {
            'id': comparison_id,
            'prompt': prompt,
            'model_a': model_a,
            'model_b': model_b,
            'response_a': response_a.content,
            'response_b': response_b.content,
            'latency_a': response_a.latency_ms,
            'latency_b': response_b.latency_ms,
            'usage_a': response_a.usage,
            'usage_b': response_b.usage,
            'sources_a': response_a.metadata.get('rag_sources', []),
            'sources_b': response_b.metadata.get('rag_sources', [])
        }

        return JsonResponse({
            'ok': True,
            'comparison': comparison
        })
    except Exception as e:
        logger.error(f"Model comparison error: {e}")
        return JsonResponse({'ok': False, 'error': str(e)}, status=500)


# =============================================================================
# SYSTEM ADMIN ENDPOINTS
# =============================================================================

@csrf_exempt
@require_http_methods(["GET"])
def ai_system_stats(request):
    """Get comprehensive system statistics"""
    ensure_initialized()

    try:
        llm_service = get_enhanced_llm_service()
        vector_db = get_enhanced_vector_db()
        feedback_db = get_enhanced_feedback_db()

        return JsonResponse({
            'ok': True,
            'llm_service': llm_service.get_usage_stats(),
            'vector_db': vector_db.get_stats(),
            'learning_system': feedback_db.get_stats(),
            'timestamp': time.time()
        })
    except Exception as e:
        logger.error(f"System stats error: {e}")
        return JsonResponse({'ok': False, 'error': str(e)}, status=500)


# Initialize on module load
ensure_initialized()