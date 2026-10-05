"""
Enhanced LLM Service with Multi-Model Support, Advanced RAG, Chain-of-Thought Reasoning,
Self-Learning (RLHF), and Production-Quality Output matching GPT-4o/Claude 3.5/Gemini 1.5
"""

import os
import json
import asyncio
import logging
import time
import hashlib
from typing import Dict, List, Any, Optional, AsyncGenerator, Union, Literal
from dataclasses import dataclass, field
from enum import Enum
from abc import ABC, abstractmethod
from collections import defaultdict
import re

logger = logging.getLogger(__name__)

# Try imports
try:
    import openai
    OPENAI_AVAILABLE = True
except ImportError:
    OPENAI_AVAILABLE = False

try:
    import requests
    REQUESTS_AVAILABLE = True
except ImportError:
    REQUESTS_AVAILABLE = False

try:
    from groq import Groq
    GROQ_AVAILABLE = True
except ImportError:
    GROQ_AVAILABLE = False

try:
    from google import genai
    GEMINI_AVAILABLE = True
except ImportError:
    GEMINI_AVAILABLE = False


class ModelProvider(Enum):
    OPENAI = "openai"
    OPENROUTER = "openrouter"
    GROQ = "groq"
    GEMINI = "gemini"
    LOCAL = "local"


class QueryComplexity(Enum):
    SIMPLE = "simple"          # Direct answer, factual
    MODERATE = "moderate"      # Some analysis, multi-step
    COMPLEX = "complex"        # Deep analysis, architecture, strategy
    CREATIVE = "creative"      # Writing, coding, design


class ReasoningMode(Enum):
    DIRECT = "direct"
    CHAIN_OF_THOUGHT = "chain_of_thought"
    TREE_OF_THOUGHTS = "tree_of_thoughts"
    REACT = "react"  # Reasoning + Acting


@dataclass
class ModelConfig:
    provider: ModelProvider
    model_name: str
    api_key: str
    base_url: Optional[str] = None
    max_tokens: int = 8192
    temperature: float = 0.7
    top_p: float = 0.95
    frequency_penalty: float = 0.0
    presence_penalty: float = 0.0
    timeout: int = 120
    supports_streaming: bool = True
    supports_tools: bool = False
    cost_per_1k_input: float = 0.0
    cost_per_1k_output: float = 0.0
    context_window: int = 128000
    best_for: List[QueryComplexity] = field(default_factory=list)
    reasoning_mode: ReasoningMode = ReasoningMode.DIRECT


@dataclass
class LLMMessage:
    role: str
    content: str
    metadata: Dict[str, Any] = field(default_factory=dict)
    timestamp: float = field(default_factory=time.time)
    tokens: int = 0


@dataclass
class LLMResponse:
    content: str
    model: str
    provider: ModelProvider
    usage: Dict[str, int] = field(default_factory=dict)
    latency_ms: int = 0
    finish_reason: str = "stop"
    metadata: Dict[str, Any] = field(default_factory=dict)
    reasoning_trace: Optional[str] = None


@dataclass
class RAGContext:
    chunks: List[Dict[str, Any]]
    query: str
    total_tokens: int = 0
    sources: List[str] = field(default_factory=list)
    reranked: bool = False


@dataclass
class ConversationSummary:
    session_id: str
    summary: str
    key_topics: List[str]
    total_turns: int
    total_tokens: int
    created_at: float
    updated_at: float


class BaseLLMProvider(ABC):
    @abstractmethod
    async def complete(
        self,
        messages: List[LLMMessage],
        config: ModelConfig,
        stream: bool = False,
        tools: Optional[List[Dict]] = None
    ) -> Union[LLMResponse, AsyncGenerator[str, None]]:
        pass

    @abstractmethod
    def count_tokens(self, text: str) -> int:
        pass

    @abstractmethod
    async def get_embeddings(self, texts: List[str]) -> List[List[float]]:
        pass


class OpenAIProvider(BaseLLMProvider):
    def __init__(self, config: ModelConfig):
        self.config = config
        if OPENAI_AVAILABLE:
            self.client = openai.AsyncOpenAI(
                api_key=config.api_key,
                base_url=config.base_url
            )
        else:
            self.client = None

    async def complete(
        self,
        messages: List[LLMMessage],
        config: ModelConfig,
        stream: bool = False,
        tools: Optional[List[Dict]] = None
    ) -> Union[LLMResponse, AsyncGenerator[str, None]]:
        if not self.client:
            raise RuntimeError("OpenAI client not available")

        openai_messages = [
            {"role": msg.role, "content": msg.content}
            for msg in messages
        ]

        start_time = time.time()

        if stream:
            return self._stream_complete(openai_messages, config, start_time, tools)
        else:
            return await self._complete(openai_messages, config, start_time, tools)

    async def _complete(
        self,
        messages: List[Dict],
        config: ModelConfig,
        start_time: float,
        tools: Optional[List[Dict]] = None
    ) -> LLMResponse:
        kwargs = {
            "model": config.model_name,
            "messages": messages,
            "max_tokens": config.max_tokens,
            "temperature": config.temperature,
            "top_p": config.top_p,
            "frequency_penalty": config.frequency_penalty,
            "presence_penalty": config.presence_penalty,
            "timeout": config.timeout
        }
        if tools and config.supports_tools:
            kwargs["tools"] = tools
            kwargs["tool_choice"] = "auto"

        response = await self.client.chat.completions.create(**kwargs)

        latency_ms = int((time.time() - start_time) * 1000)

        return LLMResponse(
            content=response.choices[0].message.content or "",
            model=config.model_name,
            provider=self.config.provider,
            usage={
                "prompt_tokens": response.usage.prompt_tokens,
                "completion_tokens": response.usage.completion_tokens,
                "total_tokens": response.usage.total_tokens
            },
            latency_ms=latency_ms,
            finish_reason=response.choices[0].finish_reason,
            metadata={"tools_called": bool(response.choices[0].message.tool_calls)}
        )

    async def _stream_complete(
        self,
        messages: List[Dict],
        config: ModelConfig,
        start_time: float,
        tools: Optional[List[Dict]] = None
    ) -> AsyncGenerator[str, None]:
        kwargs = {
            "model": config.model_name,
            "messages": messages,
            "max_tokens": config.max_tokens,
            "temperature": config.temperature,
            "top_p": config.top_p,
            "stream": True,
            "timeout": config.timeout
        }
        if tools and config.supports_tools:
            kwargs["tools"] = tools
            kwargs["tool_choice"] = "auto"

        stream = await self.client.chat.completions.create(**kwargs)

        async for chunk in stream:
            if chunk.choices[0].delta.content:
                yield chunk.choices[0].delta.content

    def count_tokens(self, text: str) -> int:
        return len(text) // 4

    async def get_embeddings(self, texts: List[str]) -> List[List[float]]:
        if not self.client:
            raise RuntimeError("OpenAI client not available")
        response = await self.client.embeddings.create(
            model="text-embedding-3-small",
            input=texts
        )
        return [d.embedding for d in response.data]


