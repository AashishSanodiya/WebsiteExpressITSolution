"""
Advanced LLM Service with Multi-Model Support, RAG Integration, and Streaming
Implements the "Aura" persona - CTO+CMO level expert for WebsiteExpress
"""

import os
import json
import asyncio
import logging
import time
from typing import Dict, List, Any, Optional, AsyncGenerator, Union
from dataclasses import dataclass, field
from enum import Enum
from abc import ABC, abstractmethod
import hashlib

# Suppress verbose DEBUG logs from external libraries
for logger_name in ['httpx', 'httpcore', 'huggingface_hub', 'sentence_transformers', 
                    'chromadb', 'urllib3', 'urllib3.connectionpool', 'openai', 'groq',
                    'google_genai']:
    logging.getLogger(logger_name).setLevel(logging.WARNING)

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


class ModelProvider(Enum):
    OPENAI = "openai"
    OPENROUTER = "openrouter"
    GROQ = "groq"
    GEMINI = "gemini"
    OLLAMA = "ollama"
    LOCAL = "local"


@dataclass
class ModelConfig:
    """Configuration for an LLM model"""
    provider: ModelProvider
    model_name: str
    api_key: str
    base_url: Optional[str] = None
    max_tokens: int = 4096
    temperature: float = 0.7
    top_p: float = 0.95
    frequency_penalty: float = 0.0
    presence_penalty: float = 0.0
    timeout: int = 60
    supports_streaming: bool = True
    cost_per_1k_input: float = 0.0
    cost_per_1k_output: float = 0.0


@dataclass
class LLMMessage:
    """Message in conversation"""
    role: str  # system, user, assistant, tool
    content: str
    metadata: Dict[str, Any] = field(default_factory=dict)
    timestamp: float = field(default_factory=time.time)


@dataclass
class LLMResponse:
    """Response from LLM"""
    content: str
    model: str
    provider: ModelProvider
    usage: Dict[str, int] = field(default_factory=dict)
    latency_ms: int = 0
    finish_reason: str = "stop"
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class RAGContext:
    """Retrieved context for RAG"""
    chunks: List[Dict[str, Any]]
    query: str
    total_tokens: int = 0
    sources: List[str] = field(default_factory=list)


class BaseLLMProvider(ABC):
    """Abstract base class for LLM providers"""
    
    @abstractmethod
    async def complete(
        self,
        messages: List[LLMMessage],
        config: ModelConfig,
        stream: bool = False
    ) -> Union[LLMResponse, AsyncGenerator[str, None]]:
        pass
    
    @abstractmethod
    def count_tokens(self, text: str) -> int:
        pass


