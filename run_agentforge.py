#!/usr/bin/env python3
"""
Direct runner for AgentForge - bypasses UV cache
"""
import sys
from pathlib import Path

# Add src to path
src_path = Path(__file__).parent / "src"
sys.path.insert(0, str(src_path))

# Import and run
from src.main import main

if __name__ == "__main__":
    main()