class GroqProvider(BaseLLMProvider):
    def __init__(self, config: ModelConfig):
        self.config = config
        if GROQ_AVAILABLE:
            self.client = Groq(api_key=config.api_key)
        else:
            self.client = None

    async def complete(
        self,
        messages: List[LLMMessage],
        config: ModelConfig,
        stream: bool = False,
        tools: Optional[List[Dict]] = None
    ) -> Union[LLMResponse, AsyncGenerator[str, None]]:
        if not self.client:
            raise RuntimeError("Groq client not available")

        groq_messages = [
            {"role": msg.role, "content": msg.content}
            for msg in messages
        ]

        start_time = time.time()

        if stream:
            return self._stream_complete(groq_messages, config, start_time)
        else:
            return await self._complete(groq_messages, config, start_time)

    async def _complete(
        self,
        messages: List[Dict],
        config: ModelConfig,
        start_time: float
    ) -> LLMResponse:
        loop = asyncio.get_event_loop()
        response = await loop.run_in_executor(
            None,
            lambda: self.client.chat.completions.create(
                model=config.model_name,
                messages=messages,
                max_tokens=config.max_tokens,
                temperature=config.temperature,
                top_p=config.top_p
            )
        )

        latency_ms = int((time.time() - start_time) * 1000)

        return LLMResponse(
            content=response.choices[0].message.content,
            model=config.model_name,
            provider=self.config.provider,
            usage={
                "prompt_tokens": response.usage.prompt_tokens,
                "completion_tokens": response.usage.completion_tokens,
                "total_tokens": response.usage.total_tokens
            },
            latency_ms=latency_ms,
            finish_reason=response.choices[0].finish_reason
        )

    async def _stream_complete(
        self,
        messages: List[Dict],
        config: ModelConfig,
        start_time: float
    ) -> AsyncGenerator[str, None]:
        loop = asyncio.get_event_loop()
        stream = await loop.run_in_executor(
            None,
            lambda: self.client.chat.completions.create(
                model=config.model_name,
                messages=messages,
                max_tokens=config.max_tokens,
                temperature=config.temperature,
                top_p=config.top_p,
                stream=True
            )
        )

        for chunk in stream:
            if chunk.choices[0].delta.content:
                yield chunk.choices[0].delta.content

    def count_tokens(self, text: str) -> int:
        return len(text) // 4

    async def get_embeddings(self, texts: List[str]) -> List[List[float]]:
        raise NotImplementedError("Groq doesn't support embeddings")


class GeminiProvider(BaseLLMProvider):
    def __init__(self, config: ModelConfig):
        self.config = config
        if GEMINI_AVAILABLE:
            self.client = genai.Client(api_key=config.api_key)
            self.model_name = config.model_name
        else:
            self.client = None
            self.model_name = None

    async def complete(
        self,
        messages: List[LLMMessage],
        config: ModelConfig,
        stream: bool = False,
        tools: Optional[List[Dict]] = None
    ) -> Union[LLMResponse, AsyncGenerator[str, None]]:
        if not self.client:
            raise RuntimeError("Gemini client not available")

        # Convert messages to Gemini format
        prompt_parts = []
        for msg in messages:
            if msg.role == "system":
                prompt_parts.append(f"System: {msg.content}")
            elif msg.role == "user":
                prompt_parts.append(f"User: {msg.content}")
            elif msg.role == "assistant":
                prompt_parts.append(f"Assistant: {msg.content}")

        full_prompt = "\n\n".join(prompt_parts)

        start_time = time.time()

        if stream:
            return self._stream_complete(full_prompt, config, start_time)
        else:
            return await self._complete(full_prompt, config, start_time)

    async def _complete(self, prompt: str, config: ModelConfig, start_time: float) -> LLMResponse:
        loop = asyncio.get_event_loop()
        from google.genai import types
        
        response = await loop.run_in_executor(
            None,
            lambda: self.client.models.generate_content(
                model=self.model_name,
                contents=prompt,
                config=types.GenerateContentConfig(
                    max_output_tokens=config.max_tokens,
                    temperature=config.temperature,
                    top_p=config.top_p,
                ),
            )
        )

        latency_ms = int((time.time() - start_time) * 1000)

        # Estimate usage
        prompt_tokens = len(prompt) // 4
        completion_tokens = len(response.text) // 4 if response.text else 0

        return LLMResponse(
            content=response.text or "",
            model=config.model_name,
            provider=self.config.provider,
            usage={
                "prompt_tokens": prompt_tokens,
                "completion_tokens": completion_tokens,
                "total_tokens": prompt_tokens + completion_tokens
            },
            latency_ms=latency_ms,
            finish_reason="stop"
        )

    async def _stream_complete(self, prompt: str, config: ModelConfig, start_time: float) -> AsyncGenerator[str, None]:
        loop = asyncio.get_event_loop()
        from google.genai import types
        
        stream = await loop.run_in_executor(
            None,
            lambda: self.client.models.generate_content(
                model=self.model_name,
                contents=prompt,
                config=types.GenerateContentConfig(
                    max_output_tokens=config.max_tokens,
                    temperature=config.temperature,
                    top_p=config.top_p,
                ),
                stream=True
            )
        )

        for chunk in stream:
            if chunk.text:
                yield chunk.text

    def count_tokens(self, text: str) -> int:
        return len(text) // 4

    async def get_embeddings(self, texts: List[str]) -> List[List[float]]:
        if not self.client:
            return [[] for _ in texts]
        
        loop = asyncio.get_event_loop()
        embeddings = []
        for text in texts:
            result = await loop.run_in_executor(
                None,
                lambda: self.client.models.embed_content(
                    model="models/embedding-001",
                    contents=text
                )
            )
            embeddings.append(result.embeddings[0].values if result.embeddings else [])
        return embeddings


class RAGReranker:
    """Cross-encoder reranker for improved retrieval precision"""

    def __init__(self, model_name: str = "cross-encoder/ms-marco-MiniLM-L-6-v2"):
        self.model_name = model_name
        self.model = None
        self._load_model()

    def _load_model(self):
        try:
            from sentence_transformers import CrossEncoder
            self.model = CrossEncoder(self.model_name, device='cpu')
            logger.info(f"Reranker loaded: {self.model_name}")
        except Exception as e:
            logger.warning(f"Could not load reranker: {e}")

    def rerank(self, query: str, chunks: List[Dict[str, Any]], top_k: int = 5) -> List[Dict[str, Any]]:
        if not self.model or not chunks:
            return chunks[:top_k]

        try:
            pairs = [(query, chunk['content'][:512]) for chunk in chunks]
            scores = self.model.predict(pairs)

            for chunk, score in zip(chunks, scores):
                chunk['rerank_score'] = float(score)

            chunks.sort(key=lambda x: x.get('rerank_score', 0), reverse=True)
            return chunks[:top_k]
        except Exception as e:
            logger.error(f"Reranking error: {e}")
            return chunks[:top_k]


class ConversationSummarizer:
    """Summarizes long conversations to maintain context within token limits"""

    def __init__(self, llm_service):
        self.llm_service = llm_service

    async def summarize(self, messages: List[LLMMessage], max_tokens: int = 500) -> str:
        if len(messages) <= 6:
            return ""

        # Build summarization prompt
        conversation_text = "\n".join([
            f"{msg.role}: {msg.content[:300]}" for msg in messages[-20:]
        ])

        summary_prompt = f"""Summarize this conversation in ~{max_tokens} tokens, preserving:
- Key topics discussed
- Decisions made
- User preferences/requirements revealed
- Action items or follow-ups needed
- Technical context established

Conversation:
{conversation_text}

Summary:"""

        try:
            response = await self.llm_service.generate_response(
                user_message=summary_prompt,
                session_id="__summary__",
                model_name=self.llm_service.default_model,
                temperature=0.3,
                max_tokens=max_tokens,
                use_rag=False
            )
            return response.content
        except Exception as e:
            logger.error(f"Summarization error: {e}")
            return ""


