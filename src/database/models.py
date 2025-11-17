"""
Pydantic models for AgentForge database entities.

These models provide type-safe validation for all database operations
and ensure data integrity throughout the application.
"""

from datetime import datetime
from typing import Optional, List, Dict, Any
from enum import Enum
from pydantic import BaseModel, Field, field_validator
import uuid


class TransportType(str, Enum):
    """MCP server transport mechanism types."""
    SSE = "sse"
    HTTP = "http"
    STDIO = "stdio"


class ProviderType(str, Enum):
    """LLM provider types."""
    OPENAI = "openai"
    ANTHROPIC = "anthropic"
    GEMINI = "gemini"
    AZURE = "azure"
    OPENROUTER = "openrouter"
    CUSTOM = "custom"


class MessageRole(str, Enum):
    """Message role types."""
    USER = "user"
    ASSISTANT = "assistant"
    SYSTEM = "system"
    TOOL = "tool"


class ToolExecutionStatus(str, Enum):
    """Tool execution status types."""
    PENDING = "pending"
    RUNNING = "running"
    SUCCESS = "success"
    ERROR = "error"
    CANCELLED = "cancelled"


class LLMProvider(BaseModel):
    """LLM provider configuration model."""
    id: Optional[int] = None
    name: str = Field(..., min_length=1, max_length=100)
    api_endpoint: str = Field(..., min_length=1)
    encrypted_api_key: bytes
    model_name: str = Field(..., min_length=1)
    temperature: float = Field(default=0.7, ge=0.0, le=2.0)
    max_tokens: int = Field(default=4096, gt=0)
    top_p: float = Field(default=1.0, ge=0.0, le=1.0)
    provider_type: ProviderType = ProviderType.CUSTOM
    supports_streaming: bool = True
    supports_caching: bool = False
    is_active: bool = True
    created_at: datetime = Field(default_factory=datetime.now)

    @field_validator('encrypted_api_key')
    @classmethod
    def validate_encrypted_key(cls, v: bytes) -> bytes:
        """Ensure encrypted key is not empty."""
        if not v or len(v) == 0:
            raise ValueError("Encrypted API key cannot be empty")
        return v


class MCPServer(BaseModel):
    """MCP server configuration model."""
    id: Optional[int] = None
    name: str = Field(..., min_length=1, max_length=100)
    transport_type: TransportType
    endpoint: Optional[str] = None  # URL for SSE/HTTP
    command: Optional[str] = None  # Executable path for Stdio
    args: Optional[List[str]] = Field(default_factory=list)
    env_vars: Optional[Dict[str, str]] = Field(default_factory=dict)
    capabilities: List[str] = Field(default_factory=list)
    is_enabled: bool = True
    connection_timeout_ms: int = Field(default=5000, gt=0)
    created_at: datetime = Field(default_factory=datetime.now)

    @field_validator('endpoint')
    @classmethod
    def validate_endpoint_for_transport(cls, v: Optional[str], info) -> Optional[str]:
        """Ensure endpoint is provided for SSE/HTTP transports."""
        if 'transport_type' in info.data:
            transport = info.data['transport_type']
            if transport in [TransportType.SSE, TransportType.HTTP] and not v:
                raise ValueError(f"Endpoint required for {transport} transport")
        return v

    @field_validator('command')
    @classmethod
    def validate_command_for_stdio(cls, v: Optional[str], info) -> Optional[str]:
        """Ensure command is provided for Stdio transport."""
        if 'transport_type' in info.data:
            transport = info.data['transport_type']
            if transport == TransportType.STDIO and not v:
                raise ValueError("Command required for Stdio transport")
        return v


class MCPTool(BaseModel):
    """MCP tool registry model."""
    id: Optional[int] = None
    server_id: int
    tool_name: str = Field(..., min_length=1)
    description: Optional[str] = None
    input_schema: Dict[str, Any] = Field(default_factory=dict)
    requires_approval: bool = False
    is_enabled: bool = True


class ConversationThread(BaseModel):
    """Conversation thread model."""
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    title: str = Field(..., min_length=1, max_length=200)
    llm_provider_id: Optional[int] = None  # Can be set later when first message is sent
    created_at: datetime = Field(default_factory=datetime.now)
    updated_at: datetime = Field(default_factory=datetime.now)
    message_count: int = Field(default=0, ge=0)
    total_tokens_used: int = Field(default=0, ge=0)


class Message(BaseModel):
    """Message model with branching support."""
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    thread_id: str
    role: MessageRole
    content: str
    metadata: Optional[Dict[str, Any]] = Field(default_factory=dict)
    token_count: Optional[int] = Field(default=0, ge=0)
    created_at: datetime = Field(default_factory=datetime.now)
    parent_message_id: Optional[str] = None  # For conversation branching


class GraphCheckpoint(BaseModel):
    """LangGraph state checkpoint model."""
    thread_id: str
    checkpoint_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    state_data: Dict[str, Any]
    created_at: datetime = Field(default_factory=datetime.now)


class ToolExecution(BaseModel):
    """Tool execution audit trail model."""
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    message_id: str
    tool_name: str
    input_params: Dict[str, Any] = Field(default_factory=dict)
    output_result: Optional[Dict[str, Any]] = None
    execution_time_ms: Optional[int] = Field(default=0, ge=0)
    status: ToolExecutionStatus = ToolExecutionStatus.PENDING
    error_message: Optional[str] = None
    created_at: datetime = Field(default_factory=datetime.now)


class CacheMetric(BaseModel):
    """Cache performance metrics model."""
    id: Optional[int] = None
    thread_id: str
    cache_tokens_used: int = Field(default=0, ge=0)
    cache_tokens_saved: int = Field(default=0, ge=0)
    cost_before: float = Field(default=0.0, ge=0.0)
    cost_after: float = Field(default=0.0, ge=0.0)
    cache_hit_rate: float = Field(default=0.0, ge=0.0, le=1.0)
    recorded_at: datetime = Field(default_factory=datetime.now)


class AppSetting(BaseModel):
    """Application settings model."""
    key: str = Field(..., min_length=1)
    value: str
    updated_at: datetime = Field(default_factory=datetime.now)
