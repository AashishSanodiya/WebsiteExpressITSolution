"""
Enhanced Self-Learning System with RLHF (Reinforcement Learning from Human Feedback)
Features:
- Preference Learning (DPO - Direct Preference Optimization)
- Reward Model Training
- Automatic Preference Pair Generation
- Model Evaluation & A/B Testing
- Continuous Improvement Pipeline
- Implicit & Explicit Feedback Integration
"""

import os
import json
import sqlite3
import threading
import time
import hashlib
import logging
from datetime import datetime, timedelta
from typing import Dict, List, Any, Optional, Tuple, Literal
from dataclasses import dataclass, asdict, field
from enum import Enum
from collections import defaultdict
import uuid

logger = logging.getLogger(__name__)

try:
    import numpy as np
    NUMPY_AVAILABLE = True
except ImportError:
    NUMPY_AVAILABLE = False

try:
    from sentence_transformers import SentenceTransformer, util
    SENTENCE_TRANSFORMERS_AVAILABLE = True
except ImportError:
    SENTENCE_TRANSFORMERS_AVAILABLE = False


class FeedbackType(Enum):
    POSITIVE = "positive"
    NEGATIVE = "negative"
    CORRECTION = "correction"
    RATING = "rating"
    PREFERENCE = "preference"  # A vs B comparison


class PreferenceLabel(Enum):
    A_BETTER = "a_better"
    B_BETTER = "b_better"
    EQUAL = "equal"
    BOTH_BAD = "both_bad"


@dataclass
class ConversationTurn:
    id: str
    session_id: str
    turn_number: int
    user_message: str
    assistant_response: str
    model_used: str
    rag_sources: List[str]
    latency_ms: int
    timestamp: float
    tokens_estimate: int
    metadata: Dict[str, Any]
    reasoning_trace: Optional[str] = None


@dataclass
class FeedbackEntry:
    id: str
    session_id: str
    turn_id: str
    feedback_type: FeedbackType
    rating: Optional[int] = None  # 1-5 for rating type
    comment: Optional[str] = None
    timestamp: float = field(default_factory=time.time)
    user_id: Optional[str] = None
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class PreferencePair:
    """Pair of responses for preference learning (DPO)"""
    id: str
    prompt: str
    response_a: str
    response_b: str
    model_a: str
    model_b: str
    label: PreferenceLabel
    source: str  # 'human', 'auto', 'model_judge'
    quality_score_a: float = 0.0
    quality_score_b: float = 0.0
    created_at: float = field(default_factory=time.time)
    validated: bool = False
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class LearningExample:
    """Training example for SFT (Supervised Fine-Tuning)"""
    id: str
    input_text: str
    expected_output: str
    actual_output: str
    category: str
    quality_score: float
    source: str
    created_at: float
    validated: bool = False
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class RewardModelExample:
    """Example for reward model training"""
    id: str
    prompt: str
    response: str
    reward: float  # 0-1
    feedback_type: FeedbackType
    created_at: float
    validated: bool = False


@dataclass
class ModelComparison:
    """A/B test result between models"""
    id: str
    model_a: str
    model_b: str
    prompt: str
    response_a: str
    response_b: str
    winner: PreferenceLabel
    judge: str  # 'human', 'auto', 'llm_judge'
    created_at: float


