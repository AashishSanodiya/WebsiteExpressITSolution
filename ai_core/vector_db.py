"""
Vector Database Service for RAG (Retrieval-Augmented Generation)
Uses ChromaDB for local vector storage with sentence-transformers embeddings
"""

import os
import json
import hashlib
from typing import List, Dict, Any, Optional, Tuple
from dataclasses import dataclass
import logging

# Suppress verbose DEBUG logs from external libraries
for logger_name in ['httpx', 'httpcore', 'huggingface_hub', 'sentence_transformers', 
                    'chromadb', 'urllib3', 'urllib3.connectionpool']:
    logging.getLogger(logger_name).setLevel(logging.WARNING)

logger = logging.getLogger(__name__)

# Try to import ChromaDB and sentence-transformers
try:
    import chromadb
    from chromadb.config import Settings
    CHROMADB_AVAILABLE = True
except ImportError:
    CHROMADB_AVAILABLE = False
    logger.warning("ChromaDB not installed. Run: pip install chromadb")

try:
    from sentence_transformers import SentenceTransformer
    SENTENCE_TRANSFORMERS_AVAILABLE = True
except ImportError:
    SENTENCE_TRANSFORMERS_AVAILABLE = False
    logger.warning("sentence-transformers not installed. Run: pip install sentence-transformers")

@dataclass
class RetrievalResult:
    """Result from vector similarity search"""
    id: str
    content: str
    metadata: Dict[str, Any]
    score: float
    distance: float

