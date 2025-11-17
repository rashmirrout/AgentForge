# LLM Selection Guide for AgentForge

## Current Issue
The application shows "Select LLM" but doesn't provide a way to select which LLM provider to use from the UI.

## How LLM Selection Currently Works

### In Settings Dialog:
1. Click **⚙ Settings** button in the sidebar
2. Go to **LLM Providers** tab
3. Click **Add Provider** button
4. Fill in provider details:
   - **Name**: e.g., "GPT-4"
   - **Provider Type**: Choose from dropdown (OpenAI, Anthropic, Google)
   - **API Key**: Enter your API key
   - **Model Name**: e.g., "gpt-4-turbo-preview"
   - **Temperature**, **Max Tokens**, etc. (optional)
5. **Important**: Check the box "Set as Active Provider" ✓
6. Click **Save Provider**

### The "Set as Active Provider" Checkbox
- This checkbox makes the provider the **currently selected LLM**
- Only ONE provider can be active at a time
- When you save with this checked, it becomes the active provider
- The indicator at the top of the chat will update to show the active provider

## Step-by-Step: Adding Your First LLM

1. **Open Settings**
   - Click the ⚙ Settings button at the bottom of the sidebar

2. **Add a Provider**
   - Click "+ Add Provider" button
   - All fields become editable

3. **Fill in Details** (Example for OpenAI):
   ```
   Name: GPT-4
   Provider Type: openai
   API Endpoint: (leave empty for default)
   API Key: sk-your-api-key-here
   Model Name: gpt-4-turbo-preview
   Temperature: 0.7
   Max Tokens: 4096
   ```

4. **Set as Active**
   - ✓ Check "Set as Active Provider"
   - ✓ Check "Supports Streaming" (recommended)

5. **Save**
   - Click "Save Provider" button
   - You should see a success message

6. **Verify**
   - The indicator bar at top of chat should turn GREEN
   - It should show: "✓ Using: GPT-4 (gpt-4-turbo-preview)"

## Common Provider Configurations

### OpenAI (GPT-4, GPT-3.5)
```
Provider Type: openai
API Key: sk-...
Model Name: gpt-4-turbo-preview  (or gpt-3.5-turbo)
```

### Anthropic (Claude)
```
Provider Type: anthropic
API Key: sk-ant-...
Model Name: claude-3-opus-20240229  (or claude-3-sonnet-20240229)
```

### Google (Gemini)
```
Provider Type: google
API Key: AIza...
Model Name: gemini-pro  (or gemini-pro-vision)
```

## Switching Between Providers

If you have multiple providers configured:

1. Go to Settings → LLM Providers
2. Click on the provider you want to use from the list
3. Check "Set as Active Provider" ✓
4. Click "Save Provider"
5. The active provider indicator will update

## Troubleshooting

### "No LLM Selected" (Red Warning)
- **Cause**: No provider has been set as active
- **Solution**: 
  1. Go to Settings
  2. Select or add a provider
  3. Check "Set as Active Provider"
  4. Save

### "Provider Name - Not Configured" (Red Warning)
- **Cause**: Provider is set as active but API key is missing or invalid
- **Solution**:
  1. Go to Settings
  2. Click on the provider
  3. Enter valid API key
  4. Save

### "Using: Provider Name (model)" (Green Success)
- **Status**: Everything is configured correctly!
- You can now send messages

## Future Enhancement Needed

Ideally, there should be a dropdown selector at the top of the chat window to quickly switch between configured providers without going into Settings. This would require modifying `src/ui/chat_widget.py` to add a QComboBox that lists all available providers and allows quick switching.

For now, use the Settings dialog and the "Set as Active Provider" checkbox to select which LLM to use.
