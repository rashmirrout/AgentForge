"""
Chat widget for displaying conversation messages and handling user input.

Provides message rendering with markdown support and streaming capabilities.
"""

import logging
from typing import Optional, List
from datetime import datetime
import uuid

from PySide6.QtWidgets import (
    QWidget,
    QVBoxLayout,
    QTextEdit,
    QPlainTextEdit,
    QPushButton,
    QHBoxLayout,
    QScrollArea,
    QLabel,
    QComboBox,
)
from PySide6.QtCore import Qt, Signal, QThread, QTimer
from PySide6.QtGui import QTextCursor, QFont

from ..database.db_manager import DatabaseManager
from ..database.models import Message, MessageRole, LLMProvider
from ..core.llm_manager import LLMManager
from ..core.streaming_handler import StreamingHandler
from ..workflows.workflow_manager import WorkflowManager

logger = logging.getLogger(__name__)

class ChatWidget(QWidget):
    """
    Chat interface widget with message display and input.
    
    Features:
    - Message bubble rendering with markdown
    - Streaming message updates
    - User input with send button
    - Auto-scroll to latest message
    """
    
    # Signals
    message_sent = Signal(str)
    streaming_started = Signal()
    streaming_finished = Signal()
    
    def __init__(self, db_manager: DatabaseManager):
        """
        Initialize chat widget.
        
        Args:
            db_manager: Database manager instance
        """
        super().__init__()
        
        self.db_manager = db_manager
        self.current_thread_id: Optional[str] = None
        self.llm_manager: Optional[LLMManager] = None
        self.streaming_handler: Optional[StreamingHandler] = None
        self.workflow_manager: Optional[WorkflowManager] = None
        
        self._setup_ui()
        self._connect_signals()
        
        logger.info("Chat widget initialized")
    
    def _setup_ui(self) -> None:
        """Set up the user interface."""
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        
        # LLM Provider selector at top
        llm_selector_container = QWidget()
        llm_selector_layout = QHBoxLayout(llm_selector_container)
        llm_selector_layout.setContentsMargins(12, 8, 12, 8)
        llm_selector_layout.setSpacing(8)
        
        llm_label = QLabel("AI Model:")
        llm_label.setStyleSheet("color: #9CA3AF; font-weight: bold;")
        llm_selector_layout.addWidget(llm_label)
        
        self.llm_selector = QComboBox()
        self.llm_selector.setObjectName("llmSelector")
        self.llm_selector.setMinimumWidth(300)
        self.llm_selector.setStyleSheet(
            "QComboBox { background-color: #1F2937; color: #E5E7EB; "
            "padding: 6px 12px; border: 1px solid #374151; border-radius: 4px; }"
            "QComboBox:hover { border-color: #00D4FF; }"
            "QComboBox::drop-down { border: none; }"
            "QComboBox::down-arrow { image: none; border: none; }"
        )
        self.llm_selector.currentIndexChanged.connect(self._on_llm_selected)
        llm_selector_layout.addWidget(self.llm_selector)
        
        llm_selector_layout.addStretch()
        
        llm_selector_container.setStyleSheet(
            "background-color: #111827; border-bottom: 1px solid #374151;"
        )
        layout.addWidget(llm_selector_container)
        
        # Message display area
        self.message_display = QTextEdit()
        self.message_display.setReadOnly(True)
        self.message_display.setObjectName("messageDisplay")
        layout.addWidget(self.message_display)
        
        # Input area
        input_container = QWidget()
        input_layout = QVBoxLayout(input_container)
        input_layout.setContentsMargins(16, 16, 16, 16)
        input_layout.setSpacing(8)
        
        # Message input
        self.message_input = QPlainTextEdit()
        self.message_input.setObjectName("messageInput")
        self.message_input.setPlaceholderText("Type your message here...")
        self.message_input.setMaximumHeight(150)
        self.message_input.setMinimumHeight(60)
        input_layout.addWidget(self.message_input)
        
        # Button row
        button_layout = QHBoxLayout()
        button_layout.addStretch()
        
        self.send_button = QPushButton("Send")
        self.send_button.setObjectName("primaryButton")
        self.send_button.setCursor(Qt.PointingHandCursor)
        self.send_button.clicked.connect(self._on_send_clicked)
        self.send_button.setMinimumWidth(100)
        button_layout.addWidget(self.send_button)
        
        input_layout.addLayout(button_layout)
        layout.addWidget(input_container)
    
    def _connect_signals(self) -> None:
        """Connect internal signals."""
        # Enable Ctrl+Enter to send
        self.message_input.installEventFilter(self)
    
    def eventFilter(self, obj, event):
        """Handle keyboard shortcuts in message input."""
        from PySide6.QtCore import QEvent
        from PySide6.QtGui import QKeyEvent
        
        if obj == self.message_input and event.type() == QEvent.KeyPress:
            key_event = QKeyEvent(event)
            # Ctrl+Enter or Cmd+Enter to send
            if (key_event.key() == Qt.Key_Return or key_event.key() == Qt.Key_Enter):
                if key_event.modifiers() & (Qt.ControlModifier | Qt.MetaModifier):
                    self._on_send_clicked()
                    return True
        
        return super().eventFilter(obj, event)
    
    async def load_thread(self, thread_id: str) -> None:
        """
        Load conversation thread and display messages.
        
        Args:
            thread_id: Thread ID to load
        """
        try:
            self.current_thread_id = thread_id
            
            # Clear current display
            self.message_display.clear()
            
            # Load messages from database
            messages = await self.db_manager.get_messages_for_thread(thread_id)
            
            # Display messages
            for message in messages:
                self._append_message(message)
            
            # Scroll to bottom
            self._scroll_to_bottom()
            
            logger.info(f"Loaded {len(messages)} messages for thread {thread_id}")
            
        except Exception as e:
            logger.error(f"Failed to load thread {thread_id}: {e}")
            raise
    
    def _append_message(self, message: Message) -> None:
        """
        Append a message to the display.
        
        Args:
            message: Message to display
        """
        cursor = self.message_display.textCursor()
        cursor.movePosition(QTextCursor.End)
        
        # Insert message with formatting
        if message.role == MessageRole.USER:
            self._insert_user_message(cursor, message)
        elif message.role == MessageRole.ASSISTANT:
            self._insert_assistant_message(cursor, message)
        elif message.role == MessageRole.SYSTEM:
            self._insert_system_message(cursor, message)
        
        self.message_display.setTextCursor(cursor)
    
    def _insert_user_message(self, cursor: QTextCursor, message: Message) -> None:
        """Insert user message with styling."""
        # Message container with subtle background
        cursor.insertHtml(
            f'<div style="margin: 16px; padding: 12px; '
            f'background-color: rgba(15, 76, 117, 0.3); border-radius: 8px; '
            f'border-left: 3px solid #0F4C75; max-width: 80%; margin-left: auto;">'
            f'<p style="color: #E5E7EB; margin: 0;">{self._escape_html(message.content)}</p>'
            f'<p style="color: #9CA3AF; font-size: 11px; margin: 4px 0 0 0;">'
            f'{message.created_at.strftime("%I:%M %p")}</p>'
            f'</div>'
        )
    
    def _insert_assistant_message(self, cursor: QTextCursor, message: Message) -> None:
        """Insert assistant message with markdown rendering."""
        # Convert markdown to HTML
        html_content = self._render_markdown(message.content)
        
        cursor.insertHtml(
            f'<div style="margin: 16px; padding: 12px; '
            f'background-color: rgba(17, 24, 39, 0.3); border-radius: 8px; '
            f'max-width: 80%; border-left: 3px solid #00D4FF;">'
            f'<div style="color: #E5E7EB;">{html_content}</div>'
            f'<p style="color: #9CA3AF; font-size: 11px; margin: 4px 0 0 0;">'
            f'{message.created_at.strftime("%I:%M %p")}'
            f'{f" • {message.token_count} tokens" if message.token_count else ""}</p>'
            f'</div>'
        )
    
    def _insert_system_message(self, cursor: QTextCursor, message: Message) -> None:
        """Insert system message with styling."""
        cursor.insertHtml(
            f'<div style="margin: 16px; padding: 8px; '
            f'background-color: #1F2937; border-radius: 4px; '
            f'text-align: center;">'
            f'<p style="color: #9CA3AF; font-size: 12px; margin: 0;">{self._escape_html(message.content)}</p>'
            f'</div>'
        )
    
    def _render_markdown(self, text: str) -> str:
        """
        Render markdown text to HTML.
        
        Args:
            text: Markdown text
            
        Returns:
            HTML string
        """
        try:
            import markdown
            from markdown.extensions import fenced_code, codehilite, tables
            
            md = markdown.Markdown(extensions=[
                'fenced_code',
                'codehilite',
                'tables',
                'nl2br',
            ])
            
            html = md.convert(text)
            return html
        except Exception as e:
            logger.error(f"Failed to render markdown: {e}")
            return self._escape_html(text)
    
    def _escape_html(self, text: str) -> str:
        """Escape HTML special characters."""
        return (text
                .replace('&', '&amp;')
                .replace('<', '&lt;')
                .replace('>', '&gt;')
                .replace('"', '&quot;')
                .replace("'", '&#39;')
                .replace('\n', '<br>'))
    
    def _scroll_to_bottom(self) -> None:
        """Scroll message display to bottom."""
        scrollbar = self.message_display.verticalScrollBar()
        scrollbar.setValue(scrollbar.maximum())
    
    def _show_error_message(self, error_text: str) -> None:
        """
        Display an error message in the chat.
        
        Args:
            error_text: Error message to display
        """
        error_message = Message(
            id=str(uuid.uuid4()),
            thread_id=self.current_thread_id or "no-thread",
            role=MessageRole.SYSTEM,
            content=error_text,
            metadata={},
            token_count=0,
            created_at=datetime.now(),
            parent_message_id=None,
        )
        self._append_message(error_message)
        self._scroll_to_bottom()
    
    def _on_send_clicked(self) -> None:
        """Handle send button click."""
        message_text = self.message_input.toPlainText().strip()
        
        if not message_text:
            return
        
        # Clear input
        self.message_input.clear()
        
        # Emit signal
        self.message_sent.emit(message_text)
        
        # Process message asynchronously
        import asyncio
        asyncio.create_task(self._process_message(message_text))
    
    async def _process_message(self, message_text: str) -> None:
        """
        Process user message using agentic workflow.
        
        Args:
            message_text: User's message text
        """
        try:
            if not self.current_thread_id:
                logger.error("No active thread")
                self._show_error_message("No active conversation. Please create a new thread.")
                return
            
            if not self.workflow_manager:
                logger.error("Workflow manager not initialized")
                self._show_error_message("Workflow manager not initialized. Please restart the application.")
                return
            
            # Check if LLM provider is selected/configured
            if not self.llm_manager:
                logger.error("LLM manager not initialized")
                self._show_error_message(
                    "⚠️ LLM manager not initialized. Please restart the application."
                )
                return
            
            # Check if provider is selected
            if not self.llm_manager.current_provider:
                logger.error("No LLM provider selected")
                self._show_error_message(
                    "⚠️ No AI model selected. Please select an LLM provider in Settings → LLM Providers before sending messages."
                )
                return
            
            # Check if provider is configured (has API key)
            provider_info = self.llm_manager.get_provider_info()
            if not provider_info or not provider_info.get('api_key_configured'):
                logger.error("LLM provider not configured")
                self._show_error_message(
                    f"⚠️ AI model '{self.llm_manager.current_provider.name}' is not configured. Please configure the API key in Settings → LLM Providers."
                )
                return
            
            # Create user message
            user_message = Message(
                id=str(uuid.uuid4()),
                thread_id=self.current_thread_id,
                role=MessageRole.USER,
                content=message_text,
                metadata={},
                token_count=None,
                created_at=datetime.now(),
                parent_message_id=None,
            )
            
            # Display user message
            self._append_message(user_message)
            self._scroll_to_bottom()
            
            # Disable input during processing
            self.send_button.setEnabled(False)
            self.message_input.setEnabled(False)
            self.send_button.setText("Processing...")
            
            # Emit streaming started signal
            self.streaming_started.emit()
            
            # Stream workflow response
            async for update in self.workflow_manager.stream_response(
                self.current_thread_id,
                message_text,
                max_iterations=10
            ):
                if update["type"] == "response":
                    # Create and display assistant message
                    assistant_message = Message(
                        id=str(uuid.uuid4()),
                        thread_id=self.current_thread_id,
                        role=MessageRole.ASSISTANT,
                        content=update["data"]["content"],
                        metadata={
                            "iteration_count": update["data"]["iteration_count"],
                            "tokens_used": update["data"]["tokens_used"]
                        },
                        token_count=update["data"]["tokens_used"],
                        created_at=datetime.now(),
                        parent_message_id=user_message.id,
                    )
                    
                    self._append_message(assistant_message)
                    self._scroll_to_bottom()
                    
                elif update["type"] == "tool":
                    # Show tool execution
                    tool_data = update["data"]
                    tool_msg = Message(
                        id=str(uuid.uuid4()),
                        thread_id=self.current_thread_id,
                        role=MessageRole.SYSTEM,
                        content=f"🔧 Tool: {tool_data.get('tool_name', 'unknown')}",
                        metadata=tool_data,
                        token_count=0,
                        created_at=datetime.now(),
                        parent_message_id=None,
                    )
                    self._append_message(tool_msg)
                    self._scroll_to_bottom()
                    
                elif update["type"] == "error":
                    # Show error
                    error_message = Message(
                        id=str(uuid.uuid4()),
                        thread_id=self.current_thread_id,
                        role=MessageRole.SYSTEM,
                        content=f"❌ Error: {update['data']['error']}",
                        metadata={},
                        token_count=0,
                        created_at=datetime.now(),
                        parent_message_id=None,
                    )
                    self._append_message(error_message)
                    self._scroll_to_bottom()
                    
                elif update["type"] == "complete":
                    # Update thread statistics
                    thread = await self.db_manager.get_conversation_thread(self.current_thread_id)
                    if thread:
                        thread.updated_at = datetime.now()
                        await self.db_manager.update_conversation_thread(thread)
                    
                    logger.info(
                        f"Workflow complete: {update['data']['iterations']} iterations, "
                        f"{update['data']['tokens']} tokens"
                    )
            
            # Emit streaming finished signal
            self.streaming_finished.emit()
            
        except Exception as e:
            logger.error(f"Failed to process message: {e}", exc_info=True)
            
            # Show error message
            error_message = Message(
                id=str(uuid.uuid4()),
                thread_id=self.current_thread_id,
                role=MessageRole.SYSTEM,
                content=f"❌ Error: {str(e)}",
                metadata={},
                token_count=0,
                created_at=datetime.now(),
                parent_message_id=None,
            )
            self._append_message(error_message)
            self._scroll_to_bottom()
        
        finally:
            # Re-enable input
            self.send_button.setEnabled(True)
            self.send_button.setText("Send")
            self.message_input.setEnabled(True)
            self.message_input.setFocus()
    
    def set_llm_manager(self, llm_manager: LLMManager) -> None:
        """
        Set LLM manager for generating responses.
        
        Args:
            llm_manager: LLM manager instance
        """
        self.llm_manager = llm_manager
        logger.info("LLM manager set for chat widget")
    
    def set_workflow_manager(self, workflow_manager: WorkflowManager) -> None:
        """
        Set workflow manager for agentic response generation.
        
        Args:
            workflow_manager: Workflow manager instance
        """
        self.workflow_manager = workflow_manager
        self.llm_manager = workflow_manager.llm_manager
        
        # Load LLM providers immediately using QTimer to ensure event loop is running
        QTimer.singleShot(0, self._load_llm_providers_sync)
        
        logger.info("Workflow manager set for chat widget")
    
    def _load_llm_providers_sync(self) -> None:
        """Synchronous wrapper to load LLM providers."""
        import asyncio
        asyncio.create_task(self._load_llm_providers())
    
    async def _load_llm_providers(self) -> None:
        """Load all LLM providers into the selector dropdown."""
        try:
            logger.info("🔄 Starting to load LLM providers...")
            
            # Block signals while updating
            self.llm_selector.blockSignals(True)
            
            # Clear current items
            self.llm_selector.clear()
            
            # Add placeholder
            self.llm_selector.addItem("⚠️ No LLM Selected - Configure in Settings", None)
            logger.info("   Added placeholder item to dropdown")
            
            # Get all providers from database
            providers = await self.db_manager.get_all_llm_providers()
            logger.info(f"   Retrieved {len(providers)} provider(s) from database")
            
            if not providers:
                logger.warning("   ⚠️ No LLM providers configured in database")
                self.llm_selector.blockSignals(False)
                return
            
            # Add providers to dropdown
            current_index = 0
            active_provider_found = False
            
            for idx, provider in enumerate(providers):
                # Check if API key is configured
                try:
                    api_key = self.llm_manager.encryption_manager.decrypt(provider.encrypted_api_key)
                    has_api_key = bool(api_key and api_key.strip())
                except Exception as decrypt_err:
                    logger.warning(f"   ⚠️ Failed to decrypt API key for provider '{provider.name}': {decrypt_err}")
                    has_api_key = False
                
                # Format display text
                if has_api_key:
                    display_text = f"✓ {provider.name} ({provider.model_name})"
                    logger.info(f"   ✓ Provider '{provider.name}' is configured")
                else:
                    display_text = f"⚠️ {provider.name} - Not Configured"
                    logger.warning(f"   ⚠️ Provider '{provider.name}' has no API key")
                
                # Add to combo box with provider object as data
                self.llm_selector.addItem(display_text, provider)
                
                # Check if this is the currently active provider
                is_current = self.llm_manager.current_provider and provider.id == self.llm_manager.current_provider.id
                is_active_in_db = provider.is_active
                
                if is_current or is_active_in_db:
                    current_index = idx + 1  # +1 because of placeholder at index 0
                    active_provider_found = True
                    logger.info(f"   🎯 Found active provider: '{provider.name}' (index: {current_index})")
                    
                    # Set this provider in LLM manager if not already set
                    if not is_current:
                        logger.info(f"   Setting '{provider.name}' as current provider in LLM manager")
                        self.llm_manager.set_provider(provider)
            
            # Set current selection
            self.llm_selector.setCurrentIndex(current_index)
            logger.info(f"   Dropdown current index set to: {current_index}")
            
            if not active_provider_found:
                logger.warning("   ⚠️ No active provider found - user must select one")
            
            # Unblock signals
            self.llm_selector.blockSignals(False)
            
            logger.info(f"✅ Successfully loaded {len(providers)} LLM provider(s) into selector")
            
        except Exception as e:
            logger.error(f"❌ Failed to load LLM providers: {e}", exc_info=True)
            self.llm_selector.blockSignals(False)
    
    def _on_llm_selected(self, index: int) -> None:
        """
        Handle LLM provider selection from dropdown.
        
        Args:
            index: Selected index in combo box
        """
        try:
            if index <= 0:  # Placeholder selected
                logger.info("No LLM provider selected")
                return
            
            # Get selected provider
            provider = self.llm_selector.itemData(index)
            
            if not provider:
                logger.error("No provider data for selected index")
                return
            
            # Set as active provider in LLM manager
            self.llm_manager.set_provider(provider)
            
            # Update provider in database to mark as active
            import asyncio
            asyncio.create_task(self._set_active_provider(provider))
            
            logger.info(f"Selected LLM provider: {provider.name}")
            
        except Exception as e:
            logger.error(f"Failed to set LLM provider: {e}", exc_info=True)
    
    async def _set_active_provider(self, provider: LLMProvider) -> None:
        """
        Set the selected provider as active in the database.
        
        Args:
            provider: Provider to set as active
        """
        try:
            # First, set all providers to inactive
            all_providers = await self.db_manager.get_all_llm_providers()
            for p in all_providers:
                if p.is_active:
                    p.is_active = False
                    await self.db_manager.update_llm_provider(p)
            
            # Then set the selected provider as active
            provider.is_active = True
            await self.db_manager.update_llm_provider(provider)
            
            logger.info(f"Set {provider.name} as active provider in database")
            
        except Exception as e:
            logger.error(f"Failed to update active provider in database: {e}", exc_info=True)
    
    async def _reload_llm_providers(self) -> None:
        """Reload LLM providers after settings change."""
        if self.llm_manager:
            await self._load_llm_providers()
            logger.info("LLM providers reloaded")