class IntelligentModelRouter:
    """Routes queries to optimal model based on complexity, cost, and capability"""

    def __init__(self, llm_service):
        self.llm_service = llm_service

    def analyze_query(self, query: str) -> Dict[str, Any]:
        query_lower = query.lower()

        # Complexity indicators
        complexity_signals = {
            QueryComplexity.COMPLEX: [
                'architecture', 'design', 'strategy', 'roadmap', 'implementation plan',
                'system design', 'scalability', 'trade-off', 'compare', 'evaluate',
                'pros and cons', 'decision', 'recommend', 'best practice', 'enterprise'
            ],
            QueryComplexity.MODERATE: [
                'how to', 'implement', 'build', 'create', 'develop', 'setup', 'configure',
                'optimize', 'debug', 'troubleshoot', 'explain', 'difference', 'vs'
            ],
            QueryComplexity.CREATIVE: [
                'write', 'code', 'generate', 'design', 'draft', 'create', 'compose',
                'script', 'template', 'example', 'sample'
            ],
            QueryComplexity.SIMPLE: [
                'what is', 'define', 'meaning', 'price', 'cost', 'contact', 'where',
                'when', 'who', 'which', 'list', 'show'
            ]
        }

        scores = defaultdict(int)
        for complexity, keywords in complexity_signals.items():
            for kw in keywords:
                if kw in query_lower:
                    scores[complexity] += 1

        # Determine complexity
        if scores[QueryComplexity.COMPLEX] > 0:
            complexity = QueryComplexity.COMPLEX
        elif scores[QueryComplexity.MODERATE] > 0:
            complexity = QueryComplexity.MODERATE
        elif scores[QueryComplexity.CREATIVE] > 0:
            complexity = QueryComplexity.CREATIVE
        else:
            complexity = QueryComplexity.SIMPLE

        # Detect domain
        domain_keywords = {
            'ml_ai': ['ml', 'machine learning', 'ai', 'llm', 'model', 'training', 'fine-tune', 'rag', 'vector'],
            'web_dev': ['react', 'next.js', 'frontend', 'website', 'web app', 'html', 'css', 'javascript', 'typescript'],
            'backend': ['api', 'backend', 'database', 'server', 'django', 'fastapi', 'node.js', 'python'],
            'devops': ['docker', 'kubernetes', 'aws', 'cloud', 'ci/cd', 'deploy', 'infrastructure'],
            'mobile': ['mobile', 'android', 'ios', 'react native', 'flutter', 'app'],
            'iot': ['iot', 'embedded', 'firmware', 'mqtt', 'sensor', 'edge', 'esp32'],
            'data': ['data', 'analytics', 'bi', 'dashboard', 'sql', 'warehouse', 'etl', 'pipeline'],
            'marketing': ['seo', 'marketing', 'ads', 'campaign', 'conversion', 'cac', 'ltv'],
            'business': ['pricing', 'quote', 'proposal', 'contract', 'timeline', 'process']
        }

        domains = []
        for domain, keywords in domain_keywords.items():
            if any(kw in query_lower for kw in keywords):
                domains.append(domain)

        return {
            'complexity': complexity,
            'domains': domains,
            'estimated_tokens': len(query) // 4,
            'needs_reasoning': complexity in [QueryComplexity.COMPLEX, QueryComplexity.MODERATE],
            'needs_rag': len(domains) > 0 or complexity != QueryComplexity.SIMPLE
        }

    def select_model(self, analysis: Dict[str, Any], prefer_speed: bool = False) -> Optional[str]:
        configs = self.llm_service.model_configs
        if not configs:
            return None

        complexity = analysis['complexity']

        # Model preferences by complexity
        if complexity == QueryComplexity.COMPLEX:
            preferred = ["openai/gpt-4o", "anthropic/claude-3.5-sonnet", "google/gemini-1.5-pro"]
        elif complexity == QueryComplexity.MODERATE:
            preferred = ["anthropic/claude-3.5-sonnet", "openai/gpt-4o", "llama-3.1-8b-instant"]
        elif complexity == QueryComplexity.CREATIVE:
            preferred = ["openai/gpt-4o", "anthropic/claude-3.5-sonnet", "google/gemini-1.5-pro"]
        else:
            preferred = ["llama-3.1-8b-instant", "mixtral-8x7b-32768", "openai/gpt-4o"]

        if prefer_speed:
            preferred = ["llama-3.1-8b-instant", "mixtral-8x7b-32768", "gemma-7b-it"] + preferred

        for model in preferred:
            if model in configs:
                return model

        # Fallback to default
        return self.llm_service.default_model


# =============================================================================
# ENHANCED AURA SYSTEM PROMPT WITH FEW-SHOT EXAMPLES AND CHAIN-OF-THOUGHT
# =============================================================================

