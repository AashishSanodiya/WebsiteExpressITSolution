"""
Utils for AI Terminal - Conversation Memory & Rate Limiting
"""
from collections import defaultdict, deque
from datetime import datetime, timedelta
import threading

class ConversationMemory:
    """User ke conversation ko store karta hai"""
    def __init__(self):
        self.conversations = defaultdict(lambda: deque(maxlen=50))
        self.lock = threading.Lock()
    
    def add_message(self, session_id, role, content):
        """Message add karo"""
        with self.lock:
            message = {
                "role": role,
                "content": content,
                "timestamp": datetime.now().isoformat()
            }
            self.conversations[session_id].append(message)
            print(f"[MEMORY] Added {role} message - {content[:50]}...")
    
    def get_history(self, session_id):
        """History return karo"""
        with self.lock:
            history = list(self.conversations[session_id])
            print(f"[MEMORY] Retrieved {len(history)} messages")
            return history
    
    def clear_history(self, session_id):
        """History clear karo"""
        with self.lock:
            if session_id in self.conversations:
                del self.conversations[session_id]
                print(f"[MEMORY] Cleared history for {session_id}")
    
    def get_stats(self, session_id):
        """Stats return karo"""
        with self.lock:
            messages = self.conversations[session_id]
            user_msgs = sum(1 for m in messages if m['role'] == 'user')
            assistant_msgs = sum(1 for m in messages if m['role'] == 'assistant')
            return {
                "total_messages": len(messages),
                "user_messages": user_msgs,
                "assistant_messages": assistant_msgs
            }


class RateLimiter:
    """Rate limiting - Spam se bachne ke liye"""
    def __init__(self, max_requests=10, time_window=60):
        self.max_requests = max_requests
        self.time_window = timedelta(seconds=time_window)
        self.requests = defaultdict(lambda: deque())
        self.lock = threading.Lock()
    
    def is_allowed(self, session_id):
        """Check karo ki allowed hai ya nahi"""
        with self.lock:
            now = datetime.now()
            
            # Puraani requests remove karo
            while self.requests[session_id] and (now - self.requests[session_id][0]) > self.time_window:
                self.requests[session_id].popleft()
            
            # Check limit
            if len(self.requests[session_id]) >= self.max_requests:
                print(f"[RATE_LIMIT] User {session_id} rate limited!")
                return False
            
            # Naya request add karo
            self.requests[session_id].append(now)
            return True
    
    def reset_user(self, session_id):
        """User ka limit reset karo"""
        with self.lock:
            if session_id in self.requests:
                del self.requests[session_id]


# ===== GLOBAL INSTANCES =====
conversation_memory = ConversationMemory()
rate_limiter = RateLimiter(max_requests=20, time_window=60)