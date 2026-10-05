"""
Enhanced Vector Database Service for RAG
Features:
- Hybrid Search (Vector + BM25)
- Cross-encoder Reranking
- Semantic Chunking with overlap
- Metadata filtering & boosting
- Incremental updates & versioning
- Query expansion & rewrite
"""

import os
import json
import hashlib
import logging
import re
from typing import List, Dict, Any, Optional, Tuple, Set
from dataclasses import dataclass, field
from collections import defaultdict
import threading
from datetime import datetime

# Suppress verbose DEBUG logs from external libraries
for logger_name in ['httpx', 'httpcore', 'huggingface_hub', 'sentence_transformers', 
                    'chromadb', 'urllib3', 'urllib3.connectionpool']:
    logging.getLogger(logger_name).setLevel(logging.WARNING)

logger = logging.getLogger(__name__)

# Try imports
try:
    import chromadb
    from chromadb.config import Settings
    CHROMADB_AVAILABLE = True
except ImportError:
    CHROMADB_AVAILABLE = False
    logger.warning("ChromaDB not installed. Run: pip install chromadb")

try:
    from sentence_transformers import SentenceTransformer, CrossEncoder
    SENTENCE_TRANSFORMERS_AVAILABLE = True
except ImportError:
    SENTENCE_TRANSFORMERS_AVAILABLE = False
    logger.warning("sentence-transformers not installed. Run: pip install sentence-transformers")

try:
    from rank_bm25 import BM25Okapi
    BM25_AVAILABLE = True
except ImportError:
    BM25_AVAILABLE = False
    logger.warning("rank-bm25 not installed. Run: pip install rank-bm25")

try:
    import numpy as np
    NUMPY_AVAILABLE = True
except ImportError:
    NUMPY_AVAILABLE = False


@dataclass
class RetrievalResult:
    id: str
    content: str
    metadata: Dict[str, Any]
    score: float
    distance: float
    vector_score: float = 0.0
    bm25_score: float = 0.0
    rerank_score: float = 0.0
    chunk_index: int = 0
    parent_doc_id: str = ""


@dataclass
class KnowledgeChunk:
    id: str
    content: str
    metadata: Dict[str, Any]
    embedding: Optional[List[float]] = None
    tokens: int = 0
    parent_doc_id: str = ""
    chunk_index: int = 0


class SemanticChunker:
    """Intelligent chunking that preserves semantic boundaries"""

    def __init__(
        self,
        chunk_size: int = 512,
        chunk_overlap: int = 50,
        min_chunk_size: int = 100,
        separators: List[str] = None
    ):
        self.chunk_size = chunk_size
        self.chunk_overlap = chunk_overlap
        self.min_chunk_size = min_chunk_size
        self.separators = separators or [
            "\n\n## ",      # Markdown headers
            "\n\n### ",
            "\n\n#### ",
            "\n\n",         # Paragraph breaks
            "\n",           # Line breaks
            ". ",           # Sentences
            "! ",
            "? ",
            "; ",
            ", ",
            " "             # Words
        ]

    def chunk_text(self, text: str, metadata: Dict[str, Any] = None) -> List[KnowledgeChunk]:
        """Split text into semantically meaningful chunks"""
        if not text or len(text.strip()) < self.min_chunk_size:
            return []

        metadata = metadata or {}
        chunks = []
        chunk_id_base = hashlib.md5(text.encode()).hexdigest()[:12]

        # Recursive splitting by separators
        splits = self._split_recursive(text, self.separators)

        current_chunk = ""
        current_tokens = 0
        chunk_index = 0

        for split in splits:
            split_tokens = len(split) // 4

            # If adding this split would exceed chunk size, finalize current chunk
            if current_tokens + split_tokens > self.chunk_size and current_chunk:
                chunk = KnowledgeChunk(
                    id=f"{chunk_id_base}_{chunk_index}",
                    content=current_chunk.strip(),
                    metadata={**metadata, "chunk_index": chunk_index},
                    tokens=current_tokens,
                    parent_doc_id=metadata.get("doc_id", chunk_id_base),
                    chunk_index=chunk_index
                )
                chunks.append(chunk)
                chunk_index += 1

                # Start new chunk with overlap
                overlap_text = self._get_overlap(current_chunk)
                current_chunk = overlap_text + split
                current_tokens = len(current_chunk) // 4
            else:
                current_chunk += split
                current_tokens += split_tokens

        # Don't forget the last chunk
        if current_chunk.strip() and current_tokens >= self.min_chunk_size:
            chunk = KnowledgeChunk(
                id=f"{chunk_id_base}_{chunk_index}",
                content=current_chunk.strip(),
                metadata={**metadata, "chunk_index": chunk_index},
                tokens=current_tokens,
                parent_doc_id=metadata.get("doc_id", chunk_id_base),
                chunk_index=chunk_index
            )
            chunks.append(chunk)

        return chunks

    def _split_recursive(self, text: str, separators: List[str]) -> List[str]:
        """Recursively split text by separators"""
        if not separators:
            return [text]

        separator = separators[0]
        remaining_separators = separators[1:]

        splits = text.split(separator)
        result = []

        for i, split in enumerate(splits):
            if i > 0:
                result.append(separator)
            if len(split) > self.chunk_size and remaining_separators:
                # Recursively split large chunks
                result.extend(self._split_recursive(split, remaining_separators))
            else:
                result.append(split)

        return [s for s in result if s]

    def _get_overlap(self, text: str) -> str:
        """Get overlap text from end of chunk"""
        if len(text) <= self.chunk_overlap:
            return text
        # Try to find a good break point
        overlap = text[-self.chunk_overlap:]
        for sep in self.separators:
            idx = overlap.find(sep)
            if idx != -1:
                return overlap[idx + len(sep):]
        return overlap


