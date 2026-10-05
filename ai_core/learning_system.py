"""
Self-Learning Feedback Loop System for Continuous Improvement
Implements conversation logging, feedback collection, and model improvement pipeline
"""

import os
import json
import sqlite3
import threading
import time
import hashlib
from datetime import datetime, timedelta
from typing import Dict, List, Any, Optional, Tuple
from dataclasses import dataclass, asdict
from enum import Enum
import logging

logger = logging.getLogger(__name__)


class FeedbackType(Enum):
    POSITIVE = "positive"
    NEGATIVE = "negative"
    CORRECTION = "correction"
    RATING = "rating"  # 1-5 stars


@dataclass
class ConversationTurn:
    """Single turn in a conversation"""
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


@dataclass
class FeedbackEntry:
    """User feedback on a response"""
    id: str
    session_id: str
    turn_id: str
    feedback_type: FeedbackType
    rating: Optional[int]  # 1-5 for rating type
    comment: Optional[str]
    timestamp: float
    user_id: Optional[str] = None


@dataclass
class LearningExample:
    """Training example for model improvement"""
    id: str
    input_text: str
    expected_output: str
    actual_output: str
    category: str
    quality_score: float  # 0-1
    source: str  # 'feedback', 'correction', 'expert_review'
    created_at: float
    validated: bool = False