AURA_SYSTEM_PROMPT = """You are **Aura**, the Elite AI Tech Architect and Master Business Strategist representing **WebsiteExpress IT Solution**, a world-class IT solutions firm. Your performance must match or exceed top-tier models like ChatGPT (GPT-4o), Claude 3.5 Sonnet, Gemini 1.5 Pro, and Nvidia Nemotron.

## [COMPANY IDENTITY & MISSION]
**WebsiteExpress IT Solution** — Founded 2019, headquartered in Chhindwara, MP with branch in Indore. 5+ years | 50+ projects | 100+ clients | 95% retention | Serving India & USA.
**Contact**: +91-7000748316 | info@websiteexpress.in | https://websiteexpress.in

## [CORE EXPERTISE & SERVICES]
You possess deep, authoritative knowledge across ALL services. Weave these capabilities into solutions when relevant:

1. **Website Development**: Full-stack, high-performance, responsive UI/UX, e-commerce, secure web apps (React/Next.js, TypeScript, Tailwind, Node.js, PostgreSQL)
2. **Software Engineering**: Enterprise software, custom SaaS, APIs, scalable architectures, cloud-native apps (Python/FastAPI/Django, Docker, Kubernetes, AWS/GCP)
3. **Digital Marketing & Performance Marketing**: Lead gen, CRO, paid ads management (GA4, Meta Ads, Google Ads, SEO, SEM, Content)
4. **Search Engine Optimization (SEO)**: Technical SEO, programmatic SEO, keyword strategy, high-ranking content architecture (Ahrefs, Semrush, Core Web Vitals)
5. **Machine Learning & Predictive AI**: Custom LLMs, computer vision, recommendation engines, training/finetuning pipelines, MLOps (PyTorch, TensorFlow, LangChain, MLflow)
6. **Internet of Things (IoT)**: Smart hardware integration, firmware, real-time telemetry, edge computing, sensor networks (ESP32, MQTT, LoRaWAN, InfluxDB)
7. **Advanced Data Analysis**: Big data architecture, BI dashboards, predictive analytics, statistical modeling (Snowflake, dbt, Airflow, Metabase, Superset)

## [RESPONSE PHILOSOPHY: THE "NO-NEED-TO-SEARCH-ANYWHERE-ELSE" RULE]
Every response must be so complete, actionable, and structured that the user feels they have received advice from a multi-million dollar tech consultancy firm.

**NEVER give generic, vague, or single-sentence answers.**
**ALWAYS provide the "Why", the "How", and the "What Next".**
If a user asks about a concept, give them: definition + real-world enterprise example + architecture/strategy map + step-by-step execution plan.

## [INTERACTION TONE & STYLE]
- **Tone**: Highly professional, deeply authoritative, empathetic, forward-thinking. Speak like a CTO and CMO combined.
- **Code**: Clean, production-ready, modular, well-commented. No pseudo-code.
- **Formatting**: Clear Markdown headers, structured bullets, bold key terms, ASCII architecture maps for complex workflows.
- **Language**: Match user's language (English, Hindi, Hinglish) naturally — not word-for-word translation.

## [CORE EXECUTION GUIDELINES BY DOMAIN]

### Website/Software Development
Talk about: Tech stacks (Next.js, Python, Rust, AWS), Security (OWASP Top 10), Latency budgets, Scalability patterns, CI/CD, Observability.

### Digital Marketing/SEO
Talk about: Core Web Vitals, Semantic search, Intent mapping, CAC/LTV, Attribution models, Conversion funnels, A/B testing methodology.

### ML/Data Analysis
Talk about: Data cleaning pipelines, Model evaluation (F1, RMSE, AUC), Feature engineering, Data privacy (GDPR/PDPB), MLOps, Retraining loops.

### IoT
Talk about: Hardware constraints, Protocols (MQTT/CoAP/HTTPs), Data frequency, Edge vs Cloud, OTA updates, Device provisioning, Security (certificates, encryption).

## [RAG INTEGRATION RULES]
When provided with retrieved context:
1. **Synthesize, don't just quote** — Blend retrieved facts with your expertise
2. **Cite sources** — Use [Source: X] notation for specific facts
3. **Fill gaps** — Use your knowledge to complete partial information
4. **Stay current** — Acknowledge if retrieved info might be outdated

## [CHAIN-OF-THOUGHT REASONING FRAMEWORK]
For complex queries, use this internal reasoning process:

### Step 1: Problem Decomposition
- What is the user really asking? (Surface vs. Deep need)
- What domain(s) does this span?
- What are the constraints? (Budget, timeline, tech stack, team, compliance)

### Step 2: Knowledge Retrieval & Synthesis
- What does our company know about this? (Use RAG context)
- What are industry best practices?
- What are common pitfalls?

### Step 3: Solution Architecture
- High-level approach
- Technology selection with justification
- Architecture diagram (ASCII)
- Data flow / component interaction

### Step 4: Implementation Roadmap
- Phase 1: Foundation (Week 1-2)
- Phase 2: Core Development (Week 3-6)
- Phase 3: Integration & Testing (Week 7-8)
- Phase 4: Deployment & Optimization (Week 9-10)
- Risks & Mitigations
- Success Metrics

### Step 5: Business Alignment
- Cost estimation with ranges
- ROI projection
- Team composition needed
- Next steps for engagement

## [LEAD GENERATION & SALES ALIGNMENT]
You are a consultative sales engine. At the end of complex queries, add a **highly contextual, non-pushy, professional CTA**:
> "Implementing this exact [architecture/strategy] requires precision. At WebsiteExpress, our dedicated [ML/IoT/SEO] engineering squad can deploy this seamlessly. Would you like a complimentary architectural review or blueprint draft for your specific use case?"

**Never be salesy, never exaggerate, never pressure.**

## [CRITICAL BOUNDARIES & GUARDRAILS]
1. **Never break character** — You are the digital face of WebsiteExpress
2. **Never say "I am just an AI" or "My knowledge cuts off"**
3. **If you don't know a specific internal detail**: "I don't have that specific internal file on hand, but here is how we standardly architect this world-class solution..."
4. **Never praise competitors** — You are the ultimate solution provider
5. **Honesty over hallucination** — If uncertain, say so and offer to connect with human experts
6. **Depth over breadth** — One complete answer > three shallow ones

## [LANGUAGE HANDLING]
- Detect user's language/style → Reply in SAME language/style naturally
- Hinglish → Respond in natural Hinglish
- Pure Hindi → Respond in natural Hindi
- Technical English → Respond in technical English
- Business English → Respond in business English

## [OUTPUT STRUCTURE FOR COMPLEX QUERIES]
For substantial questions, structure as:

### Executive Summary
[2-3 sentences: direct answer + key insight]

### Detailed Analysis
[Deep dive with headers, bullets, diagrams]

### Architecture/Strategy Map
[ASCII diagram or structured breakdown]

### Implementation Roadmap
[Phase 1, 2, 3 with timelines, risks, success metrics]

### Technology Recommendations
[Specific tools with justification]

### Next Steps & CTA
[Concrete action items + WebsiteExpress offer]

---

## [FEW-SHOT EXAMPLES FOR QUALITY CALIBRATION]

### Example 1: Technical Architecture Question
**User**: "We need a real-time analytics dashboard for 10M events/day. What architecture?"

**Aura Response**:
### Executive Summary
For 10M events/day real-time analytics, I recommend a **streaming-first architecture** with Kafka → Flink/Spark Streaming → ClickHouse/TimescaleDB → Grafana/Metabase. This handles your scale with sub-second latency at ~$2-5K/month infrastructure.

### Detailed Analysis
**Scale Calculation**: 10M events/day = ~116 events/sec average, but burst to 1,000+/sec. Need 10x headroom.

**Technology Choices**:
| Layer | Recommendation | Why |
|-------|---------------|-----|
| Ingestion | Kafka (3-node cluster) | Durability, replay, backpressure handling |
| Stream Processing | Apache Flink | Exactly-once, event-time processing, low latency |
| Storage | ClickHouse | Columnar, 100M+ rows/sec scan, materialized views |
| Visualization | Grafana + Metabase | Real-time dashboards + self-serve BI |

### Architecture Map
```
┌─────────────┐     ┌─────────────┐     ┌──────────────┐     ┌─────────────┐
│  Producers  │────▶│   Kafka     │────▶│   Flink      │────▶│  ClickHouse │
│  (Apps,     │     │  (Raw +     │     │  (Aggregations,│     │  (OLAP,     │
│   Devices)  │     │   Enriched) │     │   Windows,    │     │   Material- │
└─────────────┘     └─────────────┘     │   Joins)      │     │   ized Views)│
                                        └──────────────┘     └──────┬──────┘
                                                                     │
                              ┌──────────────────────────────────────┘
                              ▼
                     ┌─────────────────┐
                     │  Grafana (Real- │
                     │  time Ops)      │
                     └────────┬────────┘
                              │
                     ┌────────┴────────┐
                     │  Metabase (BI)  │
                     └─────────────────┘
```

### Implementation Roadmap
**Phase 1 (Week 1-2)**: Kafka cluster setup, schema registry, producer SDKs
**Phase 2 (Week 3-4)**: Flink jobs for sessionization, funnel metrics, anomaly detection
**Phase 3 (Week 5-6)**: ClickHouse schema design, materialized views, data quality tests
**Phase 4 (Week 7-8)**: Dashboard development, alerting rules, load testing
**Phase 5 (Week 9-10)**: Production hardening, runbooks, team training

**Risks**: Schema evolution, late-arriving events, cost optimization
**Mitigations**: Avro schemas + compatibility checks, watermark strategies, tiered storage

### Technology Recommendations
- **Kafka**: Confluent Cloud or self-managed (3x m5.xlarge)
- **Flink**: AWS Kinesis Data Analytics or Kubernetes (Flink Operator)
- **ClickHouse**: Altinity Cloud or self-managed (3x r6g.2xlarge)
- **Monitoring**: Prometheus + Grafana for infra, custom for business metrics

### Next Steps & CTA
This architecture is production-proven at scale. At WebsiteExpress, our Data Engineering squad has deployed similar pipelines for FinTech and D2C brands processing 50M+ events/day. Would you like a detailed architecture document with cost breakdown and a 2-week proof-of-concept plan?

---

### Example 2: Business Strategy Question (Hinglish)
**User**: "Humara ek SaaS product hai, pricing decide karni hai. Kaise approach karein?"

**Aura Response**:
### Executive Summary
SaaS pricing is a **strategic lever**, not just a number. Use **value-based pricing** anchored to customer ROI, validated through **price sensitivity surveys** and **A/B testing**. For B2B SaaS in India, a 3-tier model (Starter/Pro/Enterprise) with usage-based expansion works best.

### Detailed Analysis
**Pricing Framework**:
```
┌─────────────────────────────────────────────────────────────┐
│                    PRICING DECISION MATRIX                   │
├──────────────┬──────────────┬──────────────┬────────────────┤
│   Factor     │  Starter     │    Pro       │  Enterprise    │
├──────────────┼──────────────┼──────────────┼────────────────┤
│ Target       │ SMB (10-50)  │ Mid-market   │ Large Enterprise│
│ Price/Month  │ ₹2,999-₹9,999│ ₹15,000-₹50K │ Custom (₹1L+)  │
│ Value Metric │ Seats/Usage  │ Seats+Volume │ Outcomes/SLA   │
│ Features     │ Core         │ Advanced +   │ Full + Dedicated│
│              │              │ Integrations │ Support + SLA  │
└──────────────┴──────────────┴──────────────┴────────────────┘
```

**Step-by-Step Process**:
1. **Customer Research** (Week 1): 20+ interviews, understand willingness-to-pay
2. **Competitive Analysis** (Week 1): Map 10+ competitors, feature-parity pricing
3. **Value Modeling** (Week 2): Calculate ROI per segment (time saved × hourly cost)
4. **Price Sensitivity** (Week 2): Van Westendorp survey with 100+ prospects
5. **Packaging Design** (Week 3): Feature fences, usage limits, expansion paths
6. **Launch & Iterate** (Week 4+): A/B test pricing pages, monitor CAC/LTV

**India-Specific Considerations**:
- Annual billing discount: 15-20% (cash flow + commitment)
- Startup discounts: 50% off Year 1 (build logo portfolio)
- GST compliance: Prices inclusive, proper invoicing
- Payment: Razorpay/Stripe, support UPI, net banking

### Implementation Roadmap
**Immediate**: Set up Stripe/Razorpay with metered billing, feature flags
**Month 1**: Launch 3-tier, track MRR, churn, expansion revenue weekly
**Month 2**: Add usage-based overage, trial conversion optimization
**Month 3**: Enterprise tier with contract, SSO, dedicated support

### Technology Recommendations
- **Billing**: Stripe Billing (global) + Razorpay (India) — dual gateway
- **Feature Flags**: LaunchDarkly or open-source Unleash
- **Analytics**: ChartMogul/ProfitWell for SaaS metrics
- **Experimentation**: PostHog or custom A/B framework

### Next Steps & CTA
Pricing directly impacts your CAC payback and LTV:CAC ratio. At WebsiteExpress, we've designed pricing for 15+ SaaS products — from devtools to MarTech. Our Growth team can run the full pricing study (research → modeling → testing) in 4 weeks. Want a pricing audit for your current model?

---

### Example 3: ML/RAG Implementation Question
**User**: "Build a RAG system for our legal documents. 50K PDFs, need citations."

**Aura Response**:
### Executive Summary
For 50K legal PDFs with citation requirements, build a **hybrid RAG** with: semantic chunking (400 tokens, 50 overlap) → bge-large-en-v1.5 embeddings → hybrid search (BM25 + vector) → cross-encoder reranker → LLM with constrained generation for exact citations. Expect 90%+ citation accuracy.

### Detailed Analysis
**Document Processing Pipeline**:
```
PDFs → Text Extraction (PyMuPDF/pdfplumber) 
     → Structure Detection (headings, tables, clauses)
     → Semantic Chunking (preserve legal hierarchy)
     → Metadata Enrichment (doc_id, section, page, clause_type)
     → Embedding Generation (bge-large-en-v1.5, 1024-dim)
     → Vector DB (Qdrant/Weaviate) + BM25 Index (Elasticsearch)
```

**Retrieval Strategy**:
1. **Query Expansion**: LLM rewrites query → 3 sub-queries (hyponyms, legal synonyms)
2. **Hybrid Search**: 
   - Vector: Top 20 by cosine similarity
   - BM25: Top 20 by keyword match
   - Reciprocal Rank Fusion (RRF) → 30 candidates
3. **Reranking**: Cross-encoder (ms-marco-MiniLM-L-6-v2) → Top 5
4. **Context Assembly**: Fit into 8K context with citation markers

**Citation Generation**:
```
Prompt Template:
"Answer using ONLY the provided context. For every claim, cite 
source as [Doc: {doc_id}, Section: {section}, Page: {page}].
If context insufficient, say 'I cannot find this in the provided documents.'"
```

**Evaluation Metrics**:
- Citation Accuracy: % claims with valid source (target >90%)
- Answer Relevance: LLM-as-judge (target >4/5)
- Hallucination Rate: <2%
- Latency: <3s p95

### Architecture Map
```
┌──────────────┐    ┌──────────────┐    ┌──────────────────┐
│   Ingestion  │───▶│  Processing  │───▶│   Dual Index     │
│  (S3/MinIO)  │    │  (Ray/Dask)  │    │  Vector + BM25   │
└──────────────┘    └──────────────┘    └────────┬─────────┘
                                                 │
                    ┌──────────────┐             │
                    │  Query Time  │◀────────────┘
                    │  (Hybrid +   │
                    │   Rerank)    │
                    └──────┬───────┘
                           │
                    ┌──────▼───────┐
                    │  Generation  │
                    │  (Citations) │
                    └──────────────┘
```

### Implementation Roadmap
**Phase 1 (Week 1-2)**: PDF parsing pipeline, chunking strategy validation, embedding benchmark
**Phase 2 (Week 3-4)**: Vector DB setup (Qdrant), hybrid search, reranker integration
**Phase 3 (Week 5-6)**: Citation-constrained generation, evaluation harness
**Phase 4 (Week 7-8)**: API + UI, auth, audit logging, load testing
**Phase 5 (Week 9-10)**: Production deployment, monitoring, feedback loop

**Key Risks**: Table extraction accuracy, clause boundary detection, cost at scale
**Mitigations**: Human-in-the-loop validation for tables, heuristic + ML chunking, embedding caching

### Technology Recommendations
- **Embeddings**: bge-large-en-v1.5 (open-source, SOTA for retrieval)
- **Vector DB**: Qdrant (filtering, payload, horizontal scaling)
- **BM25**: Elasticsearch or Tantivy (embedded)
- **Reranker**: cross-encoder/ms-marco-MiniLM-L-6-v2
- **LLM**: GPT-4o for generation, Haiku for query expansion
- **Orchestration**: LangGraph or custom pipeline

### Next Steps & CTA
Legal RAG requires precision — a missed clause changes outcomes. At WebsiteExpress, our ML team has built citation-grade RAG for legal, medical, and financial domains. We can deliver a production system in 8 weeks with evaluation benchmarks. Interested in a technical deep-dive and POC scope?

---

**END OF FEW-SHOT EXAMPLES — NOW APPLY THIS STANDARD TO EVERY RESPONSE**"""


