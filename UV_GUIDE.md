# UV/UVX Quick Start Guide for AgentForge

This guide explains how to use UV (the ultra-fast Python package manager) with AgentForge.

## What is UV?

UV is a modern, fast Python package and project manager written in Rust. It's significantly faster than pip and provides better dependency resolution.

**Key Benefits:**
- ⚡ 10-100x faster than pip
- 🔒 Better dependency resolution
- 🎯 Project-based virtual environments
- 📦 Lock file support for reproducible builds
- 🚀 Zero-config tool running with `uvx`

## Installation

### Install UV

**Windows (PowerShell):**
```powershell
powershell -c "irm https://astral.sh/uv/install.ps1 | iex"
```

**macOS/Linux:**
```bash
curl -LsSf https://astral.sh/uv/install.sh | sh
```

**With pip (fallback):**
```bash
pip install uv
```

### Verify Installation

```bash
uv --version
```

## Using AgentForge with UV

### 1. Initial Setup

Clone the repository and sync dependencies:

```bash
# Clone the repo
git clone https://github.com/rashmirrout/AgentForge.git
cd AgentForge

# Sync all dependencies (creates .venv automatically)
uv sync

# Or sync with optional groups
uv sync --all-extras  # Includes dev and build tools
```

This creates a virtual environment in `.venv/` and installs all dependencies from `pyproject.toml`.

### 2. Running AgentForge

**Option A: Using `uv run` (Recommended)**
```bash
# Run the application
uv run python src/main.py

# Or use the project script
uv run agentforge
```

**Option B: Activate virtual environment**
```bash
# Windows
.venv\Scripts\activate

# macOS/Linux
source .venv/bin/activate

# Then run normally
python src/main.py
```

### 3. Development Workflow

**Install dev dependencies:**
```bash
uv sync --extra dev
```

**Run tests:**
```bash
uv run pytest tests/ -v
```

**Run tests with coverage:**
```bash
uv run pytest tests/ --cov=src --cov-report=html
```

**Code formatting:**
```bash
uv run black src/ tests/
```

**Linting:**
```bash
uv run ruff check src/ tests/
```

**Type checking:**
```bash
uv run mypy src/
```

### 4. Building Executable

**Build with UV:**
```bash
# Install build dependencies
uv sync --extra build

# Run build script
uv run python build.py

# Or with options
uv run python build.py --clean --skip-tests
```

### 5. Adding Dependencies

**Add a new runtime dependency:**
```bash
uv add package-name
```

**Add a dev dependency:**
```bash
uv add --dev package-name
```

**Add a specific version:**
```bash
uv add "package-name>=1.0.0,<2.0.0"
```

### 6. Updating Dependencies

**Update all dependencies:**
```bash
uv sync --upgrade
```

**Update specific package:**
```bash
uv add --upgrade package-name
```

## UV vs Traditional Pip

| Task | UV Command | Pip Equivalent |
|------|------------|----------------|
| Create venv | `uv venv` | `python -m venv .venv` |
| Install deps | `uv sync` | `pip install -r requirements.txt` |
| Add package | `uv add package` | `pip install package` + manual update |
| Run script | `uv run script.py` | Activate venv first |
| Run tool | `uvx tool` | `pipx run tool` |

## Lock File

UV automatically creates a `uv.lock` file that ensures reproducible installations:

```bash
# Commit uv.lock to git for reproducibility
git add uv.lock
git commit -m "Lock dependencies"
```

## Common Commands Cheat Sheet

```bash
# Project Setup
uv sync                      # Install all dependencies
uv sync --all-extras        # Install with dev + build tools
uv venv                     # Create virtual environment

# Running Code
uv run python script.py     # Run Python script
uv run pytest              # Run tests
uv run agentforge          # Run project CLI

# Package Management
uv add package             # Add dependency
uv add --dev package       # Add dev dependency
uv remove package          # Remove dependency
uv sync --upgrade          # Update all packages

# Building
uv run python build.py     # Build executable
uv run pyinstaller spec    # Direct PyInstaller

# Tools (without installation)
uvx black .                # Format code
uvx ruff check .           # Lint code
uvx pytest                 # Run tests
```

## Troubleshooting

### UV not found after installation

Add UV to your PATH:

**Windows:**
```powershell
$env:PATH += ";$HOME\.cargo\bin"
```

**macOS/Linux:**
```bash
export PATH="$HOME/.cargo/bin:$PATH"
```

### Dependencies not syncing

Try clearing the cache:
```bash
uv cache clean
uv sync --reinstall
```

### Virtual environment issues

Remove and recreate:
```bash
rm -rf .venv
uv sync
```

## Migration from pip

If you're migrating from traditional pip:

1. **Keep requirements.txt** (optional, for compatibility)
2. **UV reads pyproject.toml** (primary source)
3. **Generated .venv** replaces manual venv creation
4. **uv.lock** ensures reproducibility (like poetry.lock)

## Performance Comparison

Typical AgentForge dependency installation:

- **pip**: ~45 seconds
- **UV**: ~3 seconds

## Additional Resources

- [UV Documentation](https://docs.astral.sh/uv/)
- [UV GitHub](https://github.com/astral-sh/uv)
- [Python Packaging Guide](https://packaging.python.org/)

## Support

If you encounter issues with UV:

1. Check UV version: `uv --version` (use latest)
2. Clear cache: `uv cache clean`
3. Reinstall: `uv sync --reinstall`
4. Fallback to pip: `pip install -r requirements.txt`

---

**Recommended**: Use UV for development and building. It's significantly faster and more reliable than traditional tools.
