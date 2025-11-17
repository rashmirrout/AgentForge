"""
Unit tests for workflow components.

Tests the LangGraph-based agentic workflow system including state management,
context management, and graph execution.
"""

import pytest
import asyncio
from datetime import datetime
from unittest.mock import Mock, AsyncMock, patch

from src.workflows.workflow_state import WorkflowState
from src.workflows.context_manager import ContextManager
from src.workflows.workflow_manager import WorkflowManager
from src.database.models import Message, MessageRole, LLMProvider, ProviderType


class TestWorkflowState:
    """Test WorkflowState data model."""
    
    def test_workflow_state_creation(self):
        """Test creating a new workflow state."""
        state = WorkflowState(thread_id="test-123")
        
        assert state.thread_id == "test-123"
        assert state.iteration_count == 0
        assert state.max_iterations == 10
        assert len(state.messages) == 0
        assert state.should_continue == True
    
    def test_add_message(self):
        """Test adding messages to state."""
        state = WorkflowState(thread_id="test-123")
        
        msg = Message(
            thread_id="test-123",
            role=MessageRole.USER,
            content="Hello",
            token_count=5
        )
        
        state.add_message(msg)
        
        assert len(state.messages) == 1
        assert len(state.short_term_context) == 1
        assert state.total_tokens_used == 5
    
    def test_short_term_context_limit(self):
        """Test that short-term context is limited to 20 messages."""
        state = WorkflowState(thread_id="test-123")
        
        # Add 25 messages
        for i in range(25):
            msg = Message(
                thread_id="test-123",
                role=MessageRole.USER,
                content=f"Message {i}",
                token_count=10
            )
            state.add_message(msg)
        
        assert len(state.messages) == 25
        assert len(state.short_term_context) == 20
        assert state.short_term_context[0].content == "Message 5"
    
    def test_iteration_limit(self):
        """Test that iteration limit is enforced."""
        state = WorkflowState(thread_id="test-123", max_iterations=5)
        
        # Increment iterations
        for i in range(5):
            state.increment_iteration()
            assert state.can_continue_iteration() == (i < 4)
        
        assert state.iteration_count == 5
        assert state.can_continue_iteration() == False
        assert state.stop_reason == "max_iterations_reached"
    
    def test_token_budget_enforcement(self):
        """Test that token budget is enforced."""
        state = WorkflowState(thread_id="test-123", token_budget=100)
        
        # Add messages that exceed budget
        for i in range(15):
            msg = Message(
                thread_id="test-123",
                role=MessageRole.USER,
                content=f"Message {i}",
                token_count=10
            )
            state.add_message(msg)
        
        assert state.total_tokens_used == 150
        assert state.can_continue_iteration() == False
        assert state.stop_reason == "token_budget_exceeded"
    
    def test_tool_call_management(self):
        """Test adding and clearing tool calls."""
        state = WorkflowState(thread_id="test-123")
        
        state.add_tool_call("read_file", {"path": "test.txt"})
        state.add_tool_call("write_file", {"path": "out.txt", "content": "data"})
        
        assert len(state.pending_tool_calls) == 2
        
        state.clear_pending_tools()
        assert len(state.pending_tool_calls) == 0
    
    def test_tool_result_tracking(self):
        """Test tracking tool execution results."""
        state = WorkflowState(thread_id="test-123")
        
        state.add_tool_result("read_file", {"content": "file data"}, True)
        state.add_tool_result("write_file", {"error": "permission denied"}, False)
        
        assert len(state.tool_results) == 2
        assert state.tool_results[0]["success"] == True
        assert state.tool_results[1]["success"] == False
    
    def test_state_serialization(self):
        """Test state serialization to dict."""
        state = WorkflowState(thread_id="test-123")
        state.increment_iteration()
        state.add_tool_call("test_tool", {"arg": "value"})
        
        data = state.to_dict()
        
        assert data["thread_id"] == "test-123"
        assert data["iteration_count"] == 1
        assert len(data["pending_tool_calls"]) == 1
        assert data["max_iterations"] == 10
    
    def test_state_deserialization(self):
        """Test state deserialization from dict."""
        messages = [
            Message(
                thread_id="test-123",
                role=MessageRole.USER,
                content="Hello",
                token_count=5
            )
        ]
        
        data = {
            "thread_id": "test-123",
            "iteration_count": 2,
            "max_iterations": 10,
            "total_tokens_used": 50,
            "token_budget": 100000,
            "should_continue": True,
            "stop_reason": None,
        }
        
        state = WorkflowState.from_dict(data, messages)
        
        assert state.thread_id == "test-123"
        assert state.iteration_count == 2
        assert len(state.messages) == 1
        assert len(state.short_term_context) == 1