class EnhancedFeedbackDatabase:
    """SQLite database with support for RLHF data structures"""

    def __init__(self, db_path: str = "./learning_data/feedback_enhanced.db"):
        self.db_path = db_path
        os.makedirs(os.path.dirname(db_path), exist_ok=True)
        self._lock = threading.Lock()
        self._init_db()

    def _init_db(self):
        with self._lock:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()

            # Conversations table (enhanced)
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS conversations (
                    id TEXT PRIMARY KEY,
                    session_id TEXT NOT NULL,
                    turn_number INTEGER NOT NULL,
                    user_message TEXT NOT NULL,
                    assistant_response TEXT NOT NULL,
                    model_used TEXT NOT NULL,
                    rag_sources TEXT,
                    latency_ms INTEGER,
                    timestamp REAL NOT NULL,
                    tokens_estimate INTEGER,
                    metadata TEXT,
                    reasoning_trace TEXT
                )
            """)

            # Feedback table (enhanced)
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS feedback (
                    id TEXT PRIMARY KEY,
                    session_id TEXT NOT NULL,
                    turn_id TEXT NOT NULL,
                    feedback_type TEXT NOT NULL,
                    rating INTEGER,
                    comment TEXT,
                    timestamp REAL NOT NULL,
                    user_id TEXT,
                    metadata TEXT
                )
            """)

            # Preference pairs for DPO
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS preference_pairs (
                    id TEXT PRIMARY KEY,
                    prompt TEXT NOT NULL,
                    response_a TEXT NOT NULL,
                    response_b TEXT NOT NULL,
                    model_a TEXT NOT NULL,
                    model_b TEXT NOT NULL,
                    label TEXT NOT NULL,
                    source TEXT NOT NULL,
                    quality_score_a REAL DEFAULT 0,
                    quality_score_b REAL DEFAULT 0,
                    created_at REAL NOT NULL,
                    validated INTEGER DEFAULT 0,
                    metadata TEXT
                )
            """)

            # Learning examples for SFT
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS learning_examples (
                    id TEXT PRIMARY KEY,
                    input_text TEXT NOT NULL,
                    expected_output TEXT NOT NULL,
                    actual_output TEXT NOT NULL,
                    category TEXT NOT NULL,
                    quality_score REAL NOT NULL,
                    source TEXT NOT NULL,
                    created_at REAL NOT NULL,
                    validated INTEGER DEFAULT 0,
                    metadata TEXT
                )
            """)

            # Reward model training data
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS reward_model_data (
                    id TEXT PRIMARY KEY,
                    prompt TEXT NOT NULL,
                    response TEXT NOT NULL,
                    reward REAL NOT NULL,
                    feedback_type TEXT NOT NULL,
                    created_at REAL NOT NULL,
                    validated INTEGER DEFAULT 0
                )
            """)

            # Model comparisons (A/B testing)
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS model_comparisons (
                    id TEXT PRIMARY KEY,
                    model_a TEXT NOT NULL,
                    model_b TEXT NOT NULL,
                    prompt TEXT NOT NULL,
                    response_a TEXT NOT NULL,
                    response_b TEXT NOT NULL,
                    winner TEXT NOT NULL,
                    judge TEXT NOT NULL,
                    created_at REAL NOT NULL
                )
            """)

            # Model performance metrics (daily aggregates)
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS model_metrics (
                    id TEXT PRIMARY KEY,
                    model_name TEXT NOT NULL,
                    date TEXT NOT NULL,
                    total_requests INTEGER DEFAULT 0,
                    avg_latency_ms REAL DEFAULT 0,
                    avg_tokens REAL DEFAULT 0,
                    positive_feedback INTEGER DEFAULT 0,
                    negative_feedback INTEGER DEFAULT 0,
                    avg_rating REAL DEFAULT 0,
                    error_count INTEGER DEFAULT 0,
                    preference_wins INTEGER DEFAULT 0,
                    preference_losses INTEGER DEFAULT 0
                )
            """)

            # Training job tracking
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS training_jobs (
                    id TEXT PRIMARY KEY,
                    job_type TEXT NOT NULL,  -- 'sft', 'dpo', 'reward_model'
                    status TEXT NOT NULL,    -- 'pending', 'running', 'completed', 'failed'
                    config TEXT,             -- JSON config
                    started_at REAL,
                    completed_at REAL,
                    output_path TEXT,
                    metrics TEXT,            -- JSON metrics
                    error_message TEXT
                )
            """)

            # Indexes
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_conversations_session ON conversations(session_id)")
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_conversations_timestamp ON conversations(timestamp)")
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_feedback_turn ON feedback(turn_id)")
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_feedback_session ON feedback(session_id)")
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_preference_pairs_label ON preference_pairs(label)")
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_preference_validated ON preference_pairs(validated)")
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_learning_category ON learning_examples(category)")
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_learning_validated ON learning_examples(validated)")
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_reward_validated ON reward_model_data(validated)")
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_model_metrics_date ON model_metrics(model_name, date)")

            conn.commit()
            conn.close()

    # =========================================================================
    # Conversation Methods
    # =========================================================================

    def save_conversation_turn(self, turn: ConversationTurn) -> bool:
        try:
            with self._lock:
                conn = sqlite3.connect(self.db_path)
                cursor = conn.cursor()
                cursor.execute("""
                    INSERT OR REPLACE INTO conversations
                    (id, session_id, turn_number, user_message, assistant_response,
                     model_used, rag_sources, latency_ms, timestamp, tokens_estimate, metadata, reasoning_trace)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """, (
                    turn.id, turn.session_id, turn.turn_number,
                    turn.user_message, turn.assistant_response,
                    turn.model_used, json.dumps(turn.rag_sources),
                    turn.latency_ms, turn.timestamp, turn.tokens_estimate,
                    json.dumps(turn.metadata), turn.reasoning_trace
                ))
                conn.commit()
                conn.close()
            return True
        except Exception as e:
            logger.error(f"Error saving conversation turn: {e}")
            return False

    def get_conversation_history(
        self,
        session_id: str,
        limit: int = 50,
        include_reasoning: bool = False
    ) -> List[ConversationTurn]:
        try:
            with self._lock:
                conn = sqlite3.connect(self.db_path)
                conn.row_factory = sqlite3.Row
                cursor = conn.cursor()
                cursor.execute("""
                    SELECT * FROM conversations
                    WHERE session_id = ?
                    ORDER BY turn_number DESC
                    LIMIT ?
                """, (session_id, limit))
                rows = cursor.fetchall()
                conn.close()

            turns = []
            for row in rows:
                turns.append(ConversationTurn(
                    id=row['id'],
                    session_id=row['session_id'],
                    turn_number=row['turn_number'],
                    user_message=row['user_message'],
                    assistant_response=row['assistant_response'],
                    model_used=row['model_used'],
                    rag_sources=json.loads(row['rag_sources'] or '[]'),
                    latency_ms=row['latency_ms'],
                    timestamp=row['timestamp'],
                    tokens_estimate=row['tokens_estimate'],
                    metadata=json.loads(row['metadata'] or '{}'),
                    reasoning_trace=row['reasoning_trace'] if include_reasoning else None
                ))
            return list(reversed(turns))
        except Exception as e:
            logger.error(f"Error getting conversation history: {e}")
            return []

    # =========================================================================
    # Feedback Methods
    # =========================================================================

    def save_feedback(self, feedback: FeedbackEntry) -> bool:
        try:
            with self._lock:
                conn = sqlite3.connect(self.db_path)
                cursor = conn.cursor()
                cursor.execute("""
                    INSERT OR REPLACE INTO feedback
                    (id, session_id, turn_id, feedback_type, rating, comment, timestamp, user_id, metadata)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """, (
                    feedback.id, feedback.session_id, feedback.turn_id,
                    feedback.feedback_type.value, feedback.rating,
                    feedback.comment, feedback.timestamp, feedback.user_id,
                    json.dumps(feedback.metadata)
                ))
                conn.commit()
                conn.close()
            return True
        except Exception as e:
            logger.error(f"Error saving feedback: {e}")
            return False

    def get_feedback_for_turn(self, turn_id: str) -> List[FeedbackEntry]:
        try:
            with self._lock:
                conn = sqlite3.connect(self.db_path)
                conn.row_factory = sqlite3.Row
                cursor = conn.cursor()
                cursor.execute("SELECT * FROM feedback WHERE turn_id = ?", (turn_id,))
                rows = cursor.fetchall()
                conn.close()

            feedback_list = []
            for row in rows:
                feedback_list.append(FeedbackEntry(
                    id=row['id'],
                    session_id=row['session_id'],
                    turn_id=row['turn_id'],
                    feedback_type=FeedbackType(row['feedback_type']),
                    rating=row['rating'],
                    comment=row['comment'],
                    timestamp=row['timestamp'],
                    user_id=row['user_id'],
                    metadata=json.loads(row['metadata'] or '{}')
                ))
            return feedback_list
        except Exception as e:
            logger.error(f"Error getting feedback: {e}")
            return []

    # =========================================================================
    # Preference Pair Methods (DPO)
    # =========================================================================

    def save_preference_pair(self, pair: PreferencePair) -> bool:
        try:
            with self._lock:
                conn = sqlite3.connect(self.db_path)
                cursor = conn.cursor()
                cursor.execute("""
                    INSERT OR REPLACE INTO preference_pairs
                    (id, prompt, response_a, response_b, model_a, model_b,
                     label, source, quality_score_a, quality_score_b,
                     created_at, validated, metadata)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """, (
                    pair.id, pair.prompt, pair.response_a, pair.response_b,
                    pair.model_a, pair.model_b, pair.label.value, pair.source,
                    pair.quality_score_a, pair.quality_score_b,
                    pair.created_at, int(pair.validated), json.dumps(pair.metadata)
                ))
                conn.commit()
                conn.close()
            return True
        except Exception as e:
            logger.error(f"Error saving preference pair: {e}")
            return False

    def get_preference_pairs(
        self,
        label: Optional[PreferenceLabel] = None,
        validated_only: bool = False,
        limit: int = 1000
    ) -> List[PreferencePair]:
        try:
            with self._lock:
                conn = sqlite3.connect(self.db_path)
                conn.row_factory = sqlite3.Row
                cursor = conn.cursor()

                query = "SELECT * FROM preference_pairs WHERE 1=1"
                params = []

                if label:
                    query += " AND label = ?"
                    params.append(label.value)
                if validated_only:
                    query += " AND validated = 1"

                query += " ORDER BY created_at DESC LIMIT ?"
                params.append(limit)

                cursor.execute(query, params)
                rows = cursor.fetchall()
                conn.close()

            pairs = []
            for row in rows:
                pairs.append(PreferencePair(
                    id=row['id'],
                    prompt=row['prompt'],
                    response_a=row['response_a'],
                    response_b=row['response_b'],
                    model_a=row['model_a'],
                    model_b=row['model_b'],
                    label=PreferenceLabel(row['label']),
                    source=row['source'],
                    quality_score_a=row['quality_score_a'],
                    quality_score_b=row['quality_score_b'],
                    created_at=row['created_at'],
                    validated=bool(row['validated']),
                    metadata=json.loads(row['metadata'] or '{}')
                ))
            return pairs
        except Exception as e:
            logger.error(f"Error getting preference pairs: {e}")
            return []

    # =========================================================================
    # Learning Example Methods (SFT)
    # =========================================================================

    def save_learning_example(self, example: LearningExample) -> bool:
        try:
            with self._lock:
                conn = sqlite3.connect(self.db_path)
                cursor = conn.cursor()
                cursor.execute("""
                    INSERT OR REPLACE INTO learning_examples
                    (id, input_text, expected_output, actual_output, category,
                     quality_score, source, created_at, validated, metadata)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """, (
                    example.id, example.input_text, example.expected_output,
                    example.actual_output, example.category, example.quality_score,
                    example.source, example.created_at, int(example.validated),
                    json.dumps(example.metadata)
                ))
                conn.commit()
                conn.close()
            return True
        except Exception as e:
            logger.error(f"Error saving learning example: {e}")
            return False

    def get_learning_examples(
        self,
        category: Optional[str] = None,
        validated_only: bool = False,
        min_quality: float = 0.0,
        limit: int = 1000
    ) -> List[LearningExample]:
        try:
            with self._lock:
                conn = sqlite3.connect(self.db_path)
                conn.row_factory = sqlite3.Row
                cursor = conn.cursor()

                query = "SELECT * FROM learning_examples WHERE quality_score >= ?"
                params = [min_quality]

                if category:
                    query += " AND category = ?"
                    params.append(category)
                if validated_only:
                    query += " AND validated = 1"

                query += " ORDER BY quality_score DESC, created_at DESC LIMIT ?"
                params.append(limit)

                cursor.execute(query, params)
                rows = cursor.fetchall()
                conn.close()

            examples = []
            for row in rows:
                examples.append(LearningExample(
                    id=row['id'],
                    input_text=row['input_text'],
                    expected_output=row['expected_output'],
                    actual_output=row['actual_output'],
                    category=row['category'],
                    quality_score=row['quality_score'],
                    source=row['source'],
                    created_at=row['created_at'],
                    validated=bool(row['validated']),
                    metadata=json.loads(row['metadata'] or '{}')
                ))
            return examples
        except Exception as e:
            logger.error(f"Error getting learning examples: {e}")
            return []

    # =========================================================================
    # Reward Model Data Methods
    # =========================================================================

    def save_reward_example(self, example: RewardModelExample) -> bool:
        try:
            with self._lock:
                conn = sqlite3.connect(self.db_path)
                cursor = conn.cursor()
                cursor.execute("""
                    INSERT OR REPLACE INTO reward_model_data
                    (id, prompt, response, reward, feedback_type, created_at, validated)
                    VALUES (?, ?, ?, ?, ?, ?, ?)
                """, (
                    example.id, example.prompt, example.response,
                    example.reward, example.feedback_type.value,
                    example.created_at, int(example.validated)
                ))
                conn.commit()
                conn.close()
            return True
        except Exception as e:
            logger.error(f"Error saving reward example: {e}")
            return False

    def get_reward_examples(self, validated_only: bool = False, limit: int = 10000) -> List[RewardModelExample]:
        try:
            with self._lock:
                conn = sqlite3.connect(self.db_path)
                conn.row_factory = sqlite3.Row
                cursor = conn.cursor()

                query = "SELECT * FROM reward_model_data WHERE 1=1"
                params = []

                if validated_only:
                    query += " AND validated = 1"

                query += " ORDER BY created_at DESC LIMIT ?"
                params.append(limit)

                cursor.execute(query, params)
                rows = cursor.fetchall()
                conn.close()

            examples = []
            for row in rows:
                examples.append(RewardModelExample(
                    id=row['id'],
                    prompt=row['prompt'],
                    response=row['response'],
                    reward=row['reward'],
                    feedback_type=FeedbackType(row['feedback_type']),
                    created_at=row['created_at'],
                    validated=bool(row['validated'])
                ))
            return examples
        except Exception as e:
            logger.error(f"Error getting reward examples: {e}")
            return []

    # =========================================================================
    # Model Comparison Methods (A/B Testing)
    # =========================================================================

    def save_model_comparison(self, comparison: ModelComparison) -> bool:
        try:
            with self._lock:
                conn = sqlite3.connect(self.db_path)
                cursor = conn.cursor()
                cursor.execute("""
                    INSERT OR REPLACE INTO model_comparisons
                    (id, model_a, model_b, prompt, response_a, response_b, winner, judge, created_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """, (
                    comparison.id, comparison.model_a, comparison.model_b,
                    comparison.prompt, comparison.response_a, comparison.response_b,
                    comparison.winner.value, comparison.judge, comparison.created_at
                ))
                conn.commit()
                conn.close()
            return True
        except Exception as e:
            logger.error(f"Error saving model comparison: {e}")
            return False

    def get_model_comparisons(self, model_a: str = None, model_b: str = None, limit: int = 100) -> List[ModelComparison]:
        try:
            with self._lock:
                conn = sqlite3.connect(self.db_path)
                conn.row_factory = sqlite3.Row
                cursor = conn.cursor()

                query = "SELECT * FROM model_comparisons WHERE 1=1"
                params = []

                if model_a:
                    query += " AND model_a = ?"
                    params.append(model_a)
                if model_b:
                    query += " AND model_b = ?"
                    params.append(model_b)

                query += " ORDER BY created_at DESC LIMIT ?"
                params.append(limit)

                cursor.execute(query, params)
                rows = cursor.fetchall()
                conn.close()

            comparisons = []
            for row in rows:
                comparisons.append(ModelComparison(
                    id=row['id'],
                    model_a=row['model_a'],
                    model_b=row['model_b'],
                    prompt=row['prompt'],
                    response_a=row['response_a'],
                    response_b=row['response_b'],
                    winner=PreferenceLabel(row['winner']),
                    judge=row['judge'],
                    created_at=row['created_at']
                ))
            return comparisons
        except Exception as e:
            logger.error(f"Error getting model comparisons: {e}")
            return []

    # =========================================================================
    # Metrics & Analytics
    # =========================================================================

    def update_daily_metrics(self, model_name: str, metrics: Dict[str, Any]) -> bool:
        try:
            date_str = datetime.now().strftime("%Y-%m-%d")
            metric_id = hashlib.md5(f"{model_name}:{date_str}".encode()).hexdigest()[:16]

            with self._lock:
                conn = sqlite3.connect(self.db_path)
                cursor = conn.cursor()

                cursor.execute("""
                    INSERT INTO model_metrics
                    (id, model_name, date, total_requests, avg_latency_ms,
                     avg_tokens, positive_feedback, negative_feedback, avg_rating,
                     error_count, preference_wins, preference_losses)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    ON CONFLICT(model_name, date) DO UPDATE SET
                        total_requests = total_requests + excluded.total_requests,
                        avg_latency_ms = (avg_latency_ms * total_requests + excluded.avg_latency_ms * excluded.total_requests) / (total_requests + excluded.total_requests),
                        avg_tokens = (avg_tokens * total_requests + excluded.avg_tokens * excluded.total_requests) / (total_requests + excluded.total_requests),
                        positive_feedback = positive_feedback + excluded.positive_feedback,
                        negative_feedback = negative_feedback + excluded.negative_feedback,
                        avg_rating = (avg_rating * (positive_feedback + negative_feedback) + excluded.avg_rating * (excluded.positive_feedback + excluded.negative_feedback)) / (positive_feedback + negative_feedback + excluded.positive_feedback + excluded.negative_feedback),
                        error_count = error_count + excluded.error_count,
                        preference_wins = preference_wins + excluded.preference_wins,
                        preference_losses = preference_losses + excluded.preference_losses
                """, (
                    metric_id, model_name, date_str,
                    metrics.get('total_requests', 0),
                    metrics.get('avg_latency_ms', 0),
                    metrics.get('avg_tokens', 0),
                    metrics.get('positive_feedback', 0),
                    metrics.get('negative_feedback', 0),
                    metrics.get('avg_rating', 0),
                    metrics.get('error_count', 0),
                    metrics.get('preference_wins', 0),
                    metrics.get('preference_losses', 0)
                ))
                conn.commit()
                conn.close()
            return True
        except Exception as e:
            logger.error(f"Error updating metrics: {e}")
            return False

    def get_model_performance(self, model_name: str, days: int = 30) -> Dict[str, Any]:
        try:
            cutoff_date = (datetime.now() - timedelta(days=days)).strftime("%Y-%m-%d")

            with self._lock:
                conn = sqlite3.connect(self.db_path)
                conn.row_factory = sqlite3.Row
                cursor = conn.cursor()
                cursor.execute("""
                    SELECT * FROM model_metrics
                    WHERE model_name = ? AND date >= ?
                    ORDER BY date DESC
                """, (model_name, cutoff_date))
                rows = cursor.fetchall()
                conn.close()

            if not rows:
                return {"model": model_name, "data_available": False}

            total_requests = sum(r['total_requests'] for r in rows)
            avg_latency = sum(r['avg_latency_ms'] * r['total_requests'] for r in rows) / max(total_requests, 1)
            total_positive = sum(r['positive_feedback'] for r in rows)
            total_negative = sum(r['negative_feedback'] for r in rows)
            total_feedback = total_positive + total_negative
            avg_rating = sum(r['avg_rating'] * (r['positive_feedback'] + r['negative_feedback']) for r in rows) / max(total_feedback, 1)
            total_errors = sum(r['error_count'] for r in rows)
            total_wins = sum(r['preference_wins'] for r in rows)
            total_losses = sum(r['preference_losses'] for r in rows)

            return {
                "model": model_name,
                "period_days": days,
                "total_requests": total_requests,
                "avg_latency_ms": round(avg_latency, 2),
                "positive_feedback": total_positive,
                "negative_feedback": total_negative,
                "feedback_ratio": round(total_positive / max(total_feedback, 1), 3),
                "avg_rating": round(avg_rating, 2),
                "error_rate": round(total_errors / max(total_requests, 1), 4),
                "preference_win_rate": round(total_wins / max(total_wins + total_losses, 1), 3),
                "data_available": True
            }
        except Exception as e:
            logger.error(f"Error getting model performance: {e}")
            return {"model": model_name, "error": str(e)}

    def get_stats(self) -> Dict[str, Any]:
        try:
            with self._lock:
                conn = sqlite3.connect(self.db_path)
                cursor = conn.cursor()

                cursor.execute("SELECT COUNT(*) FROM conversations")
                total_conversations = cursor.fetchone()[0]

                cursor.execute("SELECT COUNT(DISTINCT session_id) FROM conversations")
                unique_sessions = cursor.fetchone()[0]

                cursor.execute("SELECT COUNT(*) FROM feedback")
                total_feedback = cursor.fetchone()[0]

                cursor.execute("SELECT COUNT(*) FROM preference_pairs")
                total_preferences = cursor.fetchone()[0]

                cursor.execute("SELECT COUNT(*) FROM preference_pairs WHERE validated = 1")
                validated_preferences = cursor.fetchone()[0]

                cursor.execute("SELECT COUNT(*) FROM learning_examples")
                total_examples = cursor.fetchone()[0]

                cursor.execute("SELECT COUNT(*) FROM learning_examples WHERE validated = 1")
                validated_examples = cursor.fetchone()[0]

                cursor.execute("SELECT COUNT(*) FROM reward_model_data")
                total_reward = cursor.fetchone()[0]

                cursor.execute("SELECT COUNT(*) FROM model_comparisons")
                total_comparisons = cursor.fetchone()[0]

                conn.close()

            return {
                "total_conversation_turns": total_conversations,
                "unique_sessions": unique_sessions,
                "total_feedback_entries": total_feedback,
                "total_preference_pairs": total_preferences,
                "validated_preference_pairs": validated_preferences,
                "total_learning_examples": total_examples,
                "validated_examples": validated_examples,
                "total_reward_examples": total_reward,
                "total_model_comparisons": total_comparisons,
                "database_path": self.db_path
            }
        except Exception as e:
            logger.error(f"Error getting stats: {e}")
            return {"error": str(e)}