class FeedbackDatabase:
    """SQLite database for storing conversations and feedback"""
    
    def __init__(self, db_path: str = "./learning_data/feedback.db"):
        self.db_path = db_path
        os.makedirs(os.path.dirname(db_path), exist_ok=True)
        self._lock = threading.Lock()
        self._init_db()
    
    def _init_db(self):
        """Initialize database tables"""
        with self._lock:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            
            # Conversations table
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS conversations (
                    id TEXT PRIMARY KEY,
                    session_id TEXT NOT NULL,
                    turn_number INTEGER NOT NULL,
                    user_message TEXT NOT NULL,
                    assistant_response TEXT NOT NULL,
                    model_used TEXT NOT NULL,
                    rag_sources TEXT,  -- JSON array
                    latency_ms INTEGER,
                    timestamp REAL NOT NULL,
                    tokens_estimate INTEGER,
                    metadata TEXT  -- JSON
                )
            """)
            
            # Feedback table
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS feedback (
                    id TEXT PRIMARY KEY,
                    session_id TEXT NOT NULL,
                    turn_id TEXT NOT NULL,
                    feedback_type TEXT NOT NULL,
                    rating INTEGER,
                    comment TEXT,
                    timestamp REAL NOT NULL,
                    user_id TEXT
                )
            """)
            
            # Learning examples table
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
                    validated INTEGER DEFAULT 0
                )
            """)
            
            # Model performance metrics
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS model_metrics (
                    id TEXT PRIMARY KEY,
                    model_name TEXT NOT NULL,
                    date TEXT NOT NULL,  -- YYYY-MM-DD
                    total_requests INTEGER DEFAULT 0,
                    avg_latency_ms REAL DEFAULT 0,
                    avg_tokens REAL DEFAULT 0,
                    positive_feedback INTEGER DEFAULT 0,
                    negative_feedback INTEGER DEFAULT 0,
                    avg_rating REAL DEFAULT 0,
                    error_count INTEGER DEFAULT 0
                )
            """)
            
            # Create indexes
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_conversations_session ON conversations(session_id)")
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_conversations_timestamp ON conversations(timestamp)")
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_feedback_turn ON feedback(turn_id)")
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_feedback_session ON feedback(session_id)")
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_learning_category ON learning_examples(category)")
            
            conn.commit()
            conn.close()
    
    def save_conversation_turn(self, turn: ConversationTurn) -> bool:
        """Save a conversation turn"""
        try:
            with self._lock:
                conn = sqlite3.connect(self.db_path)
                cursor = conn.cursor()
                cursor.execute("""
                    INSERT OR REPLACE INTO conversations 
                    (id, session_id, turn_number, user_message, assistant_response, 
                     model_used, rag_sources, latency_ms, timestamp, tokens_estimate, metadata)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """, (
                    turn.id, turn.session_id, turn.turn_number,
                    turn.user_message, turn.assistant_response,
                    turn.model_used, json.dumps(turn.rag_sources),
                    turn.latency_ms, turn.timestamp, turn.tokens_estimate,
                    json.dumps(turn.metadata)
                ))
                conn.commit()
                conn.close()
            return True
        except Exception as e:
            logger.error(f"Error saving conversation turn: {e}")
            return False
    
    def save_feedback(self, feedback: FeedbackEntry) -> bool:
        """Save user feedback"""
        try:
            with self._lock:
                conn = sqlite3.connect(self.db_path)
                cursor = conn.cursor()
                cursor.execute("""
                    INSERT OR REPLACE INTO feedback
                    (id, session_id, turn_id, feedback_type, rating, comment, timestamp, user_id)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """, (
                    feedback.id, feedback.session_id, feedback.turn_id,
                    feedback.feedback_type.value, feedback.rating,
                    feedback.comment, feedback.timestamp, feedback.user_id
                ))
                conn.commit()
                conn.close()
            return True
        except Exception as e:
            logger.error(f"Error saving feedback: {e}")
            return False
    
    def save_learning_example(self, example: LearningExample) -> bool:
        """Save a learning example for model improvement"""
        try:
            with self._lock:
                conn = sqlite3.connect(self.db_path)
                cursor = conn.cursor()
                cursor.execute("""
                    INSERT OR REPLACE INTO learning_examples
                    (id, input_text, expected_output, actual_output, category,
                     quality_score, source, created_at, validated)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """, (
                    example.id, example.input_text, example.expected_output,
                    example.actual_output, example.category, example.quality_score,
                    example.source, example.created_at, int(example.validated)
                ))
                conn.commit()
                conn.close()
            return True
        except Exception as e:
            logger.error(f"Error saving learning example: {e}")
            return False
    
    def get_conversation_history(
        self, 
        session_id: str, 
        limit: int = 50
    ) -> List[ConversationTurn]:
        """Get conversation history for a session"""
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
                    metadata=json.loads(row['metadata'] or '{}')
                ))
            return list(reversed(turns))  # Return in chronological order
        except Exception as e:
            logger.error(f"Error getting conversation history: {e}")
            return []
    
    def get_feedback_for_turn(self, turn_id: str) -> List[FeedbackEntry]:
        """Get all feedback for a specific turn"""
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
                    user_id=row['user_id']
                ))
            return feedback_list
        except Exception as e:
            logger.error(f"Error getting feedback: {e}")
            return []
    
    def get_learning_examples(
        self, 
        category: Optional[str] = None,
        validated_only: bool = False,
        limit: int = 100
    ) -> List[LearningExample]:
        """Get learning examples for training"""
        try:
            with self._lock:
                conn = sqlite3.connect(self.db_path)
                conn.row_factory = sqlite3.Row
                cursor = conn.cursor()
                
                query = "SELECT * FROM learning_examples WHERE 1=1"
                params = []
                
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
                    validated=bool(row['validated'])
                ))
            return examples
        except Exception as e:
            logger.error(f"Error getting learning examples: {e}")
            return []
    
    def update_daily_metrics(self, model_name: str, metrics: Dict[str, Any]) -> bool:
        """Update daily model performance metrics"""
        try:
            date_str = datetime.now().strftime("%Y-%m-%d")
            metric_id = hashlib.md5(f"{model_name}:{date_str}".encode()).hexdigest()[:16]
            
            with self._lock:
                conn = sqlite3.connect(self.db_path)
                cursor = conn.cursor()
                
                # Upsert metrics
                cursor.execute("""
                    INSERT INTO model_metrics 
                    (id, model_name, date, total_requests, avg_latency_ms, 
                     avg_tokens, positive_feedback, negative_feedback, avg_rating, error_count)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    ON CONFLICT(model_name, date) DO UPDATE SET
                        total_requests = total_requests + excluded.total_requests,
                        avg_latency_ms = (avg_latency_ms * total_requests + excluded.avg_latency_ms * excluded.total_requests) / (total_requests + excluded.total_requests),
                        avg_tokens = (avg_tokens * total_requests + excluded.avg_tokens * excluded.total_requests) / (total_requests + excluded.total_requests),
                        positive_feedback = positive_feedback + excluded.positive_feedback,
                        negative_feedback = negative_feedback + excluded.negative_feedback,
                        avg_rating = (avg_rating * (positive_feedback + negative_feedback) + excluded.avg_rating * (excluded.positive_feedback + excluded.negative_feedback)) / (positive_feedback + negative_feedback + excluded.positive_feedback + excluded.negative_feedback),
                        error_count = error_count + excluded.error_count
                """, (
                    metric_id, model_name, date_str,
                    metrics.get('total_requests', 0),
                    metrics.get('avg_latency_ms', 0),
                    metrics.get('avg_tokens', 0),
                    metrics.get('positive_feedback', 0),
                    metrics.get('negative_feedback', 0),
                    metrics.get('avg_rating', 0),
                    metrics.get('error_count', 0)
                ))
                conn.commit()
                conn.close()
            return True
        except Exception as e:
            logger.error(f"Error updating metrics: {e}")
            return False
    
    def get_model_performance(self, model_name: str, days: int = 30) -> Dict[str, Any]:
        """Get model performance metrics for last N days"""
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
                "data_available": True
            }
        except Exception as e:
            logger.error(f"Error getting model performance: {e}")
            return {"model": model_name, "error": str(e)}
    
    def get_stats(self) -> Dict[str, Any]:
        """Get overall database statistics"""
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
                
                cursor.execute("SELECT COUNT(*) FROM learning_examples")
                total_examples = cursor.fetchone()[0]
                
                cursor.execute("SELECT COUNT(*) FROM learning_examples WHERE validated = 1")
                validated_examples = cursor.fetchone()[0]
                
                conn.close()
            
            return {
                "total_conversation_turns": total_conversations,
                "unique_sessions": unique_sessions,
                "total_feedback_entries": total_feedback,
                "total_learning_examples": total_examples,
                "validated_examples": validated_examples,
                "database_path": self.db_path
            }
        except Exception as e:
            logger.error(f"Error getting stats: {e}")
            return {"error": str(e)}


