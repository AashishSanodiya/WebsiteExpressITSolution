"""
AI Core Package for WebsiteExpress - Advanced AI with RAG, Learning, and Aura Persona
"""

__version__ = "2.0.0"
__author__ = "WebsiteExpress IT Solution"

# Core modules
from .company_knowledge import COMPANY_PROFILE, SERVICES, KNOWLEDGE_CHUNKS
from .vector_db import VectorDatabaseService, get_vector_db, initialize_vector_db
from .llm_service import LLMService, get_llm_service, initialize_llm_service
from .learning_system import (
    FeedbackDatabase, SelfLearningPipeline, FeedbackCollector,
    FeedbackType, ConversationTurn, FeedbackEntry, LearningExample,
    get_feedback_db, get_learning_pipeline, get_feedback_collector,
    initialize_learning_system
)
from .views import (
    ai_chat, terminal_health, ai_feedback, ai_implicit_feedback,
    ai_conversation_history, ai_clear_session, ai_models,
    ai_analytics, ai_export_training_data, ai_knowledge_search
)

__all__ = [
    # Knowledge
    'COMPANY_PROFILE', 'SERVICES', 'KNOWLEDGE_CHUNKS',
    # Vector DB
    'VectorDatabaseService', 'get_vector_db', 'initialize_vector_db',
    # LLM Service
    'LLMService', 'get_llm_service', 'initialize_llm_service',
    # Learning System
    'FeedbackDatabase', 'SelfLearningPipeline', 'FeedbackCollector',
    'FeedbackType', 'ConversationTurn', 'FeedbackEntry', 'LearningExample',
    'get_feedback_db', 'get_learning_pipeline', 'get_feedback_collector',
    'initialize_learning_system',
    # API Views
    'ai_chat', 'terminal_health', 'ai_feedback', 'ai_implicit_feedback',
    'ai_conversation_history', 'ai_clear_session', 'ai_models',
    'ai_analytics', 'ai_export_training_data', 'ai_knowledge_search',
]