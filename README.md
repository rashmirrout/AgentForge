# AgentForge

**A Production-Grade Agentic AI Desktop Framework**

AgentForge is a comprehensive desktop application that provides a professional chat interface for building and running agentic AI workflows. It features multi-LLM provider support, Model Context Protocol (MCP) integration, and advanced workflow orchestration with LangGraph.

[![Python 3.10+](https://img.shields.io/badge/python-3.10+-blue.svg)](https://www.python.org/downloads/)
[![UV](https://img.shields.io/badge/uv-compatible-green.svg)](https://github.com/astral-sh/uv)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)

## ✨ Features

### 🤖 Multi-LLM Provider Support
- **Flexible Configuration**: User-defined models and custom API endpoints
- **Multiple Providers**: OpenAI, Anthropic Claude, Google Gemini, Azure OpenAI, OpenRouter
- **Streaming Responses**: Real-time token-by-token rendering with visual feedback
- **Context Caching**: Up to 90% cost reduction with intelligent prompt caching

### 🔧 MCP Server Integration
- **Three Transport Types**: SSE (Server-Sent Events), HTTP, and Stdio
- **Built-in Tools**: 10 filesystem operations out-of-the-box
- **External Servers**: Connect to Python, Node.js, or Docker MCP servers
- **Tool Discovery**: Automatic schema extraction and registration

### 🔄 Agentic Workflows (LangGraph)
- **7-Node State Machine**: Sophisticated workflow orchestration
- **Iterative Execution**: Up to 10 iterations with intelligent loop detection
- **State Persistence**: Automatic checkpointing and resume capability
- **Memory Management**: Short-term (20 messages) + long-term (summarization)

### 🎨 Professional Desktop UI
- **Claude Desktop Aesthetic**: Modern, clean interface with dark theme
- **Keyboard Shortcuts**: Full keyboard navigation (Ctrl+N, Ctrl+K, Ctrl+L, etc.)
- **Markdown Rendering**: Code blocks with syntax highlighting
- **Loading Indicators**: Visual feedback during workflow execution

### 🔒 Security & Privacy
- **Encrypted API Keys**: Fernet symmetric encryption
- **OS-Secure Storage**: Keys stored in platform-specific secure locations
- **Local Database**: All data stays on your machine (SQLite)
- **Audit Trail**: Complete logging of all tool executions

## 🚀 Quick Start

### Prerequisites
- **Python 3.10 or higher**
- **UV** (recommended) or pip

### Installation with UV (Recommended)

UV is an ultra-fast Python package manager that's 10-100x faster than pip.

**1. Install UV:**

```bash
# Windows (PowerShell)
powershell -c "irm https://astral.sh/uv/install.ps1 | iex"

# macOS/Linux
curl -LsSf https://astral.sh/uv/install.sh | sh
```

**2. Clone and Setup:**

```bash
git clone https://github.com/rashmirrout/AgentForge.git
cd AgentForge

# Sync all dependencies (creates .venv automatically)
uv sync

# Or sync with dev tools
uv sync --all-extras
```

**3. Run AgentForge:**

```bash
# Option A: Using uv run (recommended)
uv run python src/main.py

# Option B: Activate venv and run
source .venv/bin/activate  # macOS/Linux
.venv\Scripts\activate     # Windows
python src/main.py
```

### Installation with pip (Traditional)

```bash
# Clone repository
git clone https://github.com/rashmirrout/AgentForge.git
cd AgentForge

# Create virtual environment
python -m venv .venv
source .venv/bin/activate  # macOS/Linux
.venv\Scripts\activate     # Windows

# Install dependencies
pip install -r requirements.txt

# Run application
python src/main.py
```

For detailed UV usage, see [UV_GUIDE.md](UV_GUIDE.md).

## 📖 Documentation

- **[User Guide](docs/USER_GUIDE.md)** - Complete usage documentation
- **[UV Guide](UV_GUIDE.md)** - Modern package management with UV
- **[Implementation Status](IMPLEMENTATION_STATUS.md)** - Development progress

## 🏗️ Project Status

**Overall Progress: 97% Complete** 🎉

### ✅ Phase 1: Foundation (100%)
- [x] SQLite database schema (11 tables with indexes)
- [x] Pydantic data models with validation
- [x] Async CRUD operations
- [x] Fernet encryption with OS-secure key storage
- [x] Logging system with file and console handlers

### ✅ Phase 2: Professional UI & LLM Integration (100%)
- [x] PySide6 main window with Claude Desktop design
- [x] Chat interface with message bubbles and markdown
- [x] Settings dialog for LLM provider management
- [x] Multi-provider LLM support (OpenAI, Anthropic, Gemini, Azure, OpenRouter)
- [x] Streaming response handler with QThread integration
- [x] Context caching (Anthropic cache_control, OpenAI prefix caching)

### ✅ Phase 3: MCP Integration (100%)
- [x] SSE transport implementation
- [x] HTTP transport implementation
- [x] Stdio transport with JSON-RPC
- [x] Built-in filesystem MCP server (10 tools)
- [x] MCP client and server registry
- [x] Tool execution and discovery

### ✅ Phase 4: Agentic Workflows (100%)
- [x] LangGraph 7-node state machine
- [x] Context management and caching
- [x] Memory system (short-term + long-term summarization)
- [x] State checkpointing and resume
- [x] Workflow manager with UI integration

### ✅ Phase 5: Polish & Packaging (97%)
- [x] Keyboard shortcuts (Ctrl+N, Ctrl+K, Ctrl+L, Ctrl+,, Ctrl+Q)
- [x] Loading indicators and progress visualization
- [x] Error handling and recovery
- [x] PyInstaller build configuration
- [x] Comprehensive testing (20+ unit tests)
- [x] Complete documentation
- [x] UV/UVX support
- [ ] Final executable build and testing

## 🎯 Key Features

### Keyboard Shortcuts
- **Ctrl+N**: New chat
- **Ctrl+K**: Clear chat display
- **Ctrl+L**: Focus message input
- **Ctrl+,**: Open settings
- **Ctrl+Q**: Quit application
- **Ctrl+Enter**: Send message (from input field)

### Supported LLM Providers
1. **OpenAI** - GPT-4, GPT-3.5
2. **Anthropic** - Claude 3 (Opus, Sonnet, Haiku)
3. **Google** - Gemini Pro, Gemini Ultra
4. **Azure OpenAI** - Enterprise deployment
5. **OpenRouter** - Access to 100+ models

### MCP Transport Types
1. **SSE (Server-Sent Events)** - Real-time server communication
2. **HTTP** - RESTful API integration
3. **Stdio** - Subprocess-based tool execution

## 🔨 Development

### Running Tests

**With UV:**
```bash
uv run pytest tests/ -v
uv run pytest tests/ --cov=src --cov-report=html
```

**With pip:**
```bash
pytest tests/ -v
pytest tests/ --cov=src --cov-report=html
```

### Building Executable

**With UV (recommended):**
```bash
# Install build dependencies
uv sync --extra build

# Build executable
uv run python build.py

# Or with options
uv run python build.py --clean --skip-tests
```

**With pip:**
```bash
pip install pyinstaller
python build.py
```

### Code Quality

```bash
# Formatting
uv run black src/ tests/

# Linting
uv run ruff check src/ tests/

# Type checking
uv run mypy src/
```

## 🏛️ Architecture

```
AgentForge/
├── src/
│   ├── main.py                  # Application entry point
│   ├── database/                # SQLite database layer
│   │   ├── db_manager.py        # Async CRUD operations
│   │   ├── models.py            # Pydantic models
│   │   └── schema.py            # SQL schema
│   ├── utils/                   # Utility modules
│   │   ├── encryption.py        # API key encryption
│   │   ├── logger.py            # Logging configuration
│   │   └── validators.py        # Input validation
│   ├── ui/                      # PySide6 UI components
│   │   ├── main_window.py       # Main window + shortcuts
│   │   ├── chat_widget.py       # Chat interface
│   │   └── settings_dialog.py   # Settings UI
│   ├── core/                    # LLM integration
│   │   ├── llm_manager.py       # Multi-LLM support
│   │   └── streaming_handler.py # Response streaming
│   ├── mcp/                     # MCP integration
│   │   ├── client.py            # MCP client
│   │   ├── transports/          # SSE, HTTP, Stdio
│   │   └── servers/             # Built-in servers
│   └── workflows/               # Agentic workflows
│       ├── workflow_state.py    # State model
│       ├── context_manager.py   # Memory management
│       ├── graph_builder.py     # LangGraph 7-node
│       └── workflow_manager.py  # UI integration
├── tests/                       # Unit and integration tests
├── docs/                        # Documentation
├── pyproject.toml               # UV/pip configuration
├── requirements.txt             # Pip fallback
└── build.py                     # Build automation
```

## 🗄️ Database Schema

11 tables with complete audit trail:

- **llm_providers** - LLM configurations with encrypted keys
- **mcp_servers** - MCP server configurations
- **mcp_tools** - Tool registry with schemas
- **conversation_threads** - Chat sessions
- **messages** - Individual messages with branching
- **graph_checkpoints** - LangGraph state snapshots
- **tool_executions** - Audit trail
- **cache_metrics** - Performance tracking
- **app_settings** - Configuration

## 🔐 Security

### API Key Encryption
All API keys are encrypted using Fernet before storage:

- **Windows**: `%APPDATA%\AgentForge\.keyfile`
- **macOS**: `~/Library/Application Support/AgentForge/.keyfile`
- **Linux**: `~/.config/agentforge/.keyfile`

### Data Privacy
- ✅ All data stored locally (SQLite)
- ✅ No telemetry or external transmission
- ✅ Complete audit trail
- ✅ Encrypted credentials

## 🎯 Technical Highlights

1. **Async Architecture**: Full async/await with qasync integration
2. **Context Caching**: 90% cost savings with intelligent caching
3. **State Persistence**: Complete checkpoint and resume
4. **Memory Management**: Short-term (20 msgs) + long-term (summary)
5. **Test Coverage**: 20+ unit tests for workflows
6. **Modern Tooling**: UV support for 10-100x faster installs

## 📚 Additional Resources

- [UV Documentation](https://docs.astral.sh/uv/)
- [LangGraph Guide](https://langchain-ai.github.io/langgraph/)
- [MCP Specification](https://modelcontextprotocol.io/)
- [PySide6 Docs](https://doc.qt.io/qtforpython/)

## 🤝 Contributing

Contributions welcome! Please see:
1. Fork the repository
2. Create a feature branch
3. Run tests: `uv run pytest`
4. Submit a pull request

## 📄 License

MIT License - see LICENSE file for details

## 🙏 Acknowledgments

- Built with [PySide6](https://doc.qt.io/qtforpython/) (LGPL)
- Uses [LangGraph](https://github.com/langchain-ai/langgraph) for workflows
- Integrates [Model Context Protocol](https://modelcontextprotocol.io/)
- Inspired by Claude Desktop's interface
- Powered by [UV](https://github.com/astral-sh/uv) for fast dependency management

---

**Status**: 97% Complete | Ready for final build 🚀

**Last Updated**: November 17, 2025

*For questions or support, please open an issue on GitHub.*
