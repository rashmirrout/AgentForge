"""
Stdio (Standard Input/Output) transport for MCP protocol.

Implements subprocess-based communication with MCP servers using stdin/stdout.
"""

import logging
import json
import asyncio
from typing import Any, Dict, List, Optional
from asyncio.subprocess import Process

from .base import BaseTransport, TransportState

logger = logging.getLogger(__name__)

class StdioTransport(BaseTransport):
    """
    Stdio transport implementation for MCP.
    
    Launches MCP server as subprocess and communicates via stdin/stdout
    using JSON-RPC protocol.
    """
    
    def __init__(self, server_name: str, config: Dict[str, Any]):
        """
        Initialize Stdio transport.
        
        Args:
            server_name: Name of the MCP server
            config: Configuration with 'command', 'args', and 'env'
        """
        super().__init__(server_name, config)
        
        self.command = config.get('command')
        if not self.command:
            raise ValueError("Stdio transport requires 'command' in config")
        
        self.args = config.get('args', [])
        self.env = config.get('env', {})
        
        self.process: Optional[Process] = None
        self._request_id = 0
        self._pending_requests: Dict[int, asyncio.Future] = {}
        self._reader_task: Optional[asyncio.Task] = None
        
        logger.info(f"Stdio transport configured for command: {self.command}")
    
    async def connect(self) -> bool:
        """Launch subprocess and establish stdio connection."""
        try:
            self.state = TransportState.CONNECTING
            
            # Build environment variables
            import os
            env = os.environ.copy()
            env.update(self.env)
            
            # Launch subprocess
            self.process = await asyncio.create_subprocess_exec(
                self.command,
                *self.args,
                stdin=asyncio.subprocess.PIPE,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
                env=env
            )
            
            # Start reader task
            self._reader_task = asyncio.create_task(self._read_responses())
            
            # Send initialization request
            response = await self._send_request("initialize", {
                "protocolVersion": "2024-11-05",
                "capabilities": {
                    "tools": {},
                    "resources": {}
                },
                "clientInfo": {
                    "name": "AgentForge",
                    "version": "1.0.0"
                }
            })
            
            if response and not response.get('error'):
                self.state = TransportState.CONNECTED
                logger.info(f"Stdio transport connected: {self.command}")
                return True
            else:
                logger.error(f"Stdio initialization failed: {response}")
                self.state = TransportState.ERROR
                return False
                
        except Exception as e:
            logger.error(f"Stdio connection failed: {e}")
            self.state = TransportState.ERROR
            return False
    
    async def disconnect(self) -> None:
        """Terminate subprocess and close stdio connection."""
        try:
            # Cancel reader task
            if self._reader_task:
                self._reader_task.cancel()
                try:
                    await self._reader_task
                except asyncio.CancelledError:
                    pass
                self._reader_task = None
            
            # Terminate process
            if self.process:
                try:
                    self.process.terminate()
                    await asyncio.wait_for(self.process.wait(), timeout=5.0)
                except asyncio.TimeoutError:
                    self.process.kill()
                    await self.process.wait()
                
                self.process = None
            
            self.state = TransportState.DISCONNECTED
            logger.info(f"Stdio transport disconnected: {self.command}")
            
        except Exception as e:
            logger.error(f"Error disconnecting Stdio transport: {e}")
    
    async def list_tools(self) -> List[Dict[str, Any]]:
        """List available tools via stdio."""
        try:
            response = await self._send_request("tools/list", {})
            
            if response and not response.get('error'):
                return response.get('result', {}).get('tools', [])
            else:
                logger.error(f"Failed to list tools: {response}")
                return []
                
        except Exception as e:
            logger.error(f"Error listing tools: {e}")
            return []
    
    async def call_tool(
        self,
        tool_name: str,
        arguments: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Execute a tool via stdio."""
        try:
            response = await self._send_request("tools/call", {
                "name": tool_name,
                "arguments": arguments
            })
            
            if response and not response.get('error'):
                return response.get('result', {})
            else:
                error_msg = response.get('error', {}).get('message', 'Unknown error')
                logger.error(f"Tool execution failed: {error_msg}")
                return {"error": error_msg}
                
        except Exception as e:
            logger.error(f"Error calling tool {tool_name}: {e}")
            return {"error": str(e)}
    
    async def list_resources(self) -> List[Dict[str, Any]]:
        """List available resources via stdio."""
        try:
            response = await self._send_request("resources/list", {})
            
            if response and not response.get('error'):
                return response.get('result', {}).get('resources', [])
            else:
                logger.error(f"Failed to list resources: {response}")
                return []
                
        except Exception as e:
            logger.error(f"Error listing resources: {e}")
            return []
    
    async def read_resource(self, uri: str) -> Dict[str, Any]:
        """Read a resource via stdio."""
        try:
            response = await self._send_request("resources/read", {"uri": uri})
            
            if response and not response.get('error'):
                return response.get('result', {})
            else:
                error_msg = response.get('error', {}).get('message', 'Unknown error')
                logger.error(f"Resource read failed: {error_msg}")
                return {"error": error_msg}
                
        except Exception as e:
            logger.error(f"Error reading resource {uri}: {e}")
            return {"error": str(e)}
    
    async def _send_request(
        self,
        method: str,
        params: Dict[str, Any]
    ) -> Optional[Dict[str, Any]]:
        """Send JSON-RPC request via stdin."""
        if not self.process or not self.process.stdin:
            raise RuntimeError("Not connected")
        
        # Create request
        self._request_id += 1
        request = {
            "jsonrpc": "2.0",
            "id": self._request_id,
            "method": method,
            "params": params
        }
        
        # Create future for response
        future = asyncio.Future()
        self._pending_requests[self._request_id] = future
        
        try:
            # Send request
            request_json = json.dumps(request) + "\n"
            self.process.stdin.write(request_json.encode())
            await self.process.stdin.drain()
            
            # Wait for response (with timeout)
            response = await asyncio.wait_for(future, timeout=30.0)
            return response
            
        except asyncio.TimeoutError:
            logger.error(f"Request timeout for method: {method}")
            self._pending_requests.pop(self._request_id, None)
            return {"error": {"message": "Request timeout"}}
        except Exception as e:
            logger.error(f"Error sending request: {e}")
            self._pending_requests.pop(self._request_id, None)
            return {"error": {"message": str(e)}}
    
    async def _read_responses(self) -> None:
        """Read and process responses from stdout."""
        if not self.process or not self.process.stdout:
            return
        
        try:
            while True:
                line = await self.process.stdout.readline()
                if not line:
                    break
                
                try:
                    response = json.loads(line.decode())
                    request_id = response.get('id')
                    
                    if request_id and request_id in self._pending_requests:
                        future = self._pending_requests.pop(request_id)
                        if not future.done():
                            future.set_result(response)
                    else:
                        # Notification or error
                        logger.debug(f"Received notification: {response}")
                        
                except json.JSONDecodeError as e:
                    logger.warning(f"Invalid JSON from subprocess: {e}")
                    
        except Exception as e:
            logger.error(f"Error reading responses: {e}")
        finally:
            # Cancel all pending requests
            for future in self._pending_requests.values():
                if not future.done():
                    future.set_exception(RuntimeError("Connection closed"))
            self._pending_requests.clear()
