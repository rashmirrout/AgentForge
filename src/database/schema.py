"""
SQLite database schema definitions for AgentForge.

This module contains all SQL table creation statements and indexes
for the embedded SQLite database.
"""

# SQL Schema version for migration tracking
SCHEMA_VERSION = 1

# LLM Provider configurations table
CREATE_LLM_PROVIDERS_TABLE = """
CREATE TABLE IF NOT EXISTS llm_providers (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL UNIQUE,
    api_endpoint TEXT NOT NULL,
    encrypted_api_key BLOB NOT NULL,
    model_name TEXT NOT NULL,
    temperature REAL DEFAULT 0.7,
    max_tokens INTEGER DEFAULT 4096,
    top_p REAL DEFAULT 1.0,
    provider_type TEXT DEFAULT 'custom',
    supports_streaming BOOLEAN DEFAULT 1,
    supports_caching BOOLEAN DEFAULT 0,
    is_active BOOLEAN DEFAULT 1,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
"""

# MCP Server configurations table
CREATE_MCP_SERVERS_TABLE = """
CREATE TABLE IF NOT EXISTS mcp_servers (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL UNIQUE,
    transport_type TEXT NOT NULL CHECK(transport_type IN ('sse', 'http', 'stdio')),
    endpoint TEXT,
    command TEXT,
    args TEXT,
    env_vars TEXT,
    capabilities TEXT,
    is_enabled BOOLEAN DEFAULT 1,
    connection_timeout_ms INTEGER DEFAULT 5000,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
"""

# MCP Tools registry table
CREATE_MCP_TOOLS_TABLE = """
CREATE TABLE IF NOT EXISTS mcp_tools (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    server_id INTEGER NOT NULL,
    tool_name TEXT NOT NULL,
    description TEXT,
    input_schema TEXT,
    requires_approval BOOLEAN DEFAULT 0,
    is_enabled BOOLEAN DEFAULT 1,
    FOREIGN KEY (server_id) REFERENCES mcp_servers(id) ON DELETE CASCADE,
    UNIQUE(server_id, tool_name)
);
"""

# Conversation threads table
CREATE_CONVERSATION_THREADS_TABLE = """
CREATE TABLE IF NOT EXISTS conversation_threads (
    id TEXT PRIMARY KEY,
    title TEXT NOT NULL,
    llm_provider_id INTEGER,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    message_count INTEGER DEFAULT 0,
    total_tokens_used INTEGER DEFAULT 0,
    FOREIGN KEY (llm_provider_id) REFERENCES llm_providers(id)
);
"""

# Messages table with branching support
CREATE_MESSAGES_TABLE = """
CREATE TABLE IF NOT EXISTS messages (
    id TEXT PRIMARY KEY,
    thread_id TEXT NOT NULL,
    role TEXT NOT NULL CHECK(role IN ('user', 'assistant', 'system', 'tool')),
    content TEXT NOT NULL,
    metadata TEXT,
    token_count INTEGER DEFAULT 0,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    parent_message_id TEXT,
    FOREIGN KEY (thread_id) REFERENCES conversation_threads(id) ON DELETE CASCADE,
    FOREIGN KEY (parent_message_id) REFERENCES messages(id)
);
"""

# LangGraph state checkpoints table
CREATE_GRAPH_CHECKPOINTS_TABLE = """
CREATE TABLE IF NOT EXISTS graph_checkpoints (
    thread_id TEXT NOT NULL,
    checkpoint_id TEXT NOT NULL,
    state_data TEXT NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (thread_id, checkpoint_id),
    FOREIGN KEY (thread_id) REFERENCES conversation_threads(id) ON DELETE CASCADE
);
"""

# Tool execution audit trail table
CREATE_TOOL_EXECUTIONS_TABLE = """
CREATE TABLE IF NOT EXISTS tool_executions (
    id TEXT PRIMARY KEY,
    message_id TEXT NOT NULL,
    tool_name TEXT NOT NULL,
    input_params TEXT,
    output_result TEXT,
    execution_time_ms INTEGER DEFAULT 0,
    status TEXT DEFAULT 'pending' CHECK(status IN ('pending', 'running', 'success', 'error', 'cancelled')),
    error_message TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (message_id) REFERENCES messages(id) ON DELETE CASCADE
);
"""

# Cache performance metrics table
CREATE_CACHE_METRICS_TABLE = """
CREATE TABLE IF NOT EXISTS cache_metrics (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    thread_id TEXT NOT NULL,
    cache_tokens_used INTEGER DEFAULT 0,
    cache_tokens_saved INTEGER DEFAULT 0,
    cost_before REAL DEFAULT 0.0,
    cost_after REAL DEFAULT 0.0,
    cache_hit_rate REAL DEFAULT 0.0,
    recorded_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (thread_id) REFERENCES conversation_threads(id) ON DELETE CASCADE
);
"""

# Application settings table
CREATE_APP_SETTINGS_TABLE = """
CREATE TABLE IF NOT EXISTS app_settings (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
"""

# Schema version tracking table
CREATE_SCHEMA_VERSION_TABLE = """
CREATE TABLE IF NOT EXISTS schema_version (
    version INTEGER PRIMARY KEY,
    applied_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
"""

# Indexes for performance optimization
CREATE_INDEXES = [
    "CREATE INDEX IF NOT EXISTS idx_messages_thread ON messages(thread_id, created_at);",
    "CREATE INDEX IF NOT EXISTS idx_threads_updated ON conversation_threads(updated_at DESC);",
    "CREATE INDEX IF NOT EXISTS idx_tool_executions_message ON tool_executions(message_id);",
    "CREATE INDEX IF NOT EXISTS idx_cache_metrics_thread ON cache_metrics(thread_id);",
    "CREATE INDEX IF NOT EXISTS idx_messages_parent ON messages(parent_message_id);",
    "CREATE INDEX IF NOT EXISTS idx_mcp_tools_server ON mcp_tools(server_id);",
    "CREATE INDEX IF NOT EXISTS idx_llm_providers_active ON llm_providers(is_active);",
    "CREATE INDEX IF NOT EXISTS idx_mcp_servers_enabled ON mcp_servers(is_enabled);",
]

# All table creation statements in order
ALL_TABLES = [
    CREATE_SCHEMA_VERSION_TABLE,
    CREATE_LLM_PROVIDERS_TABLE,
    CREATE_MCP_SERVERS_TABLE,
    CREATE_MCP_TOOLS_TABLE,
    CREATE_CONVERSATION_THREADS_TABLE,
    CREATE_MESSAGES_TABLE,
    CREATE_GRAPH_CHECKPOINTS_TABLE,
    CREATE_TOOL_EXECUTIONS_TABLE,
    CREATE_CACHE_METRICS_TABLE,
    CREATE_APP_SETTINGS_TABLE,
]

# Default settings to initialize on first run
DEFAULT_SETTINGS = {
    "theme": "dark",
    "font_size": "14",
    "auto_save_interval_seconds": "30",
    "max_conversation_history": "50",
    "enable_telemetry": "false",
    "default_temperature": "0.7",
    "default_max_tokens": "4096",
    "enable_context_caching": "true",
    "max_agent_iterations": "10",
}