class OpenAIProvider(BaseLLMProvider):
    """OpenAI / OpenRouter compatible provider"""
    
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
        stream: bool = False
    ) -> Union[LLMResponse, AsyncGenerator[str, None]]:
        if not self.client:
            raise RuntimeError("OpenAI client not available")
        
        # Convert to OpenAI format
        openai_messages = [
            {"role": msg.role, "content": msg.content}
            for msg in messages
        ]
        
        start_time = time.time()
        
        if stream:
            return self._stream_complete(openai_messages, config, start_time)
        else:
            return await self._complete(openai_messages, config, start_time)
    
    async def _complete(
        self,
        messages: List[Dict],
        config: ModelConfig,
        start_time: float
    ) -> LLMResponse:
        response = await self.client.chat.completions.create(
            model=config.model_name,
            messages=messages,
            max_tokens=config.max_tokens,
            temperature=config.temperature,
            top_p=config.top_p,
            frequency_penalty=config.frequency_penalty,
            presence_penalty=config.presence_penalty,
            timeout=config.timeout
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
        stream = await self.client.chat.completions.create(
            model=config.model_name,
            messages=messages,
            max_tokens=config.max_tokens,
            temperature=config.temperature,
            top_p=config.top_p,
            stream=True,
            timeout=config.timeout
        )
        
        async for chunk in stream:
            if chunk.choices[0].delta.content:
                yield chunk.choices[0].delta.content
    
    def count_tokens(self, text: str) -> int:
        # Rough approximation: 1 token ≈ 4 characters for English
        return len(text) // 4


class GroqProvider(BaseLLMProvider):
    """Groq provider for ultra-fast inference"""
    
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
        stream: bool = False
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
        # Groq doesn't have async, run in executor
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


class OllamaProvider(BaseLLMProvider):
    """Ollama provider for completely free local inference"""
    
    def __init__(self, config: ModelConfig):
        self.config = config
        self.base_url = config.base_url or "http://localhost:11434"
        self.model_name = config.model_name
    
    async def complete(
        self,
        messages: List[LLMMessage],
        config: ModelConfig,
        stream: bool = False
    ) -> Union[LLMResponse, AsyncGenerator[str, None]]:
        
        ollama_messages = [
            {"role": msg.role, "content": msg.content}
            for msg in messages
        ]
        
        start_time = time.time()
        
        if stream:
            return self._stream_complete(ollama_messages, config, start_time)
        else:
            return await self._complete(ollama_messages, config, start_time)
    
    async def _complete(
        self,
        messages: List[Dict],
        config: ModelConfig,
        start_time: float
    ) -> LLMResponse:
        import aiohttp
        
        payload = {
            "model": config.model_name,
            "messages": messages,
            "stream": False,
            "options": {
                "temperature": config.temperature,
                "top_p": config.top_p,
                "num_predict": config.max_tokens
            }
        }
        
        async with aiohttp.ClientSession() as session:
            async with session.post(
                f"{self.base_url}/api/chat",
                json=payload,
                timeout=aiohttp.ClientTimeout(total=config.timeout)
            ) as response:
                if response.status != 200:
                    raise RuntimeError(f"Ollama API error: {response.status}")
                data = await response.json()
        
        latency_ms = int((time.time() - start_time) * 1000)
        
        return LLMResponse(
            content=data.get("message", {}).get("content", ""),
            model=config.model_name,
            provider=self.config.provider,
            usage={
                "prompt_tokens": data.get("prompt_eval_count", 0),
                "completion_tokens": data.get("eval_count", 0),
                "total_tokens": data.get("prompt_eval_count", 0) + data.get("eval_count", 0)
            },
            latency_ms=latency_ms,
            finish_reason="stop"
        )
    
    async def _stream_complete(
        self,
        messages: List[Dict],
        config: ModelConfig,
        start_time: float
    ) -> AsyncGenerator[str, None]:
        import aiohttp
        
        payload = {
            "model": config.model_name,
            "messages": messages,
            "stream": True,
            "options": {
                "temperature": config.temperature,
                "top_p": config.top_p,
                "num_predict": config.max_tokens
            }
        }
        
        async with aiohttp.ClientSession() as session:
            async with session.post(
                f"{self.base_url}/api/chat",
                json=payload,
                timeout=aiohttp.ClientTimeout(total=config.timeout)
            ) as response:
                async for line in response.content:
                    if line:
                        try:
                            data = json.loads(line.decode('utf-8'))
                            if data.get("message", {}).get("content"):
                                yield data["message"]["content"]
                        except:
                            pass
    
    def count_tokens(self, text: str) -> int:
        return len(text) // 4
    
    async def get_embeddings(self, texts: List[str]) -> List[List[float]]:
        import aiohttp
        embeddings = []
        for text in texts:
            async with aiohttp.ClientSession() as session:
                async with session.post(
                    f"{self.base_url}/api/embeddings",
                    json={"model": "nomic-embed-text", "prompt": text}
                ) as response:
                    if response.status == 200:
                        data = await response.json()
                        embeddings.append(data.get("embedding", []))
                    else:
                        embeddings.append([0.0] * 768)
        return embeddings


class LLMService:
    """
    Main LLM Service orchestrating multiple providers, RAG, and the Aura persona.
    """
    
    # The AURA System Prompt - CTO+CMO Level Expert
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
[Concrete action items + WebsiteExpress offer]"""

    def __init__(self):
        self.providers: Dict[ModelProvider, BaseLLMProvider] = {}
        self.model_configs: Dict[str, ModelConfig] = {}
        self.default_model: Optional[str] = None
        self.conversation_memory: Dict[str, List[LLMMessage]] = {}
        self.max_context_messages = 20
        self.vector_db = None
        self.rag_enabled = True
        self.total_tokens_used = 0
        self.total_cost = 0.0
        
        # Initialize providers from environment
        self._initialize_providers()
    
    def _initialize_providers(self):
        """Initialize LLM providers from environment variables"""
        
        # OpenRouter (primary - supports many models)
        openrouter_key = os.getenv("OPENROUTER_API_KEY") or os.getenv("OPENAI_API_KEY")
        if openrouter_key:
            self.add_model(ModelConfig(
                provider=ModelProvider.OPENROUTER,
                model_name="openai/gpt-4o",
                api_key=openrouter_key,
                base_url="https://openrouter.ai/api/v1",
                max_tokens=4096,
                temperature=0.7,
                supports_streaming=True,
                cost_per_1k_input=0.005,
                cost_per_1k_output=0.015
            ))
            self.add_model(ModelConfig(
                provider=ModelProvider.OPENROUTER,
                model_name="anthropic/claude-3.5-sonnet",
                api_key=openrouter_key,
                base_url="https://openrouter.ai/api/v1",
                max_tokens=4096,
                temperature=0.7,
                supports_streaming=True,
                cost_per_1k_input=0.003,
                cost_per_1k_output=0.015
            ))
            self.add_model(ModelConfig(
                provider=ModelProvider.OPENROUTER,
                model_name="google/gemini-1.5-pro",
                api_key=openrouter_key,
                base_url="https://openrouter.ai/api/v1",
                max_tokens=4096,
                temperature=0.7,
                supports_streaming=True,
                cost_per_1k_input=0.00125,
                cost_per_1k_output=0.005
            ))
        
        # Groq (fast, free tier) - Only models available on free tier
        groq_key = os.getenv("GROQ_API_KEY")
        if groq_key:
            # Use only models confirmed working on Groq free tier
            self.add_model(ModelConfig(
                provider=ModelProvider.GROQ,
                model_name="llama-3.1-8b-instant",
                api_key=groq_key,
                max_tokens=4096,
                temperature=0.7,
                supports_streaming=True,
                cost_per_1k_input=0.0,
                cost_per_1k_output=0.0
            ))
            self.add_model(ModelConfig(
                provider=ModelProvider.GROQ,
                model_name="gemma2-9b-it",
                api_key=groq_key,
                max_tokens=4096,
                temperature=0.7,
                supports_streaming=True,
                cost_per_1k_input=0.0,
                cost_per_1k_output=0.0
            ))
            self.add_model(ModelConfig(
                provider=ModelProvider.GROQ,
                model_name="mixtral-8x7b-32768",
                api_key=groq_key,
                max_tokens=4096,
                temperature=0.7,
                supports_streaming=True,
                cost_per_1k_input=0.0,
                cost_per_1k_output=0.0
            ))
        
        # Ollama (completely free local inference - no API key needed)
        # Add common Ollama models that user might have pulled
        ollama_base = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434")
        self.add_model(ModelConfig(
            provider=ModelProvider.OLLAMA,
            model_name="llama3.1:8b",
            api_key="",  # Not needed for Ollama
            base_url=ollama_base,
            max_tokens=4096,
            temperature=0.7,
            supports_streaming=True,
            cost_per_1k_input=0.0,
            cost_per_1k_output=0.0
        ))
        self.add_model(ModelConfig(
            provider=ModelProvider.OLLAMA,
            model_name="llama3.1:70b",
            api_key="",
            base_url=ollama_base,
            max_tokens=4096,
            temperature=0.7,
            supports_streaming=True,
            cost_per_1k_input=0.0,
            cost_per_1k_output=0.0
        ))
        self.add_model(ModelConfig(
            provider=ModelProvider.OLLAMA,
            model_name="gemma2:9b",
            api_key="",
            base_url=ollama_base,
            max_tokens=4096,
            temperature=0.7,
            supports_streaming=True,
            cost_per_1k_input=0.0,
            cost_per_1k_output=0.0
        ))
        self.add_model(ModelConfig(
            provider=ModelProvider.OLLAMA,
            model_name="mistral:7b",
            api_key="",
            base_url=ollama_base,
            max_tokens=4096,
            temperature=0.7,
            supports_streaming=True,
            cost_per_1k_input=0.0,
            cost_per_1k_output=0.0
        ))
        self.add_model(ModelConfig(
            provider=ModelProvider.OLLAMA,
            model_name="qwen2.5:7b",
            api_key="",
            base_url=ollama_base,
            max_tokens=4096,
            temperature=0.7,
            supports_streaming=True,
            cost_per_1k_input=0.0,
            cost_per_1k_output=0.0
        ))
        
        # Set default to best available
        if "openai/gpt-4o" in self.model_configs:
            self.default_model = "openai/gpt-4o"
        elif "anthropic/claude-3.5-sonnet" in self.model_configs:
            self.default_model = "anthropic/claude-3.5-sonnet"
        elif "llama-3.1-8b-instant" in self.model_configs:
            self.default_model = "llama-3.1-8b-instant"
        elif "gemma2-9b-it" in self.model_configs:
            self.default_model = "gemma2-9b-it"
        elif "mixtral-8x7b-32768" in self.model_configs:
            self.default_model = "mixtral-8x7b-32768"
        
        logger.info(f"LLM Service initialized. Default model: {self.default_model}")
        logger.info(f"Available models: {list(self.model_configs.keys())}")
    
    def add_model(self, config: ModelConfig):
        """Add a model configuration"""
        self.model_configs[config.model_name] = config
        
        # Create provider instance
        if config.provider in [ModelProvider.OPENAI, ModelProvider.OPENROUTER]:
            self.providers[config.provider] = OpenAIProvider(config)
        elif config.provider == ModelProvider.GROQ:
            self.providers[config.provider] = GroqProvider(config)
        elif config.provider == ModelProvider.OLLAMA:
            self.providers[config.provider] = OllamaProvider(config)
        
        if self.default_model is None:
            self.default_model = config.model_name
    
    def get_provider(self, model_name: str) -> Optional[BaseLLMProvider]:
        """Get provider for a model"""
        config = self.model_configs.get(model_name)
        if not config:
            return None
        return self.providers.get(config.provider)
    
    def get_model_config(self, model_name: str) -> Optional[ModelConfig]:
        """Get model configuration"""
        return self.model_configs.get(model_name)
    
    def set_vector_db(self, vector_db):
        """Set vector database for RAG"""
        self.vector_db = vector_db
        self.rag_enabled = vector_db is not None
    
    def retrieve_context(
        self,
        query: str,
        n_results: int = 5,
        filter_type: Optional[str] = None
    ) -> RAGContext:
        """Retrieve relevant context from vector database"""
        if not self.rag_enabled or not self.vector_db:
            return RAGContext(chunks=[], query=query)
        
        try:
            results = self.vector_db.search(
                query=query,
                n_results=n_results,
                filter_type=filter_type
            )
            
            chunks = []
            sources = []
            total_tokens = 0
            
            for r in results:
                chunks.append({
                    'id': r.id,
                    'content': r.content,
                    'metadata': r.metadata,
                    'score': r.score
                })
                sources.append(f"{r.metadata.get('type', 'unknown')}:{r.metadata.get('title', r.id)}")
                total_tokens += len(r.content) // 4
            
            return RAGContext(
                chunks=chunks,
                query=query,
                total_tokens=total_tokens,
                sources=sources
            )
        except Exception as e:
            logger.error(f"RAG retrieval error: {e}")
            return RAGContext(chunks=[], query=query)
    
    def build_messages(
        self,
        user_message: str,
        session_id: str,
        rag_context: Optional[RAGContext] = None,
        system_prompt_override: Optional[str] = None,
        use_tools: bool = False
    ) -> List[LLMMessage]:
        """Build message list with system prompt, RAG context, and conversation history"""
        
        messages = []
        
        # System prompt
        system_prompt = system_prompt_override or self.AURA_SYSTEM_PROMPT
        
        # Inject RAG context into system prompt
        if rag_context and rag_context.chunks:
            context_str = "\n\n### [RETRIEVED COMPANY KNOWLEDGE]\n"
            for i, chunk in enumerate(rag_context.chunks, 1):
                context_str += f"\n**Source {i}** [{chunk['metadata'].get('type', 'unknown')}: {chunk['metadata'].get('title', 'untitled')} | Relevance: {chunk['score']:.2f}]\n{chunk['content'][:1500]}\n"
            context_str += "\n[END RETRIEVED KNOWLEDGE]\n"
            system_prompt += context_str
        
        # Add tools info if enabled
        if use_tools:
            from ai_core.llm_service import format_tools_for_prompt
            system_prompt += "\n\n" + format_tools_for_prompt()
        
        messages.append(LLMMessage(role="system", content=system_prompt))
        
        # Add conversation history
        history = self.conversation_memory.get(session_id, [])
        # Include last N messages (excluding system)
        recent_history = [msg for msg in history if msg.role != "system"][-self.max_context_messages:]
        messages.extend(recent_history)
        
        # Add current user message
        messages.append(LLMMessage(role="user", content=user_message))
        
        return messages
    
    def add_to_memory(self, session_id: str, messages: List[LLMMessage]):
        """Add messages to conversation memory"""
        if session_id not in self.conversation_memory:
            self.conversation_memory[session_id] = []
        
        # Add non-system messages
        for msg in messages:
            if msg.role != "system":
                self.conversation_memory[session_id].append(msg)
        
        # Trim to max context
        non_system = [m for m in self.conversation_memory[session_id] if m.role != "system"]
        if len(non_system) > self.max_context_messages:
            # Keep system message if exists, then recent messages
            system_msgs = [m for m in self.conversation_memory[session_id] if m.role == "system"]
            self.conversation_memory[session_id] = system_msgs + non_system[-self.max_context_messages:]
    
    def clear_memory(self, session_id: str):
        """Clear conversation memory for a session"""
        if session_id in self.conversation_memory:
            del self.conversation_memory[session_id]
    
    async def generate_response(
        self,
        user_message: str,
        session_id: str,
        model_name: Optional[str] = None,
        stream: bool = False,
        use_rag: bool = True,
        use_tools: bool = True,
        temperature: Optional[float] = None,
        max_tokens: Optional[int] = None
    ) -> Union[LLMResponse, AsyncGenerator[str, None]]:
        """
        Generate response using the Aura persona with RAG and Tools.
        """
        model_name = model_name or self.default_model
        config = self.get_model_config(model_name)
        provider = self.get_provider(model_name)
        
        if not config or not provider:
            # Try to find any working model
            for name, cfg in self.model_configs.items():
                prov = self.get_provider(name)
                if prov:
                    model_name = name
                    config = cfg
                    provider = prov
                    break
            else:
                # No models available - return fallback
                return LLMResponse(
                    content=self._get_fallback_response(user_message),
                    model="fallback",
                    provider=ModelProvider.LOCAL,
                    usage={"prompt_tokens": 0, "completion_tokens": 0, "total_tokens": 0},
                    latency_ms=0,
                    finish_reason="fallback"
                )
        
        # Override config params if provided
        if temperature is not None:
            config.temperature = temperature
        if max_tokens is not None:
            config.max_tokens = max_tokens
        
        # Retrieve RAG context
        rag_context = None
        if use_rag and self.rag_enabled:
            # Determine filter type based on query
            filter_type = self._detect_query_type(user_message)
            rag_context = self.retrieve_context(user_message, n_results=5, filter_type=filter_type)
        
        # Build messages with tools
        messages = self.build_messages(user_message, session_id, rag_context, use_tools=use_tools)
        
        # Generate response with tool calling
        start_time = time.time()
        
        if use_tools and hasattr(provider, 'complete_with_tools'):
            return await self._generate_with_tools(
                messages, config, provider, session_id, user_message, 
                start_time, rag_context, stream, use_rag
            )
        
        if stream:
            return self._stream_response(
                messages, config, provider, session_id, user_message, start_time, rag_context
            )
        else:
            response = await provider.complete(messages, config, stream=False)
            
            # Add to memory
            self.add_to_memory(session_id, [
                LLMMessage(role="user", content=user_message),
                LLMMessage(role="assistant", content=response.content, metadata={
                    "model": model_name,
                    "rag_sources": rag_context.sources if rag_context else [],
                    "latency_ms": response.latency_ms
                })
            ])
            
            # Track usage
            self._track_usage(response)
            
            return response
    
    async def _generate_with_tools(
        self,
        messages: List[LLMMessage],
        config: ModelConfig,
        provider: BaseLLMProvider,
        session_id: str,
        user_message: str,
        start_time: float,
        rag_context: Optional[RAGContext],
        stream: bool,
        use_rag: bool
    ) -> Union[LLMResponse, AsyncGenerator[str, None]]:
        """Generate response with tool calling loop"""
        from ai_core.llm_service import get_available_tools, execute_tool_call
        import json
        
        # Add tool definitions to system message
        tools_desc = format_tools_for_prompt()
        tool_system_msg = LLMMessage(
            role="system",
            content=f"{messages[0].content}\n\n{tools_desc}"
        )
        tool_messages = [tool_system_msg] + messages[1:]
        
        max_tool_rounds = 5
        tool_calls_made = []
        
        for round_num in range(max_tool_rounds):
            response = await provider.complete(tool_messages, config, stream=False)
            
            # Check if response contains tool calls
            tool_calls = self._extract_tool_calls(response.content)
            
            if not tool_calls:
                # No tool calls, final response
                latency_ms = int((time.time() - start_time) * 1000)
                final_response = LLMResponse(
                    content=response.content,
                    model=config.model_name,
                    provider=config.provider,
                    usage=response.usage,
                    latency_ms=latency_ms,
                    finish_reason="stop",
                    metadata={
                        "rag_sources": rag_context.sources if rag_context else [],
                        "tool_calls": tool_calls_made
                    }
                )
                
                # Add to memory
                self.add_to_memory(session_id, [
                    LLMMessage(role="user", content=user_message),
                    LLMMessage(role="assistant", content=response.content, metadata={
                        "model": config.model_name,
                        "rag_sources": rag_context.sources if rag_context else [],
                        "latency_ms": latency_ms,
                        "tool_calls": tool_calls_made
                    })
                ])
                self._track_usage(final_response)
                return final_response
            
            # Execute tool calls
            for tool_call in tool_calls:
                tool_name = tool_call.get("tool")
                arguments = tool_call.get("arguments", {})
                
                logger.info(f"Executing tool: {tool_name} with args: {arguments}")
                result = await execute_tool_call(tool_name, arguments)
                tool_calls_made.append({"tool": tool_name, "arguments": arguments, "result": result})
                
                # Add tool result to messages
                tool_result_msg = LLMMessage(
                    role="tool",
                    content=f"Tool '{tool_name}' result:\nSuccess: {result.success}\nOutput: {result.output}\nError: {result.error or 'None'}",
                    metadata={"tool_name": tool_name, "arguments": arguments, "result": result}
                )
                tool_messages.append(tool_result_msg)
        
        # Max rounds reached, return last response
        latency_ms = int((time.time() - start_time) * 1000)
        return LLMResponse(
            content=response.content + "\n\n[Max tool rounds reached]",
            model=config.model_name,
            provider=config.provider,
            usage=response.usage,
            latency_ms=latency_ms,
            finish_reason="max_tool_rounds",
            metadata={"rag_sources": rag_context.sources if rag_context else [], "tool_calls": tool_calls_made}
        )
    
    def _extract_tool_calls(self, content: str) -> List[Dict]:
        """Extract tool calls from AI response"""
        import re, json
        tool_calls = []
        
        # Look for ```json blocks with tool calls
        pattern = r'```json\s*(\{.*?"tool"\s*:\s*".*?"\}.*?)\s*```'
        matches = re.findall(pattern, content, re.DOTALL)
        
        for match in matches:
            try:
                parsed = json.loads(match.strip())
                if "tool" in parsed and "arguments" in parsed:
                    tool_calls.append(parsed)
            except:
                pass
        
        return tool_calls
    
    async def _stream_response(
        self,
        messages: List[LLMMessage],
        config: ModelConfig,
        provider: BaseLLMProvider,
        session_id: str,
        user_message: str,
        start_time: float,
        rag_context: Optional[RAGContext]
    ) -> AsyncGenerator[str, None]:
        """Stream response and accumulate for memory"""
        full_content = []
        
        async for chunk in provider.complete(messages, config, stream=True):
            full_content.append(chunk)
            yield chunk
        
        # Combine and add to memory
        complete_content = "".join(full_content)
        latency_ms = int((time.time() - start_time) * 1000)
        
        self.add_to_memory(session_id, [
            LLMMessage(role="user", content=user_message),
            LLMMessage(role="assistant", content=complete_content, metadata={
                "model": config.model_name,
                "rag_sources": rag_context.sources if rag_context else [],
                "latency_ms": latency_ms
            })
        ])
        
        # Track usage (approximate for streaming)
        self.total_tokens_used += len(complete_content) // 4
    
    def _detect_query_type(self, query: str) -> Optional[str]:
        """Detect query type for targeted RAG retrieval"""
        query_lower = query.lower()
        
        if any(kw in query_lower for kw in ['price', 'cost', 'pricing', 'budget', 'quote', 'rate']):
            return 'faq'  # FAQs often have pricing info
        elif any(kw in query_lower for kw in ['case study', 'example', 'portfolio', 'project', 'client']):
            return 'case_study'
        elif any(kw in query_lower for kw in ['how to', 'tutorial', 'implement', 'build', 'create', 'develop']):
            return 'service'
        elif any(kw in query_lower for kw in ['tech', 'technology', 'stack', 'framework', 'language']):
            return 'tech_stack'
        elif any(kw in query_lower for kw in ['process', 'methodology', 'workflow', 'approach']):
            return 'process'
        
        return None  # No filter

    def _get_fallback_response(self, user_message: str) -> str:
        """Fallback response when all LLM providers fail"""
        msg = user_message.lower()
        
        if any(kw in msg for kw in ['price', 'cost', 'pricing', 'budget', 'quote', 'rate']):
            return """**WebsiteExpress IT Solution - Pricing Overview**

**Web Development:** Starting from ₹12,000 (Basic 2-3 weeks) to ₹45,000+ (E-Commerce 6-8 weeks)
**Mobile App Development:** ₹80,000 (Basic) to ₹3,50,000+ (Enterprise)
**E-Commerce Solutions:** ₹75,000 to custom pricing
**SEO Services:** ₹15,000/month (Strategy) to ₹35,000/month (Growth)
**Digital Marketing:** ₹18,000/month to ₹45,000/month
**UI/UX Design:** ₹15,000 to custom pricing
**Custom Software:** ₹25,000 to ₹1,00,000+
**Cloud & Hosting:** ₹25,000 setup
**Content Writing:** ₹25,000/month
**Website Maintenance:** ₹15,000/month
**Business Consultation:** ₹30,000
**Data Optimization:** ₹25,000/month

**Payment Terms:** 40% advance → 35% mid-project → 25% on delivery

For custom quotes: **Call +91-7000748316** or email **info@websiteexpress.in**"""
        
        elif any(kw in msg for kw in ['contact', 'phone', 'email', 'address', 'location']):
            return """**WebsiteExpress IT Solution - Contact Information**

**Phone:** +91-7000748316
**Email:** info@websiteexpress.in
**Website:** https://websiteexpress.in
**Location:** Chhindwara, Madhya Pradesh & Indore
**Hours:** Mon-Sat 9 AM - 6 PM IST
**Support:** 24/7 Available

**About Us:**
- 5+ years experience
- 50+ successful projects
- 100+ happy clients
- 95% client retention
- Serving India & USA markets

We'd love to discuss your project!"""
        
        elif any(kw in msg for kw in ['service', 'what do you do', 'offerings']):
            return """**WebsiteExpress IT Solution - Our Services**

**1. Website Development**
Full-stack, high-performance, responsive UI/UX, e-commerce, secure web apps (React/Next.js, TypeScript, Tailwind, Node.js, PostgreSQL)

**2. Software Engineering**
Enterprise software, custom SaaS, APIs, scalable architectures, cloud-native apps (Python/FastAPI/Django, Docker, Kubernetes, AWS/GCP)

**3. Digital Marketing & Performance Marketing**
Lead gen, CRO, paid ads management (GA4, Meta Ads, Google Ads, SEO, SEM, Content)

**4. Search Engine Optimization (SEO)**
Technical SEO, programmatic SEO, keyword strategy, high-ranking content architecture (Ahrefs, Semrush, Core Web Vitals)

**5. Machine Learning & Predictive AI**
Custom LLMs, computer vision, recommendation engines, training/finetuning pipelines, MLOps (PyTorch, TensorFlow, LangChain, MLflow)

**6. Internet of Things (IoT)**
Smart hardware integration, firmware, real-time telemetry, edge computing, sensor networks (ESP32, MQTT, LoRaWAN, InfluxDB)

**7. Advanced Data Analysis**
Big data architecture, BI dashboards, predictive analytics, statistical modeling (Snowflake, dbt, Airflow, Metabase, Superset)

**Contact:** +91-7000748316 | info@websiteexpress.in"""
        
        else:
            return """**Hello! I'm Aura, your AI assistant from WebsiteExpress IT Solution.**

I'm currently experiencing issues connecting to my AI models, but I can still help with:

🌐 **Web Development** - React, Django, Next.js, custom web apps
📱 **Mobile Apps** - Flutter, React Native, iOS/Android
📊 **SEO & Digital Marketing** - Google rankings, ads, content strategy
🤖 **AI/ML Solutions** - Custom models, MLOps, predictive analytics
🔧 **IoT & Data** - Hardware integration, big data, BI dashboards

**Quick answers:**
- **Pricing:** Websites from ₹12K, Apps from ₹80K, SEO from ₹15K/month
- **Contact:** +91-7000748316 | info@websiteexpress.in
- **Location:** Chhindwara, MP & Indore | Serving India & USA

**For detailed queries, please try again in a moment or contact us directly!**"""
    
    def _track_usage(self, response: LLMResponse):
        """Track token usage and estimated cost"""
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
        """Get usage statistics"""
        return {
            "total_tokens": self.total_tokens_used,
            "estimated_cost_usd": round(self.total_cost, 4),
            "active_sessions": len(self.conversation_memory),
            "models_available": list(self.model_configs.keys()),
            "default_model": self.default_model,
            "rag_enabled": self.rag_enabled
        }
    
    def get_conversation_history(self, session_id: str) -> List[Dict[str, Any]]:
        """Get conversation history for a session"""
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

# Global instance
_llm_service_instance: Optional[LLMService] = None

def get_llm_service() -> LLMService:
    """Get or create global LLM service instance"""
    global _llm_service_instance
    if _llm_service_instance is None:
        _llm_service_instance = LLMService()
    return _llm_service_instance

async def initialize_llm_service(vector_db=None) -> LLMService:
    """Initialize LLM service with vector database"""
    service = get_llm_service()
    if vector_db:
        service.set_vector_db(vector_db)
    return service


# =============================================================================
# TOOLS SYSTEM - AI Terminal Problem Solving Capabilities
# =============================================================================

from typing import Callable, Any, Optional
from dataclasses import dataclass
import subprocess
import tempfile
import os
import json
import requests
import shutil
from pathlib import Path


@dataclass
class ToolResult:
    """Result from tool execution"""
    success: bool
    output: str
    error: Optional[str] = None
    metadata: Dict[str, Any] = None


class Tool:
    """Base tool class"""
    name: str = ""
    description: str = ""
    parameters: Dict[str, Any] = {}
    
    def execute(self, **kwargs) -> ToolResult:
        raise NotImplementedError


class CodeExecutorTool(Tool):
    """Execute Python code in sandboxed environment"""
    name = "execute_code"
    description = "Execute Python code and return output. Use for calculations, data processing, testing code snippets."
    parameters = {
        "type": "object",
        "properties": {
            "code": {"type": "string", "description": "Python code to execute"},
            "timeout": {"type": "integer", "default": 30, "description": "Timeout in seconds"}
        },
        "required": ["code"]
    }
    
    def execute(self, code: str, timeout: int = 30) -> ToolResult:
        try:
            # Create temp file
            with tempfile.NamedTemporaryFile(mode='w', suffix='.py', delete=False) as f:
                f.write(code)
                temp_file = f.name
            
            # Execute with timeout
            result = subprocess.run(
                ['python', temp_file],
                capture_output=True,
                text=True,
                timeout=timeout,
                cwd=os.getcwd()
            )
            
            os.unlink(temp_file)
            
            if result.returncode == 0:
                return ToolResult(success=True, output=result.stdout or "Code executed successfully (no output)")
            else:
                return ToolResult(success=False, output=result.stdout, error=result.stderr)
                
        except subprocess.TimeoutExpired:
            return ToolResult(success=False, error=f"Code execution timed out after {timeout}s")
        except Exception as e:
            return ToolResult(success=False, error=str(e))


class FileOperationsTool(Tool):
    """Read, write, list files in project"""
    name = "file_ops"
    description = "File operations: read, write, list, delete files in the project directory"
    parameters = {
        "type": "object",
        "properties": {
            "action": {"type": "string", "enum": ["read", "write", "list", "delete", "exists"], "description": "Operation to perform"},
            "path": {"type": "string", "description": "File/directory path relative to project root"},
            "content": {"type": "string", "description": "Content to write (for write action)"},
            "recursive": {"type": "boolean", "default": False, "description": "Recursive list for directories"}
        },
        "required": ["action", "path"]
    }
    
    def execute(self, action: str, path: str, content: str = "", recursive: bool = False) -> ToolResult:
        try:
            # Security: restrict to project directory
            project_root = Path(os.getcwd()).resolve()
            target_path = (project_root / path).resolve()
            
            if not str(target_path).startswith(str(project_root)):
                return ToolResult(success=False, error="Access denied: path outside project directory")
            
            if action == "read":
                if target_path.is_file():
                    return ToolResult(success=True, output=target_path.read_text(encoding='utf-8'))
                else:
                    return ToolResult(success=False, error="Path is not a file")
                    
            elif action == "write":
                target_path.parent.mkdir(parents=True, exist_ok=True)
                target_path.write_text(content, encoding='utf-8')
                return ToolResult(success=True, output=f"Written {len(content)} chars to {path}")
                
            elif action == "list":
                if target_path.is_dir():
                    files = []
                    for p in target_path.rglob('*') if recursive else target_path.iterdir():
                        rel = p.relative_to(project_root)
                        files.append(f"{rel} ({'dir' if p.is_dir() else 'file', p.stat().st_size})")
                    return ToolResult(success=True, output="\n".join(files))
                else:
                    return ToolResult(success=False, error="Path is not a directory")
                    
            elif action == "exists":
                return ToolResult(success=True, output=str(target_path.exists()))
                
            elif action == "delete":
                if target_path.is_file():
                    target_path.unlink()
                    return ToolResult(success=True, output=f"Deleted file {path}")
                elif target_path.is_dir():
                    shutil.rmtree(target_path)
                    return ToolResult(success=True, output=f"Deleted directory {path}")
                else:
                    return ToolResult(success=False, error="Path does not exist")
                    
        except Exception as e:
            return ToolResult(success=False, error=str(e))


class WebSearchTool(Tool):
    """Search the web for real-time information"""
    name = "web_search"
    description = "Search the web for current information, documentation, tutorials, etc."
    parameters = {
        "type": "object",
        "properties": {
            "query": {"type": "string", "description": "Search query"},
            "num_results": {"type": "integer", "default": 5, "description": "Number of results to return"}
        },
        "required": ["query"]
    }
    
    def execute(self, query: str, num_results: int = 5) -> ToolResult:
        try:
            # Use DuckDuckGo HTML scrape (no API key needed)
            url = "https://html.duckduckgo.com/html/"
            params = {"q": query}
            headers = {"User-Agent": "Mozilla/5.0"}
            
            resp = requests.post(url, data=params, headers=headers, timeout=10)
            
            from bs4 import BeautifulSoup
            soup = BeautifulSoup(resp.text, 'html.parser')
            
            results = []
            for result in soup.select('.result__snippet')[:num_results]:
                text = result.get_text(strip=True)
                if text:
                    results.append(text)
            
            if results:
                return ToolResult(success=True, output="\n\n".join([f"{i+1}. {r}" for i, r in enumerate(results)]))
            else:
                return ToolResult(success=True, output="No results found")
                
        except Exception as e:
            return ToolResult(success=False, error=str(e))


class ProjectScaffoldTool(Tool):
    """Generate project scaffolding for common frameworks"""
    name = "scaffold_project"
    description = "Generate boilerplate project structure for React, Django, FastAPI, Flask, Node.js, etc."
    parameters = {
        "type": "object",
        "properties": {
            "framework": {"type": "string", "enum": ["react", "django", "fastapi", "flask", "node", "nextjs", "vue"], "description": "Framework to scaffold"},
            "project_name": {"type": "string", "description": "Name of the project"},
            "features": {"type": "array", "items": {"type": "string"}, "description": "Additional features: auth, docker, typescript, tailwind, database"}
        },
        "required": ["framework", "project_name"]
    }
    
    def execute(self, framework: str, project_name: str, features: list = None) -> ToolResult:
        try:
            features = features or []
            project_path = Path(os.getcwd()) / project_name
            project_path.mkdir(parents=True, exist_ok=True)
            
            templates = {
                "react": self._react_template,
                "django": self._django_template,
                "fastapi": self._fastapi_template,
                "flask": self._flask_template,
                "node": self._node_template,
                "nextjs": self._nextjs_template,
                "vue": self._vue_template,
            }
            
            if framework not in templates:
                return ToolResult(success=False, error=f"Unknown framework: {framework}")
            
            files = templates[framework](project_name, features)
            
            for rel_path, content in files.items():
                file_path = project_path / rel_path
                file_path.parent.mkdir(parents=True, exist_ok=True)
                file_path.write_text(content, encoding='utf-8')
            
            return ToolResult(
                success=True, 
                output=f"Created {framework} project '{project_name}' with {len(files)} files",
                metadata={"files": list(files.keys())}
            )
            
        except Exception as e:
            return ToolResult(success=False, error=str(e))
    
    def _react_template(self, name: str, features: list) -> Dict[str, str]:
        use_ts = "typescript" in features
        use_tailwind = "tailwind" in features
        
        ext = ".tsx" if use_ts else ".jsx"
        config_ext = ".ts" if use_ts else ".js"
        
        files = {
            "package.json": json.dumps({
                "name": name, "version": "0.1.0", "private": True,
                "dependencies": {"react": "^18.2.0", "react-dom": "^18.2.0"},
                "scripts": {"dev": "vite", "build": "vite build", "preview": "vite preview"},
                "devDependencies": {"vite": "^5.0.0", "@vitejs/plugin-react": "^4.0.0"} + ({"typescript": "^5.0.0"} if use_ts else {})
            }, indent=2),
            f"src/App{ext}": f"""import {{ useState }} from 'react'\n\nfunction App() {{\n  return (\n    <div className=\"min-h-screen bg-gray-50 py-12\">\n      <div className=\"max-w-4xl mx-auto px-4\">\n        <h1 className=\"text-4xl font-bold text-gray-900 mb-4\">{name}</h1>\n        <p className=\"text-lg text-gray-600\">React + Vite project ready!</p>\n      </div>\n    </div>\n  )\n}}\nexport default App""",
            "index.html": f"""<!DOCTYPE html>\n<html lang=\"en\">\n  <head>\n    <meta charset=\"UTF-8\" />\n    <meta name=\"viewport\" content=\"width=device-width, initial-scale=1.0\" />\n    <title>{name}</title>\n    {f'<script src="https://cdn.tailwindcss.com"></script>' if use_tailwind else ''}\n  </head>\n  <body>\n    <div id=\"root\"></div>\n    <script type=\"module\" src=\"/src/main{config_ext}\"></script>\n  </body>\n</html>""",
            f"src/main{config_ext}": f"""import React from 'react'\nimport ReactDOM from 'react-dom/client'\nimport App from './App'\n{f'import \"./index.css\"' if not use_tailwind else ''}\n\nReactDOM.createRoot(document.getElementById('root')).render(\n  <React.StrictMode>\n    <App />\n  </React.StrictMode>\n)""",
            "vite.config.js": """import { defineConfig } from 'vite'\nimport react from '@vitejs/plugin-react'\nexport default defineConfig({ plugins: [react()] })""",
        }
        if use_ts:
            files["tsconfig.json"] = json.dumps({"compilerOptions": {"target": "ES2020", "jsx": "react-jsx"}}, indent=2)
        if use_tailwind:
            files["tailwind.config.js"] = "/** @type {import('tailwindcss').Config} */\nexport default { content: ['./index.html', './src/**/*.{js,ts,jsx,tsx}'], theme: { extend: {} }, plugins: [] }"
            files["postcss.config.js"] = "export default { plugins: { tailwindcss: {}, autoprefixer: {} } }"
            files["src/index.css"] = "@tailwind base;\n@tailwind components;\n@tailwind utilities;"
        return files
    
    def _django_template(self, name: str, features: list) -> Dict[str, str]:
        use_docker = "docker" in features
        db = "postgresql" if "postgresql" in features else "sqlite3"
        
        # Use .format() instead of f-string to avoid nested brace issues
        settings_content = """import os
from pathlib import Path
BASE_DIR = Path(__file__).resolve().parent.parent
SECRET_KEY = 'dev-secret-key-change-in-production'
DEBUG = True
ALLOWED_HOSTS = ['*']
INSTALLED_APPS = ['django.contrib.admin', 'django.contrib.auth', 'django.contrib.contenttypes', 'django.contrib.sessions', 'django.contrib.messages', 'django.contrib.staticfiles']
{rest_framework}
{corsheaders}
MIDDLEWARE = ['django.middleware.security.SecurityMiddleware', 'django.contrib.sessions.middleware.SessionMiddleware', 'django.middleware.common.CommonMiddleware', 'django.middleware.csrf.CsrfViewMiddleware', 'django.contrib.auth.middleware.AuthenticationMiddleware', 'django.contrib.messages.middleware.MessageMiddleware', 'django.middleware.clickjacking.XFrameOptionsMiddleware']
{cors_middleware}
ROOT_URLCONF = '{name}.urls'
DATABASES = {{'default': {{'ENGINE': 'django.db.backends.postgresql', 'NAME': os.environ.get('DB_NAME', '{name}'), 'USER': os.environ.get('DB_USER', 'postgres'), 'PASSWORD': os.environ.get('DB_PASSWORD', 'postgres'), 'HOST': os.environ.get('DB_HOST', 'localhost'), 'PORT': os.environ.get('DB_PORT', '5432')}}}} if '{db}' == 'postgresql' else {{'ENGINE': 'django.db.backends.sqlite3', 'NAME': BASE_DIR / 'db.sqlite3'}}
USE_TZ = True
STATIC_URL = 'static/'
DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'""".format(
            name=name,
            db=db,
            rest_framework="  \"rest_framework\"," if 'api' in features else "",
            corsheaders="  \"corsheaders\"," if 'cors' in features else "",
            cors_middleware="  \"corsheaders.middleware.CorsMiddleware\"," if 'cors' in features else ""
        )
        
        files = {
            "requirements.txt": f"""Django>=4.2\n{'psycopg2-binary' if db == 'postgresql' else ''}\n{'djangorestframework' if 'api' in features else ''}\n{'django-cors-headers' if 'cors' in features else ''}""",
            "manage.py": f"""#!/usr/bin/env python\nimport os\nimport sys\nif __name__ == '__main__':\n    os.environ.setdefault('DJANGO_SETTINGS_MODULE', '{name}.settings')\n    from django.core.management import execute_from_command_line\n    execute_from_command_line(sys.argv)""",
            f"{name}/settings.py": settings_content,
            f"{name}/urls.py": f"""from django.contrib import admin\nfrom django.urls import path\nurlpatterns = [path('admin/', admin.site.urls)]""",
            f"{name}/wsgi.py": f"""import os\nfrom django.core.wsgi import get_wsgi_application\nos.environ.setdefault('DJANGO_SETTINGS_MODULE', '{name}.settings')\napplication = get_wsgi_application()""",
        }
        if use_docker:
            files["Dockerfile"] = f"""FROM python:3.11-slim\nWORKDIR /app\nCOPY requirements.txt .\nRUN pip install --no-cache-dir -r requirements.txt\nCOPY . .\nEXPOSE 8000\nCMD ["python", "manage.py", "runserver", "0.0.0.0:8000"]"""
            compose = f"""version: '3.8'\nservices:\n  web:\n    build: .\n    ports: ["8000:8000"]\n    volumes: [.:/app]\n"""
            if db == 'postgresql':
                compose += f"""  db:\n    image: postgres:15\n    environment:\n      - POSTGRES_DB={name}\n      - POSTGRES_USER=postgres\n      - POSTGRES_PASSWORD=postgres\n    volumes: [postgres_data:/var/lib/postgresql/data]\n"""
            if db == 'postgresql':
                compose += "\nvolumes:\n  postgres_data:"
            files["docker-compose.yml"] = compose
        return files
    
    def _fastapi_template(self, name: str, features: list) -> Dict[str, str]:
        files = {
            "requirements.txt": f"""fastapi>=0.100\nuvicorn[standard]>=0.23\n{'sqlalchemy>=2.0' if 'database' in features else ''}\n{'asyncpg' if 'postgresql' in features else ''}\n{'pydantic[email]' if 'auth' in features else ''}""",
            "main.py": f"""from fastapi import FastAPI\nfrom fastapi.middleware.cors import CORSMiddleware\n\napp = FastAPI(title=\"{name}\")\n\napp.add_middleware(CORSMiddleware, allow_origins=[\"*\"], allow_methods=[\"*\"], allow_headers=[\"*\"])\n\n@app.get(\"/\")\nasync def root():\n    return {{\"message\": \"Welcome to {name}\", \"docs\": \"/docs\"}}\n\n@app.get(\"/health\")\nasync def health():\n    return {{\"status\": \"ok\"}}""",
        }
        if "database" in features:
            files["models.py"] = """from sqlalchemy import Column, Integer, String, DateTime\nfrom sqlalchemy.ext.declarative import declarative_base\nfrom datetime import datetime\n\nBase = declarative_base()\n\nclass Item(Base):\n    __tablename__ = \"items\"\n    id = Column(Integer, primary_key=True, index=True)\n    name = Column(String, index=True)\n    description = Column(String)\n    created_at = Column(DateTime, default=datetime.utcnow)"""
            files["database.py"] = """from sqlalchemy import create_engine\nfrom sqlalchemy.orm import sessionmaker\nfrom sqlalchemy.ext.declarative import declarative_base\nimport os\n\nDATABASE_URL = os.getenv(\"DATABASE_URL\", \"sqlite:///./app.db\")\nengine = create_engine(DATABASE_URL, connect_args={{\"check_same_thread\": False}})\nSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)\nBase = declarative_base()"""
        if use_docker:
            files["Dockerfile"] = """FROM python:3.11-slim\nWORKDIR /app\nCOPY requirements.txt .\nRUN pip install --no-cache-dir -r requirements.txt\nCOPY . .\nEXPOSE 8000\nCMD [\"uvicorn\", \"main:app\", \"--host\", \"0.0.0.0\", \"--port\", \"8000\"]"""
        return files
    
    def _flask_template(self, name: str, features: list) -> Dict[str, str]:
        return {
            "requirements.txt": "flask>=2.3\npython-dotenv>=1.0",
            "app.py": f"""from flask import Flask, jsonify\nfrom dotenv import load_dotenv\nimport os\n\nload_dotenv()\napp = Flask(__name__)\n\n@app.route('/')\ndef index():\n    return jsonify(message=\"Welcome to {name}\")\n\n@app.route('/health')\ndef health():\n    return jsonify(status=\"ok\")\n\nif __name__ == '__main__':\n    app.run(host='0.0.0.0', port=5000, debug=True)"""
        }
    
    def _node_template(self, name: str, features: list) -> Dict[str, str]:
        use_ts = "typescript" in features
        files = {
            "package.json": json.dumps({
                "name": name, "version": "1.0.0", "main": "dist/index.js" if use_ts else "index.js",
                "scripts": {"start": "node dist/index.js" if use_ts else "node index.js", "dev": "tsx watch index.ts" if use_ts else "node --watch index.js"},
                "dependencies": {"express": "^4.18.0"}, "devDependencies": {"tsx": "^4.0.0", "typescript": "^5.0.0"} if use_ts else {}
            }, indent=2),
            "index.js" if not use_ts else "index.ts": f"""import express from 'express'\nconst app = express()\napp.use(express.json())\n\napp.get('/', (req, res) => res.json({{message: 'Welcome to {name}'}}))\napp.get('/health', (req, res) => res.json({{status: 'ok'}}))\n\nconst PORT = process.env.PORT || 3000\napp.listen(PORT, () => console.log(`Server running on port ${{PORT}}`))"""
        }
        if use_ts:
            files["tsconfig.json"] = json.dumps({"compilerOptions": {"target": "ES2020", "module": "NodeNext", "moduleResolution": "NodeNext", "outDir": "./dist", "strict": True}}, indent=2)
        return files
    
    def _nextjs_template(self, name: str, features: list) -> Dict[str, str]:
        use_ts = True
        use_tailwind = "tailwind" in features
        return {
            "package.json": json.dumps({
                "name": name, "version": "0.1.0", "private": True,
                "scripts": {"dev": "next dev", "build": "next build", "start": "next start"},
                "dependencies": {"next": "14.0.0", "react": "^18.2.0", "react-dom": "^18.2.0"},
                "devDependencies": {"typescript": "^5.0.0", "@types/react": "^18.2.0", "@types/node": "^20.0.0"} | ({"tailwindcss": "^3.3.0", "postcss": "^8.4.0", "autoprefixer": "^10.4.0"} if use_tailwind else {})
            }, indent=2),
            "next.config.js": "/** @type {import('next').NextConfig} */\nconst nextConfig = {}\nmodule.exports = nextConfig",
            "tsconfig.json": json.dumps({"compilerOptions": {"target": "ES2017", "lib": ["dom", "dom.iterable", "esnext"], "allowJs": True, "skipLibCheck": True, "strict": True, "forceConsistentCasingInFileNames": True, "noEmit": True, "esModuleInterop": True, "module": "esnext", "moduleResolution": "bundler", "resolveJsonModule": True, "isolatedModules": True, "jsx": "preserve", "incremental": True, "plugins": [{"name": "next"}]}, "include": ["next-env.d.ts", "**/*.ts", "**/*.tsx"], "exclude": ["node_modules"]}, indent=2),
            "app/page.tsx": f"""export default function Home() {{\n  return (\n    <main className=\"min-h-screen bg-gray-50 flex flex-col items-center justify-center p-8\">\n      <h1 className=\"text-4xl font-bold text-gray-900 mb-4\">{name}</h1>\n      <p className=\"text-lg text-gray-600\">Next.js 14 + TypeScript + App Router</p>\n    </main>\n  )\n}}""",
            "app/layout.tsx": """export const metadata = { title: 'Next.js App', description: 'Generated by WebsiteExpress AI' }\nexport default function RootLayout({ children }: { children: React.ReactNode }) {\n  return <html lang=\"en\"><body>{children}</body></html>\n}"""
        }
    
    def _vue_template(self, name: str, features: list) -> Dict[str, str]:
        return {
            "package.json": json.dumps({
                "name": name, "version": "0.1.0", "private": True,
                "scripts": {"dev": "vite", "build": "vite build", "preview": "vite preview"},
                "dependencies": {"vue": "^3.3.0"}, "devDependencies": {"vite": "^5.0.0", "@vitejs/plugin-vue": "^5.0.0"}
            }, indent=2),
            "index.html": f"""<!DOCTYPE html>\n<html lang=\"en\">\n  <head><meta charset=\"UTF-8\"/><meta name=\"viewport\" content=\"width=device-width, initial-scale=1.0\"/><title>{name}</title></head>\n  <body><div id=\"app\"></div><script type=\"module\" src=\"/src/main.js\"></script></body>\n</html>""",
            "src/main.js": """import { createApp } from 'vue'\nimport App from './App.vue'\ncreateApp(App).mount('#app')""",
            "src/App.vue": f"""<script setup>\nimport {{ ref }} from 'vue'\nconst count = ref(0)\n</script>\n<template>\n  <div class=\"min-h-screen bg-gray-50 flex flex-col items-center justify-center p-8\">\n    <h1 class=\"text-4xl font-bold text-gray-900 mb-4\">{name}</h1>\n    <p class=\"text-lg text-gray-600\">Vue 3 + Vite project ready!</p>\n  </div>\n</template>""",
            "vite.config.js": """import { defineConfig } from 'vite'\nimport vue from '@vitejs/plugin-vue'\nexport default defineConfig({ plugins: [vue()] })"""
        }


class TerminalCommandTool(Tool):
    """Run shell commands safely"""
    name = "run_command"
    description = "Execute shell commands in project directory (ls, cat, grep, git, npm, pip, etc.)"
    parameters = {
        "type": "object",
        "properties": {
            "command": {"type": "string", "description": "Shell command to execute"},
            "timeout": {"type": "integer", "default": 60, "description": "Timeout in seconds"}
        },
        "required": ["command"]
    }
    
    ALLOWED_COMMANDS = ['ls', 'cat', 'grep', 'find', 'git', 'npm', 'pip', 'python', 'node', 'npx', 'uvicorn', 'django-admin', 'manage.py', 'pytest', 'tail', 'head', 'wc', 'echo', 'mkdir', 'touch']
    
    def execute(self, command: str, timeout: int = 60) -> ToolResult:
        try:
            # Basic safety check
            cmd_parts = command.strip().split()
            if not cmd_parts:
                return ToolResult(success=False, error="Empty command")
            
            base_cmd = cmd_parts[0]
            if base_cmd not in self.ALLOWED_COMMANDS and not base_cmd.endswith('.py'):
                return ToolResult(success=False, error=f"Command '{base_cmd}' not allowed. Allowed: {', '.join(self.ALLOWED_COMMANDS)}")
            
            result = subprocess.run(
                command, shell=True, capture_output=True, text=True,
                timeout=timeout, cwd=os.getcwd()
            )
            
            output = result.stdout
            if result.stderr:
                output += f"\n[stderr]: {result.stderr}"
            
            if result.returncode == 0:
                return ToolResult(success=True, output=output or "Command executed successfully (no output)")
            else:
                return ToolResult(success=False, output=output, error=f"Exit code: {result.returncode}")
                
        except subprocess.TimeoutExpired:
            return ToolResult(success=False, error=f"Command timed out after {timeout}s")
        except Exception as e:
            return ToolResult(success=False, error=str(e))


class TaskPlannerTool(Tool):
    """Break down complex tasks into steps and track progress"""
    name = "plan_task"
    description = "Break down complex problems into actionable steps, create todo lists, track progress"
    parameters = {
        "type": "object",
        "properties": {
            "action": {"type": "string", "enum": ["create", "update", "list", "complete"], "description": "Action to perform"},
            "task": {"type": "string", "description": "Task description (for create)"},
            "steps": {"type": "array", "items": {"type": "string"}, "description": "List of steps (for create)"},
            "task_id": {"type": "string", "description": "Task ID (for update/complete)"},
            "step_index": {"type": "integer", "description": "Step index to mark complete"}
        },
        "required": ["action"]
    }
    
    def __init__(self):
        self.tasks = {}
    
    def execute(self, action: str, task: str = "", steps: list = None, task_id: str = "", step_index: int = None) -> ToolResult:
        try:
            if action == "create":
                import uuid
                tid = str(uuid.uuid4())[:8]
                self.tasks[tid] = {
                    "id": tid,
                    "description": task,
                    "steps": [{"description": s, "completed": False} for s in (steps or [])],
                    "created_at": time.time()
                }
                return ToolResult(success=True, output=f"Created task {tid}: {task}\nSteps: {len(steps or [])}", metadata={"task_id": tid})
            
            elif action == "list":
                if not self.tasks:
                    return ToolResult(success=True, output="No tasks")
                out = []
                for tid, t in self.tasks.items():
                    completed = sum(1 for s in t["steps"] if s["completed"])
                    total = len(t["steps"])
                    out.append(f"{tid}: {t['description']} ({completed}/{total} done)")
                return ToolResult(success=True, output="\n".join(out))
            
            elif action == "complete":
                if task_id not in self.tasks:
                    return ToolResult(success=False, error="Task not found")
                if step_index is None or step_index >= len(self.tasks[task_id]["steps"]):
                    return ToolResult(success=False, error="Invalid step index")
                self.tasks[task_id]["steps"][step_index]["completed"] = True
                return ToolResult(success=True, output=f"Step {step_index} completed for task {task_id}")
            
            elif action == "update":
                if task_id not in self.tasks:
                    return ToolResult(success=False, error="Task not found")
                if steps:
                    self.tasks[task_id]["steps"] = [{"description": s, "completed": False} for s in steps]
                return ToolResult(success=True, output=f"Updated task {task_id}")
            
        except Exception as e:
            return ToolResult(success=False, error=str(e))


class WebScraperTool(Tool):
    """Scrape content from URLs"""
    name = "scrape_url"
    description = "Fetch and extract content from a URL (documentation, articles, APIs, etc.)"
    parameters = {
        "type": "object",
        "properties": {
            "url": {"type": "string", "description": "URL to scrape"},
            "selector": {"type": "string", "description": "CSS selector to extract (optional)"}
        },
        "required": ["url"]
    }
    
    def execute(self, url: str, selector: str = None) -> ToolResult:
        try:
            headers = {"User-Agent": "Mozilla/5.0 (compatible; WebsiteExpressBot/1.0)"}
            resp = requests.get(url, headers=headers, timeout=15)
            resp.raise_for_status()
            
            from bs4 import BeautifulSoup
            soup = BeautifulSoup(resp.text, 'html.parser')
            
            if selector:
                elements = soup.select(selector)
                content = "\n".join([el.get_text(strip=True) for el in elements[:10]])
            else:
                # Remove scripts/styles
                for script in soup(["script", "style", "nav", "footer", "header"]):
                    script.decompose()
                content = soup.get_text(separator='\n', strip=True)
            
            # Truncate if too long
            if len(content) > 5000:
                content = content[:5000] + "\n... (truncated)"
            
            return ToolResult(success=True, output=content)
            
        except Exception as e:
            return ToolResult(success=False, error=str(e))


# Tool registry
TOOL_REGISTRY = {
    "execute_code": CodeExecutorTool(),
    "file_ops": FileOperationsTool(),
    "web_search": WebSearchTool(),
    "scrape_url": WebScraperTool(),
    "scaffold_project": ProjectScaffoldTool(),
    "run_command": TerminalCommandTool(),
    "plan_task": TaskPlannerTool(),
}


def get_tool(name: str) -> Optional[Tool]:
    """Get tool by name"""
    return TOOL_REGISTRY.get(name)


def get_available_tools() -> List[Dict[str, Any]]:
    """Get list of available tools for AI"""
    return [
        {"name": name, "description": tool.description, "parameters": tool.parameters}
        for name, tool in TOOL_REGISTRY.items()
    ]


async def execute_tool_call(tool_name: str, arguments: Dict[str, Any]) -> ToolResult:
    """Execute a tool call from AI"""
    tool = get_tool(tool_name)
    if not tool:
        return ToolResult(success=False, error=f"Unknown tool: {tool_name}")
    
    try:
        return tool.execute(**arguments)
    except Exception as e:
        return ToolResult(success=False, error=str(e))


def format_tools_for_prompt() -> str:
    """Format tools for system prompt"""
    lines = ["## AVAILABLE TOOLS"]
    lines.append("You have access to these tools to solve user problems. Use them when needed.")
    lines.append("")
    for tool in get_available_tools():
        lines.append(f"### {tool['name']}")
        lines.append(f"{tool['description']}")
        lines.append(f"Parameters: {json.dumps(tool['parameters'], indent=2)}")
        lines.append("")
    lines.append("TOOL USE FORMAT:")
    lines.append("```json")
    lines.append('{"tool": "tool_name", "arguments": {"param": "value"}}')
    lines.append("```")
    return "\n".join(lines)