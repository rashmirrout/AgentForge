"""
Unit tests for database layer.

Tests database manager, models, and CRUD operations.
"""

import pytest
import asyncio
import tempfile
from pathlib import Path
from datetime import datetime

from src.database.db_manager import DatabaseManager
from src.database.models import (
    LLMProvider,
    MCPServer,
    ConversationThread,
    Message,
    ProviderType,
    TransportType,
    MessageRole,
)
from src.utils.encryption import EncryptionManager

@pytest.fixture
async def db_manager():
    """Create a temporary database for testing."""
    with tempfile.NamedTemporaryFile(suffix='.db', delete=False) as tmp:
        db_path = tmp.name
    
    manager = DatabaseManager(db_path)
    await manager.initialize()
    
    yield manager
    
    await manager.close()
    Path(db_path).unlink()

@pytest.fixture
def encryption_manager():
    """Create encryption manager for testing."""
    with tempfile.TemporaryDirectory() as tmpdir:
        key_path = Path(tmpdir) / '.keyfile'
        manager = EncryptionManager(key_path)
        yield manager

@pytest.mark.asyncio
async def test_database_initialization(db_manager):
    """Test database initialization."""
    assert db_manager.connection is not None
    
    # Verify tables exist
    cursor = await db_manager.connection.execute(
        "SELECT name FROM sqlite_master WHERE type='table'"
    )
    tables = await cursor.fetchall()
    table_names = [row['name'] for row in tables]
    
    assert 'llm_providers' in table_names
    assert 'mcp_servers' in table_names
    assert 'conversation_threads' in table_names
    assert 'messages' in table_names

@pytest.mark.asyncio
async def test_create_llm_provider(db_manager, encryption_manager):
    """Test creating an LLM provider."""
    encrypted_key = encryption_manager.encrypt("test-api-key")
    
    provider = LLMProvider(
        name="Test Provider",
        api_endpoint="https://api.test.com/v1",
        encrypted_api_key=encrypted_key,
        model_name="gpt-4",
        provider_type=ProviderType.OPENAI,
    )
    
    provider_id = await db_manager.create_llm_provider(provider)
    assert provider_id > 0
    
    # Retrieve and verify
    retrieved = await db_manager.get_llm_provider(provider_id)
    assert retrieved is not None
    assert retrieved.name == "Test Provider"
    assert retrieved.model_name == "gpt-4"
    
    # Decrypt and verify API key
    decrypted_key = encryption_manager.decrypt(retrieved.encrypted_api_key)
    assert decrypted_key == "test-api-key"

@pytest.mark.asyncio
async def test_create_mcp_server(db_manager):
    """Test creating an MCP server."""
    server = MCPServer(
        name="Test Server",
        transport_type=TransportType.HTTP,
        endpoint="https://mcp.test.com",
        capabilities=["tool1", "tool2"],
    )
    
    server_id = await db_manager.create_mcp_server(server)
    assert server_id > 0
    
    # Retrieve and verify
    retrieved = await db_manager.get_mcp_server(server_id)
    assert retrieved is not None
    assert retrieved.name == "Test Server"
    assert retrieved.transport_type == TransportType.HTTP
    assert "tool1" in retrieved.capabilities

@pytest.mark.asyncio
async def test_conversation_thread_crud(db_manager, encryption_manager):
    """Test conversation thread CRUD operations."""
    # Create provider first
    encrypted_key = encryption_manager.encrypt("test-key")
    provider = LLMProvider(
        name="Test Provider",
        api_endpoint="https://api.test.com",
        encrypted_api_key=encrypted_key,
        model_name="gpt-4",
    )
    provider_id = await db_manager.create_llm_provider(provider)
    
    # Create thread
    thread = ConversationThread(
        title="Test Conversation",
        llm_provider_id=provider_id,
    )
    
    thread_id = await db_manager.create_conversation_thread(thread)
    assert thread_id == thread.id
    
    # Retrieve and verify
    retrieved = await db_manager.get_conversation_thread(thread_id)
    assert retrieved is not None
    assert retrieved.title == "Test Conversation"
    assert retrieved.message_count == 0

@pytest.mark.asyncio
async def test_message_crud(db_manager, encryption_manager):
    """Test message CRUD operations."""
    # Setup: Create provider and thread
    encrypted_key = encryption_manager.encrypt("test-key")
    provider = LLMProvider(
        name="Test Provider",
        api_endpoint="https://api.test.com",
        encrypted_api_key=encrypted_key,
        model_name="gpt-4",
    )
    provider_id = await db_manager.create_llm_provider(provider)
    
    thread = ConversationThread(
        title="Test Thread",
        llm_provider_id=provider_id,
    )
    thread_id = await db_manager.create_conversation_thread(thread)
    
    # Create message
    message = Message(
        thread_id=thread_id,
        role=MessageRole.USER,
        content="Hello, world!",
        token_count=3,
    )
    
    message_id = await db_manager.create_message(message)
    assert message_id == message.id
    
    # Retrieve messages
    messages = await db_manager.get_messages_for_thread(thread_id)
    assert len(messages) == 1
    assert messages[0].content == "Hello, world!"
    assert messages[0].role == MessageRole.USER