class PreferenceDataGenerator:
    """
    Generates preference pairs from various signals for DPO training
    """

    def __init__(self, feedback_db: EnhancedFeedbackDatabase, llm_service=None):
        self.feedback_db = feedback_db
        self.llm_service = llm_service
        self.similarity_model = None
        if SENTENCE_TRANSFORMERS_AVAILABLE:
            try:
                self.similarity_model = SentenceTransformer('all-MiniLM-L6-v2')
            except Exception as e:
                logger.warning(f"Could not load similarity model: {e}")

    def generate_from_explicit_feedback(self) -> int:
        """Generate preference pairs from explicit ratings/comparisons"""
        generated = 0

        # Get turns with both positive and negative feedback
        try:
            with self.feedback_db._lock:
                conn = sqlite3.connect(self.feedback_db.db_path)
                conn.row_factory = sqlite3.Row
                cursor = conn.cursor()

                # Find sessions with mixed feedback on similar queries
                cursor.execute("""
                    SELECT f1.session_id, f1.turn_id as turn_id_a, f2.turn_id as turn_id_b
                    FROM feedback f1
                    JOIN feedback f2 ON f1.session_id = f2.session_id
                    WHERE f1.feedback_type = 'positive'
                    AND f2.feedback_type = 'negative'
                    AND f1.turn_id != f2.turn_id
                """)
                pairs = cursor.fetchall()
                conn.close()

            for pair in pairs:
                # Get the conversation turns
                turn_a = self._get_turn(pair['turn_id_a'])
                turn_b = self._get_turn(pair['turn_id_b'])

                if turn_a and turn_b:
                    # Check if they're for similar queries (same intent)
                    if self._similar_intent(turn_a.user_message, turn_b.user_message):
                        pref_pair = PreferencePair(
                            id=hashlib.md5(f"{pair['turn_id_a']}:{pair['turn_id_b']}".encode()).hexdigest()[:16],
                            prompt=turn_a.user_message,
                            response_a=turn_a.assistant_response,
                            response_b=turn_b.assistant_response,
                            model_a=turn_a.model_used,
                            model_b=turn_b.model_used,
                            label=PreferenceLabel.A_BETTER,
                            source='human_feedback',
                            quality_score_a=0.8,
                            quality_score_b=0.3,
                            metadata={'source_turns': [turn_a.id, turn_b.id]}
                        )
                        self.feedback_db.save_preference_pair(pref_pair)
                        generated += 1

        except Exception as e:
            logger.error(f"Error generating from explicit feedback: {e}")

        return generated

    def generate_from_model_comparisons(self) -> int:
        """Generate preference pairs from A/B test comparisons"""
        generated = 0

        comparisons = self.feedback_db.get_model_comparisons(limit=500)
        for comp in comparisons:
            pref_pair = PreferencePair(
                id=comp.id,
                prompt=comp.prompt,
                response_a=comp.response_a,
                response_b=comp.response_b,
                model_a=comp.model_a,
                model_b=comp.model_b,
                label=comp.winner,
                source=f'model_comparison_{comp.judge}',
                quality_score_a=0.9 if comp.winner == PreferenceLabel.A_BETTER else 0.2,
                quality_score_b=0.9 if comp.winner == PreferenceLabel.B_BETTER else 0.2,
                metadata={'judge': comp.judge}
            )
            self.feedback_db.save_preference_pair(pref_pair)
            generated += 1

        return generated

    def generate_from_corrections(self) -> int:
        """Generate preference pairs from user corrections"""
        generated = 0

        try:
            with self.feedback_db._lock:
                conn = sqlite3.connect(self.feedback_db.db_path)
                conn.row_factory = sqlite3.Row
                cursor = conn.cursor()

                cursor.execute("""
                    SELECT f.*, c.user_message, c.assistant_response, c.model_used, c.id as turn_id
                    FROM feedback f
                    JOIN conversations c ON f.turn_id = c.id
                    WHERE f.feedback_type = 'correction'
                    AND f.comment IS NOT NULL
                """)
                corrections = cursor.fetchall()
                conn.close()

            for corr in corrections:
                pref_pair = PreferencePair(
                    id=hashlib.md5(f"{corr['turn_id']}:{corr['id']}".encode()).hexdigest()[:16],
                    prompt=corr['user_message'],
                    response_a=corr['comment'],  # User's correction = preferred
                    response_b=corr['assistant_response'],  # Original = dispreferred
                    model_a='human_correction',
                    model_b=corr['model_used'],
                    label=PreferenceLabel.A_BETTER,
                    source='human_correction',
                    quality_score_a=0.95,
                    quality_score_b=0.2,
                    metadata={'correction_feedback_id': corr['id']}
                )
                self.feedback_db.save_preference_pair(pref_pair)
                generated += 1

        except Exception as e:
            logger.error(f"Error generating from corrections: {e}")

        return generated

    def generate_from_implicit_signals(self) -> int:
        """Generate preference pairs from implicit signals (regeneration, etc.)"""
        generated = 0

        try:
            with self.feedback_db._lock:
                conn = sqlite3.connect(self.feedback_db.db_path)
                conn.row_factory = sqlite3.Row
                cursor = conn.cursor()

                # Find regenerated responses (user didn't like first, got second)
                cursor.execute("""
                    SELECT c1.id as turn_id_a, c2.id as turn_id_b, c1.session_id
                    FROM conversations c1
                    JOIN conversations c2 ON c1.session_id = c2.session_id
                    WHERE c1.turn_number + 1 = c2.turn_number
                    AND c1.user_message = c2.user_message
                    AND c1.model_used = c2.model_used
                """)
                regens = cursor.fetchall()
                conn.close()

            for regen in regens:
                turn_a = self._get_turn(regen['turn_id_a'])
                turn_b = self._get_turn(regen['turn_id_b'])

                if turn_a and turn_b:
                    # Second response is preferred (user asked for regeneration)
                    pref_pair = PreferencePair(
                        id=hashlib.md5(f"{regen['turn_id_a']}:{regen['turn_id_b']}".encode()).hexdigest()[:16],
                        prompt=turn_a.user_message,
                        response_a=turn_b.assistant_response,  # Regenerated = preferred
                        response_b=turn_a.assistant_response,  # Original = dispreferred
                        model_a=turn_b.model_used,
                        model_b=turn_a.model_used,
                        label=PreferenceLabel.A_BETTER,
                        source='implicit_regeneration',
                        quality_score_a=0.7,
                        quality_score_b=0.4,
                        metadata={'implicit_signal': 'regeneration'}
                    )
                    self.feedback_db.save_preference_pair(pref_pair)
                    generated += 1

        except Exception as e:
            logger.error(f"Error generating from implicit signals: {e}")

        return generated

    def _get_turn(self, turn_id: str) -> Optional[ConversationTurn]:
        # Search across all sessions - in practice, we'd index by turn_id
        # For now, return None and let caller handle
        return None

    def _similar_intent(self, query1: str, query2: str) -> bool:
        """Check if two queries have similar intent using embeddings"""
        if not self.similarity_model:
            # Fallback: simple keyword overlap
            words1 = set(query1.lower().split())
            words2 = set(query2.lower().split())
            overlap = len(words1 & words2) / max(len(words1), len(words2), 1)
            return overlap > 0.5

        try:
            emb1 = self.similarity_model.encode(query1)
            emb2 = self.similarity_model.encode(query2)
            similarity = util.cos_sim(emb1, emb2).item()
            return similarity > 0.7
        except Exception:
            return False

    def generate_all(self) -> Dict[str, int]:
        """Generate preference pairs from all sources"""
        return {
            'explicit_feedback': self.generate_from_explicit_feedback(),
            'model_comparisons': self.generate_from_model_comparisons(),
            'corrections': self.generate_from_corrections(),
            'implicit_signals': self.generate_from_implicit_signals()
        }


