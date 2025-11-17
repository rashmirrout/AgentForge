"""
Workflow state model for LangGraph-based agentic workflows.

Defines the state structure that flows through the workflow graph.
"""

from typing import List, Dict, Any, Optional
from dataclasses import dataclass, field
from datetime import datetime

from ..database.models import Message, MessageRole

@dataclass
class WorkflowState:
    """
    State object that flows through the LangGraph workflow.
    
    This state is passed between nodes and tracks the complete
    conversation context, tool executions, and decision points.
    """
    
    # Core conversation data
    thread_id: str
    messages: List[Message] = field(default_factory=list)
    
    # Current iteration tracking
    iteration_count: int = 0
    max_iterations: int = 10
    
    # Context window management
    short_term_context: List[Message] = field(default_factory=list)  # Last 20 messages
    long_term_summary: Optional[str] = None
    total_tokens_used: int = 0
    token_budget: int = 100000  # Default budget
    
    # Tool execution tracking
    pending_tool_calls: List[Dict[str, Any]] = field(default_factory=list)
    tool_results: List[Dict[str, Any]] = field(default_factory=list)
    
    # LLM response tracking
    current_response: Optional[str] = None
    response_metadata: Dict[str, Any] = field(default_factory=dict)
    
    # Decision tracking
    should_continue: bool = True
    stop_reason: Optional[str] = None
    
    # Cache optimization
    use_cache: bool = False
    cache_metadata: Dict[str, Any] = field(default_factory=dict)
    
    # Checkpoint information
    graph_checkpoint_id: Optional[str] = None
    last_checkpoint_time: Optional[datetime] = None
    
    # Error handling
    error: Optional[str] = None
    retry_count: int = 0
    max_retries: int = 3
    
    def add_message(self, message: Message) -> None:
        """Add a message to the conversation."""
        self.messages.append(message)
        
        # Update short-term context (keep last 20)
        self.short_term_context.append(message)
        if len(self.short_term_context) > 20:
            self.short_term_context.pop(0)
        
        # Update token count
        if message.token_count:
            self.total_tokens_used += message.token_count
    
    def get_messages_for_llm(self) -> List[Dict[str, str]]:
        """
        Convert messages to LLM API format.
        
        Returns:
            List of message dicts with 'role' and 'content'
        """
        llm_messages = []
        
        # Add long-term summary as system message if available
        if self.long_term_summary:
            llm_messages.append({
                "role": "system",
                "content": f"Previous conversation summary: {self.long_term_summary}"
            })
        
        # Add short-term context
        for msg in self.short_term_context:
            llm_messages.append({
                "role": msg.role.value,
                "content": msg.content
            })
        
        return llm_messages
    
    def should_use_cache(self) -> bool:
        """
        Determine if context caching should be used.
        
        Returns:
            True if caching is beneficial
        """
        # Use cache if:
        # 1. Cache is enabled
        # 2. We have sufficient context (>10 messages)
        # 3. Token budget allows
        return (
            self.use_cache and
            len(self.short_term_context) > 10 and
            self.total_tokens_used < self.token_budget * 0.8
        )
    
    def can_continue_iteration(self) -> bool:
        """
        Check if workflow can continue to next iteration.
        
        Returns:
            True if iteration can continue
        """
        if not self.should_continue:
            return False
        
        if self.iteration_count >= self.max_iterations:
            self.stop_reason = "max_iterations_reached"
            return False
        
        if self.total_tokens_used >= self.token_budget:
            self.stop_reason = "token_budget_exceeded"
            return False
        
        if self.error and self.retry_count >= self.max_retries:
            self.stop_reason = "max_retries_exceeded"
            return False
        
        return True
    
    def increment_iteration(self) -> None:
        """Increment iteration counter."""
        self.iteration_count += 1
    
    def add_tool_call(self, tool_name: str, arguments: Dict[str, Any]) -> None:
        """Add a pending tool call."""
        self.pending_tool_calls.append({
            "tool_name": tool_name,
            "arguments": arguments,
            "timestamp": datetime.now()
        })
    
    def add_tool_result(self, tool_name: str, result: Any, success: bool = True) -> None:
        """Add a tool execution result."""
        self.tool_results.append({
            "tool_name": tool_name,
            "result": result,
            "success": success,
            "timestamp": datetime.now()
        })
    
    def clear_pending_tools(self) -> None:
        """Clear pending tool calls after execution."""
        self.pending_tool_calls.clear()
    
    def set_error(self, error: str) -> None:
        """Set error state and increment retry counter."""
        self.error = error
        self.retry_count += 1
    
    def clear_error(self) -> None:
        """Clear error state."""
        self.error = None
        self.retry_count = 0
    
    def to_dict(self) -> Dict[str, Any]:
        """
        Serialize state to dictionary for persistence.
        
        Returns:
            State as dictionary
        """
        return {
            "thread_id": self.thread_id,
            "iteration_count": self.iteration_count,
            "max_iterations": self.max_iterations,
            "total_tokens_used": self.total_tokens_used,
            "token_budget": self.token_budget,
            "pending_tool_calls": self.pending_tool_calls,
            "tool_results": self.tool_results,
            "current_response": self.current_response,
            "response_metadata": self.response_metadata,
            "should_continue": self.should_continue,
            "stop_reason": self.stop_reason,
            "use_cache": self.use_cache,
            "cache_metadata": self.cache_metadata,
            "graph_checkpoint_id": self.graph_checkpoint_id,
            "last_checkpoint_time": self.last_checkpoint_time.isoformat() if self.last_checkpoint_time else None,
            "error": self.error,
            "retry_count": self.retry_count,
            "long_term_summary": self.long_term_summary,
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any], messages: List[Message]) -> "WorkflowState":
        """
        Deserialize state from dictionary.
        
        Args:
            data: State dictionary
            messages: Full message list from database
            
        Returns:
            Reconstructed WorkflowState
        """
        state = cls(
            thread_id=data["thread_id"],
            messages=messages,
            iteration_count=data.get("iteration_count", 0),
            max_iterations=data.get("max_iterations", 10),
            total_tokens_used=data.get("total_tokens_used", 0),
            token_budget=data.get("token_budget", 100000),
            pending_tool_calls=data.get("pending_tool_calls", []),
            tool_results=data.get("tool_results", []),
            current_response=data.get("current_response"),
            response_metadata=data.get("response_metadata", {}),
            should_continue=data.get("should_continue", True),
            stop_reason=data.get("stop_reason"),
            use_cache=data.get("use_cache", False),
            cache_metadata=data.get("cache_metadata", {}),
            graph_checkpoint_id=data.get("graph_checkpoint_id"),
            error=data.get("error"),
            retry_count=data.get("retry_count", 0),
            long_term_summary=data.get("long_term_summary"),
        )
        
        # Reconstruct short-term context (last 20 messages)
        state.short_term_context = messages[-20:] if len(messages) > 20 else messages.copy()
        
        if data.get("last_checkpoint_time"):
            state.last_checkpoint_time = datetime.fromisoformat(data["last_checkpoint_time"])
        
        return state