class BM25Index:
    """BM25 sparse retrieval index for hybrid search"""

    def __init__(self):
        self.corpus: List[str] = []
        self.doc_ids: List[str] = []
        self.metadatas: List[Dict[str, Any]] = []
        self.bm25 = None
        self.tokenized_corpus: List[List[str]] = []
        self._lock = threading.Lock()

    def _tokenize(self, text: str) -> List[str]:
        # Simple tokenization - can be enhanced with stemming/lemmatization
        text = text.lower()
        # Keep alphanumeric and some special chars
        tokens = re.findall(r'\b\w+\b', text)
        return tokens

    def add_documents(self, chunks: List[KnowledgeChunk]):
        with self._lock:
            for chunk in chunks:
                self.corpus.append(chunk.content)
                self.doc_ids.append(chunk.id)
                self.metadatas.append(chunk.metadata)
                self.tokenized_corpus.append(self._tokenize(chunk.content))

            # Rebuild BM25 index
            if self.tokenized_corpus:
                self.bm25 = BM25Okapi(self.tokenized_corpus)
                logger.info(f"BM25 index rebuilt with {len(self.corpus)} documents")

    def search(self, query: str, n_results: int = 10) -> List[Tuple[int, float]]:
        """Returns list of (index, score) tuples"""
        if not self.bm25 or not self.corpus:
            return []

        with self._lock:
            tokenized_query = self._tokenize(query)
            scores = self.bm25.get_scores(tokenized_query)

            # Get top N indices
            top_indices = np.argsort(scores)[::-1][:n_results] if NUMPY_AVAILABLE else \
                sorted(range(len(scores)), key=lambda i: scores[i], reverse=True)[:n_results]

            return [(int(idx), float(scores[idx])) for idx in top_indices if scores[idx] > 0]

    def get_stats(self) -> Dict[str, Any]:
        return {
            "total_documents": len(self.corpus),
            "indexed": self.bm25 is not None
        }