class LLMJudge:
    """Uses LLM to judge response quality and create preference pairs"""

    def __init__(self, llm_service):
        self.llm_service = llm_service
        self.judge_prompt = """You are an expert evaluator comparing two AI responses. 
Evaluate based on:
1. Accuracy & factual correctness
2. Completeness & depth
3. Clarity & structure
4. Actionability & practical value
5. Adherence to instructions

Respond with ONLY a JSON object:
{
  "winner": "A" | "B" | "TIE",
  "reasoning": "Brief explanation",
  "score_a": 0-10,
  "score_b": 0-10
}"""

    async def judge_pair(self, prompt: str, response_a: str, response_b: str) -> Optional[Dict]:
        """Use LLM to judge which response is better"""
        eval_prompt = f"""{self.judge_prompt}

PROMPT:
{prompt}

RESPONSE A:
{response_a}

RESPONSE B:
{response_b}

JSON:"""

        try:
            response = await self.llm_service.generate_response(
                user_message=eval_prompt,
                session_id=f"judge_{uuid.uuid4().hex[:8]}",
                temperature=0.1,
                max_tokens=500,
                use_rag=False
            )

            result = json.loads(response.content.strip())
            return result
        except Exception as e:
            logger.error(f"LLM Judge error: {e}")
            return None

    async def auto_generate_preferences(self, limit: int = 50) -> int:
        """Automatically generate preference pairs using LLM judge"""
        generated = 0

        # Get recent conversations with multiple model responses
        # This would compare different models on same prompts
        # Implementation depends on having comparison data

        return generated


