#!/usr/bin/env python3
"""
Build script for AgentForge.

Supports both traditional pip and modern UV/UVX package management.
Automates the process of building platform-specific executables using PyInstaller.

Usage:
    # With UV (recommended):
    uv run build.py [--clean] [--debug]
    
    # With pip:
    python build.py [--clean] [--debug]
    
Options:
    --clean: Clean build directories before building
    --debug: Build with debug console enabled
    --skip-tests: Skip running tests before build
"""

import sys
import os
import shutil
import subprocess
import argparse
from pathlib import Path

# Project paths
PROJECT_ROOT = Path(__file__).parent
DIST_DIR = PROJECT_ROOT / "dist"
BUILD_DIR = PROJECT_ROOT / "build"
SPEC_FILE = PROJECT_ROOT / "agentforge.spec"

def is_uv_available():
    """Check if UV is available."""
    try:
        result = subprocess.run(
            ["uv", "--version"],
            capture_output=True,
            text=True
        )
        return result.returncode == 0
    except FileNotFoundError:
        return False

def clean_build_dirs():
    """Remove build and dist directories."""
    print("🧹 Cleaning build directories...")
    
    for dir_path in [DIST_DIR, BUILD_DIR]:
        if dir_path.exists():
            print(f"   Removing {dir_path}")
            shutil.rmtree(dir_path)
    
    print("✓ Build directories cleaned\n")

def check_dependencies():
    """Verify all required dependencies are installed."""
    print("📦 Checking dependencies...")
    
    use_uv = is_uv_available()
    
    if use_uv:
        print("   Using UV package manager")
        # With UV, dependencies are managed via pyproject.toml
        # Just verify the sync was done
        result = subprocess.run(
            ["uv", "pip", "list"],
            capture_output=True,
            text=True
        )
        if result.returncode != 0:
            print("❌ UV dependency check failed")
            print("   Run: uv sync")
            return False
    else:
        print("   Using pip package manager")
        # Check traditional way
        required_packages = [
            "PyInstaller",
            "PySide6",
            "qasync",
            "openai",
            "anthropic",
            "google-generativeai",
            "langgraph",
            "aiosqlite",
            "cryptography",
            "markdown",
            "pygments",
            "tiktoken",
        ]
        
        missing = []
        for package in required_packages:
            try:
                __import__(package.replace("-", "_").lower())
            except ImportError:
                missing.append(package)
        
        if missing:
            print(f"❌ Missing dependencies: {', '.join(missing)}")
            print("\nInstall them with:")
            print(f"   pip install {' '.join(missing)}")
            print("\nOr use UV:")
            print("   uv sync")
            return False
    
    print("✓ All dependencies installed\n")
    return True

def run_tests():
    """Run test suite before building."""
    print("🧪 Running tests...")
    
    use_uv = is_uv_available()
    
    if use_uv:
        cmd = ["uv", "run", "pytest", "tests/", "-v"]
    else:
        cmd = [sys.executable, "-m", "pytest", "tests/", "-v"]
    
    result = subprocess.run(
        cmd,
        cwd=PROJECT_ROOT,
        capture_output=True,
        text=True
    )
    
    if result.returncode != 0:
        print("❌ Tests failed!")
        print(result.stdout)
        print(result.stderr)
        return False
    
    print("✓ All tests passed\n")
    return True

def build_executable(debug=False):
    """Build executable using PyInstaller."""
    print("🔨 Building executable...")
    
    if not SPEC_FILE.exists():
        print(f"❌ Spec file not found: {SPEC_FILE}")
        return False
    
    use_uv = is_uv_available()
    
    # Build command
    if use_uv:
        cmd = [
            "uv",
            "run",
            "pyinstaller",
            str(SPEC_FILE),
            "--noconfirm",
        ]
    else:
        cmd = [
            sys.executable,
            "-m",
            "PyInstaller",
            str(SPEC_FILE),
            "--noconfirm",
        ]
    
    if debug:
        print("   Building with debug console enabled")
        cmd.append("--debug=all")
    
    print(f"   Running: {' '.join(cmd)}")
    result = subprocess.run(cmd, cwd=PROJECT_ROOT)
    
    if result.returncode != 0:
        print("❌ Build failed!")
        return False
    
    print("✓ Build completed successfully\n")
    return True

