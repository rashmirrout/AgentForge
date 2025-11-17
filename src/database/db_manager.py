"""
Database manager for AgentForge SQLite database.

This module provides async database operations with connection pooling,
transaction management, and CRUD operations for all entities.
"""

import aiosqlite
import json
import logging
from pathlib import Path
from typing import Optional, List, Dict, Any
from datetime import datetime

from .schema import (
    ALL_TABLES,
    CREATE_INDEXES,
    DEFAULT_SETTINGS,
    SCHEMA_VERSION,
)
from .models import (
    LLMProvider,
    MCPServer,
    MCPTool,
    ConversationThread,
    Message,
    GraphCheckpoint,
    ToolExecution,
    CacheMetric,
    AppSetting,
)

logger = logging.getLogger(__name__)


class DatabaseManager:
    """
    Manages all database operations for AgentForge.
    
    Provides async CRUD operations, connection pooling, and transaction
    management for the embedded SQLite database.
    """
    
    def __init__(self, db_path: str = "agentforge.db"):
        """
        Initialize database manager.
        
        Args:
            db_path: Path to SQLite database file
        """
        self.db_path = Path(db_path)
        self.connection: Optional[aiosqlite.Connection] = None
        
    async def initialize(self) -> None:
        """Initialize database connection and create schema if needed."""
        try:
            # Create database file if it doesn't exist
            self.db_path.parent.mkdir(parents=True, exist_ok=True)
            
            # Connect to database
            self.connection = await aiosqlite.connect(str(self.db_path))
            self.connection.row_factory = aiosqlite.Row
            
            # Enable foreign keys
            await self.connection.execute("PRAGMA foreign_keys = ON;")
            
            # Create tables
            await self._create_tables()
            
            # Create indexes
            await self._create_indexes()
            
            # Initialize default settings
            await self._initialize_default_settings()
            
            # Set schema version
            await self._set_schema_version()
            
            await self.connection.commit()
            
            logger.info(f"Database initialized at {self.db_path}")
            
        except Exception as e:
            logger.error(f"Failed to initialize database: {e}")
            raise
    
    async def _create_tables(self) -> None:
        """Create all database tables."""
        for table_sql in ALL_TABLES:
            await self.connection.execute(table_sql)
    
    async def _create_indexes(self) -> None:
        """Create all database indexes."""
        for index_sql in CREATE_INDEXES:
            await self.connection.execute(index_sql)
    
    async def _initialize_default_settings(self) -> None:
        """Initialize default application settings."""
        for key, value in DEFAULT_SETTINGS.items():
            await self.connection.execute(
                """
                INSERT OR IGNORE INTO app_settings (key, value)
                VALUES (?, ?)
                """,
                (key, value)
            )
    
    async def _set_schema_version(self) -> None:
        """Set current schema version."""
        await self.connection.execute(
            """
            INSERT OR REPLACE INTO schema_version (version)
            VALUES (?)
            """,
            (SCHEMA_VERSION,)
        )
    
    async def close(self) -> None:
        """Close database connection."""
        if self.connection:
            await self.connection.close()
            logger.info("Database connection closed")
    
    # LLM Provider CRUD operations
    
    async def create_llm_provider(self, provider: LLMProvider) -> int:
        """Create a new LLM provider configuration."""
        cursor = await self.connection.execute(
            """
            INSERT INTO llm_providers (
                name, api_endpoint, encrypted_api_key, model_name,
                temperature, max_tokens, top_p, provider_type,
                supports_streaming, supports_caching, is_active
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                provider.name,
                provider.api_endpoint,
                provider.encrypted_api_key,
                provider.model_name,
                provider.temperature,
                provider.max_tokens,
                provider.top_p,
                provider.provider_type.value,
                provider.supports_streaming,
                provider.supports_caching,
                provider.is_active,
            )
        )
        await self.connection.commit()
        return cursor.lastrowid
    
    async def get_llm_provider(self, provider_id: int) -> Optional[LLMProvider]:
        """Get LLM provider by ID."""
        cursor = await self.connection.execute(
            "SELECT * FROM llm_providers WHERE id = ?",
            (provider_id,)
        )
        row = await cursor.fetchone()
        if row:
            return LLMProvider(**dict(row))
        return None
    
    async def get_all_llm_providers(self, active_only: bool = False) -> List[LLMProvider]:
        """Get all LLM providers."""
        query = "SELECT * FROM llm_providers"
        if active_only:
            query += " WHERE is_active = 1"
        query += " ORDER BY created_at DESC"
        
        cursor = await self.connection.execute(query)
        rows = await cursor.fetchall()
        return [LLMProvider(**dict(row)) for row in rows]
    
    async def update_llm_provider(self, provider: LLMProvider) -> None:
        """Update LLM provider configuration."""
        await self.connection.execute(
            """
            UPDATE llm_providers
            SET name = ?, api_endpoint = ?, encrypted_api_key = ?,
                model_name = ?, temperature = ?, max_tokens = ?,
                top_p = ?, provider_type = ?, supports_streaming = ?,
                supports_caching = ?, is_active = ?
            WHERE id = ?
            """,
            (
                provider.name,
                provider.api_endpoint,
                provider.encrypted_api_key,
                provider.model_name,
                provider.temperature,
                provider.max_tokens,
                provider.top_p,
                provider.provider_type.value,
                provider.supports_streaming,
                provider.supports_caching,
                provider.is_active,
                provider.id,
            )
        )
        await self.connection.commit()
    
    async def delete_llm_provider(self, provider_id: int) -> None:
        """Delete LLM provider."""
        await self.connection.execute(
            "DELETE FROM llm_providers WHERE id = ?",
            (provider_id,)
        )
        await self.connection.commit()
    
    # MCP Server CRUD operations
    
    async def create_mcp_server(self, server: MCPServer) -> int:
        """Create a new MCP server configuration."""
        cursor = await self.connection.execute(
            """
            INSERT INTO mcp_servers (
                name, transport_type, endpoint, command, args,
                env_vars, capabilities, is_enabled, connection_timeout_ms
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                server.name,
                server.transport_type.value,
                server.endpoint,
                server.command,
                json.dumps(server.args),
                json.dumps(server.env_vars),
                json.dumps(server.capabilities),
                server.is_enabled,
                server.connection_timeout_ms,
            )
        )
        await self.connection.commit()
        return cursor.lastrowid
    
    async def get_mcp_server(self, server_id: int) -> Optional[MCPServer]:
        """Get MCP server by ID."""
        cursor = await self.connection.execute(
            "SELECT * FROM mcp_servers WHERE id = ?",
            (server_id,)
        )
        row = await cursor.fetchone()
        if row:
            data = dict(row)
            data['args'] = json.loads(data['args']) if data['args'] else []
            data['env_vars'] = json.loads(data['env_vars']) if data['env_vars'] else {}
            data['capabilities'] = json.loads(data['capabilities']) if data['capabilities'] else []
            return MCPServer(**data)
        return None
    
    async def get_all_mcp_servers(self, enabled_only: bool = False) -> List[MCPServer]:
        """Get all MCP servers."""
        query = "SELECT * FROM mcp_servers"
        if enabled_only:
            query += " WHERE is_enabled = 1"
        query += " ORDER BY created_at DESC"
        
        cursor = await self.connection.execute(query)
        rows = await cursor.fetchall()
        
        servers = []
        for row in rows:
            data = dict(row)
            data['args'] = json.loads(data['args']) if data['args'] else []
            data['env_vars'] = json.loads(data['env_vars']) if data['env_vars'] else {}
            data['capabilities'] = json.loads(data['capabilities']) if data['capabilities'] else []
            servers.append(MCPServer(**data))
        
        return servers
    
    # Conversation Thread CRUD operations
    
    async def create_conversation_thread(self, thread: ConversationThread) -> str:
        """Create a new conversation thread."""
        await self.connection.execute(
            """
            INSERT INTO conversation_threads (
                id, title, llm_provider_id, created_at, updated_at,
                message_count, total_tokens_used
            ) VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                thread.id,
                thread.title,
                thread.llm_provider_id,
                thread.created_at,
                thread.updated_at,
                thread.message_count,
                thread.total_tokens_used,
            )
        )
        await self.connection.commit()
        return thread.id
    
    async def get_conversation_thread(self, thread_id: str) -> Optional[ConversationThread]:
        """Get conversation thread by ID."""
        cursor = await self.connection.execute(
            "SELECT * FROM conversation_threads WHERE id = ?",
            (thread_id,)
        )
        row = await cursor.fetchone()
        if row:
            return ConversationThread(**dict(row))
        return None
    
    async def get_all_conversation_threads(self, limit: int = 50) -> List[ConversationThread]:
        """Get all conversation threads ordered by most recent."""
        cursor = await self.connection.execute(
            """
            SELECT * FROM conversation_threads
            ORDER BY updated_at DESC
            LIMIT ?
            """,
            (limit,)
        )
        rows = await cursor.fetchall()
        return [ConversationThread(**dict(row)) for row in rows]
    
    async def update_conversation_thread(self, thread: ConversationThread) -> None:
        """Update conversation thread."""
        await self.connection.execute(
            """
            UPDATE conversation_threads
            SET title = ?, llm_provider_id = ?, updated_at = ?, message_count = ?, total_tokens_used = ?
            WHERE id = ?
            """,
            (
                thread.title,
                thread.llm_provider_id,
                datetime.now(),
                thread.message_count,
                thread.total_tokens_used,
                thread.id,
            )
        )
        await self.connection.commit()
    
    # Message CRUD operations
    
    async def create_message(self, message: Message) -> str:
        """Create a new message."""
        await self.connection.execute(
            """
            INSERT INTO messages (
                id, thread_id, role, content, metadata,
                token_count, created_at, parent_message_id
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                message.id,
                message.thread_id,
                message.role.value,
                message.content,
                json.dumps(message.metadata),
                message.token_count,
                message.created_at,
                message.parent_message_id,
            )
        )
        await self.connection.commit()
        return message.id
    
    async def get_messages_for_thread(
        self,
        thread_id: str,
        limit: Optional[int] = None
    ) -> List[Message]:
        """Get all messages for a conversation thread."""
        query = """
            SELECT * FROM messages
            WHERE thread_id = ?
            ORDER BY created_at ASC
        """
        params = [thread_id]
        
        if limit:
            query += " LIMIT ?"
            params.append(limit)
        
        cursor = await self.connection.execute(query, params)
        rows = await cursor.fetchall()
        
        messages = []
        for row in rows:
            data = dict(row)
            data['metadata'] = json.loads(data['metadata']) if data['metadata'] else {}
            messages.append(Message(**data))
        
        return messages
    
    # Settings operations
    
    async def get_setting(self, key: str) -> Optional[str]:
        """Get application setting value."""
        cursor = await self.connection.execute(
            "SELECT value FROM app_settings WHERE key = ?",
            (key,)
        )
        row = await cursor.fetchone()
        return row['value'] if row else None
    
    async def set_setting(self, key: str, value: str) -> None:
        """Set application setting value."""
        await self.connection.execute(
            """
            INSERT OR REPLACE INTO app_settings (key, value, updated_at)
            VALUES (?, ?, ?)
            """,
            (key, value, datetime.now())
        )
        await self.connection.commit()
    
    # Graph Checkpoint CRUD operations
    
    async def create_checkpoint(self, checkpoint: GraphCheckpoint) -> str:
        """Create a new workflow checkpoint."""
        await self.connection.execute(
            """
            INSERT INTO graph_checkpoints (
                thread_id, checkpoint_id, state_data, created_at
            ) VALUES (?, ?, ?, ?)
            """,
            (
                checkpoint.thread_id,
                checkpoint.checkpoint_id,
                json.dumps(checkpoint.state_data),
                checkpoint.created_at,
            )
        )
        await self.connection.commit()
        return checkpoint.checkpoint_id
    
    async def get_latest_checkpoint(self, thread_id: str) -> Optional[GraphCheckpoint]:
        """Get the most recent checkpoint for a thread."""
        cursor = await self.connection.execute(
            """
            SELECT * FROM graph_checkpoints
            WHERE thread_id = ?
            ORDER BY created_at DESC
            LIMIT 1
            """,
            (thread_id,)
        )
        row = await cursor.fetchone()
        if row:
            data = dict(row)
            data['state_data'] = json.loads(data['state_data'])
            return GraphCheckpoint(**data)
        return None
    
    async def get_checkpoint(self, checkpoint_id: str) -> Optional[GraphCheckpoint]:
        """Get checkpoint by ID."""
        cursor = await self.connection.execute(
            """
            SELECT * FROM graph_checkpoints
            WHERE checkpoint_id = ?
            """,
            (checkpoint_id,)
        )
        row = await cursor.fetchone()
        if row:
            data = dict(row)
            data['state_data'] = json.loads(data['state_data'])
            return GraphCheckpoint(**data)
        return None
    
    # Tool Execution CRUD operations
    
    async def create_tool_execution(self, execution: ToolExecution) -> str:
        """Create a new tool execution record."""
        await self.connection.execute(
            """
            INSERT INTO tool_executions (
                id, message_id, tool_name, input_params,
                output_result, execution_time_ms, status, error_message
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                execution.id,
                execution.message_id,
                execution.tool_name,
                json.dumps(execution.input_params),
                json.dumps(execution.output_result) if execution.output_result else None,
                execution.execution_time_ms,
                execution.status.value,
                execution.error_message,
            )
        )
        await self.connection.commit()
        return execution.id
    
    async def get_tool_executions_for_message(self, message_id: str) -> List[ToolExecution]:
        """Get all tool executions for a message."""
        cursor = await self.connection.execute(
            """
            SELECT * FROM tool_executions
            WHERE message_id = ?
            ORDER BY created_at ASC
            """,
            (message_id,)
        )
        rows = await cursor.fetchall()
        
        executions = []
        for row in rows:
            data = dict(row)
            data['input_params'] = json.loads(data['input_params']) if data['input_params'] else {}
            data['output_result'] = json.loads(data['output_result']) if data['output_result'] else None
            executions.append(ToolExecution(**data))
        
        return executions
    
    # Cache Metrics CRUD operations
    
    async def create_cache_metric(self, metric: CacheMetric) -> int:
        """Create a new cache metric record."""
        cursor = await self.connection.execute(
            """
            INSERT INTO cache_metrics (
                thread_id, cache_tokens_used, cache_tokens_saved,
                cost_before, cost_after, cache_hit_rate
            ) VALUES (?, ?, ?, ?, ?, ?)
            """,
            (
                metric.thread_id,
                metric.cache_tokens_used,
                metric.cache_tokens_saved,
                metric.cost_before,
                metric.cost_after,
                metric.cache_hit_rate,
            )
        )
        await self.connection.commit()
        return cursor.lastrowid
    
    async def get_cache_metrics_for_thread(self, thread_id: str) -> List[CacheMetric]:
        """Get all cache metrics for a thread."""
        cursor = await self.connection.execute(
            """
            SELECT * FROM cache_metrics
            WHERE thread_id = ?
            ORDER BY recorded_at DESC
            """,
            (thread_id,)
        )
        rows = await cursor.fetchall()
        return [CacheMetric(**dict(row)) for row in rows]