class RLHFPipeline:
    """
    Complete RLHF Pipeline:
    1. Collect feedback (explicit + implicit)
    2. Generate preference pairs
    3. Train reward model
    4. Generate DPO training data
    5. Export for fine-tuning
    """

    def __init__(
        self,
        feedback_db: EnhancedFeedbackDatabase,
        llm_service=None,
        auto_validate_threshold: float = 0.85
    ):
        self.feedback_db = feedback_db
        self.llm_service = llm_service
        self.auto_validate_threshold = auto_validate_threshold
        self.preference_generator = PreferenceDataGenerator(feedback_db, llm_service)
        self.llm_judge = LLMJudge(llm_service) if llm_service else None
        self.processing = False

    def process_feedback_loop(self) -> Dict[str, int]:
        """Main processing loop - run periodically"""
        if self.processing:
            return {"status": "already_running"}

        self.processing = True
        results = {}

        try:
            # 1. Generate preference pairs from all sources
            pref_results = self.preference_generator.generate_all()
            results.update(pref_results)

            # 2. Auto-validate high-quality pairs
            validated = self.auto_validate_preferences()
            results['auto_validated'] = validated

            # 3. Generate reward model training data
            reward_count = self.generate_reward_data()
            results['reward_examples'] = reward_count

            # 4. Generate SFT learning examples
            sft_count = self.generate_sft_examples()
            results['sft_examples'] = sft_count

            # 5. Update model metrics
            self.update_all_model_metrics()
            results['metrics_updated'] = True

            return results

        except Exception as e:
            logger.error(f"RLHF pipeline error: {e}")
            results['error'] = str(e)
            return results
        finally:
            self.processing = False

    def auto_validate_preferences(self, min_quality: float = None) -> int:
        """Auto-validate high-quality preference pairs"""
        threshold = min_quality or self.auto_validate_threshold

        try:
            with self.feedback_db._lock:
                conn = sqlite3.connect(self.feedback_db.db_path)
                cursor = conn.cursor()
                cursor.execute("""
                    UPDATE preference_pairs
                    SET validated = 1
                    WHERE quality_score_a >= ? AND quality_score_b <= ? AND validated = 0
                """, (threshold, 1 - threshold))
                updated = cursor.rowcount
                conn.commit()
                conn.close()
            return updated
        except Exception as e:
            logger.error(f"Error auto-validating: {e}")
            return 0

    def generate_reward_data(self) -> int:
        """Generate reward model training data from feedback"""
        generated = 0

        try:
            # From ratings (1-5 -> 0-1 reward)
            with self.feedback_db._lock:
                conn = sqlite3.connect(self.feedback_db.db_path)
                conn.row_factory = sqlite3.Row
                cursor = conn.cursor()

                cursor.execute("""
                    SELECT f.*, c.user_message, c.assistant_response
                    FROM feedback f
                    JOIN conversations c ON f.turn_id = c.id
                    WHERE f.rating IS NOT NULL
                """)
                ratings = cursor.fetchall()
                conn.close()

            for rating in ratings:
                reward = (rating['rating'] - 1) / 4.0  # Normalize 1-5 to 0-1
                example = RewardModelExample(
                    id=hashlib.md5(f"reward:{rating['id']}".encode()).hexdigest()[:16],
                    prompt=rating['user_message'],
                    response=rating['assistant_response'],
                    reward=reward,
                    feedback_type=FeedbackType(rating['feedback_type']),
                    created_at=rating['timestamp'],
                    validated=rating['rating'] in [1, 5]  # High confidence for extremes
                )
                self.feedback_db.save_reward_example(example)
                generated += 1

            # From preference pairs (winner gets 1, loser gets 0)
            pairs = self.feedback_db.get_preference_pairs(validated_only=True)
            for pair in pairs:
                if pair.label == PreferenceLabel.A_BETTER:
                    self._save_pair_rewards(pair, 1.0, 0.0)
                elif pair.label == PreferenceLabel.B_BETTER:
                    self._save_pair_rewards(pair, 0.0, 1.0)
                elif pair.label == PreferenceLabel.EQUAL:
                    self._save_pair_rewards(pair, 0.5, 0.5)
                generated += 2

        except Exception as e:
            logger.error(f"Error generating reward data: {e}")

        return generated

    def _save_pair_rewards(self, pair: PreferencePair, reward_a: float, reward_b: float):
        for response, reward in [(pair.response_a, reward_a), (pair.response_b, reward_b)]:
            example = RewardModelExample(
                id=hashlib.md5(f"reward:{pair.id}:{reward}".encode()).hexdigest()[:16],
                prompt=pair.prompt,
                response=response,
                reward=reward,
                feedback_type=FeedbackType.PREFERENCE,
                created_at=pair.created_at,
                validated=pair.validated
            )
            self.feedback_db.save_reward_example(example)

    def generate_sft_examples(self) -> int:
        """Generate supervised fine-tuning examples from high-quality interactions"""
        generated = 0

        try:
            # From positive feedback (rating >= 4)
            with self.feedback_db._lock:
                conn = sqlite3.connect(self.feedback_db.db_path)
                conn.row_factory = sqlite3.Row
                cursor = conn.cursor()

                cursor.execute("""
                    SELECT f.*, c.user_message, c.assistant_response, c.model_used
                    FROM feedback f
                    JOIN conversations c ON f.turn_id = c.id
                    WHERE (f.feedback_type = 'positive' OR (f.feedback_type = 'rating' AND f.rating >= 4))
                """)
                positive = cursor.fetchall()
                conn.close()

            for pos in positive:
                example = LearningExample(
                    id=hashlib.md5(f"sft:{pos['id']}".encode()).hexdigest()[:16],
                    input_text=pos['user_message'],
                    expected_output=pos['assistant_response'],
                    actual_output=pos['assistant_response'],
                    category=self._categorize_query(pos['user_message']),
                    quality_score=0.8 if pos['feedback_type'] == 'positive' else pos['rating'] / 5.0,
                    source=pos['feedback_type'],
                    created_at=pos['timestamp'],
                    validated=True,
                    metadata={'model': pos['model_used']}
                )
                self.feedback_db.save_learning_example(example)
                generated += 1

            # From corrections (use correction as expected output)
            with self.feedback_db._lock:
                conn = sqlite3.connect(self.feedback_db.db_path)
                conn.row_factory = sqlite3.Row
                cursor = conn.cursor()

                cursor.execute("""
                    SELECT f.*, c.user_message, c.assistant_response, c.model_used
                    FROM feedback f
                    JOIN conversations c ON f.turn_id = c.id
                    WHERE f.feedback_type = 'correction' AND f.comment IS NOT NULL
                """)
                corrections = cursor.fetchall()
                conn.close()

            for corr in corrections:
                example = LearningExample(
                    id=hashlib.md5(f"sft_corr:{corr['id']}".encode()).hexdigest()[:16],
                    input_text=corr['user_message'],
                    expected_output=corr['comment'],
                    actual_output=corr['assistant_response'],
                    category=self._categorize_query(corr['user_message']),
                    quality_score=0.9,
                    source='correction',
                    created_at=corr['timestamp'],
                    validated=True,
                    metadata={'model': corr['model_used'], 'original_response': corr['assistant_response']}
                )
                self.feedback_db.save_learning_example(example)
                generated += 1

        except Exception as e:
            logger.error(f"Error generating SFT examples: {e}")

        return generated

    def _categorize_query(self, query: str) -> str:
        query_lower = query.lower()
        categories = {
            'web_dev': ['website', 'web app', 'frontend', 'react', 'next.js', 'html', 'css'],
            'backend': ['api', 'backend', 'database', 'server', 'django', 'fastapi'],
            'ml_ai': ['ml', 'machine learning', 'ai', 'llm', 'model', 'training', 'rag'],
            'mobile': ['mobile', 'android', 'ios', 'flutter', 'react native'],
            'devops': ['docker', 'kubernetes', 'aws', 'cloud', 'deploy', 'ci/cd'],
            'iot': ['iot', 'embedded', 'sensor', 'mqtt', 'firmware', 'esp32'],
            'data': ['data', 'analytics', 'bi', 'dashboard', 'sql', 'warehouse'],
            'marketing': ['seo', 'marketing', 'ads', 'campaign', 'conversion'],
            'business': ['price', 'cost', 'timeline', 'quote', 'contract', 'proposal']
        }

        for cat, keywords in categories.items():
            if any(kw in query_lower for kw in keywords):
                return cat
        return 'general'

    def update_all_model_metrics(self):
        """Update daily metrics for all models"""
        try:
            with self.feedback_db._lock:
                conn = sqlite3.connect(self.feedback_db.db_path)
                conn.row_factory = sqlite3.Row
                cursor = conn.cursor()

                # Get unique models from recent conversations
                cursor.execute("""
                    SELECT DISTINCT model_used FROM conversations
                    WHERE timestamp > ?
                """, (time.time() - 86400,))  # Last 24 hours
                models = [row['model_used'] for row in cursor.fetchall()]
                conn.close()

            for model in models:
                self._update_model_metrics(model)

        except Exception as e:
            logger.error(f"Error updating model metrics: {e}")

    def _update_model_metrics(self, model_name: str):
        """Update metrics for a specific model"""
        try:
            with self.feedback_db._lock:
                conn = sqlite3.connect(self.feedback_db.db_path)
                conn.row_factory = sqlite3.Row
                cursor = conn.cursor()

                # Get conversations for this model in last 24h
                cursor.execute("""
                    SELECT * FROM conversations
                    WHERE model_used = ? AND timestamp > ?
                """, (model_name, time.time() - 86400))
                conversations = cursor.fetchall()

                if not conversations:
                    return

                # Get feedback for these conversations
                turn_ids = [c['id'] for c in conversations]
                placeholders = ','.join('?' * len(turn_ids))
                cursor.execute(f"""
                    SELECT * FROM feedback WHERE turn_id IN ({placeholders})
                """, turn_ids)
                feedback = cursor.fetchall()

                # Calculate metrics
                total_requests = len(conversations)
                avg_latency = sum(c['latency_ms'] for c in conversations) / total_requests
                avg_tokens = sum(c['tokens_estimate'] for c in conversations) / total_requests

                positive = sum(1 for f in feedback if f['feedback_type'] == 'positive')
                negative = sum(1 for f in feedback if f['feedback_type'] == 'negative')
                ratings = [f['rating'] for f in feedback if f['rating'] is not None]
                avg_rating = sum(ratings) / len(ratings) if ratings else 0

                # Preference wins/losses
                cursor.execute("""
                    SELECT winner FROM model_comparisons
                    WHERE (model_a = ? OR model_b = ?) AND created_at > ?
                """, (model_name, model_name, time.time() - 86400))
                comparisons = cursor.fetchall()

                wins = sum(1 for c in comparisons if
                          (c['winner'] == 'a_better' and c['model_a'] == model_name) or
                          (c['winner'] == 'b_better' and c['model_b'] == model_name))
                losses = sum(1 for c in comparisons if
                            (c['winner'] == 'a_better' and c['model_b'] == model_name) or
                            (c['winner'] == 'b_better' and c['model_a'] == model_name))

                conn.close()

                self.feedback_db.update_daily_metrics(model_name, {
                    'total_requests': total_requests,
                    'avg_latency_ms': avg_latency,
                    'avg_tokens': avg_tokens,
                    'positive_feedback': positive,
                    'negative_feedback': negative,
                    'avg_rating': avg_rating,
                    'error_count': 0,
                    'preference_wins': wins,
                    'preference_losses': losses
                })

        except Exception as e:
            logger.error(f"Error updating metrics for {model_name}: {e}")

    # =========================================================================
    # Export for Fine-Tuning
    # =========================================================================

    def export_dpo_data(
        self,
        output_path: str,
        format: str = "jsonl",
        min_quality: float = 0.7,
        validated_only: bool = True
    ) -> int:
        """Export preference pairs for DPO training"""
        pairs = self.feedback_db.get_preference_pairs(
            validated_only=validated_only,
            limit=10000
        )

        pairs = [p for p in pairs if p.quality_score_a >= min_quality or p.quality_score_b >= min_quality]

        if not pairs:
            return 0

        os.makedirs(os.path.dirname(output_path), exist_ok=True)

        if format == "jsonl":
            with open(output_path, 'w') as f:
                for pair in pairs:
                    # DPO format: chosen/rejected
                    if pair.label == PreferenceLabel.A_BETTER:
                        chosen, rejected = pair.response_a, pair.response_b
                    elif pair.label == PreferenceLabel.B_BETTER:
                        chosen, rejected = pair.response_b, pair.response_a
                    else:
                        continue  # Skip ties for DPO

                    record = {
                        "prompt": pair.prompt,
                        "chosen": chosen,
                        "rejected": rejected,
                        "source": pair.source,
                        "quality_chosen": max(pair.quality_score_a, pair.quality_score_b),
                        "quality_rejected": min(pair.quality_score_a, pair.quality_score_b)
                    }
                    f.write(json.dumps(record, ensure_ascii=False) + '\n')

        elif format == "hf":  # HuggingFace format
            import datasets
            dataset_dict = {
                "prompt": [],
                "chosen": [],
                "rejected": []
            }
            for pair in pairs:
                if pair.label == PreferenceLabel.A_BETTER:
                    dataset_dict["prompt"].append(pair.prompt)
                    dataset_dict["chosen"].append(pair.response_a)
                    dataset_dict["rejected"].append(pair.response_b)
                elif pair.label == PreferenceLabel.B_BETTER:
                    dataset_dict["prompt"].append(pair.prompt)
                    dataset_dict["chosen"].append(pair.response_b)
                    dataset_dict["rejected"].append(pair.response_a)

            dataset = datasets.Dataset.from_dict(dataset_dict)
            dataset.save_to_disk(output_path)

        return len(pairs)

    def export_sft_data(
        self,
        output_path: str,
        format: str = "jsonl",
        min_quality: float = 0.7,
        validated_only: bool = True
    ) -> int:
        """Export learning examples for SFT training"""
        examples = self.feedback_db.get_learning_examples(
            validated_only=validated_only,
            min_quality=min_quality,
            limit=10000
        )

        if not examples:
            return 0

        os.makedirs(os.path.dirname(output_path), exist_ok=True)

        if format == "jsonl":
            with open(output_path, 'w') as f:
                for ex in examples:
                    record = {
                        "messages": [
                            {"role": "user", "content": ex.input_text},
                            {"role": "assistant", "content": ex.expected_output}
                        ],
                        "category": ex.category,
                        "quality": ex.quality_score,
                        "source": ex.source
                    }
                    f.write(json.dumps(record, ensure_ascii=False) + '\n')

        elif format == "alpaca":
            with open(output_path, 'w') as f:
                for ex in examples:
                    record = {
                        "instruction": ex.input_text,
                        "input": "",
                        "output": ex.expected_output
                    }
                    f.write(json.dumps(record, ensure_ascii=False) + '\n')

        elif format == "sharegpt":
            with open(output_path, 'w') as f:
                for ex in examples:
                    record = {
                        "conversations": [
                            {"from": "human", "value": ex.input_text},
                            {"from": "gpt", "value": ex.expected_output}
                        ],
                        "category": ex.category
                    }
                    f.write(json.dumps(record, ensure_ascii=False) + '\n')

        return len(examples)

    def export_reward_model_data(
        self,
        output_path: str,
        format: str = "jsonl",
        validated_only: bool = True
    ) -> int:
        """Export data for reward model training"""
        examples = self.feedback_db.get_reward_examples(
            validated_only=validated_only,
            limit=50000
        )

        if not examples:
            return 0

        os.makedirs(os.path.dirname(output_path), exist_ok=True)

        if format == "jsonl":
            with open(output_path, 'w') as f:
                for ex in examples:
                    record = {
                        "prompt": ex.prompt,
                        "response": ex.response,
                        "reward": ex.reward
                    }
                    f.write(json.dumps(record, ensure_ascii=False) + '\n')

        return len(examples)


