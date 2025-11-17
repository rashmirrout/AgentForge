"""
Streaming handler for real-time LLM response display.

Provides QThread-based streaming with token-by-token emission for UI updates.
"""

import logging
from typing import Optional, AsyncIterator
from PySide6.QtCore import QThread, Signal

from .llm_manager import LLMManager

logger = logging.getLogger(__name__)

class StreamingHandler(QThread):
    """
    QThread-based handler for streaming LLM responses.
    
    Signals:
    - token_received: Emitted for each token chunk
    - streaming_complete: Emitted when streaming finishes
    - streaming_error: Emitted on error
    """
    
    # Signals
    token_received = Signal(str)  # token chunk
    streaming_complete = Signal(str)  # full response
    streaming_error = Signal(str)  # error message
    
    def __init__(
        self,
        llm_manager: LLMManager,
        messages: list,
        use_cache: bool = False,
    ):
        """
        Initialize streaming handler.
        
        Args:
            llm_manager: LLM manager instance
            messages: Conversation messages
            use_cache: Whether to use context caching
        """
        super().__init__()
        
        self.llm_manager = llm_manager
        self.messages = messages
        self.use_cache = use_cache
        self.full_response = ""
        self._stop_requested = False
        
        logger.info("Streaming handler initialized")
    
    def run(self) -> None:
        """Run streaming in thread."""
        try:
            import asyncio
            
            # Create new event loop for this thread
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)
            
            try:
                loop.run_until_complete(self._stream_response())
            finally:
                loop.close()
        
        except Exception as e:
            logger.error(f"Streaming error: {e}")
            self.streaming_error.emit(str(e))
    
    async def _stream_response(self) -> None:
        """Stream response from LLM."""
        try:
            self.full_response = ""
            
            async for chunk in self.llm_manager.generate_response(
                messages=self.messages,
                stream=True,
                use_cache=self.use_cache,
            ):
                if self._stop_requested:
                    logger.info("Streaming stopped by request")
                    break
                
                if chunk:
                    self.full_response += chunk
                    self.token_received.emit(chunk)
            
            self.streaming_complete.emit(self.full_response)
            logger.info(f"Streaming complete: {len(self.full_response)} characters")
        
        except Exception as e:
            logger.error(f"Stream processing error: {e}")
            self.streaming_error.emit(str(e))
    
    def stop(self) -> None:
        """Request streaming to stop."""
        self._stop_requested = True
        logger.info("Stop requested for streaming")