class TestContextManager:
    """Test ContextManager for memory management."""
    
    @pytest.fixture
    def mock_llm_manager(self):
        """Create mock LLM manager."""
        llm = Mock()
        llm.count_tokens = lambda text: len(text) // 4
        return llm
    
    def test_context_manager_creation(self, mock_llm_manager):
        """Test creating context manager."""
        cm = ContextManager(mock_llm_manager, max_short_term=20)
        assert cm.max_short_term == 20
    
    def test_prepare_context_short_term_only(self, mock_llm_manager):
        """Test context preparation with only short-term messages."""
        cm = ContextManager(mock_llm_manager, max_short_term=20)
        
        messages = [
            Message(
                thread_id="test",
                role=MessageRole.USER,
                content="Message " + str(i),
                token_count=10
            )
            for i in range(15)
        ]
        
        short_term, summary, tokens = cm.prepare_context(messages)
        
        assert len(short_term) == 15
        assert summary is None
        assert tokens == 150
    
    def test_prepare_context_with_summary(self, mock_llm_manager):
        """Test context preparation with long-term summary."""
        cm = ContextManager(mock_llm_manager, max_short_term=20)
        
        messages = [
            Message(
                thread_id="test",
                role=MessageRole.USER,
                content="Message " + str(i),
                token_count=10
            )
            for i in range(30)
        ]
        
        short_term, summary, tokens = cm.prepare_context(messages)
        
        assert len(short_term) == 20
        assert summary is not None
        assert "Previous conversation" in summary
    
    def test_token_estimation(self, mock_llm_manager):
        """Test token count estimation."""
        cm = ContextManager(mock_llm_manager)
        
        messages = [
            Message(
                thread_id="test",
                role=MessageRole.USER,
                content="Test",
                token_count=5
            )
            for _ in range(10)
        ]
        
        tokens = cm.estimate_tokens(messages)
        assert tokens == 50
    
    def test_budget_checking(self, mock_llm_manager):
        """Test token budget checking."""
        cm = ContextManager(mock_llm_manager)
        
        assert cm.is_within_budget(800, 1000, 0.8) == False
        assert cm.is_within_budget(700, 1000, 0.8) == True
        assert cm.is_within_budget(500, 1000, 0.8) == True
    
    def test_cache_benefit_calculation(self, mock_llm_manager):
        """Test cache benefit calculation."""
        cm = ContextManager(mock_llm_manager)
        
        benefit = cm.calculate_cache_benefit(
            message_count=20,
            avg_tokens_per_message=50
        )
        
        assert benefit["total_tokens"] == 1000
        assert benefit["cache_eligible_tokens"] == 700
        assert benefit["estimated_token_savings"] == 630
        assert benefit["cache_recommended"] == True


@pytest.mark.asyncio
class TestWorkflowManager:
    """Test WorkflowManager integration."""
    
    @pytest.fixture
    def mock_components(self):
        """Create mock components."""
        llm_manager = Mock()
        llm_manager.count_tokens = lambda text: len(text) // 4
        llm_manager.current_provider = None
        
        mcp_client = Mock()
        mcp_client.get_connected_servers = Mock(return_value=[])
        mcp_client.get_all_tools = Mock(return_value={})
        
        db_manager = AsyncMock()
        db_manager.create_conversation_thread = AsyncMock(return_value="thread-123")
        db_manager.get_messages_for_thread = AsyncMock(return_value=[])
        db_manager.create_message = AsyncMock(return_value="msg-123")
        db_manager.get_conversation_thread = AsyncMock(return_value=None)
        
        return llm_manager, mcp_client, db_manager
    
    async def test_workflow_manager_creation(self, mock_components):
        """Test creating workflow manager."""
        llm_manager, mcp_client, db_manager = mock_components
        
        wm = WorkflowManager(llm_manager, mcp_client, db_manager)
        
        assert wm.llm_manager == llm_manager
        assert wm.mcp_client == mcp_client
        assert wm.db_manager == db_manager
        assert wm.context_manager is not None
        assert wm.graph_builder is not None
    
    async def test_create_thread(self, mock_components):
        """Test creating a conversation thread."""
        llm_manager, mcp_client, db_manager = mock_components
        
        wm = WorkflowManager(llm_manager, mcp_client, db_manager)
        
        provider = LLMProvider(
            id=1,
            name="Test Provider",
            api_endpoint="http://test",
            encrypted_api_key=b"encrypted",
            model_name="test-model",
            provider_type=ProviderType.OPENAI
        )
        
        thread_id = await wm.create_thread("Test Thread", provider)
        
        assert thread_id == "thread-123"
        db_manager.create_conversation_thread.assert_called_once()
    
    async def test_get_thread_messages(self, mock_components):
        """Test getting thread messages."""
        llm_manager, mcp_client, db_manager = mock_components
        
        wm = WorkflowManager(llm_manager, mcp_client, db_manager)
        
        await wm.get_thread_messages("thread-123")
        
        db_manager.get_messages_for_thread.assert_called_once_with("thread-123")
    
    async def test_set_llm_provider(self, mock_components):
        """Test setting LLM provider."""
        llm_manager, mcp_client, db_manager = mock_components
        llm_manager.set_provider = Mock()
        
        wm = WorkflowManager(llm_manager, mcp_client, db_manager)
        
        provider = LLMProvider(
            id=1,
            name="Test Provider",
            api_endpoint="http://test",
            encrypted_api_key=b"encrypted",
            model_name="test-model",
            provider_type=ProviderType.OPENAI
        )
        
        wm.set_llm_provider(provider)
        
        llm_manager.set_provider.assert_called_once_with(provider)


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