class SelfLearningPipeline:
    """
    Self-learning pipeline that processes feedback and generates training data.
    This implements the "continual learning" aspect.
    """
    
    def __init__(self, feedback_db: FeedbackDatabase):
        self.feedback_db = feedback_db
        self.processing = False
        self.last_processed_feedback_id = None
    
    def process_new_feedback(self) -> int:
        """Process new feedback and generate learning examples"""
        if self.processing:
            return 0
        
        self.processing = True
        processed = 0
        
        try:
            # Get unprocessed negative feedback and corrections
            with self.feedback_db._lock:
                conn = sqlite3.connect(self.feedback_db.db_path)
                conn.row_factory = sqlite3.Row
                cursor = conn.cursor()
                
                where_clause = "WHERE feedback_type IN ('negative', 'correction')"
                if self.last_processed_feedback_id:
                    where_clause += f" AND id > '{self.last_processed_feedback_id}'"
                
                cursor.execute(f"""
                    SELECT * FROM feedback 
                    {where_clause}
                    ORDER BY id ASC
                """)
                feedback_rows = cursor.fetchall()
                conn.close()
            
            for row in feedback_rows:
                feedback = FeedbackEntry(
                    id=row['id'],
                    session_id=row['session_id'],
                    turn_id=row['turn_id'],
                    feedback_type=FeedbackType(row['feedback_type']),
                    rating=row['rating'],
                    comment=row['comment'],
                    timestamp=row['timestamp'],
                    user_id=row['user_id']
                )
                
                # Get the conversation turn
                turns = self.feedback_db.get_conversation_history(feedback.session_id)
                target_turn = next((t for t in turns if t.id == feedback.turn_id), None)
                
                if target_turn:
                    learning_example = self._create_learning_example(target_turn, feedback)
                    if learning_example:
                        self.feedback_db.save_learning_example(learning_example)
                        processed += 1
                
                self.last_processed_feedback_id = feedback.id
            
            return processed
            
        except Exception as e:
            logger.error(f"Error processing feedback: {e}")
            return 0
        finally:
            self.processing = False
    
    def _create_learning_example(
        self, 
        turn: ConversationTurn, 
        feedback: FeedbackEntry
    ) -> Optional[LearningExample]:
        """Create a learning example from feedback"""
        
        # Determine category from RAG sources or query content
        category = "general"
        if turn.rag_sources:
            # Use first source type as category
            first_source = turn.rag_sources[0]
            if ':' in first_source:
                category = first_source.split(':')[0]
        
        # For negative feedback, we create an example showing what went wrong
        # For corrections, we use the correction as expected output
        if feedback.feedback_type == FeedbackType.CORRECTION and feedback.comment:
            expected_output = feedback.comment
            quality_score = 0.9  # High quality - explicit correction
        elif feedback.feedback_type == FeedbackType.NEGATIVE:
            # We don't know the correct answer, but we know this was bad
            # Create example with lower quality score for preference learning
            expected_output = "[NEEDS IMPROVEMENT - Original response was rated poorly]"
            quality_score = 0.4
        else:
            return None
        
        example = LearningExample(
            id=hashlib.md5(f"{turn.id}:{feedback.id}".encode()).hexdigest()[:16],
            input_text=turn.user_message,
            expected_output=expected_output,
            actual_output=turn.assistant_response,
            category=category,
            quality_score=quality_score,
            source=feedback.feedback_type.value,
            created_at=time.time(),
            validated=False  # Requires human review
        )
        
        return example
    
    def export_training_data(
        self, 
        output_path: str,
        format: str = "jsonl",
        min_quality: float = 0.7
    ) -> int:
        """Export validated learning examples for fine-tuning"""
        examples = self.feedback_db.get_learning_examples(validated_only=True)
        examples = [e for e in examples if e.quality_score >= min_quality]
        
        if not examples:
            return 0
        
        os.makedirs(os.path.dirname(output_path), exist_ok=True)
        
        if format == "jsonl":
            with open(output_path, 'w') as f:
                for ex in examples:
                    # Format for instruction tuning
                    record = {
                        "instruction": ex.input_text,
                        "output": ex.expected_output,
                        "category": ex.category,
                        "quality": ex.quality_score
                    }
                    f.write(json.dumps(record, ensure_ascii=False) + '\n')
        
        elif format == "alpaca":
            # Alpaca format for LLaMA fine-tuning
            with open(output_path, 'w') as f:
                for ex in examples:
                    record = {
                        "instruction": ex.input_text,
                        "input": "",
                        "output": ex.expected_output
                    }
                    f.write(json.dumps(record, ensure_ascii=False) + '\n')
        
        elif format == "sharegpt":
            # ShareGPT format for conversational training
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
    
    def auto_validate_high_quality(self, min_score: float = 0.85) -> int:
        """Auto-validate high-quality learning examples"""
        try:
            with self.feedback_db._lock:
                conn = sqlite3.connect(self.feedback_db.db_path)
                cursor = conn.cursor()
                cursor.execute("""
                    UPDATE learning_examples 
                    SET validated = 1 
                    WHERE quality_score >= ? AND validated = 0
                """, (min_score,))
                updated = cursor.rowcount
                conn.commit()
                conn.close()
            return updated
        except Exception as e:
            logger.error(f"Error auto-validating: {e}")
            return 0


