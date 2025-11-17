"""
MCP Client for managing connections to multiple MCP servers.

Handles server lifecycle, tool discovery, and execution coordination.
"""

import logging
from typing import Dict, List, Optional, Any
import asyncio

from .transports import BaseTransport, SSETransport, HTTPTransport, StdioTransport
from ..database.db_manager import DatabaseManager
from ..database.models import MCPServer, TransportType, MCPTool

logger = logging.getLogger(__name__)

class MCPClient:
    """
    MCP client for managing multiple server connections.
    
    Features:
    - Multi-server support with different transports
    - Tool discovery and caching
    - Resource management
    - Connection lifecycle management
    """
    
    def __init__(self, db_manager: DatabaseManager):
        """
        Initialize MCP client.
        
        Args:
            db_manager: Database manager for persisting server configs
        """
        self.db_manager = db_manager
        self.servers: Dict[str, BaseTransport] = {}
        self._tools_cache: Dict[str, List[MCPTool]] = {}
        self._builtin_servers: Dict[str, Any] = {}  # Built-in Python servers
        
        logger.info("MCP client initialized")
    
    async def load_servers(self) -> None:
        """Load and connect to all enabled MCP servers from database."""
        try:
            servers = await self.db_manager.get_all_mcp_servers(enabled_only=True)
            
            for server_config in servers:
                await self.add_server(server_config)
            
            logger.info(f"Loaded {len(self.servers)} MCP servers")
            
        except Exception as e:
            logger.error(f"Failed to load servers: {e}")
    
    async def add_server(self, server_config: MCPServer) -> bool:
        """
        Add and connect to an MCP server.
        
        Args:
            server_config: Server configuration from database
            
        Returns:
            True if server added successfully
        """
        try:
            # Create transport based on type
            transport = self._create_transport(server_config)
            
            # Initialize and connect
            if await transport.initialize():
                self.servers[server_config.name] = transport
                
                # Cache tools
                await self._cache_server_tools(server_config.name, transport)
                
                logger.info(f"Added MCP server: {server_config.name}")
                return True
            else:
                logger.error(f"Failed to initialize server: {server_config.name}")
                return False
                
        except Exception as e:
            logger.error(f"Error adding server {server_config.name}: {e}")
            return False
    
    def _create_transport(self, server_config: MCPServer) -> BaseTransport:
        """Create appropriate transport for server."""
        config = {
            'connection_timeout_ms': server_config.connection_timeout_ms
        }
        
        if server_config.transport_type == TransportType.SSE:
            config['endpoint'] = server_config.endpoint
            return SSETransport(server_config.name, config)
        
        elif server_config.transport_type == TransportType.HTTP:
            config['endpoint'] = server_config.endpoint
            return HTTPTransport(server_config.name, config)
        
        elif server_config.transport_type == TransportType.STDIO:
            config['command'] = server_config.command
            config['args'] = server_config.args
            config['env'] = server_config.env_vars
            return StdioTransport(server_config.name, config)
        
        else:
            raise ValueError(f"Unsupported transport type: {server_config.transport_type}")
    
    async def _cache_server_tools(
        self,
        server_name: str,
        transport: BaseTransport
    ) -> None:
        """Cache tools from server in database."""
        try:
            tools = await transport.list_tools()
            
            # Get server ID
            servers = await self.db_manager.get_all_mcp_servers()
            server = next((s for s in servers if s.name == server_name), None)
            
            if not server:
                logger.error(f"Server not found in database: {server_name}")
                return
            
            # Store tools
            cached_tools = []
            for tool_def in tools:
                from datetime import datetime
                
                tool = MCPTool(
                    id=None,
                    server_id=server.id,
                    name=tool_def.get('name'),
                    description=tool_def.get('description', ''),
                    input_schema=tool_def.get('inputSchema', {}),
                    last_used=None,
                    use_count=0,
                    created_at=datetime.now(),
                )
                
                # Note: Would need to add MCPTool CRUD to db_manager
                # For now, store in memory cache
                cached_tools.append(tool)
            
            self._tools_cache[server_name] = cached_tools
            logger.info(f"Cached {len(cached_tools)} tools from {server_name}")
            
        except Exception as e:
            logger.error(f"Error caching tools from {server_name}: {e}")
    
    def register_builtin_server(self, server_name: str, server_instance: Any) -> None:
        """
        Register a built-in Python server (not using transport).
        
        Args:
            server_name: Name of the server
            server_instance: Server instance with get_tools() and execute_tool() methods
        """
        self._builtin_servers[server_name] = server_instance
        logger.info(f"Registered built-in server: {server_name}")
    
    async def call_tool(
        self,
        server_name: str,
        tool_name: str,
        arguments: Dict[str, Any]
    ) -> Dict[str, Any]:
        """
        Execute a tool on a specific server (transport or built-in).
        
        Args:
            server_name: Name of the MCP server
            tool_name: Name of the tool to execute
            arguments: Tool arguments
            
        Returns:
            Tool execution result
        """
        try:
            # Check if it's a built-in server
            if server_name in self._builtin_servers:
                builtin_server = self._builtin_servers[server_name]
                result = await builtin_server.execute_tool(tool_name, arguments)
                logger.info(f"Executed tool {tool_name} on built-in server {server_name}")
                return result
            
            # Otherwise use transport
            transport = self.servers.get(server_name)
            if not transport:
                return {"error": f"Server not connected: {server_name}"}
            
            if not transport.is_connected():
                return {"error": f"Server not connected: {server_name}"}
            
            result = await transport.call_tool(tool_name, arguments)
            
            logger.info(f"Executed tool {tool_name} on {server_name}")
            return result
            
        except Exception as e:
            logger.error(f"Error calling tool {tool_name} on {server_name}: {e}")
            return {"error": str(e)}
    
    def get_all_tools(self) -> Dict[str, List[Dict[str, Any]]]:
        """
        Get all available tools from all servers (transport and built-in).
        
        Returns:
            Dictionary mapping server names to their tools
        """
        all_tools = {}
        
        # Get tools from transport-based servers
        for server_name, transport in self.servers.items():
            tools = transport.get_available_tools()
            tool_schemas = [
                transport.get_tool_schema(tool_name)
                for tool_name in tools
            ]
            all_tools[server_name] = [t for t in tool_schemas if t]
        
        # Get tools from built-in servers
        for server_name, server_instance in self._builtin_servers.items():
            all_tools[server_name] = server_instance.get_tools()
        
        return all_tools
    
    def get_server_tools(self, server_name: str) -> List[str]:
        """
        Get list of available tools for a specific server.
        
        Args:
            server_name: Name of the server
            
        Returns:
            List of tool names
        """
        transport = self.servers.get(server_name)
        if transport:
            return transport.get_available_tools()
        return []
    
    def get_tool_schema(
        self,
        server_name: str,
        tool_name: str
    ) -> Optional[Dict[str, Any]]:
        """
        Get schema for a specific tool.
        
        Args:
            server_name: Name of the server
            tool_name: Name of the tool
            
        Returns:
            Tool schema or None
        """
        transport = self.servers.get(server_name)
        if transport:
            return transport.get_tool_schema(tool_name)
        return None
    
    async def disconnect_all(self) -> None:
        """Disconnect from all servers."""
        for server_name, transport in list(self.servers.items()):
            try:
                await transport.disconnect()
                logger.info(f"Disconnected from {server_name}")
            except Exception as e:
                logger.error(f"Error disconnecting from {server_name}: {e}")
        
        self.servers.clear()
        self._tools_cache.clear()
        logger.info("Disconnected from all MCP servers")
    
    def is_server_connected(self, server_name: str) -> bool:
        """Check if server is connected."""
        transport = self.servers.get(server_name)
        return transport.is_connected() if transport else False
    
    def get_connected_servers(self) -> List[str]:
        """Get list of connected server names."""
        return [
            name for name, transport in self.servers.items()
            if transport.is_connected()
        ]
