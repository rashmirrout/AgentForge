"""
Input validation utilities for AgentForge.

Provides validation functions for user inputs, API endpoints, and configurations.
"""

import re
from typing import Optional
from urllib.parse import urlparse

def validate_api_endpoint(endpoint: str) -> tuple[bool, Optional[str]]:
    """
    Validate API endpoint URL.
    
    Args:
        endpoint: API endpoint URL to validate
        
    Returns:
        Tuple of (is_valid, error_message)
    """
    if not endpoint:
        return False, "Endpoint cannot be empty"
    
    if not isinstance(endpoint, str):
        return False, "Endpoint must be a string"
    
    # Parse URL
    try:
        parsed = urlparse(endpoint)
        
        # Check scheme
        if parsed.scheme not in ['http', 'https']:
            return False, "Endpoint must use HTTP or HTTPS protocol"
        
        # Check netloc (hostname)
        if not parsed.netloc:
            return False, "Invalid endpoint URL format"
        
        return True, None
    
    except Exception as e:
        return False, f"Invalid URL format: {str(e)}"

def validate_model_name(model_name: str) -> tuple[bool, Optional[str]]:
    """
    Validate model name.
    
    Args:
        model_name: Model name to validate
        
    Returns:
        Tuple of (is_valid, error_message)
    """
    if not model_name:
        return False, "Model name cannot be empty"
    
    if not isinstance(model_name, str):
        return False, "Model name must be a string"
    
    # Check length
    if len(model_name) < 1 or len(model_name) > 100:
        return False, "Model name must be between 1 and 100 characters"
    
    # Allow alphanumeric, hyphens, underscores, dots, and slashes
    if not re.match(r'^[a-zA-Z0-9._/-]+$', model_name):
        return False, "Model name contains invalid characters"
    
    return True, None

def validate_temperature(temperature: float) -> tuple[bool, Optional[str]]:
    """
    Validate temperature parameter.
    
    Args:
        temperature: Temperature value to validate
        
    Returns:
        Tuple of (is_valid, error_message)
    """
    if not isinstance(temperature, (int, float)):
        return False, "Temperature must be a number"
    
    if temperature < 0.0 or temperature > 2.0:
        return False, "Temperature must be between 0.0 and 2.0"
    
    return True, None

def validate_max_tokens(max_tokens: int) -> tuple[bool, Optional[str]]:
    """
    Validate max_tokens parameter.
    
    Args:
        max_tokens: Maximum tokens value to validate
        
    Returns:
        Tuple of (is_valid, error_message)
    """
    if not isinstance(max_tokens, int):
        return False, "Max tokens must be an integer"
    
    if max_tokens < 1:
        return False, "Max tokens must be at least 1"
    
    if max_tokens > 1000000:  # Reasonable upper limit
        return False, "Max tokens exceeds reasonable limit (1,000,000)"
    
    return True, None

def validate_provider_name(name: str) -> tuple[bool, Optional[str]]:
    """
    Validate provider configuration name.
    
    Args:
        name: Provider name to validate
        
    Returns:
        Tuple of (is_valid, error_message)
    """
    if not name:
        return False, "Provider name cannot be empty"
    
    if not isinstance(name, str):
        return False, "Provider name must be a string"
    
    # Check length
    if len(name) < 1 or len(name) > 100:
        return False, "Provider name must be between 1 and 100 characters"
    
    # Allow alphanumeric, spaces, hyphens, and underscores
    if not re.match(r'^[a-zA-Z0-9 _-]+$', name):
        return False, "Provider name contains invalid characters"
    
    return True, None

def validate_file_path(path: str, must_exist: bool = False) -> tuple[bool, Optional[str]]:
    """
    Validate file path.
    
    Args:
        path: File path to validate
        must_exist: If True, check that path exists
        
    Returns:
        Tuple of (is_valid, error_message)
    """
    from pathlib import Path
    
    if not path:
        return False, "Path cannot be empty"
    
    if not isinstance(path, str):
        return False, "Path must be a string"
    
    try:
        p = Path(path)
        
        # Check for null bytes and other invalid characters
        if '\0' in path:
            return False, "Path contains invalid null character"
        
        # If must_exist, verify path exists
        if must_exist and not p.exists():
            return False, f"Path does not exist: {path}"
        
        return True, None
    
    except Exception as e:
        return False, f"Invalid path: {str(e)}"

def sanitize_filename(filename: str) -> str:
    """
    Sanitize filename by removing/replacing invalid characters.
    
    Args:
        filename: Filename to sanitize
        
    Returns:
        Sanitized filename
    """
    # Remove/replace invalid characters
    invalid_chars = r'[<>:"/\\|?*\x00-\x1f]'
    sanitized = re.sub(invalid_chars, '_', filename)
    
    # Remove leading/trailing spaces and dots
    sanitized = sanitized.strip(' .')
    
    # Ensure not empty
    if not sanitized:
        sanitized = "unnamed"
    
    # Limit length
    max_length = 255
    if len(sanitized) > max_length:
        sanitized = sanitized[:max_length]
    
    return sanitized

def validate_json_string(json_str: str) -> tuple[bool, Optional[str]]:
    """
    Validate JSON string format.
    
    Args:
        json_str: JSON string to validate
        
    Returns:
        Tuple of (is_valid, error_message)
    """
    import json
    
    if not json_str:
        return True, None  # Empty is valid (will default to {})
    
    try:
        json.loads(json_str)
        return True, None
    except json.JSONDecodeError as e:
        return False, f"Invalid JSON: {str(e)}"
