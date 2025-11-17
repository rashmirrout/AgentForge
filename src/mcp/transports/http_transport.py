"""
HTTP transport for MCP protocol.

Implements standard HTTP request/response communication with MCP servers.
"""

import logging
from typing import Any, Dict, List, Optional
import httpx

from .base import BaseTransport, TransportState

logger = logging.getLogger(__name__)

class HTTPTransport(BaseTransport):
    """
    HTTP transport implementation for MCP.
    
    Uses standard HTTP POST requests for all MCP operations.
    """
    
    def __init__(self, server_name: str, config: Dict[str, Any]):
        """
        Initialize HTTP transport.
        
        Args:
            server_name: Name of the MCP server
            config: Configuration with 'endpoint' URL
        """
        super().__init__(server_name, config)
        
        self.endpoint = config.get('endpoint')
        if not self.endpoint:
            raise ValueError("HTTP transport requires 'endpoint' in config")
        
        self.client: Optional[httpx.AsyncClient] = None
        
        logger.info(f"HTTP transport configured for {self.endpoint}")
    
    async def connect(self) -> bool:
        """Establish HTTP connection."""
        try:
            self.state = TransportState.CONNECTING
            
            # Create HTTP client with timeout
            timeout = httpx.Timeout(
                connect=self.config.get('connection_timeout_ms', 30000) / 1000,
                read=120.0,  # 2 minute read timeout
            )
            
            self.client = httpx.AsyncClient(timeout=timeout)
            
            # Test connection with handshake
            response = await self.client.post(
                f"{self.endpoint}/initialize",
                json={
                    "protocolVersion": "2024-11-05",
                    "capabilities": {
                        "tools": {},
                        "resources": {}
                    },
                    "clientInfo": {
                        "name": "AgentForge",
                        "version": "1.0.0"
                    }
                }
            )
            
            if response.status_code == 200:
                self.state = TransportState.CONNECTED
                logger.info(f"HTTP transport connected to {self.endpoint}")
                return True
            else:
                logger.error(f"HTTP handshake failed: {response.status_code}")
                self.state = TransportState.ERROR
                return False
                
        except Exception as e:
            logger.error(f"HTTP connection failed: {e}")
            self.state = TransportState.ERROR
            return False
    
    async def disconnect(self) -> None:
        """Close HTTP connection."""
        try:
            if self.client:
                await self.client.aclose()
                self.client = None
            
            self.state = TransportState.DISCONNECTED
            logger.info(f"HTTP transport disconnected from {self.endpoint}")
            
        except Exception as e:
            logger.error(f"Error disconnecting HTTP transport: {e}")
    
    async def list_tools(self) -> List[Dict[str, Any]]:
        """List available tools via HTTP."""
        try:
            if not self.client:
                raise RuntimeError("Not connected")
            
            response = await self.client.post(
                f"{self.endpoint}/tools/list",
                json={}
            )
            
            if response.status_code == 200:
                data = response.json()
                return data.get('tools', [])
            else:
                logger.error(f"Failed to list tools: {response.status_code}")
                return []
                
        except Exception as e:
            logger.error(f"Error listing tools: {e}")
            return []
    
    async def call_tool(
        self,
        tool_name: str,
        arguments: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Execute a tool via HTTP."""
        try:
            if not self.client:
                raise RuntimeError("Not connected")
            
            response = await self.client.post(
                f"{self.endpoint}/tools/call",
                json={
                    "name": tool_name,
                    "arguments": arguments
                }
            )
            
            if response.status_code == 200:
                return response.json()
            else:
                error_msg = f"Tool execution failed: {response.status_code}"
                logger.error(error_msg)
                return {"error": error_msg}
                
        except Exception as e:
            logger.error(f"Error calling tool {tool_name}: {e}")
            return {"error": str(e)}
    
    async def list_resources(self) -> List[Dict[str, Any]]:
        """List available resources via HTTP."""
        try:
            if not self.client:
                raise RuntimeError("Not connected")
            
            response = await self.client.post(
                f"{self.endpoint}/resources/list",
                json={}
            )
            
            if response.status_code == 200:
                data = response.json()
                return data.get('resources', [])
            else:
                logger.error(f"Failed to list resources: {response.status_code}")
                return []
                
        except Exception as e:
            logger.error(f"Error listing resources: {e}")
            return []
    
    async def read_resource(self, uri: str) -> Dict[str, Any]:
        """Read a resource via HTTP."""
        try:
            if not self.client:
                raise RuntimeError("Not connected")
            
            response = await self.client.post(
                f"{self.endpoint}/resources/read",
                json={"uri": uri}
            )
            
            if response.status_code == 200:
                return response.json()
            else:
                error_msg = f"Resource read failed: {response.status_code}"
                logger.error(error_msg)
                return {"error": error_msg}
                
        except Exception as e:
            logger.error(f"Error reading resource {uri}: {e}")
            return {"error": str(e)}
