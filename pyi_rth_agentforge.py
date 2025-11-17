"""
Runtime hook for AgentForge PyInstaller build.

This hook ensures that the src package modules can be imported correctly
in the PyInstaller bundle.
"""

import sys
import os

# Add the bundle directory to sys.path so relative imports work
if hasattr(sys, '_MEIPASS'):
    # Running in PyInstaller bundle
    bundle_dir = sys._MEIPASS
    
    # The src modules are at the root of the bundle, not in a 'src' subdirectory
    # So we don't need to add anything extra to sys.path
    pass