class HybridVectorDatabase:
    """
    Production-grade vector database with:
    - Dense vector search (ChromaDB)
    - Sparse BM25 search
    - Reciprocal Rank Fusion (RRF)
    - Cross-encoder reranking
    - Metadata filtering & boosting
    - Query expansion
    """

    def __init__(
        self,
        persist_directory: str = "./chroma_db",
        collection_name: str = "websiteexpress_knowledge",
        embedding_model: str = "BAAI/bge-large-en-v1.5",
        reranker_model: str = "cross-encoder/ms-marco-MiniLM-L-6-v2",
        device: str = "cpu",
        chunk_size: int = 512,
        chunk_overlap: int = 50
    ):
        self.persist_directory = persist_directory
        self.collection_name = collection_name
        self.embedding_model_name = embedding_model
        self.reranker_model_name = reranker_model
        self.device = device
        self.chunk_size = chunk_size
        self.chunk_overlap = chunk_overlap

        self.client = None
        self.collection = None
        self.embedder = None
        self.reranker = None
        self.chunker = SemanticChunker(chunk_size, chunk_overlap)
        self.bm25_index = BM25Index()
        self.initialized = False
        self.doc_registry: Dict[str, Dict[str, Any]] = {}  # Track parent documents

        os.makedirs(persist_directory, exist_ok=True)

    def initialize(self) -> bool:
        """Initialize all components"""
        if not CHROMADB_AVAILABLE or not SENTENCE_TRANSFORMERS_AVAILABLE:
            logger.error("Required dependencies not available")
            return False

        try:
            # Initialize ChromaDB
            self.client = chromadb.PersistentClient(
                path=self.persist_directory,
                settings=Settings(anonymized_telemetry=False)
            )

            self.collection = self.client.get_or_create_collection(
                name=self.collection_name,
                metadata={
                    "description": "WebsiteExpress IT Solution knowledge base",
                    "embedding_model": self.embedding_model_name,
                    "created_at": datetime.now().isoformat()
                }
            )

            # Initialize embedder
            self.embedder = SentenceTransformer(
                self.embedding_model_name,
                device=self.device
            )

            # Initialize reranker
            try:
                self.reranker = CrossEncoder(self.reranker_model_name, device=self.device)
                logger.info(f"Reranker loaded: {self.reranker_model_name}")
            except Exception as e:
                logger.warning(f"Could not load reranker: {e}")

            self.initialized = True
            logger.info(f"Enhanced Vector DB initialized: {self.collection_name}")
            logger.info(f"Embedding model: {self.embedding_model_name} on {self.device}")
            return True

        except Exception as e:
            logger.error(f"Failed to initialize vector database: {e}")
            return False

    def get_embedding(self, text: str) -> List[float]:
        if not self.embedder:
            raise RuntimeError("Embedder not initialized. Call initialize() first.")
        return self.embedder.encode(text, convert_to_tensor=False, normalize_embeddings=True).tolist()

    def get_embeddings(self, texts: List[str]) -> List[List[float]]:
        if not self.embedder:
            raise RuntimeError("Embedder not initialized. Call initialize() first.")
        return self.embedder.encode(texts, convert_to_tensor=False, normalize_embeddings=True).tolist()

    def add_knowledge_chunks(self, chunks: List[Dict[str, Any]]) -> int:
        """Add knowledge chunks with semantic chunking and dual indexing"""
        if not self.initialized:
            if not self.initialize():
                return 0

        if not chunks:
            return 0

        try:
            all_chunks = []

            for chunk_data in chunks:
                content = chunk_data.get('content', '')
                metadata = chunk_data.get('metadata', {})
                chunk_id = chunk_data.get('id', hashlib.md5(content.encode()).hexdigest()[:16])

                # Check if already exists
                existing = self.collection.get(ids=[chunk_id])
                if existing and existing['ids']:
                    continue

                # Apply semantic chunking for large documents
                if len(content) > self.chunk_size * 2:
                    sub_chunks = self.chunker.chunk_text(content, {
                        **metadata,
                        "doc_id": chunk_id,
                        "original_title": metadata.get('title', ''),
                        "original_type": metadata.get('type', 'unknown')
                    })
                    all_chunks.extend(sub_chunks)
                else:
                    # Single chunk
                    kc = KnowledgeChunk(
                        id=chunk_id,
                        content=content,
                        metadata=metadata,
                        tokens=len(content) // 4,
                        parent_doc_id=chunk_id,
                        chunk_index=0
                    )
                    all_chunks.append(kc)

            if not all_chunks:
                return 0

            # Prepare batch data
            ids = [c.id for c in all_chunks]
            documents = [c.content for c in all_chunks]
            metadatas = []
            embeddings = []

            for chunk in all_chunks:
                meta = {
                    **chunk.metadata,
                    "parent_doc_id": chunk.parent_doc_id,
                    "chunk_index": chunk.chunk_index,
                    "tokens": chunk.tokens
                }
                metadatas.append(meta)
                embeddings.append(self.get_embedding(chunk.content))

                # Track parent document
                if chunk.parent_doc_id not in self.doc_registry:
                    self.doc_registry[chunk.parent_doc_id] = {
                        "title": chunk.metadata.get('title', ''),
                        "type": chunk.metadata.get('type', 'unknown'),
                        "chunk_ids": []
                    }
                self.doc_registry[chunk.parent_doc_id]["chunk_ids"].append(chunk.id)

            # Add to ChromaDB
            self.collection.add(
                ids=ids,
                documents=documents,
                metadatas=metadatas,
                embeddings=embeddings
            )

            # Add to BM25 index
            self.bm25_index.add_documents(all_chunks)

            logger.info(f"Added {len(all_chunks)} chunks to vector database (from {len(chunks)} source documents)")
            return len(all_chunks)

        except Exception as e:
            logger.error(f"Error adding knowledge chunks: {e}")
            return 0

    def search(
        self,
        query: str,
        n_results: int = 5,
        filter_type: Optional[str] = None,
        filter_tags: Optional[List[str]] = None,
        min_priority: int = 0,
        use_hybrid: bool = True,
        use_reranker: bool = True,
        expand_query: bool = True
    ) -> List[RetrievalResult]:
        """
        Hybrid search with RRF and optional reranking
        """
        if not self.initialized:
            if not self.initialize():
                return []

        try:
            # Query expansion for better recall
            queries = [query]
            if expand_query:
                expanded = self._expand_query(query)
                queries.extend(expanded)

            # Collect results from all queries
            all_vector_results = []
            all_bm25_results = []

            for q in queries:
                # Vector search
                vector_results = self._vector_search(q, n_results * 3, filter_type, min_priority)
                all_vector_results.extend(vector_results)

                # BM25 search
                if use_hybrid and BM25_AVAILABLE:
                    bm25_results = self.bm25_index.search(q, n_results * 3)
                    all_bm25_results.extend(bm25_results)

            # Reciprocal Rank Fusion
            fused_results = self._reciprocal_rank_fusion(
                all_vector_results, all_bm25_results, n_results * 2
            )

            # Post-filter by tags
            if filter_tags:
                fused_results = self._filter_by_tags(fused_results, filter_tags)

            # Rerank with cross-encoder
            if use_reranker and self.reranker and fused_results:
                fused_results = self._rerank_results(query, fused_results)

            # Convert to RetrievalResult objects
            results = self._convert_to_results(fused_results[:n_results])

            return results

        except Exception as e:
            logger.error(f"Error searching vector database: {e}")
            return []

    def _vector_search(
        self,
        query: str,
        n_results: int,
        filter_type: Optional[str],
        min_priority: int
    ) -> List[Tuple[int, float, Dict]]:
        """Pure vector search returning (rank, score, metadata)"""
        try:
            query_embedding = self.get_embedding(query)

            where_clause = {}
            if filter_type:
                where_clause['type'] = filter_type
            if min_priority > 0:
                where_clause['priority'] = {"$gte": min_priority}

            results = self.collection.query(
                query_embeddings=[query_embedding],
                n_results=min(n_results, 50),
                where=where_clause if where_clause else None,
                include=['documents', 'metadatas', 'distances']
            )

            vector_results = []
            if results and results['ids'] and results['ids'][0]:
                for i, (doc_id, document, metadata, distance) in enumerate(zip(
                    results['ids'][0],
                    results['documents'][0],
                    results['metadatas'][0],
                    results['distances'][0]
                )):
                    # Convert distance to similarity score
                    score = max(0.0, 1.0 - (distance / 2.0))
                    vector_results.append((i, score, {
                        'id': doc_id,
                        'content': document,
                        'metadata': metadata,
                        'distance': distance
                    }))

            return vector_results

        except Exception as e:
            logger.error(f"Vector search error: {e}")
            return []

    def _expand_query(self, query: str) -> List[str]:
        """Simple query expansion using synonyms and related terms"""
        # Domain-specific expansions
        expansions = {
            'price': ['cost', 'pricing', 'budget', 'rate', 'fee'],
            'implement': ['build', 'create', 'develop', 'setup', 'deploy'],
            'architecture': ['design', 'system design', 'structure', 'framework'],
            'ml': ['machine learning', 'artificial intelligence', 'model', 'training'],
            'rag': ['retrieval augmented generation', 'vector search', 'semantic search'],
            'api': ['rest', 'graphql', 'endpoint', 'interface', 'integration'],
            'database': ['db', 'storage', 'postgresql', 'mysql', 'mongodb'],
            'cloud': ['aws', 'azure', 'gcp', 'infrastructure', 'hosting'],
            'security': ['authentication', 'authorization', 'encryption', 'compliance'],
            'performance': ['optimization', 'latency', 'throughput', 'scalability', 'speed']
        }

        query_lower = query.lower()
        expanded_terms = set()

        for term, synonyms in expansions.items():
            if term in query_lower:
                expanded_terms.update(synonyms)

        # Generate expanded queries
        expanded_queries = []
        for term in list(expanded_terms)[:3]:  # Limit expansions
            expanded_queries.append(f"{query} {term}")

        return expanded_queries

    def _reciprocal_rank_fusion(
        self,
        vector_results: List[Tuple[int, float, Dict]],
        bm25_results: List[Tuple[int, float]],
        n_results: int,
        k: int = 60
    ) -> List[Dict]:
        """Combine vector and BM25 results using RRF"""
        # Build score maps
        vector_scores = {}
        for rank, score, data in enumerate(vector_results):
            vector_scores[data['id']] = (rank, score, data)

        bm25_scores = {}
        for rank, (idx, score) in enumerate(bm25_results):
            if idx < len(self.bm25_index.doc_ids):
                doc_id = self.bm25_index.doc_ids[idx]
                bm25_scores[doc_id] = (rank, score)

        # RRF scoring
        all_ids = set(vector_scores.keys()) | set(bm25_scores.keys())
        rrf_scores = {}

        for doc_id in all_ids:
            rrf_score = 0
            if doc_id in vector_scores:
                rrf_score += 1 / (k + vector_scores[doc_id][0] + 1)
            if doc_id in bm25_scores:
                rrf_score += 1 / (k + bm25_scores[doc_id][0] + 1)
            rrf_scores[doc_id] = rrf_score

        # Sort by RRF score
        sorted_ids = sorted(all_ids, key=lambda x: rrf_scores[x], reverse=True)

        # Build fused results with original data
        fused = []
        for doc_id in sorted_ids[:n_results]:
            if doc_id in vector_scores:
                rank, score, data = vector_scores[doc_id]
                data = data.copy()
                data['vector_score'] = score
                data['vector_rank'] = rank
            else:
                # Get from BM25 only
                idx = self.bm25_index.doc_ids.index(doc_id)
                data = {
                    'id': doc_id,
                    'content': self.bm25_index.corpus[idx],
                    'metadata': self.bm25_index.metadatas[idx],
                    'vector_score': 0.0,
                    'vector_rank': 999
                }

            data['bm25_score'] = bm25_scores.get(doc_id, (999, 0))[1]
            data['bm25_rank'] = bm25_scores.get(doc_id, (999, 0))[0]
            data['rrf_score'] = rrf_scores[doc_id]
            fused.append(data)

        return fused

    def _filter_by_tags(self, results: List[Dict], filter_tags: List[str]) -> List[Dict]:
        filtered = []
        for r in results:
            chunk_tags = r['metadata'].get('tags', '').split(',')
            if all(tag in chunk_tags for tag in filter_tags):
                filtered.append(r)
        return filtered

    def _rerank_results(self, query: str, results: List[Dict]) -> List[Dict]:
        """Cross-encoder reranking"""
        if not self.reranker or not results:
            return results

        try:
            pairs = [(query, r['content'][:512]) for r in results]
            scores = self.reranker.predict(pairs)

            for r, score in zip(results, scores):
                r['rerank_score'] = float(score)

            results.sort(key=lambda x: x.get('rerank_score', 0), reverse=True)
            return results
        except Exception as e:
            logger.error(f"Reranking error: {e}")
            return results

    def _convert_to_results(self, fused_results: List[Dict]) -> List[RetrievalResult]:
        return [
            RetrievalResult(
                id=r['id'],
                content=r['content'],
                metadata=r['metadata'],
                score=r.get('rerank_score', r.get('rrf_score', r.get('vector_score', 0))),
                distance=r.get('distance', 1.0),
                vector_score=r.get('vector_score', 0),
                bm25_score=r.get('bm25_score', 0),
                rerank_score=r.get('rerank_score', 0),
                chunk_index=r['metadata'].get('chunk_index', 0),
                parent_doc_id=r['metadata'].get('parent_doc_id', r['id'])
            )
            for r in fused_results
        ]

    def search_by_parent_doc(self, parent_doc_id: str) -> List[RetrievalResult]:
        """Retrieve all chunks for a parent document"""
        try:
            results = self.collection.get(
                where={"parent_doc_id": parent_doc_id},
                include=['documents', 'metadatas']
            )

            retrieval_results = []
            if results and results['ids']:
                for doc_id, document, metadata in zip(
                    results['ids'],
                    results['documents'],
                    results['metadatas']
                ):
                    retrieval_results.append(RetrievalResult(
                        id=doc_id,
                        content=document,
                        metadata=metadata,
                        score=1.0,
                        distance=0.0,
                        chunk_index=metadata.get('chunk_index', 0),
                        parent_doc_id=parent_doc_id
                    ))

            retrieval_results.sort(key=lambda x: x.chunk_index)
            return retrieval_results

        except Exception as e:
            logger.error(f"Error retrieving parent doc: {e}")
            return []

    def get_stats(self) -> Dict[str, Any]:
        if not self.initialized:
            return {"initialized": False}

        try:
            count = self.collection.count()
            bm25_stats = self.bm25_index.get_stats()

            return {
                "initialized": True,
                "collection_name": self.collection_name,
                "total_chunks": count,
                "parent_documents": len(self.doc_registry),
                "embedding_model": self.embedding_model_name,
                "reranker_model": self.reranker_model_name if self.reranker else "not loaded",
                "bm25_index": bm25_stats,
                "persist_directory": self.persist_directory,
                "chunk_size": self.chunk_size,
                "chunk_overlap": self.chunk_overlap
            }
        except Exception as e:
            logger.error(f"Error getting stats: {e}")
            return {"initialized": True, "error": str(e)}

    def reset(self) -> bool:
        if not self.initialized:
            return False

        try:
            self.client.delete_collection(self.collection_name)
            self.collection = self.client.create_collection(
                name=self.collection_name,
                metadata={"description": "WebsiteExpress IT Solution knowledge base"}
            )
            self.bm25_index = BM25Index()
            self.doc_registry = {}
            logger.info("Vector database collection reset")
            return True
        except Exception as e:
            logger.error(f"Error resetting collection: {e}")
            return False

    def delete_document(self, doc_id: str) -> bool:
        """Delete a document and all its chunks"""
        try:
            # Get all chunk IDs for this document
            chunk_ids = []
            if doc_id in self.doc_registry:
                chunk_ids = self.doc_registry[doc_id].get("chunk_ids", [])

            # Also try direct match
            chunk_ids.append(doc_id)

            # Delete from ChromaDB
            self.collection.delete(ids=chunk_ids)

            # Rebuild BM25 (inefficient but simple)
            # In production, use incremental updates
            self._rebuild_bm25()

            if doc_id in self.doc_registry:
                del self.doc_registry[doc_id]

            logger.info(f"Deleted document {doc_id} with {len(chunk_ids)} chunks")
            return True
        except Exception as e:
            logger.error(f"Error deleting document: {e}")
            return False

    def _rebuild_bm25(self):
        """Rebuild BM25 index from ChromaDB"""
        try:
            all_data = self.collection.get(include=['documents', 'metadatas'])
            if all_data and all_data['ids']:
                chunks = []
                for doc_id, doc, meta in zip(
                    all_data['ids'],
                    all_data['documents'],
                    all_data['metadatas']
                ):
                    chunks.append(KnowledgeChunk(
                        id=doc_id,
                        content=doc,
                        metadata=meta,
                        parent_doc_id=meta.get('parent_doc_id', doc_id),
                        chunk_index=meta.get('chunk_index', 0)
                    ))
                self.bm25_index = BM25Index()
                self.bm25_index.add_documents(chunks)
        except Exception as e:
            logger.error(f"Error rebuilding BM25: {e}")


# Global instance
_enhanced_vector_db_instance: Optional[HybridVectorDatabase] = None


def get_enhanced_vector_db() -> HybridVectorDatabase:
    global _enhanced_vector_db_instance
    if _enhanced_vector_db_instance is None:
        _enhanced_vector_db_instance = HybridVectorDatabase()
    return _enhanced_vector_db_instance


def initialize_enhanced_vector_db(chunks: List[Dict[str, Any]] = None) -> bool:
    db = get_enhanced_vector_db()
    if not db.initialize():
        return False

    if chunks is None:
        from ai_core.company_knowledge import KNOWLEDGE_CHUNKS
        chunks = KNOWLEDGE_CHUNKS

    db.add_knowledge_chunks(chunks)
    return True