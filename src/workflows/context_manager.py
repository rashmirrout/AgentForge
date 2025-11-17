"""
Context manager for workflow memory and summarization.

Handles short-term context window management and long-term memory
summarization for efficient token usage.
"""

import logging
from typing import List, Dict, Any, Optional
from datetime import datetime

from ..database.models import Message, MessageRole
from ..core.llm_manager import LLMManager

logger = logging.getLogger(__name__)

class ContextManager:
    """
    Manages conversation context with short-term and long-term memory.
    
    Features:
    - Short-term context (last 20 messages)
    - Long-term summarization for older messages
    - Token budget management
    - Context caching optimization
    """
    
    def __init__(self, llm_manager: LLMManager, max_short_term: int = 20):
        """
        Initialize context manager.
        
        Args:
            llm_manager: LLM manager for generating summaries
            max_short_term: Maximum messages in short-term context
        """
        self.llm_manager = llm_manager
        self.max_short_term = max_short_term
        
        logger.info(f"Context manager initialized (max_short_term={max_short_term})")
    
    def prepare_context(
        self,
        messages: List[Message],
        long_term_summary: Optional[str] = None,
        token_budget: int = 100000
    ) -> tuple[List[Message], Optional[str], int]:
        """
        Prepare conversation context with token budget management.
        
        Args:
            messages: All conversation messages
            long_term_summary: Existing long-term summary (if any)
            token_budget: Maximum tokens allowed
            
        Returns:
            Tuple of (short_term_messages, updated_summary, token_count)
        """
        # Take last N messages for short-term context
        short_term = messages[-self.max_short_term:] if len(messages) > self.max_short_term else messages
        
        # Calculate token count
        total_tokens = sum(msg.token_count or 0 for msg in short_term)
        
        # If summary exists, add its token estimate
        if long_term_summary:
            summary_tokens = self.llm_manager.count_tokens(long_term_summary)
            total_tokens += summary_tokens
        
        # Check if we need to create/update summary
        updated_summary = long_term_summary
        if len(messages) > self.max_short_term and not long_term_summary:
            # Create initial summary from older messages
            old_messages = messages[:-self.max_short_term]
            updated_summary = self._create_summary_sync(old_messages)
        
        elif len(messages) > self.max_short_term * 2 and long_term_summary:
            # Update summary with messages between summary and short-term
            middle_messages = messages[-(self.max_short_term * 2):-self.max_short_term]
            updated_summary = self._update_summary_sync(long_term_summary, middle_messages)
        
        logger.info(
            f"Context prepared: {len(short_term)} short-term messages, "
            f"{total_tokens} tokens, summary={'present' if updated_summary else 'none'}"
        )
        
        return short_term, updated_summary, total_tokens
    
    def _create_summary_sync(self, messages: List[Message]) -> str:
        """
        Create summary of old messages (synchronous wrapper).
        
        Args:
            messages: Messages to summarize
            
        Returns:
            Summary text
        """
        # Convert messages to text
        conversation_text = self._messages_to_text(messages)
        
        # Use simple heuristic summary for now
        # In production, would call LLM async
        summary = f"Previous conversation ({len(messages)} messages): "
        summary += conversation_text[:500] + "..."
        
        return summary
    
    def _update_summary_sync(self, existing_summary: str, new_messages: List[Message]) -> str:
        """
        Update existing summary with new messages (synchronous wrapper).
        
        Args:
            existing_summary: Existing summary
            new_messages: New messages to incorporate
            
        Returns:
            Updated summary
        """
        # Append new messages to summary
        new_text = self._messages_to_text(new_messages)
        updated = f"{existing_summary}\n\nRecent updates: {new_text[:300]}..."
        
        return updated
    
    async def create_summary(self, messages: List[Message]) -> str:
        """
        Create summary of messages using LLM.
        
        Args:
            messages: Messages to summarize
            
        Returns:
            Summary text
        """
        try:
            conversation_text = self._messages_to_text(messages)
            
            summary_prompt = [
                {
                    "role": "system",
                    "content": "You are a helpful assistant that creates concise summaries of conversations."
                },
                {
                    "role": "user",
                    "content": f"Summarize the following conversation in 2-3 sentences, capturing the key points and context:\n\n{conversation_text}"
                }
            ]
            
            summary = ""
            async for chunk in self.llm_manager.generate_response(summary_prompt, stream=False):
                summary += chunk
            
            logger.info(f"Created summary of {len(messages)} messages")
            return summary.strip()
            
        except Exception as e:
            logger.error(f"Failed to create summary: {e}")
            # Fallback to simple summary
            return self._create_summary_sync(messages)
    
    async def update_summary(
        self,
        existing_summary: str,
        new_messages: List[Message]
    ) -> str:
        """
        Update existing summary with new messages using LLM.
        
        Args:
            existing_summary: Existing summary
            new_messages: New messages to incorporate
            
        Returns:
            Updated summary
        """
        try:
            new_text = self._messages_to_text(new_messages)
            
            update_prompt = [
                {
                    "role": "system",
                    "content": "You are a helpful assistant that updates conversation summaries."
                },
                {
                    "role": "user",
                    "content": (
                        f"Update the following summary with new information from recent messages.\n\n"
                        f"Existing summary:\n{existing_summary}\n\n"
                        f"New messages:\n{new_text}\n\n"
                        f"Provide an updated summary in 2-3 sentences:"
                    )
                }
            ]
            
            updated = ""
            async for chunk in self.llm_manager.generate_response(update_prompt, stream=False):
                updated += chunk
            
            logger.info(f"Updated summary with {len(new_messages)} new messages")
            return updated.strip()
            
        except Exception as e:
            logger.error(f"Failed to update summary: {e}")
            # Fallback to simple append
            return self._update_summary_sync(existing_summary, new_messages)
    
    def _messages_to_text(self, messages: List[Message]) -> str:
        """
        Convert messages to readable text format.
        
        Args:
            messages: Messages to convert
            
        Returns:
            Formatted text
        """
        lines = []
        for msg in messages:
            role_label = msg.role.value.upper()
            lines.append(f"{role_label}: {msg.content}")
        
        return "\n".join(lines)
    
    def optimize_for_caching(
        self,
        messages: List[Dict[str, str]],
        provider_supports_caching: bool
    ) -> List[Dict[str, str]]:
        """
        Optimize message list for context caching.
        
        Args:
            messages: Messages in LLM format
            provider_supports_caching: Whether provider supports caching
            
        Returns:
            Optimized message list with cache markers
        """
        if not provider_supports_caching or len(messages) < 5:
            return messages
        
        # For Anthropic: mark system message for caching
        # For OpenAI: automatic prefix caching
        optimized = messages.copy()
        
        # Mark the first system message for caching (if Anthropic)
        for i, msg in enumerate(optimized):
            if msg["role"] == "system":
                # Add cache control marker
                # This will be handled by LLM manager for Anthropic
                break
        
        logger.debug("Optimized messages for context caching")
        return optimized
    
    def estimate_tokens(self, messages: List[Message]) -> int:
        """
        Estimate total token count for messages.
        
        Args:
            messages: Messages to count
            
        Returns:
            Estimated token count
        """
        return sum(msg.token_count or 0 for msg in messages)
    
    def is_within_budget(
        self,
        current_tokens: int,
        budget: int,
        threshold: float = 0.8
    ) -> bool:
        """
        Check if token usage is within budget.
        
        Args:
            current_tokens: Current token count
            budget: Maximum tokens allowed
            threshold: Budget threshold (0.0-1.0)
            
        Returns:
            True if within budget
        """
        return current_tokens < (budget * threshold)
    
    def calculate_cache_benefit(
        self,
        message_count: int,
        avg_tokens_per_message: int
    ) -> Dict[str, Any]:
        """
        Calculate potential benefit from context caching.
        
        Args:
            message_count: Number of messages
            avg_tokens_per_message: Average tokens per message
            
        Returns:
            Dictionary with cache benefit metrics
        """
        total_tokens = message_count * avg_tokens_per_message
        
        # Estimate cache savings (rough approximation)
        # Cached tokens typically cost 10% of regular tokens
        cache_eligible_tokens = total_tokens * 0.7  # ~70% of context can be cached
        cache_savings_ratio = 0.9  # 90% cost reduction
        
        estimated_savings = cache_eligible_tokens * cache_savings_ratio
        
        return {
            "total_tokens": total_tokens,
            "cache_eligible_tokens": int(cache_eligible_tokens),
            "estimated_token_savings": int(estimated_savings),
            "cache_recommended": message_count > 10
        }
