"""
Encryption utilities for secure API key storage.

Uses Fernet symmetric encryption with OS-specific secure key storage.
"""

import os
import logging
from pathlib import Path
from typing import Optional
from cryptography.fernet import Fernet

logger = logging.getLogger(__name__)

class EncryptionManager:
    """
    Manages encryption and decryption of sensitive data like API keys.
    
    Uses Fernet symmetric encryption with a key stored in OS-specific
    secure locations:
    - Windows: %APPDATA%\\AgentForge\\.keyfile
    - macOS: ~/Library/Application Support/AgentForge/.keyfile
    - Linux: ~/.config/agentforge/.keyfile
    """
    
    def __init__(self, key_path: Optional[Path] = None):
        """
        Initialize encryption manager.
        
        Args:
            key_path: Optional custom path for encryption key.
                     If None, uses OS-specific default location.
        """
        if key_path is None:
            key_path = self._get_default_key_path()
        
        self.key_path = Path(key_path)
        self.cipher = self._load_or_create_key()
    
    def _get_default_key_path(self) -> Path:
        """Get OS-specific default path for encryption key."""
        if os.name == 'nt':  # Windows
            base_path = Path(os.environ.get('APPDATA', '~')).expanduser()
            return base_path / 'AgentForge' / '.keyfile'
        elif os.name == 'posix':
            if os.uname().sysname == 'Darwin':  # macOS
                base_path = Path.home() / 'Library' / 'Application Support'
                return base_path / 'AgentForge' / '.keyfile'
            else:  # Linux
                base_path = Path.home() / '.config'
                return base_path / 'agentforge' / '.keyfile'
        else:
            # Fallback
            return Path.home() / '.agentforge' / '.keyfile'
    
    def _load_or_create_key(self) -> Fernet:
        """Load existing key or create new one if it doesn't exist."""
        try:
            if self.key_path.exists():
                # Load existing key
                key = self.key_path.read_bytes()
                logger.info(f"Loaded encryption key from {self.key_path}")
            else:
                # Generate new key
                key = Fernet.generate_key()
                
                # Create directory if it doesn't exist
                self.key_path.parent.mkdir(parents=True, exist_ok=True)
                
                # Write key to file
                self.key_path.write_bytes(key)
                
                # Set restrictive permissions (owner read/write only)
                if os.name != 'nt':  # Unix-like systems
                    self.key_path.chmod(0o600)
                
                logger.info(f"Generated new encryption key at {self.key_path}")
            
            return Fernet(key)
        
        except Exception as e:
            logger.error(f"Failed to initialize encryption: {e}")
            raise
    
    def encrypt(self, plaintext: str) -> bytes:
        """
        Encrypt a plaintext string.
        
        Args:
            plaintext: String to encrypt
            
        Returns:
            Encrypted bytes
            
        Raises:
            ValueError: If plaintext is empty
        """
        if not plaintext:
            raise ValueError("Cannot encrypt empty string")
        
        try:
            encrypted = self.cipher.encrypt(plaintext.encode('utf-8'))
            return encrypted
        except Exception as e:
            logger.error(f"Encryption failed: {e}")
            raise
    
    def decrypt(self, ciphertext: bytes) -> str:
        """
        Decrypt ciphertext bytes to string.
        
        Args:
            ciphertext: Encrypted bytes
            
        Returns:
            Decrypted plaintext string
            
        Raises:
            ValueError: If ciphertext is empty or invalid
        """
        if not ciphertext:
            raise ValueError("Cannot decrypt empty ciphertext")
        
        try:
            decrypted = self.cipher.decrypt(ciphertext)
            return decrypted.decode('utf-8')
        except Exception as e:
            logger.error(f"Decryption failed: {e}")
            raise ValueError("Invalid ciphertext or corrupted key")
    
    def rotate_key(self) -> None:
        """
        Rotate encryption key (for security best practices).
        
        WARNING: This will invalidate all existing encrypted data.
        Should only be used with proper data migration.
        """
        logger.warning("Rotating encryption key - all encrypted data will become invalid")
        
        # Generate new key
        new_key = Fernet.generate_key()
        
        # Backup old key
        backup_path = self.key_path.with_suffix('.keyfile.backup')
        if self.key_path.exists():
            self.key_path.rename(backup_path)
            logger.info(f"Backed up old key to {backup_path}")
        
        # Write new key
        self.key_path.write_bytes(new_key)
        if os.name != 'nt':
            self.key_path.chmod(0o600)
        
        # Update cipher
        self.cipher = Fernet(new_key)
        
        logger.info("Encryption key rotated successfully")
    
    def verify_integrity(self) -> bool:
        """
        Verify that the encryption key is valid and accessible.
        
        Returns:
            True if key is valid, False otherwise
        """
        try:
            # Test encryption/decryption
            test_data = "test_integrity_check"
            encrypted = self.encrypt(test_data)
            decrypted = self.decrypt(encrypted)
            return decrypted == test_data
        except Exception as e:
            logger.error(f"Encryption integrity check failed: {e}")
            return False