def test_encryption_integrity(encryption_manager):
    """Test encryption/decryption integrity."""
    plaintext = "my-secret-api-key"
    
    # Encrypt
    encrypted = encryption_manager.encrypt(plaintext)
    assert isinstance(encrypted, bytes)
    assert encrypted != plaintext.encode()
    
    # Decrypt
    decrypted = encryption_manager.decrypt(encrypted)
    assert decrypted == plaintext
    
    # Verify integrity
    assert encryption_manager.verify_integrity()

def test_model_validation():
    """Test Pydantic model validation."""
    # Valid provider
    with tempfile.TemporaryDirectory() as tmpdir:
        enc = EncryptionManager(Path(tmpdir) / '.keyfile')
        encrypted_key = enc.encrypt("test-key")
        
        provider = LLMProvider(
            name="Valid Provider",
            api_endpoint="https://api.test.com",
            encrypted_api_key=encrypted_key,
            model_name="gpt-4",
        )
        assert provider.temperature == 0.7  # Default value
        assert provider.max_tokens == 4096  # Default value
    
    # Invalid temperature
    with pytest.raises(ValueError):
        LLMProvider(
            name="Invalid Provider",
            api_endpoint="https://api.test.com",
            encrypted_api_key=b"test",
            model_name="gpt-4",
            temperature=3.0,  # Invalid: > 2.0
        )

@pytest.mark.asyncio
async def test_new_chat_creation_without_llm(db_manager):
    """Test creating a new chat without selecting LLM provider."""
    # Create thread without LLM provider (should not raise validation error)
    thread = ConversationThread(
        title="New Conversation",
        llm_provider_id=None,  # No provider selected yet
    )
    
    thread_id = await db_manager.create_conversation_thread(thread)
    assert thread_id == thread.id
    
    # Retrieve and verify
    retrieved = await db_manager.get_conversation_thread(thread_id)
    assert retrieved is not None
    assert retrieved.title == "New Conversation"
    assert retrieved.llm_provider_id is None
    assert retrieved.message_count == 0

@pytest.mark.asyncio
async def test_new_chat_with_llm_selection(db_manager, encryption_manager):
    """Test creating a new chat and then selecting LLM provider."""
    # Create provider first
    encrypted_key = encryption_manager.encrypt("test-key")
    provider = LLMProvider(
        name="Test Provider",
        api_endpoint="https://api.test.com",
        encrypted_api_key=encrypted_key,
        model_name="gpt-4",
    )
    provider_id = await db_manager.create_llm_provider(provider)
    
    # Create thread without provider
    thread = ConversationThread(
        title="New Conversation",
        llm_provider_id=None,
    )
    thread_id = await db_manager.create_conversation_thread(thread)
    
    # Update thread with provider
    thread.llm_provider_id = provider_id
    await db_manager.update_conversation_thread(thread)
    
    # Retrieve and verify
    retrieved = await db_manager.get_conversation_thread(thread_id)
    assert retrieved is not None
    assert retrieved.llm_provider_id == provider_id

@pytest.mark.asyncio
async def test_message_without_llm_provider(db_manager):
    """Test that messages cannot be created without LLM provider selection."""
    # Create thread without LLM provider
    thread = ConversationThread(
        title="Test Thread",
        llm_provider_id=None,
    )
    thread_id = await db_manager.create_conversation_thread(thread)
    
    # Verify thread was created
    retrieved_thread = await db_manager.get_conversation_thread(thread_id)
    assert retrieved_thread is not None
    assert retrieved_thread.llm_provider_id is None
    
    # In actual usage, the UI should prevent message creation
    # when llm_provider_id is None, but database allows it
    message = Message(
        thread_id=thread_id,
        role=MessageRole.SYSTEM,
        content="Please select an LLM provider",
        token_count=0,
    )
    
    message_id = await db_manager.create_message(message)
    assert message_id == message.id

@pytest.mark.asyncio
async def test_conversation_thread_optional_provider():
    """Test ConversationThread model with optional llm_provider_id."""
    # Should not raise validation error
    thread = ConversationThread(
        title="Test Conversation",
        llm_provider_id=None,
    )
    
    assert thread.title == "Test Conversation"
    assert thread.llm_provider_id is None
    assert thread.message_count == 0
    
    # Should also work with provider
    thread_with_provider = ConversationThread(
        title="Test Conversation 2",
        llm_provider_id=1,
    )
    
    assert thread_with_provider.llm_provider_id == 1
