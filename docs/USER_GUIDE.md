# AgentForge User Guide

## Table of Contents
1. [Introduction](#introduction)
2. [Installation](#installation)
3. [Getting Started](#getting-started)
4. [LLM Configuration](#llm-configuration)
5. [MCP Server Setup](#mcp-server-setup)
6. [Using Agentic Workflows](#using-agentic-workflows)
7. [Advanced Features](#advanced-features)
8. [Troubleshooting](#troubleshooting)

---

## Introduction

AgentForge is a production-grade agentic AI desktop application that provides:

- **Multi-LLM Support**: OpenAI, Anthropic, Google Gemini, Azure OpenAI, OpenRouter
- **MCP Integration**: Connect to tools via SSE, HTTP, or Stdio transports
- **Agentic Workflows**: LangGraph-powered iterative task execution (max 10 iterations)
- **Context Management**: Smart memory with caching optimization
- **State Persistence**: Automatic checkpointing and resume capability

---

## Installation

### Option 1: Run from Source

#### Requirements
- Python 3.10 or higher
- pip package manager

#### Steps

1. **Clone the repository:**
```bash
git clone https://github.com/yourusername/AgentForge.git
cd AgentForge
```

2. **Install dependencies:**
```bash
pip install -r requirements.txt
```

3. **Run the application:**
```bash
python src/main.py
```

### Option 2: Use Pre-built Executable

Download the latest release for your platform:
- **Windows**: `AgentForge.exe`
- **macOS**: `AgentForge.app`
- **Linux**: `AgentForge` (AppImage)

Double-click to run. No installation required.

---

## Getting Started

### First Launch

On first launch, AgentForge will:
1. Create a database file (`agentforge.db`) in the application directory
2. Generate encryption keys for secure API key storage
3. Open the main window

### Creating Your First LLM Provider

1. Click **Settings** → **LLM Providers** (or press `Ctrl+,`)
2. Click **Add Provider**
3. Fill in the details:
   - **Name**: Descriptive name (e.g., "GPT-4 Turbo")
   - **Provider Type**: Select from dropdown
   - **API Endpoint**: (Auto-filled for standard providers)
   - **API Key**: Your API key (encrypted before storage)
   - **Model Name**: Specific model (e.g., "gpt-4-turbo-preview")
   - **Temperature**: 0.0-2.0 (default: 0.7)
   - **Max Tokens**: Maximum response length (default: 4096)

4. Click **Test Connection** to verify
5. Click **Save**

### Starting a Conversation

1. Click **New Chat** (or press `Ctrl+N`)
2. Select your LLM provider from the dropdown
3. Type your message in the input field
4. Press `Ctrl+Enter` or click **Send**

The agentic workflow will:
- Prepare context (short-term + long-term memory)
- Call the LLM
- Execute any requested tools
- Iterate up to 10 times if needed
- Present the final response

---

## LLM Configuration

### Supported Providers

#### OpenAI
```
Provider Type: OpenAI
API Endpoint: https://api.openai.com/v1
Models: gpt-4-turbo-preview, gpt-4, gpt-3.5-turbo
Supports: Streaming ✓, Caching ✓ (automatic prefix caching)
```

#### Anthropic (Claude)
```
Provider Type: Anthropic
API Endpoint: https://api.anthropic.com
Models: claude-3-opus-20240229, claude-3-sonnet-20240229
Supports: Streaming ✓, Caching ✓ (cache_control)
```

#### Google Gemini
```
Provider Type: Gemini
API Endpoint: (handled automatically)
Models: gemini-pro, gemini-pro-vision
Supports: Streaming ✓, Caching ✗
```

#### Azure OpenAI
```
Provider Type: Azure OpenAI
API Endpoint: https://<your-resource>.openai.azure.com
Models: Your deployment name
Supports: Streaming ✓, Caching ✓
```

#### OpenRouter
```
Provider Type: OpenRouter
API Endpoint: https://openrouter.ai/api/v1
Models: Any OpenRouter model
Supports: Streaming ✓, Caching ✗
```

### Context Caching

Context caching reduces costs by up to 90% for long conversations:

- **Anthropic**: Uses `cache_control` ephemeral caching
- **OpenAI**: Uses automatic prefix caching (GPT-4 Turbo/GPT-4o)

**When enabled:**
- Previous conversation context is cached
- Only new messages incur full cost
- Cached tokens cost ~10% of regular tokens

**Best practices:**
- Enable caching for conversations with >10 messages
- Use for long research sessions or code reviews
- Monitor cache metrics in conversation settings

---

## MCP Server Setup

### What is MCP?

Model Context Protocol (MCP) allows LLMs to use external tools and data sources.

### Built-in Filesystem Server

AgentForge includes a filesystem server with 10 tools:

1. **read_file**: Read file contents
2. **write_file**: Write data to file
3. **list_directory**: List directory contents
4. **create_directory**: Create new directory
5. **delete_file**: Delete file
6. **move_file**: Move/rename file
7. **file_info**: Get file metadata
8. **search_files**: Search for files
9. **read_multiple_files**: Read multiple files
10. **file_tree**: Get directory tree

**Automatic activation:** The filesystem server starts automatically on launch.

### Adding Custom MCP Servers

#### SSE (Server-Sent Events) Transport

```
1. Go to Settings → MCP Servers
2. Click Add Server
3. Configure:
   - Name: "My SSE Server"
   - Transport: SSE
   - Endpoint: http://localhost:8080/sse
   - Timeout: 5000ms
4. Click Save
```

#### HTTP Transport

```
1. Settings → MCP Servers → Add Server
2. Configure:
   - Name: "My HTTP Server"
   - Transport: HTTP
   - Endpoint: http://localhost:8080/mcp
3. Save
```

#### Stdio (Subprocess) Transport

```
1. Settings → MCP Servers → Add Server
2. Configure:
   - Name: "My Stdio Server"
   - Transport: Stdio
   - Command: /path/to/server
   - Arguments: ["--arg1", "value1"]
   - Environment: {"KEY": "value"}
3. Save
```

### Using Tools in Conversations

Once configured, tools are automatically available to the LLM:

**User:** "Read the contents of README.md"

**Assistant:** (internally calls filesystem.read_file with path="README.md")
"Here are the contents of README.md: ..."

---

## Using Agentic Workflows

### How It Works

AgentForge uses a 7-node LangGraph workflow:

```
1. PREPARE CONTEXT → Manage memory (20 messages + summary)
2. CALL LLM → Generate response with tool detection
3. EXECUTE TOOLS → Run requested MCP tools
4. AGGREGATE RESULTS → Combine tool outputs
5. EVALUATE STATE → Check iteration limits
6. DECIDE NEXT → Continue or finish?
7. FINALIZE RESPONSE → Save to database
```

### Iteration Control

**Maximum iterations:** 10 (configurable per conversation)

**Loop termination:**
- Task complete (no pending tool calls)
- Max iterations reached
- Token budget exceeded
- Error retry limit reached

### Monitoring Workflow Progress

During execution, you'll see:
- **Iteration count**: Current iteration number
- **Token usage**: Total tokens consumed
- **Tool executions**: Which tools were called
- **Cache status**: Whether caching is active

---

## Advanced Features

### Conversation Branching

Create alternate conversation paths:

1. Right-click on any message
2. Select "Branch from here"
3. Continue with different approach

Each branch maintains its own state and checkpoints.

### Checkpoint Resume

If a workflow is interrupted:

1. Reopen the conversation
2. Click "Resume from last checkpoint"
3. Workflow continues from last saved state

### Token Budget Management

Set per-conversation token budgets:

1. Conversation Settings → Token Budget
2. Enter maximum tokens (default: 100,000)
3. Workflow stops automatically when budget is exceeded

### Cache Metrics

View caching effectiveness:

1. Conversation Settings → Cache Metrics
2. See:
   - Cache hit rate
   - Tokens saved
   - Cost reduction percentage

---

## Troubleshooting

### Application Won't Start

**Error: Database locked**
```
Solution: Close all other AgentForge instances
```

**Error: Missing encryption key**
```
Solution:
1. Delete encryption key file
2. Restart application (new key generated)
3. Re-enter API keys
```

### LLM Connection Issues

**Error: Invalid API key**
```
Solution:
1. Settings → LLM Providers
2. Edit provider
3. Enter correct API key
4. Test connection
```

**Error: Rate limit exceeded**
```
Solution:
- Wait for rate limit reset
- Reduce message frequency
- Upgrade API plan
```

### MCP Server Issues

**Error: Server not responding**
```
Solution:
1. Check server endpoint/command
2. Verify server is running
3. Check firewall settings
4. Review server logs
```

**Error: Tool execution failed**
```
Solution:
1. Check tool arguments format
2. Verify file permissions (for filesystem tools)
3. Review error message in conversation
```

### Performance Issues

**Slow response times:**
```
Solutions:
- Enable context caching
- Reduce max_tokens setting
- Use faster model
- Check network connection
```

**High memory usage:**
```
Solutions:
- Clear old conversations
- Reduce token budget
- Restart application
```

### Database Issues

**Error: Database corruption**
```
Solution:
1. Backup agentforge.db
2. Delete original file
3. Restart application (creates new DB)
4. Import conversations if needed
```

---

## Keyboard Shortcuts

| Shortcut | Action |
|----------|--------|
| `Ctrl+N` | New conversation |
| `Ctrl+K` | Clear conversation |
| `Ctrl+,` | Open settings |
| `Ctrl+Enter` | Send message |
| `Ctrl+/` | Show/hide sidebar |
| `Ctrl+F` | Search conversations |
| `Ctrl+Q` | Quit application |

---

## Data Storage

### Locations

**Windows:** `%APPDATA%\AgentForge\`
**macOS:** `~/Library/Application Support/AgentForge/`
**Linux:** `~/.config/AgentForge/`

### Files

- `agentforge.db` - SQLite database (conversations, settings)
- `encryption.key` - Fernet encryption key (keep secure!)
- `agentforge.log` - Application logs

### Backup

**Recommended backup strategy:**
1. Export conversations regularly (Settings → Export Data)
2. Backup encryption key separately
3. Keep multiple backup versions

---

## Privacy & Security

### API Key Storage
- All API keys encrypted with Fernet (AES-128)
- Encryption key stored OS-specific secure location
- Never transmitted in plaintext

### Data Privacy
- All processing happens locally
- No data sent to third parties (except LLM providers)
- Conversations stored only on your device

### Network Security
- HTTPS enforced for all API calls
- Certificate validation enabled
- No telemetry or analytics

---

## Support

**Documentation:** https://github.com/yourusername/AgentForge/docs
**Issues:** https://github.com/yourusername/AgentForge/issues
**Discussions:** https://github.com/yourusername/AgentForge/discussions

---

*Version 1.0.0 | Last Updated: November 17, 2025*
