"""
Workflow manager for integrating LangGraph workflows with the UI.

Provides a simplified interface for the UI to interact with agentic workflows.
"""

import logging
from typing import Optional, AsyncIterator
import uuid

from .graph_builder import GraphBuilder
from .context_manager import ContextManager
from .workflow_state import WorkflowState
from ..core.llm_manager import LLMManager
from ..mcp.client import MCPClient
from ..database.db_manager import DatabaseManager
from ..database.models import ConversationThread, LLMProvider

logger = logging.getLogger(__name__)

class WorkflowManager:
    """
    High-level workflow manager for UI integration.
    
    Provides simple methods for:
    - Starting new conversations
    - Sending messages
    - Streaming responses
    - Managing workflow state
    """
    
    def __init__(
        self,
        llm_manager: LLMManager,
        mcp_client: MCPClient,
        db_manager: DatabaseManager,
        permission_callback=None
    ):
        """
        Initialize workflow manager.
        
        Args:
            llm_manager: LLM manager for AI interactions
            mcp_client: MCP client for tool execution
            db_manager: Database manager for persistence
            permission_callback: Optional callback for requesting tool execution permission
        """
        self.llm_manager = llm_manager
        self.mcp_client = mcp_client
        self.db_manager = db_manager
        self.permission_callback = permission_callback
        
        # Initialize context manager
        self.context_manager = ContextManager(llm_manager)
        
        # Initialize graph builder with permission callback
        self.graph_builder = GraphBuilder(
            llm_manager,
            mcp_client,
            db_manager,
            self.context_manager,
            permission_callback
        )
        
        logger.info("Workflow manager initialized")
    
    async def create_thread(
        self,
        title: str,
        provider: LLMProvider
    ) -> str:
        """
        Create a new conversation thread.
        
        Args:
            title: Thread title
            provider: LLM provider to use
            
        Returns:
            Thread ID
        """
        thread = ConversationThread(
            title=title,
            llm_provider_id=provider.id
        )
        
        thread_id = await self.db_manager.create_conversation_thread(thread)
        logger.info(f"Created thread: {thread_id}")
        
        return thread_id
    
    async def send_message(
        self,
        thread_id: str,
        message: str,
        max_iterations: int = 10
    ) -> WorkflowState:
        """
        Send a message and run the agentic workflow.
        
        Args:
            thread_id: Conversation thread ID
            message: User message
            max_iterations: Maximum workflow iterations
            
        Returns:
            Final workflow state
        """
        logger.info(f"Sending message to thread {thread_id}")
        
        try:
            # Run workflow
            final_state = await self.graph_builder.run_workflow(
                thread_id,
                message,
                max_iterations
            )
            
            return final_state
            
        except Exception as e:
            logger.error(f"Error in send_message: {e}")
            raise
    
    async def stream_response(
        self,
        thread_id: str,
        message: str,
        max_iterations: int = 10
    ) -> AsyncIterator[dict]:
        """
        Send a message and stream the workflow progress.
        
        This is a simplified streaming interface that yields progress updates
        as the workflow executes.
        
        Args:
            thread_id: Conversation thread ID
            message: User message
            max_iterations: Maximum workflow iterations
            
        Yields:
            Progress updates as dictionaries with:
            - type: 'node', 'response', 'tool', 'complete', 'error'
            - data: Relevant data for the update
        """
        try:
            # Yield start
            yield {
                "type": "start",
                "data": {"thread_id": thread_id, "message": message}
            }
            
            # For now, run the workflow and yield the final result
            # In a production implementation, you would modify GraphBuilder
            # to emit progress events as it processes nodes
            final_state = await self.graph_builder.run_workflow(
                thread_id,
                message,
                max_iterations
            )
            
            # Handle both dict and WorkflowState return types
            if isinstance(final_state, dict):
                # LangGraph returned a dict, extract values directly
                current_response = final_state.get("current_response")
                iteration_count = final_state.get("iteration_count", 0)
                total_tokens = final_state.get("total_tokens_used", 0)
                tool_results = final_state.get("tool_results", [])
                stop_reason = final_state.get("stop_reason")
            else:
                # WorkflowState object
                current_response = final_state.current_response
                iteration_count = final_state.iteration_count
                total_tokens = final_state.total_tokens_used
                tool_results = final_state.tool_results
                stop_reason = final_state.stop_reason
            
            # Yield response
            if current_response:
                yield {
                    "type": "response",
                    "data": {
                        "content": current_response,
                        "iteration_count": iteration_count,
                        "tokens_used": total_tokens
                    }
                }
            
            # Yield tool executions
            for tool_result in tool_results:
                yield {
                    "type": "tool",
                    "data": tool_result
                }
            
            # Yield completion
            yield {
                "type": "complete",
                "data": {
                    "thread_id": thread_id,
                    "iterations": iteration_count,
                    "tokens": total_tokens,
                    "stop_reason": stop_reason
                }
            }
            
        except Exception as e:
            logger.error(f"Error in stream_response: {e}")
            yield {
                "type": "error",
                "data": {"error": str(e)}
            }
    
    async def load_thread(self, thread_id: str) -> Optional[ConversationThread]:
        """
        Load a conversation thread.
        
        Args:
            thread_id: Thread ID to load
            
        Returns:
            ConversationThread or None
        """
        return await self.db_manager.get_conversation_thread(thread_id)
    
    async def get_thread_messages(self, thread_id: str):
        """
        Get all messages for a thread.
        
        Args:
            thread_id: Thread ID
            
        Returns:
            List of messages
        """
        return await self.db_manager.get_messages_for_thread(thread_id)
    
    async def resume_from_checkpoint(self, thread_id: str) -> Optional[WorkflowState]:
        """
        Resume workflow from last checkpoint.
        
        Args:
            thread_id: Thread ID
            
        Returns:
            Restored workflow state or None
        """
        try:
            # Get latest checkpoint
            checkpoint = await self.db_manager.get_latest_checkpoint(thread_id)
            
            if not checkpoint:
                logger.info(f"No checkpoint found for thread {thread_id}")
                return None
            
            # Load messages
            messages = await self.db_manager.get_messages_for_thread(thread_id)
            
            # Reconstruct state
            state = WorkflowState.from_dict(checkpoint.state_data, messages)
            
            logger.info(f"Resumed from checkpoint: {checkpoint.checkpoint_id}")
            return state
            
        except Exception as e:
            logger.error(f"Error resuming from checkpoint: {e}")
            return None
    
    def set_llm_provider(self, provider: LLMProvider) -> None:
        """
        Set the active LLM provider.
        
        Args:
            provider: LLM provider configuration
        """
        self.llm_manager.set_provider(provider)
        logger.info(f"Set LLM provider: {provider.name}")
    
    def get_connected_servers(self) -> list:
        """Get list of connected MCP servers."""
        return self.mcp_client.get_connected_servers()
    
    def get_available_tools(self) -> dict:
        """Get all available tools from connected servers."""
        return self.mcp_client.get_all_tools()