class FeedbackCollector:
    """Collects implicit and explicit feedback signals"""

    def __init__(self, feedback_db: EnhancedFeedbackDatabase):
        self.feedback_db = feedback_db

    def record_implicit_feedback(
        self,
        session_id: str,
        turn_id: str,
        signal: str,  # 'copy_code', 'scroll_to_bottom', 'quick_exit', 'regenerate', 'follow_up', 'share', 'export'
        metadata: Dict[str, Any] = None
    ):
        """Record implicit user behavior as feedback"""
        signal_map = {
            'copy_code': (FeedbackType.POSITIVE, 0.8),
            'scroll_to_bottom': (FeedbackType.POSITIVE, 0.6),
            'quick_exit': (FeedbackType.NEGATIVE, 0.7),
            'regenerate': (FeedbackType.NEGATIVE, 0.8),
            'follow_up': (FeedbackType.POSITIVE, 0.6),
            'share': (FeedbackType.POSITIVE, 0.9),
            'export': (FeedbackType.POSITIVE, 0.8),
            'thumbs_up': (FeedbackType.POSITIVE, 0.9),
            'thumbs_down': (FeedbackType.NEGATIVE, 0.9)
        }

        feedback_type, confidence = signal_map.get(signal, (FeedbackType.RATING, 0.5))

        feedback = FeedbackEntry(
            id=hashlib.md5(f"{turn_id}:{signal}:{time.time()}".encode()).hexdigest()[:16],
            session_id=session_id,
            turn_id=turn_id,
            feedback_type=feedback_type,
            rating=None,
            comment=f"Implicit signal: {signal} (confidence: {confidence})",
            timestamp=time.time(),
            user_id=None,
            metadata=metadata or {}
        )

        self.feedback_db.save_feedback(feedback)

    def record_explicit_feedback(
        self,
        session_id: str,
        turn_id: str,
        rating: int,  # 1-5
        comment: Optional[str] = None,
        user_id: Optional[str] = None
    ) -> bool:
        """Record explicit user rating/comment"""
        if not 1 <= rating <= 5:
            return False

        if rating >= 4:
            feedback_type = FeedbackType.POSITIVE
        elif rating <= 2:
            feedback_type = FeedbackType.NEGATIVE
        else:
            feedback_type = FeedbackType.RATING

        feedback = FeedbackEntry(
            id=hashlib.md5(f"{turn_id}:rating:{time.time()}".encode()).hexdigest()[:16],
            session_id=session_id,
            turn_id=turn_id,
            feedback_type=feedback_type,
            rating=rating,
            comment=comment,
            timestamp=time.time(),
            user_id=user_id
        )

        return self.feedback_db.save_feedback(feedback)

    def record_preference(
        self,
        session_id: str,
        prompt: str,
        response_a: str,
        response_b: str,
        model_a: str,
        model_b: str,
        preference: PreferenceLabel,
        user_id: Optional[str] = None
    ) -> bool:
        """Record explicit preference between two responses"""
        pair = PreferencePair(
            id=hashlib.md5(f"{session_id}:{prompt}:{time.time()}".encode()).hexdigest()[:16],
            prompt=prompt,
            response_a=response_a,
            response_b=response_b,
            model_a=model_a,
            model_b=model_b,
            label=preference,
            source='human_preference',
            quality_score_a=0.9 if preference == PreferenceLabel.A_BETTER else 0.2,
            quality_score_b=0.9 if preference == PreferenceLabel.B_BETTER else 0.2,
            metadata={'user_id': user_id}
        )

        return self.feedback_db.save_preference_pair(pair)

    def record_correction(
        self,
        session_id: str,
        turn_id: str,
        corrected_response: str,
        user_id: Optional[str] = None
    ) -> bool:
        """Record user correction to a response"""
        feedback = FeedbackEntry(
            id=hashlib.md5(f"{turn_id}:correction:{time.time()}".encode()).hexdigest()[:16],
            session_id=session_id,
            turn_id=turn_id,
            feedback_type=FeedbackType.CORRECTION,
            rating=None,
            comment=corrected_response,
            timestamp=time.time(),
            user_id=user_id
        )

        return self.feedback_db.save_feedback(feedback)


