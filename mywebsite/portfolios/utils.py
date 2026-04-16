"""
Utils for AI Terminal - Conversation Memory & Rate Limiting
File location: portfolios/utils.py
"""
from collections import defaultdict, deque
from datetime import datetime, timedelta
import threading

class ConversationMemory:
    """
    User ke conversation ko store karta hai
    Har user ka apna separate history
    """
    def __init__(self):
        self.conversations = defaultdict(lambda: deque(maxlen=50))  # Max 50 messages per user
        self.lock = threading.Lock()
    
    def add_message(self, session_id, role, content):
        """
        Ek message add karo conversation mein
        
        Args:
            session_id: Unique user identifier
            role: 'user' ya 'assistant'
            content: Message text
        """
        with self.lock:
            message = {
                "role": role,
                "content": content,
                "timestamp": datetime.now().isoformat()
            }
            self.conversations[session_id].append(message)
            print(f"[MEMORY] Added {role} message for {session_id} - {content[:50]}...")
    
    def get_history(self, session_id):
        """
        User ka pura conversation history return karo
        
        Args:
            session_id: Unique user identifier
            
        Returns:
            List of messages with role and content
        """
        with self.lock:
            history = list(self.conversations[session_id])
            print(f"[MEMORY] Retrieved {len(history)} messages for {session_id}")
            return history
    
    def clear_history(self, session_id):
        """
        User ka conversation clear karo
        """
        with self.lock:
            if session_id in self.conversations:
                del self.conversations[session_id]
                print(f"[MEMORY] Cleared history for {session_id}")
    
    def get_stats(self, session_id):
        """
        User ke conversation stats dikhao
        """
        with self.lock:
            messages = self.conversations[session_id]
            user_msgs = sum(1 for m in messages if m['role'] == 'user')
            assistant_msgs = sum(1 for m in messages if m['role'] == 'assistant')
            return {
                "total_messages": len(messages),
                "user_messages": user_msgs,
                "assistant_messages": assistant_msgs,
                "session_id": session_id
            }


class RateLimiter:
    """
    Rate limiting - Spam se bachne ke liye
    Ek user jab bht jaldi requests bheje to block karo
    """
    def __init__(self, max_requests=10, time_window=60):
        """
        Args:
            max_requests: Kitne requests allow karo
            time_window: Kaun se time mein (seconds)
        """
        self.max_requests = max_requests
        self.time_window = timedelta(seconds=time_window)
        self.requests = defaultdict(lambda: deque())
        self.lock = threading.Lock()
    
    def is_allowed(self, session_id):
        """
        Check karo ki user ko request bhejne dein ya nahi
        
        Args:
            session_id: User ID
            
        Returns:
            True agar allowed hai, False agar spam ho
        """
        with self.lock:
            now = datetime.now()
            
            # Puraani requests remove karo (time window se bahar)
            while self.requests[session_id] and (now - self.requests[session_id][0]) > self.time_window:
                self.requests[session_id].popleft()
            
            # Check karo limit
            if len(self.requests[session_id]) >= self.max_requests:
                print(f"[RATE_LIMIT] User {session_id} rate limited!")
                return False
            
            # Naya request add karo
            self.requests[session_id].append(now)
            print(f"[RATE_LIMIT] User {session_id} - {len(self.requests[session_id])}/{self.max_requests} requests")
            return True
    
    def reset_user(self, session_id):
        """
        User ka rate limit reset karo
        """
        with self.lock:
            if session_id in self.requests:
                del self.requests[session_id]
                print(f"[RATE_LIMIT] Reset for {session_id}")


# ===== GLOBAL INSTANCES =====
# Create karo ek global instance jo har request mein use ho
conversation_memory = ConversationMemory()
rate_limiter = RateLimiter(
    max_requests=20,      # 20 requests per minute
    time_window=60        # 1 minute window
)

# Optional: Debug function
def print_memory_stats(session_id):
    """
    Memory aur rate limit stats print karo
    """
    mem_stats = conversation_memory.get_stats(session_id)
    print(f"\n=== MEMORY STATS ===")
    print(f"Session: {mem_stats['session_id']}")
    print(f"Total Messages: {mem_stats['total_messages']}")
    print(f"User Messages: {mem_stats['user_messages']}")
    print(f"Assistant Messages: {mem_stats['assistant_messages']}")
    print("=" * 25)