"""
LLM Manager for multi-provider LLM integration.

Provides unified interface for OpenAI, Anthropic, Google Gemini, Azure OpenAI,
and OpenRouter with streaming support and context caching.
"""

import logging
from typing import Optional, Dict, Any, AsyncIterator, List
from enum import Enum

from ..database.models import LLMProvider, ProviderType
from ..utils.encryption import EncryptionManager

logger = logging.getLogger(__name__)

class LLMManager:
    """
    Manages LLM interactions across multiple providers.
    
    Features:
    - Unified interface for all providers
    - Streaming response support
    - Context caching optimization
    - Token counting and cost tracking
    """
    
    def __init__(self, encryption_manager: EncryptionManager):
        """
        Initialize LLM manager.
        
        Args:
            encryption_manager: Encryption manager for API keys
        """
        self.encryption_manager = encryption_manager
        self.current_provider: Optional[LLMProvider] = None
        
        # Provider clients (initialized on demand)
        self._openai_client = None
        self._anthropic_client = None
        self._gemini_client = None
        
        logger.info("LLM manager initialized")
    
    def set_provider(self, provider: LLMProvider) -> None:
        """
        Set active LLM provider.
        
        Args:
            provider: LLM provider configuration
        """
        self.current_provider = provider
        
        # Initialize appropriate client
        if provider.provider_type == ProviderType.OPENAI:
            self._initialize_openai(provider)
        elif provider.provider_type == ProviderType.ANTHROPIC:
            self._initialize_anthropic(provider)
        elif provider.provider_type == ProviderType.GEMINI:
            self._initialize_gemini(provider)
        elif provider.provider_type == ProviderType.AZURE:
            self._initialize_azure_openai(provider)
        elif provider.provider_type == ProviderType.OPENROUTER:
            self._initialize_openrouter(provider)
        
        logger.info(f"Set active provider: {provider.name} ({provider.provider_type.value})")
    
    def _initialize_openai(self, provider: LLMProvider) -> None:
        """Initialize OpenAI client."""
        try:
            from openai import AsyncOpenAI
            
            api_key = self.encryption_manager.decrypt(provider.encrypted_api_key)
            
            self._openai_client = AsyncOpenAI(
                api_key=api_key,
                base_url=provider.api_endpoint if provider.api_endpoint else None,
            )
            
            logger.info("OpenAI client initialized")
        except Exception as e:
            logger.error(f"Failed to initialize OpenAI client: {e}")
            raise
    
    def _initialize_anthropic(self, provider: LLMProvider) -> None:
        """Initialize Anthropic client."""
        try:
            from anthropic import AsyncAnthropic
            
            api_key = self.encryption_manager.decrypt(provider.encrypted_api_key)
            
            self._anthropic_client = AsyncAnthropic(
                api_key=api_key,
                base_url=provider.api_endpoint if provider.api_endpoint else None,
            )
            
            logger.info("Anthropic client initialized")
        except Exception as e:
            logger.error(f"Failed to initialize Anthropic client: {e}")
            raise
    
    def _initialize_gemini(self, provider: LLMProvider) -> None:
        """Initialize Google Gemini client."""
        try:
            import google.generativeai as genai
            
            api_key = self.encryption_manager.decrypt(provider.encrypted_api_key)
            genai.configure(api_key=api_key)
            
            self._gemini_client = genai.GenerativeModel(provider.model_name)
            
            logger.info("Gemini client initialized")
        except Exception as e:
            logger.error(f"Failed to initialize Gemini client: {e}")
            raise
    
    def _initialize_azure_openai(self, provider: LLMProvider) -> None:
        """Initialize Azure OpenAI client."""
        try:
            from openai import AsyncAzureOpenAI
            
            api_key = self.encryption_manager.decrypt(provider.encrypted_api_key)
            
            # Log connection details (without exposing full API key)
            logger.info(f"Initializing Azure OpenAI client:")
            logger.info(f"  Endpoint: {provider.api_endpoint}")
            logger.info(f"  Deployment: {provider.model_name}")
            logger.info(f"  API Key length: {len(api_key) if api_key else 0} characters")
            logger.info(f"  API Key prefix: {api_key[:8] if api_key and len(api_key) >= 8 else 'N/A'}...")
            
            # For Azure, use the api_version that matches your PowerShell example
            self._openai_client = AsyncAzureOpenAI(
                api_key=api_key,
                azure_endpoint=provider.api_endpoint,
                api_version="2024-05-01-preview",
                azure_deployment=provider.model_name,  # Deployment name (e.g., "GPT-4.1")
            )
            
            logger.info("Azure OpenAI client initialized successfully")
        except Exception as e:
            logger.error(f"Failed to initialize Azure OpenAI client: {e}")
            raise
    
    def _initialize_openrouter(self, provider: LLMProvider) -> None:
        """Initialize OpenRouter client (uses OpenAI SDK)."""
        try:
            from openai import AsyncOpenAI
            
            api_key = self.encryption_manager.decrypt(provider.encrypted_api_key)
            
            self._openai_client = AsyncOpenAI(
                api_key=api_key,
                base_url="https://openrouter.ai/api/v1",
            )
            
            logger.info("OpenRouter client initialized")
        except Exception as e:
            logger.error(f"Failed to initialize OpenRouter client: {e}")
            raise
    
    async def generate_response(
        self,
        messages: List[Dict[str, str]],
        stream: bool = True,
        use_cache: bool = False,
    ) -> AsyncIterator[str]:
        """
        Generate LLM response.
        
        Args:
            messages: Conversation messages
            stream: Whether to stream response
            use_cache: Whether to use context caching
            
        Yields:
            Response chunks (if streaming) or full response
            
        Raises:
            ValueError: If no provider is set
        """
        if not self.current_provider:
            raise ValueError("No LLM provider set")
        
        provider_type = self.current_provider.provider_type
        
        if provider_type == ProviderType.OPENAI or provider_type == ProviderType.AZURE:
            async for chunk in self._generate_openai(messages, stream, use_cache):
                yield chunk
        
        elif provider_type == ProviderType.ANTHROPIC:
            async for chunk in self._generate_anthropic(messages, stream, use_cache):
                yield chunk
        
        elif provider_type == ProviderType.GEMINI:
            async for chunk in self._generate_gemini(messages, stream):
                yield chunk
        
        elif provider_type == ProviderType.OPENROUTER:
            async for chunk in self._generate_openai(messages, stream, False):
                yield chunk
    
    async def _generate_openai(
        self,
        messages: List[Dict[str, str]],
        stream: bool,
        use_cache: bool,
    ) -> AsyncIterator[str]:
        """Generate response using OpenAI API."""
        try:
            # For Azure, the model is already set as azure_deployment in the client
            # For regular OpenAI, we need to specify the model in the params
            if self.current_provider.provider_type == ProviderType.AZURE:
                params = {
                    "model": self.current_provider.model_name,  # This will be the deployment name
                    "messages": messages,
                    "temperature": self.current_provider.temperature,
                    "max_tokens": self.current_provider.max_tokens,
                    "top_p": self.current_provider.top_p,
                    "stream": stream,
                }
            else:
                params = {
                    "model": self.current_provider.model_name,
                    "messages": messages,
                    "temperature": self.current_provider.temperature,
                    "max_tokens": self.current_provider.max_tokens,
                    "top_p": self.current_provider.top_p,
                    "stream": stream,
                }
            
            # Log request details to console AND log file
            import sys
            provider_type = self.current_provider.provider_type.value
            endpoint = self.current_provider.api_endpoint if self.current_provider.api_endpoint else "default OpenAI endpoint"
            
            print("\n" + "="*80, file=sys.stderr)
            print(f"🔵 API CALL DETAILS - {provider_type.upper()}", file=sys.stderr)
            print("="*80, file=sys.stderr)
            print(f"Endpoint: {endpoint}", file=sys.stderr)
            print(f"Model: {params['model']}", file=sys.stderr)
            print(f"Temperature: {params['temperature']}", file=sys.stderr)
            print(f"Max Tokens: {params['max_tokens']}", file=sys.stderr)
            print(f"Messages: {len(messages)} message(s)", file=sys.stderr)
            print(f"Stream: {stream}", file=sys.stderr)
            
            # Get API key info (first 8 chars only for security)
            api_key = self.encryption_manager.decrypt(self.current_provider.encrypted_api_key)
            key_preview = api_key[:8] + "..." if api_key and len(api_key) >= 8 else "N/A"
            print(f"API Key: {key_preview} (length: {len(api_key) if api_key else 0} chars)", file=sys.stderr)
            
            # Show the actual base URL being used
            if hasattr(self._openai_client, '_base_url'):
                print(f"Client Base URL: {self._openai_client._base_url}", file=sys.stderr)
            elif hasattr(self._openai_client, 'base_url'):
                print(f"Client Base URL: {self._openai_client.base_url}", file=sys.stderr)
            
            print("="*80, file=sys.stderr)
            print("", file=sys.stderr)
            
            logger.info(f"Sending request to {provider_type}:")
            logger.info(f"  Model: {params['model']}")
            logger.info(f"  Messages: {len(messages)} message(s)")
            logger.info(f"  Temperature: {params['temperature']}")
            logger.info(f"  Max tokens: {params['max_tokens']}")
            
            # Add prefix caching if supported
            if use_cache and self.current_provider.supports_caching:
                # OpenAI's prefix caching is automatic for gpt-4-turbo and gpt-4o
                pass
            
            response = await self._openai_client.chat.completions.create(**params)
            
            if stream:
                async for chunk in response:
                    # Azure may send chunks with empty choices array
                    if chunk.choices and len(chunk.choices) > 0:
                        delta = chunk.choices[0].delta
                        if hasattr(delta, 'content') and delta.content:
                            yield delta.content
            else:
                if response.choices and len(response.choices) > 0:
                    yield response.choices[0].message.content
        
        except Exception as e:
            logger.error(f"OpenAI API error: {e}")
            raise
    
    async def _generate_anthropic(
        self,
        messages: List[Dict[str, str]],
        stream: bool,
        use_cache: bool,
    ) -> AsyncIterator[str]:
        """Generate response using Anthropic API."""
        try:
            # Convert messages format
            system_message = None
            anthropic_messages = []
            
            for msg in messages:
                if msg["role"] == "system":
                    system_message = msg["content"]
                else:
                    anthropic_messages.append({
                        "role": msg["role"],
                        "content": msg["content"],
                    })
            
            params = {
                "model": self.current_provider.model_name,
                "messages": anthropic_messages,
                "temperature": self.current_provider.temperature,
                "max_tokens": self.current_provider.max_tokens,
                "top_p": self.current_provider.top_p,
            }
            
            if system_message:
                if use_cache and self.current_provider.supports_caching:
                    # Add cache_control for prompt caching
                    params["system"] = [
                        {
                            "type": "text",
                            "text": system_message,
                            "cache_control": {"type": "ephemeral"}
                        }
                    ]
                else:
                    params["system"] = system_message
            
            if stream:
                async with self._anthropic_client.messages.stream(**params) as response_stream:
                    async for text in response_stream.text_stream:
                        yield text
            else:
                response = await self._anthropic_client.messages.create(**params)
                yield response.content[0].text
        
        except Exception as e:
            logger.error(f"Anthropic API error: {e}")
            raise
    
    async def _generate_gemini(
        self,
        messages: List[Dict[str, str]],
        stream: bool,
    ) -> AsyncIterator[str]:
        """Generate response using Gemini API."""
        try:
            # Convert messages to Gemini format
            history = []
            user_message = None
            
            for msg in messages:
                if msg["role"] == "system":
                    # Gemini doesn't have system role, prepend to first user message
                    continue
                elif msg["role"] == "user":
                    user_message = msg["content"]
                elif msg["role"] == "assistant":
                    if user_message:
                        history.append({
                            "role": "user",
                            "parts": [user_message]
                        })
                        user_message = None
                    history.append({
                        "role": "model",
                        "parts": [msg["content"]]
                    })
            
            # Start chat
            chat = self._gemini_client.start_chat(history=history)
            
            generation_config = {
                "temperature": self.current_provider.temperature,
                "top_p": self.current_provider.top_p,
                "max_output_tokens": self.current_provider.max_tokens,
            }
            
            if stream:
                response = await chat.send_message_async(
                    user_message or messages[-1]["content"],
                    generation_config=generation_config,
                    stream=True,
                )
                async for chunk in response:
                    yield chunk.text
            else:
                response = await chat.send_message_async(
                    user_message or messages[-1]["content"],
                    generation_config=generation_config,
                )
                yield response.text
        
        except Exception as e:
            logger.error(f"Gemini API error: {e}")
            raise
    
    def count_tokens(self, text: str) -> int:
        """
        Estimate token count for text.
        
        Args:
            text: Text to count tokens for
            
        Returns:
            Estimated token count
        """
        try:
            import tiktoken
            
            # Use cl100k_base encoding (GPT-4, GPT-3.5-turbo)
            encoding = tiktoken.get_encoding("cl100k_base")
            return len(encoding.encode(text))
        
        except Exception as e:
            logger.warning(f"Failed to count tokens accurately: {e}")
            # Fallback: rough estimate (1 token ≈ 4 characters)
            return len(text) // 4
    
    def get_provider_info(self) -> Optional[Dict[str, Any]]:
        """
        Get current provider information.
        
        Returns:
            Provider info dict or None
        """
        if not self.current_provider:
            return None
        
        # Check if API key is configured
        api_key_configured = False
        try:
            api_key = self.encryption_manager.decrypt(self.current_provider.encrypted_api_key)
            api_key_configured = bool(api_key and api_key.strip())
        except:
            api_key_configured = False
        
        return {
            "name": self.current_provider.name,
            "type": self.current_provider.provider_type.value,
            "model": self.current_provider.model_name,
            "supports_streaming": self.current_provider.supports_streaming,
            "supports_caching": self.current_provider.supports_caching,
            "api_key_configured": api_key_configured,
        }