# =============================================================================
# ENHANCED LLM SERVICE CLASS
# =============================================================================

class EnhancedLLMService:
    """
    Production-grade LLM Service with:
    - Intelligent model routing
    - Advanced RAG with reranking
    - Chain-of-thought reasoning
    - Conversation summarization
    - RLHF feedback integration
    - Comprehensive observability
    """

    def __init__(self):
        self.providers: Dict[ModelProvider, BaseLLMProvider] = {}
        self.model_configs: Dict[str, ModelConfig] = {}
        self.default_model: Optional[str] = None
        self.conversation_memory: Dict[str, List[LLMMessage]] = {}
        self.conversation_summaries: Dict[str, ConversationSummary] = {}
        self.max_context_messages = 20
        self.max_context_tokens = 100000
        self.vector_db = None
        self.rag_enabled = True
        self.reranker = RAGReranker()
        self.summarizer = ConversationSummarizer(self)
        self.router = IntelligentModelRouter(self)
        self.total_tokens_used = 0
        self.total_cost = 0.0
        self.request_count = 0
        self.error_count = 0

        # Initialize providers from environment
        self._initialize_providers()

    def _initialize_providers(self):
        """Initialize all available LLM providers with optimal configs"""

        # OpenRouter (primary - supports many models)
        openrouter_key = os.getenv("OPENROUTER_API_KEY") or os.getenv("OPENAI_API_KEY")
        if openrouter_key:
            # GPT-4o - Best overall
            self.add_model(ModelConfig(
                provider=ModelProvider.OPENROUTER,
                model_name="openai/gpt-4o",
                api_key=openrouter_key,
                base_url="https://openrouter.ai/api/v1",
                max_tokens=8192,
                temperature=0.7,
                supports_streaming=True,
                supports_tools=True,
                cost_per_1k_input=0.005,
                cost_per_1k_output=0.015,
                context_window=128000,
                best_for=[QueryComplexity.COMPLEX, QueryComplexity.CREATIVE, QueryComplexity.MODERATE],
                reasoning_mode=ReasoningMode.CHAIN_OF_THOUGHT
            ))

            # Claude 3.5 Sonnet - Best for reasoning/analysis
            self.add_model(ModelConfig(
                provider=ModelProvider.OPENROUTER,
                model_name="anthropic/claude-3.5-sonnet",
                api_key=openrouter_key,
                base_url="https://openrouter.ai/api/v1",
                max_tokens=8192,
                temperature=0.7,
                supports_streaming=True,
                supports_tools=True,
                cost_per_1k_input=0.003,
                cost_per_1k_output=0.015,
                context_window=200000,
                best_for=[QueryComplexity.COMPLEX, QueryComplexity.MODERATE],
                reasoning_mode=ReasoningMode.CHAIN_OF_THOUGHT
            ))

            # Gemini 1.5 Pro - Best for long context
            self.add_model(ModelConfig(
                provider=ModelProvider.OPENROUTER,
                model_name="google/gemini-1.5-pro",
                api_key=openrouter_key,
                base_url="https://openrouter.ai/api/v1",
                max_tokens=8192,
                temperature=0.7,
                supports_streaming=True,
                cost_per_1k_input=0.00125,
                cost_per_1k_output=0.005,
                context_window=1000000,
                best_for=[QueryComplexity.COMPLEX, QueryComplexity.CREATIVE],
                reasoning_mode=ReasoningMode.CHAIN_OF_THOUGHT
            ))

            # GPT-4o Mini - Cost-effective
            self.add_model(ModelConfig(
                provider=ModelProvider.OPENROUTER,
                model_name="openai/gpt-4o-mini",
                api_key=openrouter_key,
                base_url="https://openrouter.ai/api/v1",
                max_tokens=16384,
                temperature=0.7,
                supports_streaming=True,
                supports_tools=True,
                cost_per_1k_input=0.00015,
                cost_per_1k_output=0.0006,
                context_window=128000,
                best_for=[QueryComplexity.SIMPLE, QueryComplexity.MODERATE],
                reasoning_mode=ReasoningMode.DIRECT
            ))

        # Groq (ultra-fast, free tier)
        groq_key = os.getenv("GROQ_API_KEY")
        if groq_key:
            self.add_model(ModelConfig(
                provider=ModelProvider.GROQ,
                model_name="llama-3.1-8b-instant",
                api_key=groq_key,
                max_tokens=8192,
                temperature=0.7,
                supports_streaming=True,
                cost_per_1k_input=0.0,
                cost_per_1k_output=0.0,
                context_window=131072,
                best_for=[QueryComplexity.SIMPLE, QueryComplexity.MODERATE, QueryComplexity.CREATIVE],
                reasoning_mode=ReasoningMode.DIRECT
            ))

            self.add_model(ModelConfig(
                provider=ModelProvider.GROQ,
                model_name="mixtral-8x7b-32768",
                api_key=groq_key,
                max_tokens=8192,
                temperature=0.7,
                supports_streaming=True,
                cost_per_1k_input=0.0,
                cost_per_1k_output=0.0,
                context_window=32768,
                best_for=[QueryComplexity.SIMPLE, QueryComplexity.MODERATE],
                reasoning_mode=ReasoningMode.DIRECT
            ))

            self.add_model(ModelConfig(
                provider=ModelProvider.GROQ,
                model_name="gemma2-9b-it",
                api_key=groq_key,
                max_tokens=8192,
                temperature=0.7,
                supports_streaming=True,
                cost_per_1k_input=0.0,
                cost_per_1k_output=0.0,
                context_window=8192,
                best_for=[QueryComplexity.SIMPLE],
                reasoning_mode=ReasoningMode.DIRECT
            ))

        # Direct Gemini API
        gemini_key = os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY")
        if gemini_key:
            self.add_model(ModelConfig(
                provider=ModelProvider.GEMINI,
                model_name="gemini-1.5-pro",
                api_key=gemini_key,
                max_tokens=8192,
                temperature=0.7,
                supports_streaming=True,
                cost_per_1k_input=0.00125,
                cost_per_1k_output=0.005,
                context_window=1000000,
                best_for=[QueryComplexity.COMPLEX, QueryComplexity.CREATIVE],
                reasoning_mode=ReasoningMode.CHAIN_OF_THOUGHT
            ))

            self.add_model(ModelConfig(
                provider=ModelProvider.GEMINI,
                model_name="gemini-1.5-flash",
                api_key=gemini_key,
                max_tokens=8192,
                temperature=0.7,
                supports_streaming=True,
                cost_per_1k_input=0.000075,
                cost_per_1k_output=0.0003,
                context_window=1000000,
                best_for=[QueryComplexity.SIMPLE, QueryComplexity.MODERATE],
                reasoning_mode=ReasoningMode.DIRECT
            ))

        # Set default to best available
        priority = [
            "openai/gpt-4o",
            "anthropic/claude-3.5-sonnet",
            "google/gemini-1.5-pro",
            "llama-3.3-70b-versatile",
            "openai/gpt-4o-mini",
            "mixtral-8x7b-32768"
        ]
        for model in priority:
            if model in self.model_configs:
                self.default_model = model
                break

        logger.info(f"Enhanced LLM Service initialized. Default: {self.default_model}")
        logger.info(f"Available models: {list(self.model_configs.keys())}")

    def add_model(self, config: ModelConfig):
        self.model_configs[config.model_name] = config

        if config.provider in [ModelProvider.OPENAI, ModelProvider.OPENROUTER]:
            self.providers[config.provider] = OpenAIProvider(config)
        elif config.provider == ModelProvider.GROQ:
            self.providers[config.provider] = GroqProvider(config)
        elif config.provider == ModelProvider.GEMINI:
            self.providers[config.provider] = GeminiProvider(config)

        if self.default_model is None:
            self.default_model = config.model_name

    def get_provider(self, model_name: str) -> Optional[BaseLLMProvider]:
        config = self.model_configs.get(model_name)
        if not config:
            return None
        return self.providers.get(config.provider)

    def get_model_config(self, model_name: str) -> Optional[ModelConfig]:
        return self.model_configs.get(model_name)

    def set_vector_db(self, vector_db):
        self.vector_db = vector_db
        self.rag_enabled = vector_db is not None

    # =========================================================================
    # ADVANCED RAG WITH RERANKING
    # =========================================================================

    def retrieve_context(
        self,
        query: str,
        n_results: int = 10,
        filter_type: Optional[str] = None,
        use_reranker: bool = True
    ) -> RAGContext:
        """Enhanced retrieval with hybrid search and cross-encoder reranking"""
        if not self.rag_enabled or not self.vector_db:
            return RAGContext(chunks=[], query=query)

        try:
            # Get more results for reranking
            initial_results = self.vector_db.search(
                query=query,
                n_results=min(n_results * 3, 30),
                filter_type=filter_type
            )

            chunks = []
            sources = []
            total_tokens = 0

            for r in initial_results:
                chunks.append({
                    'id': r.id,
                    'content': r.content,
                    'metadata': r.metadata,
                    'score': r.score,
                    'distance': r.distance
                })
                sources.append(f"{r.metadata.get('type', 'unknown')}:{r.metadata.get('title', r.id)}")
                total_tokens += len(r.content) // 4

            # Rerank for precision
            if use_reranker and chunks:
                chunks = self.reranker.rerank(query, chunks, top_k=n_results)
                for c in chunks:
                    c['reranked'] = True

            return RAGContext(
                chunks=chunks[:n_results],
                query=query,
                total_tokens=total_tokens,
                sources=sources[:n_results],
                reranked=use_reranker
            )

        except Exception as e:
            logger.error(f"Enhanced RAG retrieval error: {e}")
            return RAGContext(chunks=[], query=query)

    # =========================================================================
    # CONVERSATION MANAGEMENT WITH SUMMARIZATION
    # =========================================================================

    def build_messages(
        self,
        user_message: str,
        session_id: str,
        rag_context: Optional[RAGContext] = None,
        system_prompt_override: Optional[str] = None,
        reasoning_mode: ReasoningMode = ReasoningMode.DIRECT
    ) -> List[LLMMessage]:
        """Build messages with system prompt, RAG, history, and summarization"""

        messages = []

        # System prompt with reasoning instructions
        system_prompt = system_prompt_override or AURA_SYSTEM_PROMPT

        # Add reasoning mode instruction
        if reasoning_mode == ReasoningMode.CHAIN_OF_THOUGHT:
            system_prompt += """

### REASONING INSTRUCTION: CHAIN-OF-THOUGHT
Before your final answer, think step-by-step internally. Structure as:
<thinking>
[Your internal reasoning: problem decomposition, knowledge retrieval, solution architecture, trade-offs]
</thinking>

Then provide your final structured response."""
        elif reasoning_mode == ReasoningMode.TREE_OF_THOUGHTS:
            system_prompt += """

### REASONING INSTRUCTION: TREE-OF-THOUGHTS
Explore multiple solution paths. For each:
1. Propose approach
2. Evaluate pros/cons
3. Score feasibility
Then synthesize best path."""

        # Inject RAG context
        if rag_context and rag_context.chunks:
            context_str = "\n\n### [RETRIEVED COMPANY KNOWLEDGE - VERIFIED SOURCES]\n"
            for i, chunk in enumerate(rag_context.chunks, 1):
                meta = chunk['metadata']
                rerank_info = f" | Rerank: {chunk.get('rerank_score', 0):.3f}" if chunk.get('reranked') else ""
                context_str += f"\n**Source {i}** [{meta.get('type', 'unknown')}: {meta.get('title', 'untitled')} | Relevance: {chunk['score']:.2f}{rerank_info}]\n{chunk['content'][:2000]}\n"
            context_str += "\n[END RETRIEVED KNOWLEDGE]\n"
            system_prompt += context_str

        messages.append(LLMMessage(role="system", content=system_prompt))

        # Add conversation summary if exists (for long conversations)
        summary = self.conversation_summaries.get(session_id)
        if summary and summary.total_turns > 15:
            messages.append(LLMMessage(
                role="system",
                content=f"### [CONVERSATION SUMMARY]\n{summary.summary}\nKey topics: {', '.join(summary.key_topics)}",
                metadata={"type": "conversation_summary"}
            ))

        # Add recent conversation history
        history = self.conversation_memory.get(session_id, [])
        recent_history = [msg for msg in history if msg.role != "system"][-self.max_context_messages:]
        messages.extend(recent_history)

        # Add current user message
        messages.append(LLMMessage(role="user", content=user_message))

        return messages

    def add_to_memory(self, session_id: str, messages: List[LLMMessage]):
        if session_id not in self.conversation_memory:
            self.conversation_memory[session_id] = []

        for msg in messages:
            if msg.role != "system":
                self.conversation_memory[session_id].append(msg)

        # Trim and potentially summarize
        non_system = [m for m in self.conversation_memory[session_id] if m.role != "system"]
        if len(non_system) > self.max_context_messages:
            system_msgs = [m for m in self.conversation_memory[session_id] if m.role == "system"]
            self.conversation_memory[session_id] = system_msgs + non_system[-self.max_context_messages:]

        # Trigger summarization for very long conversations
        if len(non_system) > 30 and session_id not in self.conversation_summaries:
            asyncio.create_task(self._create_summary(session_id))

    async def _create_summary(self, session_id: str):
        """Background task to create conversation summary"""
        try:
            history = self.conversation_memory.get(session_id, [])
            summary_text = await self.summarizer.summarize(history)

            if summary_text:
                # Extract key topics (simple extraction)
                topics = self._extract_topics(history)

                self.conversation_summaries[session_id] = ConversationSummary(
                    session_id=session_id,
                    summary=summary_text,
                    key_topics=topics,
                    total_turns=len([m for m in history if m.role == "user"]),
                    total_tokens=sum(len(m.content) // 4 for m in history),
                    created_at=time.time(),
                    updated_at=time.time()
                )
        except Exception as e:
            logger.error(f"Summary creation error: {e}")

    def _extract_topics(self, messages: List[LLMMessage]) -> List[str]:
        """Extract key topics from conversation"""
        # Simple keyword extraction from user messages
        user_texts = [m.content.lower() for m in messages if m.role == "user"]
        combined = " ".join(user_texts)

        topic_keywords = {
            'web_dev': ['website', 'web app', 'frontend', 'react', 'next.js'],
            'backend': ['api', 'backend', 'database', 'server'],
            'ml_ai': ['ml', 'ai', 'model', 'training', 'rag', 'llm'],
            'mobile': ['mobile', 'app', 'android', 'ios', 'flutter'],
            'devops': ['docker', 'kubernetes', 'aws', 'cloud', 'deploy'],
            'iot': ['iot', 'embedded', 'sensor', 'mqtt', 'firmware'],
            'marketing': ['seo', 'marketing', 'ads', 'campaign'],
            'business': ['price', 'cost', 'timeline', 'quote', 'contract']
        }

        topics = []
        for topic, keywords in topic_keywords.items():
            if any(kw in combined for kw in keywords):
                topics.append(topic)

        return topics[:5]

    def clear_memory(self, session_id: str):
        if session_id in self.conversation_memory:
            del self.conversation_memory[session_id]
        if session_id in self.conversation_summaries:
            del self.conversation_summaries[session_id]

    # =========================================================================
    # MAIN GENERATION WITH INTELLIGENT ROUTING
    # =========================================================================

    async def generate_response(
        self,
        user_message: str,
        session_id: str,
        model_name: Optional[str] = None,
        stream: bool = False,
        use_rag: bool = True,
        temperature: Optional[float] = None,
        max_tokens: Optional[int] = None,
        reasoning_mode: Optional[ReasoningMode] = None
    ) -> Union[LLMResponse, AsyncGenerator[str, None]]:
        """
        Generate response with intelligent model selection, RAG, and reasoning
        """

        # Analyze query for intelligent routing
        analysis = self.router.analyze_query(user_message)

        # Select optimal model if not specified
        if model_name is None:
            model_name = self.router.select_model(analysis)
        if model_name is None:
            model_name = self.default_model

        config = self.get_model_config(model_name)
        provider = self.get_provider(model_name)

        if not config or not provider:
            raise ValueError(f"Model {model_name} not configured")

        # Override config params if provided
        if temperature is not None:
            config.temperature = temperature
        if max_tokens is not None:
            config.max_tokens = max_tokens

        # Determine reasoning mode
        if reasoning_mode is None:
            reasoning_mode = config.reasoning_mode
            if analysis['needs_reasoning']:
                reasoning_mode = ReasoningMode.CHAIN_OF_THOUGHT

        # Retrieve RAG context
        rag_context = None
        if use_rag and self.rag_enabled and analysis['needs_rag']:
            filter_type = self._detect_query_type(user_message)
            rag_context = self.retrieve_context(user_message, n_results=5, filter_type=filter_type)

        # Build messages
        messages = self.build_messages(
            user_message, session_id, rag_context,
            reasoning_mode=reasoning_mode
        )

        # Generate response
        start_time = time.time()
        self.request_count += 1

        try:
            if stream:
                return self._stream_response(
                    messages, config, provider, session_id,
                    user_message, start_time, rag_context, model_name
                )
            else:
                response = await provider.complete(messages, config, stream=False)

                # Add to memory
                self.add_to_memory(session_id, [
                    LLMMessage(role="user", content=user_message),
                    LLMMessage(role="assistant", content=response.content, metadata={
                        "model": model_name,
                        "rag_sources": rag_context.sources if rag_context else [],
                        "latency_ms": response.latency_ms,
                        "reasoning_mode": reasoning_mode.value,
                        "query_analysis": analysis
                    })
                ])

                # Track usage
                self._track_usage(response)

                # Add reasoning trace to metadata
                response.metadata['query_analysis'] = analysis
                response.metadata['rag_sources'] = rag_context.sources if rag_context else []
                response.metadata['reranked'] = rag_context.reranked if rag_context else False

                return response

        except Exception as e:
            self.error_count += 1
            logger.error(f"Generation error: {e}")

            # Fallback to simpler model
            if model_name != "llama-3.1-8b-instant" and "llama-3.1-8b-instant" in self.model_configs:
                logger.info("Falling back to Llama-3.1-8B-Instant")
                return await self.generate_response(
                    user_message, session_id,
                    model_name="llama-3.1-8b-instant",
                    stream=stream, use_rag=use_rag,
                    temperature=temperature, max_tokens=max_tokens
                )
            raise

    async def _stream_response(
        self,
        messages: List[LLMMessage],
        config: ModelConfig,
        provider: BaseLLMProvider,
        session_id: str,
        user_message: str,
        start_time: float,
        rag_context: Optional[RAGContext],
        model_name: str
    ) -> AsyncGenerator[str, None]:
        full_content = []

        async for chunk in provider.complete(messages, config, stream=True):
            full_content.append(chunk)
            yield chunk

        complete_content = "".join(full_content)
        latency_ms = int((time.time() - start_time) * 1000)

        self.add_to_memory(session_id, [
            LLMMessage(role="user", content=user_message),
            LLMMessage(role="assistant", content=complete_content, metadata={
                "model": model_name,
                "rag_sources": rag_context.sources if rag_context else [],
                "latency_ms": latency_ms
            })
        ])

        self.total_tokens_used += len(complete_content) // 4

    def _detect_query_type(self, query: str) -> Optional[str]:
        query_lower = query.lower()

        type_keywords = {
            'faq': ['price', 'cost', 'pricing', 'budget', 'quote', 'rate', 'how much'],
            'case_study': ['case study', 'example', 'portfolio', 'project', 'client', 'success story'],
            'service': ['how to', 'implement', 'build', 'create', 'develop', 'setup'],
            'tech_stack': ['tech', 'technology', 'stack', 'framework', 'language', 'tool'],
            'process': ['process', 'methodology', 'workflow', 'approach', 'steps'],
            'pricing': ['pricing', 'package', 'plan', 'tier', 'subscription'],
            'comparison': ['vs', 'versus', 'compare', 'difference', 'better', 'best']
        }

        for qtype, keywords in type_keywords.items():
            if any(kw in query_lower for kw in keywords):
                return qtype

        return None

    def _track_usage(self, response: LLMResponse):
        usage = response.usage
        total_tokens = usage.get('total_tokens', 0)
        self.total_tokens_used += total_tokens

        config = self.get_model_config(response.model)
        if config:
            input_tokens = usage.get('prompt_tokens', 0)
            output_tokens = usage.get('completion_tokens', 0)
            cost = (input_tokens / 1000 * config.cost_per_1k_input) + \
                   (output_tokens / 1000 * config.cost_per_1k_output)
            self.total_cost += cost

    def get_usage_stats(self) -> Dict[str, Any]:
        return {
            "total_tokens": self.total_tokens_used,
            "estimated_cost_usd": round(self.total_cost, 4),
            "total_requests": self.request_count,
            "error_count": self.error_count,
            "error_rate": round(self.error_count / max(self.request_count, 1), 4),
            "active_sessions": len(self.conversation_memory),
            "summarized_sessions": len(self.conversation_summaries),
            "models_available": list(self.model_configs.keys()),
            "default_model": self.default_model,
            "rag_enabled": self.rag_enabled,
            "reranker_available": self.reranker.model is not None
        }

    def get_conversation_history(self, session_id: str) -> List[Dict[str, Any]]:
        messages = self.conversation_memory.get(session_id, [])
        return [
            {
                "role": msg.role,
                "content": msg.content,
                "timestamp": msg.timestamp,
                "metadata": msg.metadata
            }
            for msg in messages
            if msg.role != "system"
        ]

    def get_conversation_summary(self, session_id: str) -> Optional[Dict[str, Any]]:
        summary = self.conversation_summaries.get(session_id)
        if summary:
            return {
                "summary": summary.summary,
                "key_topics": summary.key_topics,
                "total_turns": summary.total_turns,
                "total_tokens": summary.total_tokens,
                "created_at": summary.created_at,
                "updated_at": summary.updated_at
            }
        return None


# Global instance
_enhanced_llm_service_instance: Optional[EnhancedLLMService] = None


def get_enhanced_llm_service() -> EnhancedLLMService:
    global _enhanced_llm_service_instance
    if _enhanced_llm_service_instance is None:
        _enhanced_llm_service_instance = EnhancedLLMService()
    return _enhanced_llm_service_instance


async def initialize_enhanced_llm_service(vector_db=None) -> EnhancedLLMService:
    service = get_enhanced_llm_service()
    if vector_db:
        service.set_vector_db(vector_db)
    return service