"""
AgentForge - Production-grade agentic AI desktop framework.

Main application entry point with Qt event loop and async integration.
"""

import sys
import asyncio
import logging
from pathlib import Path

from PySide6.QtWidgets import QApplication
from PySide6.QtCore import Qt, QTimer
import qasync

# Import with src prefix for PyInstaller compatibility
try:
    # Try relative imports first (for development)
    from utils.logger import setup_logger
    from utils.encryption import EncryptionManager
    from database.db_manager import DatabaseManager
    from ui.main_window import MainWindow
    from core.llm_manager import LLMManager
    from mcp.client import MCPClient
    from mcp.servers.filesystem_server import FilesystemServer
    from workflows.workflow_manager import WorkflowManager
except ImportError:
    # Fall back to src prefix (for PyInstaller bundle)
    from src.utils.logger import setup_logger
    from src.utils.encryption import EncryptionManager
    from src.database.db_manager import DatabaseManager
    from src.ui.main_window import MainWindow
    from src.core.llm_manager import LLMManager
    from src.mcp.client import MCPClient
    from src.mcp.servers.filesystem_server import FilesystemServer
    from src.workflows.workflow_manager import WorkflowManager

logger = logging.getLogger(__name__)

async def initialize_app() -> tuple[DatabaseManager, EncryptionManager, LLMManager, MCPClient, WorkflowManager]:
    """
    Initialize application components.
    
    Returns:
        Tuple of (database_manager, encryption_manager, llm_manager, mcp_client, workflow_manager)
    """
    logger.info("Initializing AgentForge...")
    
    # Initialize encryption
    encryption_manager = EncryptionManager()
    if not encryption_manager.verify_integrity():
        logger.error("Encryption integrity check failed!")
        raise RuntimeError("Failed to initialize encryption")
    
    logger.info("Encryption manager initialized")
    
    # Initialize database
    db_path = Path("data/agentforge.db")
    db_path.parent.mkdir(parents=True, exist_ok=True)
    
    db_manager = DatabaseManager(str(db_path))
    await db_manager.initialize()
    
    logger.info("Database initialized")
    
    # Initialize LLM manager
    llm_manager = LLMManager(encryption_manager)
    
    # Load active provider if exists
    providers = await db_manager.get_all_llm_providers(active_only=True)
    if providers:
        llm_manager.set_provider(providers[0])
        logger.info(f"Loaded active provider: {providers[0].name}")
    
    logger.info("LLM manager initialized")
    
    # Initialize MCP client
    mcp_client = MCPClient(db_manager)
    logger.info("MCP client initialized")
    
    # Register built-in filesystem server
    # Allow access to entire filesystem (user's responsibility to use safely)
    filesystem_server = FilesystemServer(allowed_paths=["C:\\", str(Path.home())])
    mcp_client.register_builtin_server("filesystem", filesystem_server)
    logger.info("Registered built-in filesystem server with 10 tools")
    
    # Initialize workflow manager (permission callback will be set later)
    workflow_manager = WorkflowManager(llm_manager, mcp_client, db_manager)
    logger.info("Workflow manager initialized")
    
    return db_manager, encryption_manager, llm_manager, mcp_client, workflow_manager

def main():
    """Main application entry point."""
    try:
        # Set up logging first
        setup_logger()
        
        # Set application metadata
        QApplication.setApplicationName("AgentForge")
        QApplication.setOrganizationName("AgentForge")
        QApplication.setOrganizationDomain("agentforge.ai")
        
        # Enable high DPI scaling
        QApplication.setAttribute(Qt.ApplicationAttribute.AA_EnableHighDpiScaling, True)
        QApplication.setAttribute(Qt.ApplicationAttribute.AA_UseHighDpiPixmaps, True)
        
        # Create Qt application
        app = QApplication(sys.argv)
        
        # Create async event loop using qasync
        loop = qasync.QEventLoop(app)
        asyncio.set_event_loop(loop)
        
        # Initialize application components
        with loop:
            db_manager, encryption_manager, llm_manager, mcp_client, workflow_manager = loop.run_until_complete(
                initialize_app()
            )
            
            # Create and show main window
            main_window = MainWindow(db_manager)
            
            # Create permission callback that shows dialog
            async def permission_callback(tool_name, arguments):
                """Request user permission for tool execution."""
                from ui.tool_permission_dialog import ToolPermissionDialog
                from PySide6.QtCore import QTimer
                
                # Need to run dialog in main thread
                result = [False, False]  # [approved, always_approve]
                
                def show_dialog():
                    approved, always_approve = ToolPermissionDialog.request_permission(
                        tool_name, arguments, main_window
                    )
                    result[0] = approved
                    result[1] = always_approve
                
                # Run dialog synchronously in Qt event loop
                QTimer.singleShot(0, show_dialog)
                
                # Wait for dialog to complete (simple wait)
                await asyncio.sleep(0.1)
                while QApplication.instance().hasPendingEvents():
                    QApplication.processEvents()
                    await asyncio.sleep(0.05)
                
                return result[0], result[1]
            
            # Set permission callback in workflow manager
            workflow_manager.permission_callback = permission_callback
            workflow_manager.graph_builder.permission_callback = permission_callback
            
            main_window.chat_widget.set_workflow_manager(workflow_manager)
            
            # Load conversation threads
            loop.run_until_complete(main_window.load_threads())
            
            main_window.show()
            
            logger.info("AgentForge started successfully")
            logger.info("Phase 5 - Workflow integration complete")
            
            # Run application
            loop.run_forever()
        
        # Cleanup
        logger.info("Shutting down...")
        loop.run_until_complete(db_manager.close())
        logger.info("Application shutdown complete")
        
        return 0
        
    except KeyboardInterrupt:
        logger.info("Application interrupted by user")
        return 0
    except Exception as e:
        logger.error(f"Fatal error: {e}", exc_info=True)
        return 1

if __name__ == "__main__":
    sys.exit(main())
