"""
LLM service for Ollama integration
Handles text generation and chat completion
"""
import os
import httpx
from typing import List, Dict, Optional, AsyncIterator
import json
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class LLMService:
    """Service for interacting with Ollama LLM models"""

    # Model selection based on task complexity — read from env vars (same as agents)
    MODELS = {
        "fast":     os.getenv("AGENT_MODEL_FAST",    "qwen2.5:7b-instruct"),
        "balanced": os.getenv("AGENT_MODEL_ANALYST", "qwen2.5:14b-instruct"),
        "powerful": os.getenv("AGENT_MODEL_BRAIN",   "qwen2.5:32b-instruct"),
    }

    def __init__(
        self,
        ollama_url: str = None,
        model: str = None,
    ):
        """
        Initialize the LLM service

        Args:
            ollama_url: URL of the Ollama API
            model: LLM model to use
        """
        self.ollama_url = ollama_url or os.getenv('OLLAMA_API_URL', 'http://localhost:11434')
        _default = os.getenv('AGENT_MODEL_ANALYST', 'qwen2.5:14b-instruct')
        self.model = model or _default
        self.default_model = self.model
        self.client = httpx.AsyncClient(timeout=300.0)  # 5 minute timeout
        self._powerful_model_available: Optional[bool] = None  # cached after first check

    async def select_model(self, task_type: str) -> str:
        """
        Select appropriate model based on task type.
        Falls back from 32B to 14B if the powerful model is not available.

        Args:
            task_type: Type of task to perform

        Returns:
            Model name for the task
        """
        task_model_map = {
            # FAST (7b) - Simple queries
            "chat": "fast",
            "quick_response": "fast",
            "simple_query": "fast",
            "greeting": "fast",
            # BALANCED (14b) - Moderate complexity
            "document_analysis": "balanced",
            "summarization": "balanced",
            "explanation": "balanced",
            "clarify": "balanced",
            # POWERFUL (32b) - Complex, high-stakes
            "report_generation": "powerful",
            "risk_assessment": "powerful",
            "compliance_check": "powerful",
            "embedding": "fast",
        }
        model_tier = task_model_map.get(task_type, "balanced")
        selected = self.MODELS.get(model_tier, self.default_model)

        if model_tier == "powerful":
            if self._powerful_model_available is None:
                self._powerful_model_available = await self.check_model_exists(selected)
                if not self._powerful_model_available:
                    logger.warning(f"Model {selected} not available, falling back to {self.MODELS['balanced']}")
            if not self._powerful_model_available:
                return self.MODELS["balanced"]

        return selected

    async def generate(
        self,
        prompt: str,
        system_prompt: Optional[str] = None,
        temperature: float = 0.7,
        max_tokens: Optional[int] = None,
        top_p: float = 0.9,
        stream: bool = False,
        model: Optional[str] = None,
        task_type: Optional[str] = None
    ) -> str:
        """
        Generate text completion from a prompt

        Args:
            prompt: Input prompt
            system_prompt: Optional system prompt for context
            temperature: Sampling temperature (0-1)
            max_tokens: Maximum tokens to generate
            top_p: Top-p sampling parameter
            stream: Whether to stream the response
            model: Specific model to use (overrides default)
            task_type: Task type for automatic model selection

        Returns:
            Generated text
        """
        try:
            # Select model based on task type or use specified model
            if task_type:
                selected_model = await self.select_model(task_type)
            else:
                selected_model = model or self.model

            payload = {
                "model": selected_model,
                "prompt": prompt,
                "stream": stream,
                "options": {
                    "temperature": temperature,
                    "top_p": top_p
                }
            }

            # Add system prompt if provided
            if system_prompt:
                payload["system"] = system_prompt

            if max_tokens:
                payload["options"]["num_predict"] = max_tokens

            response = await self.client.post(
                f"{self.ollama_url}/api/generate",
                json=payload
            )
            response.raise_for_status()

            if stream:
                return await self._handle_stream(response)
            else:
                result = response.json()
                return result.get("response", "")

        except Exception as e:
            logger.error(f"Error generating text: {e}")
            raise

    async def chat(
        self,
        messages: List[Dict[str, str]],
        temperature: float = 0.7,
        max_tokens: Optional[int] = None,
        top_p: float = 0.9,
        stream: bool = False,
        model: Optional[str] = None,
        task_type: Optional[str] = None
    ) -> str:
        """
        Generate chat completion from messages

        Args:
            messages: List of message dicts with 'role' and 'content'
            temperature: Sampling temperature (0-1)
            max_tokens: Maximum tokens to generate
            top_p: Top-p sampling parameter
            stream: Whether to stream the response
            model: Specific model to use (overrides default)
            task_type: Task type for automatic model selection

        Returns:
            Generated response
        """
        try:
            # Select model based on task type or use specified model
            if task_type:
                selected_model = await self.select_model(task_type)
            else:
                selected_model = model or self.model

            payload = {
                "model": selected_model,
                "messages": messages,
                "stream": stream,
                "options": {
                    "temperature": temperature,
                    "top_p": top_p
                }
            }

            if max_tokens:
                payload["options"]["num_predict"] = max_tokens

            response = await self.client.post(
                f"{self.ollama_url}/api/chat",
                json=payload
            )
            response.raise_for_status()

            if stream:
                return await self._handle_stream(response)
            else:
                result = response.json()
                message = result.get("message", {})
                return message.get("content", "")

        except Exception as e:
            logger.error(f"Error in chat completion: {e}")
            raise

    async def stream_generate(
        self,
        prompt: str,
        temperature: float = 0.7,
        max_tokens: Optional[int] = None,
        top_p: float = 0.9
    ) -> AsyncIterator[str]:
        """
        Stream text generation

        Args:
            prompt: Input prompt
            temperature: Sampling temperature
            max_tokens: Maximum tokens to generate
            top_p: Top-p sampling parameter

        Yields:
            Text chunks as they're generated
        """
        try:
            payload = {
                "model": self.model,
                "prompt": prompt,
                "stream": True,
                "options": {
                    "temperature": temperature,
                    "top_p": top_p
                }
            }

            if max_tokens:
                payload["options"]["num_predict"] = max_tokens

            async with self.client.stream(
                "POST",
                f"{self.ollama_url}/api/generate",
                json=payload
            ) as response:
                response.raise_for_status()
                async for line in response.aiter_lines():
                    if line:
                        data = json.loads(line)
                        if "response" in data:
                            yield data["response"]

        except Exception as e:
            logger.error(f"Error in stream generation: {e}")
            raise

    async def stream_chat(
        self,
        messages: List[Dict[str, str]],
        temperature: float = 0.7,
        max_tokens: Optional[int] = None,
        top_p: float = 0.9
    ) -> AsyncIterator[str]:
        """
        Stream chat completion

        Args:
            messages: List of message dicts
            temperature: Sampling temperature
            max_tokens: Maximum tokens to generate
            top_p: Top-p sampling parameter

        Yields:
            Text chunks as they're generated
        """
        try:
            payload = {
                "model": self.model,
                "messages": messages,
                "stream": True,
                "options": {
                    "temperature": temperature,
                    "top_p": top_p
                }
            }

            if max_tokens:
                payload["options"]["num_predict"] = max_tokens

            async with self.client.stream(
                "POST",
                f"{self.ollama_url}/api/chat",
                json=payload
            ) as response:
                response.raise_for_status()
                async for line in response.aiter_lines():
                    if line:
                        data = json.loads(line)
                        message = data.get("message", {})
                        if "content" in message:
                            yield message["content"]

        except Exception as e:
            logger.error(f"Error in stream chat: {e}")
            raise

    async def list_models(self) -> List[Dict[str, any]]:
        """
        List available models in Ollama

        Returns:
            List of model information dictionaries
        """
        try:
            response = await self.client.get(f"{self.ollama_url}/api/tags")
            response.raise_for_status()
            result = response.json()
            return result.get("models", [])
        except Exception as e:
            logger.error(f"Error listing models: {e}")
            raise

    async def check_model_exists(self, model_name: Optional[str] = None) -> bool:
        """
        Check if a model exists in Ollama

        Args:
            model_name: Model name to check (uses default if not provided)

        Returns:
            True if model exists, False otherwise
        """
        try:
            model = model_name or self.model
            models = await self.list_models()
            return any(m.get("name") == model for m in models)
        except Exception:
            return False

    async def pull_model(self, model_name: Optional[str] = None) -> bool:
        """
        Pull a model from Ollama library

        Args:
            model_name: Model name to pull (uses default if not provided)

        Returns:
            True if successful, False otherwise
        """
        try:
            model = model_name or self.model
            response = await self.client.post(
                f"{self.ollama_url}/api/pull",
                json={"name": model}
            )
            response.raise_for_status()
            logger.info(f"Successfully pulled model: {model}")
            return True
        except Exception as e:
            logger.error(f"Error pulling model: {e}")
            return False

    async def _handle_stream(self, response: httpx.Response) -> str:
        """
        Handle streaming response and collect full text

        Args:
            response: HTTP response object

        Returns:
            Complete generated text
        """
        full_response = []
        async for line in response.aiter_lines():
            if line:
                data = json.loads(line)
                if "response" in data:
                    full_response.append(data["response"])
                elif "message" in data and "content" in data["message"]:
                    full_response.append(data["message"]["content"])

        return "".join(full_response)

    async def close(self):
        """Close the HTTP client"""
        await self.client.aclose()
