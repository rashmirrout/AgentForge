"""
Base transport class for MCP protocol.

Defines the interface that all transport implementations must follow.
"""

import logging
from abc import ABC, abstractmethod
from typing import Any, Dict, Optional, List
from enum import Enum

logger = logging.getLogger(__name__)

class TransportState(Enum):
    """Transport connection states."""
    DISCONNECTED = "disconnected"
    CONNECTING = "connecting"
    CONNECTED = "connected"
    ERROR = "error"

class BaseTransport(ABC):
    """
    Abstract base class for MCP transports.
    
    All transport implementations (SSE, HTTP, Stdio) must inherit from this
    class and implement the required methods.
    """
    
    def __init__(self, server_name: str, config: Dict[str, Any]):
        """
        Initialize transport.
        
        Args:
            server_name: Name of the MCP server
            config: Transport-specific configuration
        """
        self.server_name = server_name
        self.config = config
        self.state = TransportState.DISCONNECTED
        self._tools: Dict[str, Dict[str, Any]] = {}
        self._resources: Dict[str, Dict[str, Any]] = {}
        
        logger.info(f"Initialized {self.__class__.__name__} for {server_name}")
    
    @abstractmethod
    async def connect(self) -> bool:
        """
        Establish connection to MCP server.
        
        Returns:
            True if connection successful, False otherwise
        """
        pass
    
    @abstractmethod
    async def disconnect(self) -> None:
        """Close connection to MCP server."""
        pass
    
    @abstractmethod
    async def list_tools(self) -> List[Dict[str, Any]]:
        """
        List available tools from the server.
        
        Returns:
            List of tool definitions with schemas
        """
        pass
    
    @abstractmethod
    async def call_tool(
        self,
        tool_name: str,
        arguments: Dict[str, Any]
    ) -> Dict[str, Any]:
        """
        Execute a tool on the server.
        
        Args:
            tool_name: Name of the tool to execute
            arguments: Tool arguments
            
        Returns:
            Tool execution result
        """
        pass
    
    @abstractmethod
    async def list_resources(self) -> List[Dict[str, Any]]:
        """
        List available resources from the server.
        
        Returns:
            List of resource definitions
        """
        pass
    
    @abstractmethod
    async def read_resource(self, uri: str) -> Dict[str, Any]:
        """
        Read a resource from the server.
        
        Args:
            uri: Resource URI
            
        Returns:
            Resource content
        """
        pass
    
    async def initialize(self) -> bool:
        """
        Initialize the transport and discover capabilities.
        
        Returns:
            True if initialization successful
        """
        try:
            # Connect to server
            if not await self.connect():
                logger.error(f"Failed to connect to {self.server_name}")
                return False
            
            # Discover tools
            tools = await self.list_tools()
            self._tools = {tool['name']: tool for tool in tools}
            logger.info(f"Discovered {len(self._tools)} tools from {self.server_name}")
            
            # Discover resources
            resources = await self.list_resources()
            self._resources = {res['uri']: res for res in resources}
            logger.info(f"Discovered {len(self._resources)} resources from {self.server_name}")
            
            return True
            
        except Exception as e:
            logger.error(f"Failed to initialize {self.server_name}: {e}")
            self.state = TransportState.ERROR
            return False
    
    def get_tool_schema(self, tool_name: str) -> Optional[Dict[str, Any]]:
        """
        Get schema for a specific tool.
        
        Args:
            tool_name: Name of the tool
            
        Returns:
            Tool schema or None if not found
        """
        return self._tools.get(tool_name)
    
    def get_available_tools(self) -> List[str]:
        """
        Get list of available tool names.
        
        Returns:
            List of tool names
        """
        return list(self._tools.keys())
    
    def is_connected(self) -> bool:
        """Check if transport is connected."""
        return self.state == TransportState.CONNECTED