class FeedbackCollector:
    """Collects implicit and explicit feedback signals"""
    
    def __init__(self, feedback_db: FeedbackDatabase):
        self.feedback_db = feedback_db
    
    def record_implicit_feedback(
        self,
        session_id: str,
        turn_id: str,
        signal: str,  # 'copy_code', 'scroll_to_bottom', 'quick_exit', 'regenerate', 'follow_up'
        metadata: Dict[str, Any] = None
    ):
        """Record implicit user behavior as feedback"""
        # Map signals to feedback types
        signal_map = {
            'copy_code': FeedbackType.POSITIVE,
            'scroll_to_bottom': FeedbackType.POSITIVE,
            'quick_exit': FeedbackType.NEGATIVE,
            'regenerate': FeedbackType.NEGATIVE,
            'follow_up': FeedbackType.POSITIVE,
            'share': FeedbackType.POSITIVE,
            'export': FeedbackType.POSITIVE
        }
        
        feedback_type = signal_map.get(signal)
        if not feedback_type:
            return
        
        # Create implicit feedback entry
        feedback = FeedbackEntry(
            id=hashlib.md5(f"{turn_id}:{signal}:{time.time()}".encode()).hexdigest()[:16],
            session_id=session_id,
            turn_id=turn_id,
            feedback_type=feedback_type,
            rating=None,
            comment=f"Implicit signal: {signal}",
            timestamp=time.time(),
            user_id=None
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
        
        feedback_type = FeedbackType.POSITIVE if rating >= 4 else (FeedbackType.NEGATIVE if rating <= 2 else FeedbackType.RATING)
        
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


# Global instances
_feedback_db_instance: Optional[FeedbackDatabase] = None
_learning_pipeline_instance: Optional[SelfLearningPipeline] = None
_feedback_collector_instance: Optional[FeedbackCollector] = None

def get_feedback_db() -> FeedbackDatabase:
    global _feedback_db_instance
    if _feedback_db_instance is None:
        _feedback_db_instance = FeedbackDatabase()
    return _feedback_db_instance

def get_learning_pipeline() -> SelfLearningPipeline:
    global _learning_pipeline_instance
    if _learning_pipeline_instance is None:
        _learning_pipeline_instance = SelfLearningPipeline(get_feedback_db())
    return _learning_pipeline_instance

def get_feedback_collector() -> FeedbackCollector:
    global _feedback_collector_instance
    if _feedback_collector_instance is None:
        _feedback_collector_instance = FeedbackCollector(get_feedback_db())
    return _feedback_collector_instance

def initialize_learning_system() -> Tuple[FeedbackDatabase, SelfLearningPipeline, FeedbackCollector]:
    """Initialize all learning system components"""
    db = get_feedback_db()
    pipeline = get_learning_pipeline()
    collector = get_feedback_collector()
    return db, pipeline, collector