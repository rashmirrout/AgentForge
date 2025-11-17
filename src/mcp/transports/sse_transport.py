"""
Server-Sent Events (SSE) transport for MCP protocol.

Implements SSE-based communication with MCP servers.
"""

import logging
import json
from typing import Any, Dict, List, Optional
import httpx
import asyncio

from .base import BaseTransport, TransportState

logger = logging.getLogger(__name__)

class SSETransport(BaseTransport):
    """
    SSE transport implementation for MCP.
    
    Uses Server-Sent Events for receiving server messages and
    HTTP POST for sending requests.
    """
    
    def __init__(self, server_name: str, config: Dict[str, Any]):
        """
        Initialize SSE transport.
        
        Args:
            server_name: Name of the MCP server
            config: Configuration with 'endpoint' URL
        """
        super().__init__(server_name, config)
        
        self.endpoint = config.get('endpoint')
        if not self.endpoint:
            raise ValueError("SSE transport requires 'endpoint' in config")
        
        self.client: Optional[httpx.AsyncClient] = None
        self._event_stream: Optional[asyncio.Task] = None
        self._message_handlers = {}
        
        logger.info(f"SSE transport configured for {self.endpoint}")
    
    async def connect(self) -> bool:
        """Establish SSE connection."""
        try:
            self.state = TransportState.CONNECTING
            
            # Create HTTP client with timeout
            timeout = httpx.Timeout(
                connect=self.config.get('connection_timeout_ms', 30000) / 1000,
                read=None,  # No read timeout for SSE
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
                logger.info(f"SSE transport connected to {self.endpoint}")
                return True
            else:
                logger.error(f"SSE handshake failed: {response.status_code}")
                self.state = TransportState.ERROR
                return False
                
        except Exception as e:
            logger.error(f"SSE connection failed: {e}")
            self.state = TransportState.ERROR
            return False
    
    async def disconnect(self) -> None:
        """Close SSE connection."""
        try:
            if self._event_stream:
                self._event_stream.cancel()
                self._event_stream = None
            
            if self.client:
                await self.client.aclose()
                self.client = None
            
            self.state = TransportState.DISCONNECTED
            logger.info(f"SSE transport disconnected from {self.endpoint}")
            
        except Exception as e:
            logger.error(f"Error disconnecting SSE transport: {e}")
    
    async def list_tools(self) -> List[Dict[str, Any]]:
        """List available tools via SSE."""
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
        """Execute a tool via SSE."""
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
        """List available resources via SSE."""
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
        """Read a resource via SSE."""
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
    
    async def _start_event_stream(self) -> None:
        """Start listening to SSE event stream (for server-initiated messages)."""
        try:
            if not self.client:
                return
            
            async with self.client.stream(
                "GET",
                f"{self.endpoint}/events"
            ) as response:
                async for line in response.aiter_lines():
                    if line.startswith("data: "):
                        data = line[6:]  # Remove "data: " prefix
                        try:
                            event = json.loads(data)
                            await self._handle_event(event)
                        except json.JSONDecodeError:
                            logger.warning(f"Invalid SSE event data: {data}")
                            
        except Exception as e:
            logger.error(f"SSE event stream error: {e}")
    
    async def _handle_event(self, event: Dict[str, Any]) -> None:
        """Handle incoming SSE event."""
        event_type = event.get('type')
        logger.debug(f"Received SSE event: {event_type}")
        
        # Handle different event types
        if event_type in self._message_handlers:
            await self._message_handlers[event_type](event)