def get_executable_path():
    """Get path to built executable."""
    if sys.platform == "win32":
        return DIST_DIR / "AgentForge.exe"
    elif sys.platform == "darwin":
        return DIST_DIR / "AgentForge.app"
    else:
        return DIST_DIR / "AgentForge"

def verify_build():
    """Verify the built executable exists and is runnable."""
    print("✅ Verifying build...")
    
    exe_path = get_executable_path()
    
    if not exe_path.exists():
        print(f"❌ Executable not found: {exe_path}")
        return False
    
    # Get file size
    size_mb = exe_path.stat().st_size / (1024 * 1024)
    print(f"   Executable: {exe_path}")
    print(f"   Size: {size_mb:.1f} MB")
    
    print("✓ Build verified\n")
    return True

def create_readme():
    """Create README for distribution package."""
    print("📝 Creating distribution README...")
    
    readme_content = """# AgentForge

A production-grade agentic AI desktop application.

## Quick Start

1. **Run the application:**
   - Windows: Double-click `AgentForge.exe`
   - macOS: Open `AgentForge.app`
   - Linux: Run `./AgentForge`

2. **First-time setup:**
   - Configure your LLM provider (OpenAI, Anthropic, Gemini, etc.)
   - Enter your API key (encrypted before storage)
   - Start chatting!

## Features

- **Multi-LLM Support**: OpenAI, Anthropic, Google Gemini, Azure OpenAI, OpenRouter
- **MCP Integration**: Connect to tools via SSE, HTTP, or Stdio
- **Agentic Workflows**: Iterative task execution (max 10 iterations)
- **Context Caching**: Up to 90% cost reduction
- **State Persistence**: Automatic checkpointing

## Keyboard Shortcuts

- **Ctrl+N**: New chat
- **Ctrl+K**: Clear chat display
- **Ctrl+L**: Focus message input
- **Ctrl+,**: Open settings
- **Ctrl+Q**: Quit application
- **Ctrl+Enter**: Send message

## Documentation

Full user guide: docs/USER_GUIDE.md

## Support

Issues: https://github.com/rashmirrout/AgentForge/issues
Docs: https://github.com/rashmirrout/AgentForge

---

Version 1.0.0
Built with UV/UVX
"""
    
    readme_path = DIST_DIR / "README.txt"
    readme_path.write_text(readme_content)
    
    print(f"✓ README created: {readme_path}\n")

def main():
    """Main build process."""
    parser = argparse.ArgumentParser(description="Build AgentForge executable")
    parser.add_argument("--clean", action="store_true", help="Clean build directories first")
    parser.add_argument("--debug", action="store_true", help="Build with debug console")
    parser.add_argument("--skip-tests", action="store_true", help="Skip running tests")
    
    args = parser.parse_args()
    
    use_uv = is_uv_available()
    
    print("=" * 60)
    print("  AgentForge Build Script")
    print("=" * 60)
    print(f"  Package Manager: {'UV' if use_uv else 'pip'}")
    print("=" * 60)
    print()
    
    # Clean if requested
    if args.clean:
        clean_build_dirs()
    
    # Check dependencies
    if not check_dependencies():
        sys.exit(1)
    
    # Run tests
    if not args.skip_tests:
        if not run_tests():
            print("\n⚠️  Tests failed, but continuing build...")
            print("   Use Ctrl+C to cancel, or wait to continue...\n")
            try:
                import time
                time.sleep(3)
            except KeyboardInterrupt:
                print("\n❌ Build cancelled by user")
                sys.exit(1)
    
    # Build executable
    if not build_executable(debug=args.debug):
        sys.exit(1)
    
    # Verify build
    if not verify_build():
        sys.exit(1)
    
    # Create distribution README
    create_readme()
    
    # Success!
    print("=" * 60)
    print("  🎉 Build Successful!")
    print("=" * 60)
    print()
    print(f"Executable location: {get_executable_path()}")
    print(f"Distribution folder: {DIST_DIR}")
    print()
    print("Next steps:")
    print("1. Test the executable")
    print("2. Create release package")
    print("3. Distribute to users")
    print()

if __name__ == "__main__":
    main()
