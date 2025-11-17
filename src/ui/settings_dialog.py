"""
Settings dialog for configuring LLM providers and application preferences.

Provides tabbed interface for managing multiple LLM provider configurations.
"""

import logging
import asyncio
from typing import Optional, List
from PySide6.QtWidgets import (
    QDialog,
    QVBoxLayout,
    QHBoxLayout,
    QTabWidget,
    QWidget,
    QLabel,
    QLineEdit,
    QComboBox,
    QSpinBox,
    QDoubleSpinBox,
    QPushButton,
    QGroupBox,
    QFormLayout,
    QListWidget,
    QListWidgetItem,
    QCheckBox,
    QMessageBox,
)
from PySide6.QtCore import Qt, Signal

from ..database.db_manager import DatabaseManager
from ..database.models import LLMProvider, ProviderType
from ..utils.encryption import EncryptionManager
from ..utils.validators import (
    validate_api_endpoint,
    validate_model_name,
    validate_temperature,
    validate_max_tokens,
)

logger = logging.getLogger(__name__)

class SettingsDialog(QDialog):
    """
    Settings dialog for LLM provider configuration.
    
    Features:
    - Add/Edit/Delete LLM providers
    - Configure API keys with encryption
    - Set model parameters (temperature, max_tokens, etc.)
    - Test provider connections
    """
    
    # Signals
    provider_updated = Signal()
    
    def __init__(self, db_manager: DatabaseManager, parent=None):
        """
        Initialize settings dialog.
        
        Args:
            db_manager: Database manager instance
            parent: Parent widget
        """
        super().__init__(parent)
        
        self.db_manager = db_manager
        self.encryption_manager = EncryptionManager()
        self.current_provider: Optional[LLMProvider] = None
        
        self._setup_ui()
        
        # Load providers asynchronously
        asyncio.create_task(self._load_providers())
        
        logger.info("Settings dialog initialized")
    
    def _setup_ui(self) -> None:
        """Set up the user interface."""
        self.setWindowTitle("Settings")
        self.setMinimumSize(800, 600)
        
        layout = QVBoxLayout(self)
        
        # Tab widget
        tabs = QTabWidget()
        
        # LLM Providers tab
        providers_tab = self._create_providers_tab()
        tabs.addTab(providers_tab, "LLM Providers")
        
        # General settings tab
        general_tab = self._create_general_tab()
        tabs.addTab(general_tab, "General")
        
        layout.addWidget(tabs)
        
        # Dialog buttons
        button_layout = QHBoxLayout()
        button_layout.addStretch()
        
        close_btn = QPushButton("Close")
        close_btn.clicked.connect(self.accept)
        button_layout.addWidget(close_btn)
        
        layout.addLayout(button_layout)
    
    def _create_providers_tab(self) -> QWidget:
        """Create LLM providers configuration tab."""
        widget = QWidget()
        layout = QHBoxLayout(widget)
        
        # Left: Provider list
        left_panel = QWidget()
        left_layout = QVBoxLayout(left_panel)
        left_layout.setContentsMargins(0, 0, 0, 0)
        
        left_layout.addWidget(QLabel("Configured Providers:"))
        
        self.providers_list = QListWidget()
        self.providers_list.itemClicked.connect(self._on_provider_selected)
        left_layout.addWidget(self.providers_list)
        
        # Add/Delete buttons
        btn_layout = QHBoxLayout()
        
        add_btn = QPushButton("Add Provider")
        add_btn.setObjectName("primaryButton")
        add_btn.clicked.connect(self._on_add_provider)
        btn_layout.addWidget(add_btn)
        
        delete_btn = QPushButton("Delete")
        delete_btn.setObjectName("secondaryButton")
        delete_btn.clicked.connect(lambda: asyncio.create_task(self._on_delete_provider()))
        btn_layout.addWidget(delete_btn)
        
        left_layout.addLayout(btn_layout)
        left_panel.setMaximumWidth(250)
        
        # Right: Provider configuration
        right_panel = self._create_provider_config_panel()
        
        layout.addWidget(left_panel)
        layout.addWidget(right_panel, stretch=1)
        
        return widget
    
    def _create_provider_config_panel(self) -> QWidget:
        """Create provider configuration panel."""
        widget = QWidget()
        layout = QVBoxLayout(widget)
        
        # Provider details group
        details_group = QGroupBox("Provider Details")
        details_layout = QFormLayout()
        
        self.name_input = QLineEdit()
        self.name_input.setPlaceholderText("e.g., GPT-4 Turbo")
        details_layout.addRow("Name:", self.name_input)
        
        self.provider_type_combo = QComboBox()
        for provider_type in ProviderType:
            self.provider_type_combo.addItem(provider_type.value, provider_type)
        details_layout.addRow("Provider Type:", self.provider_type_combo)
        
        self.api_endpoint_input = QLineEdit()
        self.api_endpoint_input.setPlaceholderText("Leave empty for default")
        details_layout.addRow("API Endpoint:", self.api_endpoint_input)
        
        self.api_key_input = QLineEdit()
        self.api_key_input.setEchoMode(QLineEdit.Password)
        self.api_key_input.setPlaceholderText("Enter API key")
        details_layout.addRow("API Key:", self.api_key_input)
        
        self.model_name_input = QLineEdit()
        self.model_name_input.setPlaceholderText("e.g., gpt-4-turbo-preview")
        details_layout.addRow("Model Name:", self.model_name_input)
        
        details_group.setLayout(details_layout)
        layout.addWidget(details_group)
        
        # Model parameters group
        params_group = QGroupBox("Model Parameters")
        params_layout = QFormLayout()
        
        self.temperature_input = QDoubleSpinBox()
        self.temperature_input.setRange(0.0, 2.0)
        self.temperature_input.setSingleStep(0.1)
        self.temperature_input.setValue(0.7)
        params_layout.addRow("Temperature:", self.temperature_input)
        
        self.max_tokens_input = QSpinBox()
        self.max_tokens_input.setRange(1, 100000)
        self.max_tokens_input.setValue(4096)
        params_layout.addRow("Max Tokens:", self.max_tokens_input)
        
        self.top_p_input = QDoubleSpinBox()
        self.top_p_input.setRange(0.0, 1.0)
        self.top_p_input.setSingleStep(0.1)
        self.top_p_input.setValue(1.0)
        params_layout.addRow("Top P:", self.top_p_input)
        
        params_group.setLayout(params_layout)
        layout.addWidget(params_group)
        
        # Capabilities group
        capabilities_group = QGroupBox("Capabilities")
        capabilities_layout = QVBoxLayout()
        
        self.streaming_check = QCheckBox("Supports Streaming")
        self.streaming_check.setChecked(True)
        capabilities_layout.addWidget(self.streaming_check)
        
        self.caching_check = QCheckBox("Supports Context Caching")
        capabilities_layout.addWidget(self.caching_check)
        
        self.active_check = QCheckBox("Set as Active Provider")
        capabilities_layout.addWidget(self.active_check)
        
        capabilities_group.setLayout(capabilities_layout)
        layout.addWidget(capabilities_group)
        
        # Action buttons
        action_layout = QHBoxLayout()
        action_layout.addStretch()
        
        test_btn = QPushButton("Test Connection")
        test_btn.setObjectName("secondaryButton")
        test_btn.clicked.connect(self._on_test_connection)
        action_layout.addWidget(test_btn)
        
        self.save_btn = QPushButton("Save Provider")
        self.save_btn.setObjectName("primaryButton")
        self.save_btn.clicked.connect(lambda: asyncio.create_task(self._on_save_provider()))
        action_layout.addWidget(self.save_btn)
        
        layout.addLayout(action_layout)
        layout.addStretch()
        
        # Initially disable until provider selected
        widget.setEnabled(False)
        self.config_panel = widget
        
        return widget
    
    def _create_general_tab(self) -> QWidget:
        """Create general settings tab."""
        widget = QWidget()
        layout = QVBoxLayout(widget)
        
        # Theme settings
        theme_group = QGroupBox("Appearance")
        theme_layout = QFormLayout()
        
        theme_combo = QComboBox()
        theme_combo.addItems(["Dark", "Light"])
        theme_layout.addRow("Theme:", theme_combo)
        
        theme_group.setLayout(theme_layout)
        layout.addWidget(theme_group)
        
        # Advanced settings
        advanced_group = QGroupBox("Advanced")
        advanced_layout = QVBoxLayout()
        
        debug_check = QCheckBox("Enable Debug Logging")
        advanced_layout.addWidget(debug_check)
        
        telemetry_check = QCheckBox("Send Anonymous Usage Statistics")
        advanced_layout.addWidget(telemetry_check)
        
        advanced_group.setLayout(advanced_layout)
        layout.addWidget(advanced_group)
        
        layout.addStretch()
        
        return widget
    
    async def _load_providers(self) -> None:
        """Load LLM providers from database."""
        try:
            providers = await self.db_manager.get_all_llm_providers()
            
            self.providers_list.clear()
            
            for provider in providers:
                item = QListWidgetItem(f"{provider.name} ({provider.provider_type.value})")
                item.setData(Qt.UserRole, provider)
                
                if provider.is_active:
                    item.setText(f"⭐ {item.text()}")
                
                self.providers_list.addItem(item)
            
            logger.info(f"Loaded {len(providers)} providers")
            
        except Exception as e:
            logger.error(f"Failed to load providers: {e}")
            QMessageBox.critical(self, "Error", f"Failed to load providers: {e}")
    
    def _on_provider_selected(self, item: QListWidgetItem) -> None:
        """Handle provider selection from list."""
        provider = item.data(Qt.UserRole)
        self.current_provider = provider
        
        # Enable config panel and make fields editable
        self.config_panel.setEnabled(True)
        
        # Populate fields
        self.name_input.setText(provider.name)
        self.name_input.setReadOnly(False)
        
        index = self.provider_type_combo.findData(provider.provider_type)
        if index >= 0:
            self.provider_type_combo.setCurrentIndex(index)
        self.provider_type_combo.setEnabled(True)
        
        self.api_endpoint_input.setText(provider.api_endpoint or "")
        self.api_endpoint_input.setReadOnly(False)
        
        self.model_name_input.setText(provider.model_name)
        self.model_name_input.setReadOnly(False)
        
        # Decrypt and show API key (masked)
        try:
            api_key = self.encryption_manager.decrypt(provider.encrypted_api_key)
            self.api_key_input.setText(api_key)
            self.api_key_input.setReadOnly(False)
        except Exception as e:
            logger.error(f"Failed to decrypt API key: {e}")
            self.api_key_input.setText("")
        
        self.temperature_input.setValue(provider.temperature)
        self.max_tokens_input.setValue(provider.max_tokens)
        self.top_p_input.setValue(provider.top_p)
        
        self.streaming_check.setChecked(provider.supports_streaming)
        self.caching_check.setChecked(provider.supports_caching)
        self.active_check.setChecked(provider.is_active)
        
        logger.info(f"Selected provider: {provider.name}")
    
    def _on_add_provider(self) -> None:
        """Handle add provider button click."""
        self.current_provider = None
        self.config_panel.setEnabled(True)
        
        # Clear fields and make them editable
        self.name_input.clear()
        self.name_input.setReadOnly(False)
        
        self.provider_type_combo.setCurrentIndex(0)
        self.provider_type_combo.setEnabled(True)
        
        self.api_endpoint_input.clear()
        self.api_endpoint_input.setReadOnly(False)
        
        self.api_key_input.clear()
        self.api_key_input.setReadOnly(False)
        
        self.model_name_input.clear()
        self.model_name_input.setReadOnly(False)
        
        # Reset to defaults
        self.temperature_input.setValue(0.7)
        self.max_tokens_input.setValue(4096)
        self.top_p_input.setValue(1.0)
        
        self.streaming_check.setChecked(True)
        self.caching_check.setChecked(False)
        self.active_check.setChecked(False)
        
        logger.info("Adding new provider")
    
    async def _on_save_provider(self) -> None:
        """Save provider configuration."""
        try:
            # Validate inputs
            name = self.name_input.text().strip()
            if not name:
                QMessageBox.warning(self, "Validation Error", "Provider name is required")
                return
            
            api_key = self.api_key_input.text().strip()
            if not api_key:
                QMessageBox.warning(self, "Validation Error", "API key is required")
                return
            
            model_name = self.model_name_input.text().strip()
            if not model_name:
                QMessageBox.warning(self, "Validation Error", "Model name is required")
                return
            
            # Encrypt API key
            encrypted_key = self.encryption_manager.encrypt(api_key)
            
            # Create or update provider
            from datetime import datetime
            
            provider = LLMProvider(
                id=self.current_provider.id if self.current_provider else None,
                name=name,
                api_endpoint=self.api_endpoint_input.text().strip() or None,
                encrypted_api_key=encrypted_key,
                model_name=model_name,
                temperature=self.temperature_input.value(),
                max_tokens=self.max_tokens_input.value(),
                top_p=self.top_p_input.value(),
                provider_type=self.provider_type_combo.currentData(),
                supports_streaming=self.streaming_check.isChecked(),
                supports_caching=self.caching_check.isChecked(),
                is_active=self.active_check.isChecked(),
                created_at=self.current_provider.created_at if self.current_provider else datetime.now(),
            )
            
            if self.current_provider:
                # Update existing
                await self.db_manager.update_llm_provider(provider)
                logger.info(f"Updated provider: {provider.name}")
            else:
                # Create new
                await self.db_manager.create_llm_provider(provider)
                logger.info(f"Created provider: {provider.name}")
            
            # Reload providers list
            await self._load_providers()
            
            # Emit signal
            self.provider_updated.emit()
            
            QMessageBox.information(self, "Success", "Provider saved successfully")
            
        except Exception as e:
            logger.error(f"Failed to save provider: {e}")
            QMessageBox.critical(self, "Error", f"Failed to save provider: {e}")
    
    async def _on_delete_provider(self) -> None:
        """Delete selected provider."""
        if not self.current_provider:
            QMessageBox.warning(self, "No Selection", "Please select a provider to delete")
            return
        
        reply = QMessageBox.question(
            self,
            "Confirm Delete",
            f"Are you sure you want to delete '{self.current_provider.name}'?",
            QMessageBox.Yes | QMessageBox.No,
        )
        
        if reply == QMessageBox.Yes:
            try:
                await self.db_manager.delete_llm_provider(self.current_provider.id)
                logger.info(f"Deleted provider: {self.current_provider.name}")
                
                self.current_provider = None
                self.config_panel.setEnabled(False)
                
                await self._load_providers()
                self.provider_updated.emit()
                
            except Exception as e:
                logger.error(f"Failed to delete provider: {e}")
                QMessageBox.critical(self, "Error", f"Failed to delete provider: {e}")
    
    def _on_test_connection(self) -> None:
        """Test provider connection."""
        QMessageBox.information(
            self,
            "Test Connection",
            "Connection testing will be implemented in the next phase"
        )