class VectorDatabaseService:
    """
    Vector database service for semantic search over company knowledge.
    Uses ChromaDB with sentence-transformers embeddings.
    """
    
    def __init__(
        self,
        persist_directory: str = "./chroma_db",
        collection_name: str = "websiteexpress_knowledge",
        embedding_model: str = "all-MiniLM-L6-v2",
        device: str = "cpu"
    ):
        self.persist_directory = persist_directory
        self.collection_name = collection_name
        self.embedding_model_name = embedding_model
        self.device = device
        self.client = None
        self.collection = None
        self.embedder = None
        self.initialized = False
        
        # Ensure directory exists
        os.makedirs(persist_directory, exist_ok=True)
    
    def initialize(self) -> bool:
        """Initialize ChromaDB client and embedding model"""
        if not CHROMADB_AVAILABLE or not SENTENCE_TRANSFORMERS_AVAILABLE:
            logger.error("Required dependencies not available")
            return False
        
        try:
            # Initialize ChromaDB client
            self.client = chromadb.PersistentClient(
                path=self.persist_directory,
                settings=Settings(anonymized_telemetry=False)
            )
            
            # Get or create collection
            self.collection = self.client.get_or_create_collection(
                name=self.collection_name,
                metadata={"description": "WebsiteExpress IT Solution knowledge base"}
            )
            
            # Initialize embedding model
            self.embedder = SentenceTransformer(
                self.embedding_model_name,
                device=self.device
            )
            
            self.initialized = True
            logger.info(f"Vector database initialized: {self.collection_name}")
            logger.info(f"Embedding model: {self.embedding_model_name} on {self.device}")
            return True
            
        except Exception as e:
            logger.error(f"Failed to initialize vector database: {e}")
            return False
    
    def get_embedding(self, text: str) -> List[float]:
        """Generate embedding for a single text"""
        if not self.embedder:
            raise RuntimeError("Embedder not initialized. Call initialize() first.")
        return self.embedder.encode(text, convert_to_tensor=False).tolist()
    
    def get_embeddings(self, texts: List[str]) -> List[List[float]]:
        """Generate embeddings for multiple texts"""
        if not self.embedder:
            raise RuntimeError("Embedder not initialized. Call initialize() first.")
        return self.embedder.encode(texts, convert_to_tensor=False).tolist()
    
    def add_knowledge_chunks(self, chunks: List[Dict[str, Any]]) -> int:
        """
        Add knowledge chunks to the vector database.
        Returns number of chunks added.
        """
        if not self.initialized:
            if not self.initialize():
                return 0
        
        if not chunks:
            return 0
        
        try:
            # Prepare data for batch insertion
            ids = []
            documents = []
            metadatas = []
            embeddings = []
            
            for chunk in chunks:
                chunk_id = chunk.get('id', hashlib.md5(chunk['content'].encode()).hexdigest()[:16])
                
                # Check if already exists
                existing = self.collection.get(ids=[chunk_id])
                if existing and existing['ids']:
                    continue  # Skip if already exists
                
                ids.append(chunk_id)
                documents.append(chunk['content'])
                metadatas.append({
                    'type': chunk.get('type', 'unknown'),
                    'title': chunk.get('title', ''),
                    'tags': ','.join(chunk.get('tags', [])),
                    'priority': chunk.get('priority', 0)
                })
                embeddings.append(self.get_embedding(chunk['content']))
            
            if ids:
                self.collection.add(
                    ids=ids,
                    documents=documents,
                    metadatas=metadatas,
                    embeddings=embeddings
                )
                logger.info(f"Added {len(ids)} new knowledge chunks to vector database")
                return len(ids)
            
            return 0
            
        except Exception as e:
            logger.error(f"Error adding knowledge chunks: {e}")
            return 0
    
    def search(
        self,
        query: str,
        n_results: int = 5,
        filter_type: Optional[str] = None,
        filter_tags: Optional[List[str]] = None,
        min_priority: int = 0
    ) -> List[RetrievalResult]:
        """
        Search for relevant knowledge chunks using semantic similarity.
        
        Args:
            query: Search query
            n_results: Number of results to return
            filter_type: Filter by chunk type (service, faq, case_study, etc.)
            filter_tags: Filter by tags (must contain all)
            min_priority: Minimum priority threshold
            
        Returns:
            List of RetrievalResult objects sorted by relevance
        """
        if not self.initialized:
            if not self.initialize():
                return []
        
        try:
            # Build where clause for filtering
            where_clause = {}
            if filter_type:
                where_clause['type'] = filter_type
            if min_priority > 0:
                where_clause['priority'] = {"$gte": min_priority}
            
            # For tag filtering, we'll do post-filtering since ChromaDB
            # doesn't support array contains directly in where clause
            
            # Generate query embedding
            query_embedding = self.get_embedding(query)
            
            # Search
            results = self.collection.query(
                query_embeddings=[query_embedding],
                n_results=min(n_results * 3, 50),  # Get more for post-filtering
                where=where_clause if where_clause else None,
                include=['documents', 'metadatas', 'distances']
            )
            
            # Process results
            retrieval_results = []
            if results and results['ids'] and results['ids'][0]:
                for i, (doc_id, document, metadata, distance) in enumerate(zip(
                    results['ids'][0],
                    results['documents'][0],
                    results['metadatas'][0],
                    results['distances'][0]
                )):
                    # Post-filter by tags if needed
                    if filter_tags:
                        chunk_tags = metadata.get('tags', '').split(',')
                        if not all(tag in chunk_tags for tag in filter_tags):
                            continue
                    
                    # Convert distance to similarity score (0-1)
                    # ChromaDB uses cosine distance, so 0 = identical, 2 = opposite
                    score = max(0.0, 1.0 - (distance / 2.0))
                    
                    retrieval_results.append(RetrievalResult(
                        id=doc_id,
                        content=document,
                        metadata=metadata,
                        score=score,
                        distance=distance
                    ))
            
            # Sort by score descending and limit
            retrieval_results.sort(key=lambda x: x.score, reverse=True)
            return retrieval_results[:n_results]
            
        except Exception as e:
            logger.error(f"Error searching vector database: {e}")
            return []
    
    def hybrid_search(
        self,
        query: str,
        n_results: int = 5,
        keyword_weight: float = 0.3
    ) -> List[RetrievalResult]:
        """
        Hybrid search combining semantic and keyword matching.
        """
        # For now, just use semantic search
        # Can be extended with BM25 or keyword matching
        return self.search(query, n_results)
    
    def get_stats(self) -> Dict[str, Any]:
        """Get collection statistics"""
        if not self.initialized:
            return {"initialized": False}
        
        try:
            count = self.collection.count()
            return {
                "initialized": True,
                "collection_name": self.collection_name,
                "total_chunks": count,
                "embedding_model": self.embedding_model_name,
                "persist_directory": self.persist_directory
            }
        except Exception as e:
            logger.error(f"Error getting stats: {e}")
            return {"initialized": True, "error": str(e)}
    
    def reset(self) -> bool:
        """Reset the collection (delete all data)"""
        if not self.initialized:
            return False
        
        try:
            self.client.delete_collection(self.collection_name)
            self.collection = self.client.create_collection(
                name=self.collection_name,
                metadata={"description": "WebsiteExpress IT Solution knowledge base"}
            )
            logger.info("Vector database collection reset")
            return True
        except Exception as e:
            logger.error(f"Error resetting collection: {e}")
            return False

# Global instance
_vector_db_instance: Optional[VectorDatabaseService] = None

def get_vector_db() -> VectorDatabaseService:
    """Get or create global vector database instance"""
    global _vector_db_instance
    if _vector_db_instance is None:
        _vector_db_instance = VectorDatabaseService()
    return _vector_db_instance

def initialize_vector_db(chunks: List[Dict[str, Any]] = None) -> bool:
    """Initialize vector database with knowledge chunks"""
    db = get_vector_db()
    if not db.initialize():
        return False
    
    if chunks is None:
        from ai_core.company_knowledge import KNOWLEDGE_CHUNKS
        chunks = KNOWLEDGE_CHUNKS
    
    db.add_knowledge_chunks(chunks)
    return True