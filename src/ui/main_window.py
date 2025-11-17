"""
Main application window for AgentForge.

Provides the primary UI with sidebar navigation and chat interface.
"""

import logging
import asyncio
from typing import Optional
from PySide6.QtWidgets import (
    QMainWindow,
    QWidget,
    QVBoxLayout,
    QHBoxLayout,
    QSplitter,
    QListWidget,
    QListWidgetItem,
    QPushButton,
    QLabel,
    QStatusBar,
    QProgressBar,
    QMenu,
    QInputDialog,
    QMessageBox,
    QToolButton,
)
from PySide6.QtCore import Qt, Signal, QSize
from PySide6.QtGui import QIcon, QAction, QKeySequence, QFont

from .chat_widget import ChatWidget
from .settings_dialog import SettingsDialog
from ..database.db_manager import DatabaseManager
from ..database.models import ConversationThread

logger = logging.getLogger(__name__)


class MainWindow(QMainWindow):
    """
    Main application window with Claude Desktop inspired interface.
    
    Layout:
    - Left sidebar: Conversation threads list
    - Center: Chat widget with message display and input
    - Top toolbar: Settings and actions
    """
    
    # Signals
    thread_selected = Signal(str)  # thread_id
    new_thread_requested = Signal()
    
    def __init__(self, db_manager: DatabaseManager):
        """
        Initialize main window.
        
        Args:
            db_manager: Database manager instance
        """
        super().__init__()
        
        self.db_manager = db_manager
        self.current_thread_id: Optional[str] = None
        
        self._setup_ui()
        self._load_stylesheet()
        self._setup_shortcuts()
        self._connect_signals()
        
        logger.info("Main window initialized")
    
    def _setup_ui(self) -> None:
        """Set up the user interface."""
        # Window properties
        self.setWindowTitle("AgentForge")
        self.setMinimumSize(1200, 800)
        self.resize(1400, 900)
        
        # Central widget
        central_widget = QWidget()
        self.setCentralWidget(central_widget)
        
        # Main layout
        main_layout = QHBoxLayout(central_widget)
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.setSpacing(0)
        
        # Create splitter for sidebar and chat area
        splitter = QSplitter(Qt.Horizontal)
        
        # Left sidebar
        sidebar = self._create_sidebar()
        splitter.addWidget(sidebar)
        
        # Chat area
        self.chat_widget = ChatWidget(self.db_manager)
        splitter.addWidget(self.chat_widget)
        
        # Set splitter proportions (sidebar: chat = 1:4)
        splitter.setSizes([250, 1000])
        splitter.setCollapsible(0, False)
        splitter.setCollapsible(1, False)
        
        main_layout.addWidget(splitter)
        
        # Status bar with progress indicator
        self.status_bar = QStatusBar()
        self.setStatusBar(self.status_bar)
        
        # Add progress bar to status bar
        self.progress_bar = QProgressBar()
        self.progress_bar.setMaximumWidth(200)
        self.progress_bar.setMaximumHeight(16)
        self.progress_bar.setTextVisible(False)
        self.progress_bar.hide()
        self.status_bar.addPermanentWidget(self.progress_bar)
        
        self.status_bar.showMessage("Ready")
    
    def _create_sidebar(self) -> QWidget:
        """Create the left sidebar with conversation threads."""
        sidebar = QWidget()
        sidebar.setObjectName("sidebar")
        sidebar.setMinimumWidth(200)
        sidebar.setMaximumWidth(400)
        
        layout = QVBoxLayout(sidebar)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        
        # Header
        header = QWidget()
        header_layout = QVBoxLayout(header)
        header_layout.setContentsMargins(16, 16, 16, 16)
        
        # Title
        title_label = QLabel("AgentForge")
        title_label.setObjectName("headerLabel")
        header_layout.addWidget(title_label)
        
        # New chat button
        new_chat_btn = QPushButton("+ New Chat")
        new_chat_btn.setObjectName("primaryButton")
        new_chat_btn.setCursor(Qt.PointingHandCursor)
        new_chat_btn.clicked.connect(self._on_new_chat)
        header_layout.addWidget(new_chat_btn)
        
        layout.addWidget(header)
        
        # Conversation threads list
        self.threads_list = QListWidget()
        self.threads_list.setObjectName("threadsList")
        self.threads_list.itemClicked.connect(self._on_thread_selected)
        self.threads_list.setContextMenuPolicy(Qt.CustomContextMenu)
        self.threads_list.customContextMenuRequested.connect(self._show_thread_context_menu)
        layout.addWidget(self.threads_list)
        
        # Settings button
        settings_btn = QPushButton("⚙ Settings")
        settings_btn.setObjectName("secondaryButton")
        settings_btn.setCursor(Qt.PointingHandCursor)
        settings_btn.clicked.connect(self._on_settings)
        settings_btn.setMinimumHeight(40)
        layout.addWidget(settings_btn)
        
        return sidebar
    
    def _load_stylesheet(self) -> None:
        """Load the dark theme stylesheet."""
        try:
            from pathlib import Path
            style_path = Path(__file__).parent.parent / "resources" / "styles" / "dark.qss"
            
            if style_path.exists():
                with open(style_path, 'r') as f:
                    self.setStyleSheet(f.read())
                logger.info("Stylesheet loaded successfully")
            else:
                logger.warning(f"Stylesheet not found at {style_path}")
        except Exception as e:
            logger.error(f"Failed to load stylesheet: {e}")
    
    def _setup_shortcuts(self) -> None:
        """Set up keyboard shortcuts."""
        # New chat: Ctrl+N
        new_chat_action = QAction("New Chat", self)
        new_chat_action.setShortcut(QKeySequence.StandardKey.New)
        new_chat_action.triggered.connect(self._on_new_chat)
        self.addAction(new_chat_action)
        
        # Clear current chat: Ctrl+K
        clear_chat_action = QAction("Clear Chat", self)
        clear_chat_action.setShortcut(QKeySequence("Ctrl+K"))
        clear_chat_action.triggered.connect(self._on_clear_chat)
        self.addAction(clear_chat_action)
        
        # Settings: Ctrl+,
        settings_action = QAction("Settings", self)
        settings_action.setShortcut(QKeySequence.StandardKey.Preferences)
        settings_action.triggered.connect(self._on_settings)
        self.addAction(settings_action)
        
        # Quit: Ctrl+Q
        quit_action = QAction("Quit", self)
        quit_action.setShortcut(QKeySequence.StandardKey.Quit)
        quit_action.triggered.connect(self.close)
        self.addAction(quit_action)
        
        # Focus message input: Ctrl+L
        focus_input_action = QAction("Focus Input", self)
        focus_input_action.setShortcut(QKeySequence("Ctrl+L"))
        focus_input_action.triggered.connect(self._focus_message_input)
        self.addAction(focus_input_action)
        
        logger.info("Keyboard shortcuts configured")
    
    def _connect_signals(self) -> None:
        """Connect internal signals."""
        self.thread_selected.connect(lambda thread_id: asyncio.create_task(self._load_thread(thread_id)))
        self.new_thread_requested.connect(lambda: asyncio.create_task(self._create_new_thread()))
        self.chat_widget.message_sent.connect(lambda msg: asyncio.create_task(self._on_message_sent(msg)))
        
        # Connect loading indicators
        self.chat_widget.streaming_started.connect(self._on_streaming_started)
        self.chat_widget.streaming_finished.connect(self._on_streaming_finished)
    
    async def load_threads(self) -> None:
        """Load conversation threads from database."""
        try:
            threads = await self.db_manager.get_all_conversation_threads(limit=50)
            
            self.threads_list.clear()
            
            for thread in threads:
                item = QListWidgetItem(thread.title)
                item.setData(Qt.UserRole, thread.id)
                self.threads_list.addItem(item)
                
                # Select current thread
                if thread.id == self.current_thread_id:
                    item.setSelected(True)
                    self.threads_list.setCurrentItem(item)
            
            logger.info(f"Loaded {len(threads)} conversation threads")
            
        except Exception as e:
            logger.error(f"Failed to load threads: {e}")
            self.status_bar.showMessage(f"Error loading threads: {e}")
    
    def _on_thread_selected(self, item: QListWidgetItem) -> None:
        """Handle thread selection from list."""
        thread_id = item.data(Qt.UserRole)
        import asyncio
        asyncio.create_task(self._load_thread(thread_id))
    
    def _show_thread_context_menu(self, position) -> None:
        """Show context menu for thread list item."""
        item = self.threads_list.itemAt(position)
        if not item:
            return
        
        thread_id = item.data(Qt.UserRole)
        
        menu = QMenu(self)
        
        rename_action = QAction("Rename Conversation", self)
        rename_action.triggered.connect(lambda: self._rename_thread(thread_id, item))
        menu.addAction(rename_action)
        
        delete_action = QAction("Delete Conversation", self)
        delete_action.triggered.connect(lambda: self._delete_thread(thread_id))
        menu.addAction(delete_action)
        
        menu.exec_(self.threads_list.mapToGlobal(position))
    
    def _rename_thread_by_id(self, thread_id: str) -> None:
        """Rename a conversation thread by ID (called from icon button)."""
        import asyncio
        asyncio.create_task(self._rename_thread_dialog(thread_id))
    
    async def _rename_thread_dialog(self, thread_id: str) -> None:
        """Show rename dialog and update thread."""
        try:
            thread = await self.db_manager.get_conversation_thread(thread_id)
            if not thread:
                return
            
            new_title, ok = QInputDialog.getText(
                self,
                "Rename Conversation",
                "Enter new conversation name:",
                text=thread.title
            )
            
            if ok and new_title.strip():
                thread.title = new_title.strip()
                await self.db_manager.update_conversation_thread(thread)
                
                # Update window title if this is the current thread
                if thread_id == self.current_thread_id:
                    self.setWindowTitle(f"AgentForge - {new_title.strip()}")
                
                # Reload threads to show updated name
                await self.load_threads()
                
                self.status_bar.showMessage(f"Renamed conversation to '{new_title.strip()}'", 3000)
                logger.info(f"Renamed thread {thread_id} to '{new_title.strip()}'")
        except Exception as e:
            logger.error(f"Failed to rename thread: {e}")
            self.status_bar.showMessage(f"Error renaming conversation: {e}")
    
    def _rename_thread(self, thread_id: str, item: QListWidgetItem) -> None:
        """Rename a conversation thread."""
        current_title = item.text()
        new_title, ok = QInputDialog.getText(
            self,
            "Rename Conversation",
            "Enter new conversation name:",
            text=current_title
        )
        
        if ok and new_title.strip():
            import asyncio
            asyncio.create_task(self._update_thread_title(thread_id, new_title.strip(), item))
    
    async def _update_thread_title(self, thread_id: str, new_title: str, item: QListWidgetItem) -> None:
        """Update thread title in database and UI."""
        try:
            thread = await self.db_manager.get_conversation_thread(thread_id)
            if thread:
                thread.title = new_title
                await self.db_manager.update_conversation_thread(thread)
                item.setText(new_title)
                
                # Update window title if this is the current thread
                if thread_id == self.current_thread_id:
                    self.setWindowTitle(f"AgentForge - {new_title}")
                
                self.status_bar.showMessage(f"Renamed conversation to '{new_title}'", 3000)
                logger.info(f"Renamed thread {thread_id} to '{new_title}'")
        except Exception as e:
            logger.error(f"Failed to rename thread: {e}")
            self.status_bar.showMessage(f"Error renaming conversation: {e}")
    
    def _delete_thread(self, thread_id: str) -> None:
        """Delete a conversation thread with confirmation."""
        reply = QMessageBox.question(
            self,
            "Delete Conversation",
            "Are you sure you want to delete this conversation? This action cannot be undone.",
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.No
        )
        
        if reply == QMessageBox.Yes:
            import asyncio
            asyncio.create_task(self._delete_thread_async(thread_id))
    
    async def _delete_thread_async(self, thread_id: str) -> None:
        """Delete thread from database and UI."""
        try:
            # Delete messages first (foreign key constraint)
            await self.db_manager.connection.execute(
                "DELETE FROM messages WHERE thread_id = ?",
                (thread_id,)
            )
            
            # Delete thread
            await self.db_manager.connection.execute(
                "DELETE FROM conversation_threads WHERE id = ?",
                (thread_id,)
            )
            await self.db_manager.connection.commit()
            
            # If this was the current thread, clear chat and create new thread
            if thread_id == self.current_thread_id:
                self.current_thread_id = None
                self.chat_widget.message_display.clear()
                self.setWindowTitle("AgentForge")
            
            # Reload threads list
            await self.load_threads()
            
            self.status_bar.showMessage("Conversation deleted", 3000)
            logger.info(f"Deleted thread {thread_id}")
            
        except Exception as e:
            logger.error(f"Failed to delete thread: {e}")
            self.status_bar.showMessage(f"Error deleting conversation: {e}")
    
    async def _load_thread(self, thread_id: str) -> None:
        """Load selected conversation thread."""
        try:
            self.current_thread_id = thread_id
            await self.chat_widget.load_thread(thread_id)
            
            # Update window title
            thread = await self.db_manager.get_conversation_thread(thread_id)
            if thread:
                self.setWindowTitle(f"AgentForge - {thread.title}")
            
            self.status_bar.showMessage(f"Loaded thread: {thread_id[:8]}...")
            
        except Exception as e:
            logger.error(f"Failed to load thread {thread_id}: {e}")
            self.status_bar.showMessage(f"Error loading thread: {e}")
    
    def _on_new_chat(self) -> None:
        """Handle new chat button click."""
        # Schedule the async function to run in the event loop
        import asyncio
        asyncio.create_task(self._create_new_thread())
    
    async def _create_new_thread(self) -> None:
        """Create a new conversation thread."""
        try:
            from datetime import datetime
            import uuid
            
            # Create new thread
            thread = ConversationThread(
                id=str(uuid.uuid4()),
                title="New Conversation",
                llm_provider_id=None,  # Will be set on first message
                created_at=datetime.now(),
                updated_at=datetime.now(),
                message_count=0,
                total_tokens_used=0,
            )
            
            await self.db_manager.create_conversation_thread(thread)
            
            # Reload threads list
            await self.load_threads()
            
            # Select the new thread
            self.current_thread_id = thread.id
            await self.chat_widget.load_thread(thread.id)
            
            self.status_bar.showMessage("New conversation started")
            logger.info(f"Created new thread: {thread.id}")
            
        except Exception as e:
            logger.error(f"Failed to create new thread: {e}")
            self.status_bar.showMessage(f"Error creating thread: {e}")
    
    def _on_settings(self) -> None:
        """Open settings dialog."""
        dialog = SettingsDialog(self.db_manager, self)
        dialog.provider_updated.connect(lambda: asyncio.create_task(self.chat_widget._reload_llm_providers()))
        dialog.exec()
    
    async def _on_message_sent(self, message: str) -> None:
        """Handle message sent from chat widget."""
        try:
            # Ensure we have a thread
            if not self.current_thread_id:
                await self._create_new_thread()
            
            # Update status
            self.status_bar.showMessage("Processing message...")
            
            # Process message (will be handled by chat widget)
            logger.info(f"Message sent in thread {self.current_thread_id}")
            
        except Exception as e:
            logger.error(f"Error handling message: {e}")
            self.status_bar.showMessage(f"Error: {e}")
    
    def _on_clear_chat(self) -> None:
        """Clear the current chat display."""
        if self.chat_widget:
            self.chat_widget.message_display.clear()
            self.status_bar.showMessage("Chat cleared", 3000)
    
    def _focus_message_input(self) -> None:
        """Focus the message input field."""
        if self.chat_widget:
            self.chat_widget.message_input.setFocus()
    
    def _on_streaming_started(self) -> None:
        """Handle streaming started event."""
        self.progress_bar.setRange(0, 0)  # Indeterminate progress
        self.progress_bar.show()
        self.status_bar.showMessage("Processing workflow...")
    
    def _on_streaming_finished(self) -> None:
        """Handle streaming finished event."""
        self.progress_bar.hide()
        self.status_bar.showMessage("Ready", 2000)
    
    def set_status(self, message: str, timeout: int = 5000) -> None:
        """
        Set status bar message.
        
        Args:
            message: Status message to display
            timeout: Timeout in milliseconds (0 for permanent)
        """
        self.status_bar.showMessage(message, timeout)
    
    def closeEvent(self, event) -> None:
        """Handle window close event."""
        logger.info("Main window closing")
        event.accept()
