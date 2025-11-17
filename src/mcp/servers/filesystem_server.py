"""
Built-in Filesystem MCP Server for AgentForge.

Provides 10 essential file system tools for reading, writing, and managing files.
"""

import logging
import os
from pathlib import Path
from typing import Dict, List, Any, Optional
import json

logger = logging.getLogger(__name__)

class FilesystemServer:
    """
    Built-in MCP server for filesystem operations.
    
    Tools:
    1. read_file - Read file contents
    2. write_file - Write content to file
    3. list_directory - List directory contents
    4. create_directory - Create new directory
    5. delete_file - Delete a file
    6. move_file - Move/rename file
    7. file_info - Get file metadata
    8. search_files - Search for files by pattern
    9. read_multiple_files - Read multiple files at once
    10. file_tree - Get directory tree structure
    """
    
    def __init__(self, allowed_paths: Optional[List[str]] = None):
        """
        Initialize filesystem server.
        
        Args:
            allowed_paths: List of allowed base paths (for security)
        """
        self.allowed_paths = allowed_paths or [str(Path.home())]
        self.name = "filesystem"
        
        logger.info(f"Filesystem server initialized with paths: {self.allowed_paths}")
    
    def get_tools(self) -> List[Dict[str, Any]]:
        """Get list of available tools with their schemas."""
        return [
            {
                "name": "read_file",
                "description": "Read the complete contents of a file",
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "path": {
                            "type": "string",
                            "description": "Path to the file to read"
                        }
                    },
                    "required": ["path"]
                }
            },
            {
                "name": "write_file",
                "description": "Write content to a file (creates or overwrites)",
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "path": {
                            "type": "string",
                            "description": "Path to the file to write"
                        },
                        "content": {
                            "type": "string",
                            "description": "Content to write to the file"
                        }
                    },
                    "required": ["path", "content"]
                }
            },
            {
                "name": "list_directory",
                "description": "List contents of a directory",
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "path": {
                            "type": "string",
                            "description": "Path to the directory"
                        },
                        "recursive": {
                            "type": "boolean",
                            "description": "List recursively",
                            "default": False
                        }
                    },
                    "required": ["path"]
                }
            },
            {
                "name": "create_directory",
                "description": "Create a new directory",
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "path": {
                            "type": "string",
                            "description": "Path to the directory to create"
                        },
                        "parents": {
                            "type": "boolean",
                            "description": "Create parent directories if needed",
                            "default": True
                        }
                    },
                    "required": ["path"]
                }
            },
            {
                "name": "delete_file",
                "description": "Delete a file or directory",
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "path": {
                            "type": "string",
                            "description": "Path to the file/directory to delete"
                        }
                    },
                    "required": ["path"]
                }
            },
            {
                "name": "move_file",
                "description": "Move or rename a file/directory",
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "source": {
                            "type": "string",
                            "description": "Source path"
                        },
                        "destination": {
                            "type": "string",
                            "description": "Destination path"
                        }
                    },
                    "required": ["source", "destination"]
                }
            },
            {
                "name": "file_info",
                "description": "Get file metadata (size, modified time, etc.)",
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "path": {
                            "type": "string",
                            "description": "Path to the file"
                        }
                    },
                    "required": ["path"]
                }
            },
            {
                "name": "search_files",
                "description": "Search for files matching a pattern",
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "path": {
                            "type": "string",
                            "description": "Directory to search in"
                        },
                        "pattern": {
                            "type": "string",
                            "description": "Glob pattern (e.g., '*.py')"
                        },
                        "recursive": {
                            "type": "boolean",
                            "description": "Search recursively",
                            "default": True
                        }
                    },
                    "required": ["path", "pattern"]
                }
            },
            {
                "name": "read_multiple_files",
                "description": "Read multiple files at once",
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "paths": {
                            "type": "array",
                            "items": {"type": "string"},
                            "description": "List of file paths to read"
                        }
                    },
                    "required": ["paths"]
                }
            },
            {
                "name": "file_tree",
                "description": "Get directory tree structure",
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "path": {
                            "type": "string",
                            "description": "Root directory path"
                        },
                        "max_depth": {
                            "type": "integer",
                            "description": "Maximum depth to traverse",
                            "default": 3
                        }
                    },
                    "required": ["path"]
                }
            }
        ]
    
    def _validate_path(self, path: str) -> Path:
        """Validate path is within allowed paths."""
        resolved_path = Path(path).resolve()
        
        # Check if path is within allowed paths
        is_allowed = any(
            str(resolved_path).startswith(str(Path(allowed).resolve()))
            for allowed in self.allowed_paths
        )
        
        if not is_allowed:
            raise PermissionError(f"Access denied to path: {path}")
        
        return resolved_path
    
    async def execute_tool(
        self,
        tool_name: str,
        arguments: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Execute a filesystem tool."""
        try:
            if tool_name == "read_file":
                return await self._read_file(arguments)
            elif tool_name == "write_file":
                return await self._write_file(arguments)
            elif tool_name == "list_directory":
                return await self._list_directory(arguments)
            elif tool_name == "create_directory":
                return await self._create_directory(arguments)
            elif tool_name == "delete_file":
                return await self._delete_file(arguments)
            elif tool_name == "move_file":
                return await self._move_file(arguments)
            elif tool_name == "file_info":
                return await self._file_info(arguments)
            elif tool_name == "search_files":
                return await self._search_files(arguments)
            elif tool_name == "read_multiple_files":
                return await self._read_multiple_files(arguments)
            elif tool_name == "file_tree":
                return await self._file_tree(arguments)
            else:
                return {"error": f"Unknown tool: {tool_name}"}
                
        except Exception as e:
            logger.error(f"Error executing {tool_name}: {e}")
            return {"error": str(e)}
    
    async def _read_file(self, args: Dict[str, Any]) -> Dict[str, Any]:
        """Read file contents."""
        path = self._validate_path(args['path'])
        
        if not path.exists():
            return {"error": f"File not found: {path}"}
        
        if not path.is_file():
            return {"error": f"Not a file: {path}"}
        
        try:
            content = path.read_text(encoding='utf-8')
            return {"content": content, "path": str(path)}
        except UnicodeDecodeError:
            # Try binary read for non-text files
            content = path.read_bytes()
            return {"content": f"<binary file: {len(content)} bytes>", "path": str(path)}
    
    async def _write_file(self, args: Dict[str, Any]) -> Dict[str, Any]:
        """Write content to file."""
        path = self._validate_path(args['path'])
        content = args['content']
        
        # Create parent directories if needed
        path.parent.mkdir(parents=True, exist_ok=True)
        
        path.write_text(content, encoding='utf-8')
        return {"success": True, "path": str(path), "bytes_written": len(content)}
    
    async def _list_directory(self, args: Dict[str, Any]) -> Dict[str, Any]:
        """List directory contents."""
        path = self._validate_path(args['path'])
        recursive = args.get('recursive', False)
        
        if not path.exists():
            return {"error": f"Directory not found: {path}"}
        
        if not path.is_dir():
            return {"error": f"Not a directory: {path}"}
        
        entries = []
        pattern = "**/*" if recursive else "*"
        
        for item in path.glob(pattern):
            entries.append({
                "name": item.name,
                "path": str(item),
                "type": "directory" if item.is_dir() else "file",
                "size": item.stat().st_size if item.is_file() else 0
            })
        
        return {"entries": entries, "count": len(entries)}
    
    async def _create_directory(self, args: Dict[str, Any]) -> Dict[str, Any]:
        """Create directory."""
        path = self._validate_path(args['path'])
        parents = args.get('parents', True)
        
        path.mkdir(parents=parents, exist_ok=True)
        return {"success": True, "path": str(path)}
    
    async def _delete_file(self, args: Dict[str, Any]) -> Dict[str, Any]:
        """Delete file or directory."""
        path = self._validate_path(args['path'])
        
        if not path.exists():
            return {"error": f"Path not found: {path}"}
        
        if path.is_file():
            path.unlink()
        elif path.is_dir():
            import shutil
            shutil.rmtree(path)
        
        return {"success": True, "path": str(path)}
    
    async def _move_file(self, args: Dict[str, Any]) -> Dict[str, Any]:
        """Move or rename file."""
        source = self._validate_path(args['source'])
        dest = self._validate_path(args['destination'])
        
        if not source.exists():
            return {"error": f"Source not found: {source}"}
        
        import shutil
        shutil.move(str(source), str(dest))
        
        return {"success": True, "source": str(source), "destination": str(dest)}
    
    async def _file_info(self, args: Dict[str, Any]) -> Dict[str, Any]:
        """Get file metadata."""
        path = self._validate_path(args['path'])
        
        if not path.exists():
            return {"error": f"Path not found: {path}"}
        
        stat = path.stat()
        
        return {
            "path": str(path),
            "size": stat.st_size,
            "created": stat.st_ctime,
            "modified": stat.st_mtime,
            "is_file": path.is_file(),
            "is_directory": path.is_dir(),
            "permissions": oct(stat.st_mode)[-3:]
        }
    
    async def _search_files(self, args: Dict[str, Any]) -> Dict[str, Any]:
        """Search for files matching pattern."""
        path = self._validate_path(args['path'])
        pattern = args['pattern']
        recursive = args.get('recursive', True)
        
        if not path.is_dir():
            return {"error": f"Not a directory: {path}"}
        
        glob_pattern = f"**/{pattern}" if recursive else pattern
        matches = list(path.glob(glob_pattern))
        
        results = [
            {"path": str(match), "name": match.name}
            for match in matches
        ]
        
        return {"matches": results, "count": len(results)}
    
    async def _read_multiple_files(self, args: Dict[str, Any]) -> Dict[str, Any]:
        """Read multiple files."""
        paths = args['paths']
        results = []
        
        for file_path in paths:
            result = await self._read_file({"path": file_path})
            results.append(result)
        
        return {"files": results, "count": len(results)}
    
    async def _file_tree(self, args: Dict[str, Any]) -> Dict[str, Any]:
        """Get directory tree structure."""
        path = self._validate_path(args['path'])
        max_depth = args.get('max_depth', 3)
        
        def build_tree(current_path: Path, depth: int = 0) -> Dict[str, Any]:
            if depth >= max_depth:
                return None
            
            node = {
                "name": current_path.name,
                "type": "directory" if current_path.is_dir() else "file",
                "path": str(current_path)
            }
            
            if current_path.is_dir():
                children = []
                try:
                    for child in sorted(current_path.iterdir()):
                        child_node = build_tree(child, depth + 1)
                        if child_node:
                            children.append(child_node)
                    node["children"] = children
                except PermissionError:
                    node["error"] = "Permission denied"
            
            return node
        
        tree = build_tree(path)
        return {"tree": tree}