# Global instances
_enhanced_feedback_db_instance: Optional[EnhancedFeedbackDatabase] = None
_rlhf_pipeline_instance: Optional[RLHFPipeline] = None
_feedback_collector_instance: Optional[FeedbackCollector] = None


def get_enhanced_feedback_db() -> EnhancedFeedbackDatabase:
    global _enhanced_feedback_db_instance
    if _enhanced_feedback_db_instance is None:
        _enhanced_feedback_db_instance = EnhancedFeedbackDatabase()
    return _enhanced_feedback_db_instance


def get_rlhf_pipeline(llm_service=None) -> RLHFPipeline:
    global _rlhf_pipeline_instance
    if _rlhf_pipeline_instance is None:
        _rlhf_pipeline_instance = RLHFPipeline(get_enhanced_feedback_db(), llm_service)
    return _rlhf_pipeline_instance


def get_feedback_collector() -> FeedbackCollector:
    global _feedback_collector_instance
    if _feedback_collector_instance is None:
        _feedback_collector_instance = FeedbackCollector(get_enhanced_feedback_db())
    return _feedback_collector_instance


def initialize_enhanced_learning_system(llm_service=None) -> Tuple[EnhancedFeedbackDatabase, RLHFPipeline, FeedbackCollector]:
    """Initialize all enhanced learning system components"""
    db = get_enhanced_feedback_db()
    pipeline = get_rlhf_pipeline(llm_service)
    collector = get_feedback_collector()
    return db, pipeline, collector