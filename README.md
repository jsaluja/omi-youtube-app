# Omi YouTube Voice Agent

A Flask HTTP server for Omi that enables voice control of YouTube videos through a Chrome extension with real-time side panel monitoring.

## Features

- 🎵 **Voice Controls**: Play, pause, mute, speed control, skip forward/backward
- 🔍 **In-Video Search**: Search within current video transcript
- 📝 **Transcript Download**: Automatic yt-dlp transcript fetching for current video
- ⏱️ **Time Navigation**: Jump to specific timestamps
- 🌐 **Webhook Integration**: Receives commands from Omi platform
- 📊 **Real-time Monitoring**: Side panel shows current command status
- ⚡ **Low Latency**: Commands execute within 500ms

## Architecture

```
Omi Device → Omi Platform → HTTP POST /webhook → Flask Server → Queue Commands → Chrome Extension → YouTube
```

**Components:**
- **HTTP Server** (`app.py`): Receives Omi webhook calls with transcript segments
- **Command Processing**: Parses voice commands from transcripts and queues them
- **HTTP API** (port 3001): `/webhook` receives commands, `/commands` serves queued commands to extension
- **Chrome Extension**: Polls server every 500ms, executes commands on YouTube
- **Side Panel**: Real-time command status monitoring

## Setup

1. **Install Python dependencies:**
    ```bash
    pip install flask flask-cors
    ```

2. **Install yt-dlp (for YouTube operations):**
    ```bash
    pip install yt-dlp  # or brew install yt-dlp
    ```

3. **Install Chrome Extension:**
    - Open Chrome and go to `chrome://extensions/`
    - Enable "Developer mode"
    - Click "Load unpacked" and select the `extension/` folder
    - Click the extension icon on YouTube pages to open the side panel

4. **Run the Flask server:**
    ```bash
    python3 app.py
    ```
    The server will start HTTP endpoints on port 3001 for both Omi webhooks and extension polling.

5. **Make server accessible to Omi (for production):**
   - Use ngrok: `ngrok http 3001`
   - Or deploy to a cloud service (Heroku, Railway, etc.)
   - Use the public URL as your Omi webhook endpoint
   The MCP server will start on stdio and HTTP server on port 3001 for extension communication.

## API Endpoints

- `POST /webhook` - Receives voice commands from Omi (with uid/session_id query params)
- `GET /commands` - Extension polls for pending commands (500ms interval)
- `POST /test-command` - Manual testing endpoint for development
- `GET /health` - Health check endpoint
- `GET /transcript/<video_id>` - Get transcript for a YouTube video
- `GET /search/<video_id>/<query>` - Search within video transcript

## Voice Commands

### Basic Controls
- "play" - Start video playback
- "pause" - Pause video playback
- "mute" / "unmute" - Audio control
- "faster" / "slower" - Speed control (0.25x to 2x)
- "skip 10" / "back 10" - Skip forward/backward 10 seconds

### Time Navigation
- "jump to 30 seconds" - Jump to specific timestamp
- "go to 2 minutes" - Jump to 2:00
- "seek 1 hour 30 minutes" - Jump to 1:30:00

### In-Video Search
- "find introduction" - Search for "introduction" in current video transcript
- "search machine learning" - Search for "machine learning" in transcript
- "look for conclusion" - Search for "conclusion" in transcript
- "where is the demo" - Search for "demo" in transcript

## Webhook Payload Format

Omi sends POST requests to `/webhook` with:
```json
{
  "command": "play video",
  "action": "play"
}
```

The server parses natural language and queues commands for the extension.

## Architecture

This is a standalone Flask server with browser extension that:
- **Flask Server**: Handles voice commands from Omi and queues them for execution
- **HTTP API**: Provides `/commands` endpoint for extension polling
- **Browser Extension**: Polls the Flask server and injects JavaScript into YouTube pages
- Uses yt-dlp for YouTube search and transcript extraction (no API keys needed!)
- No complex ML or databases - lightweight command-line tools

## For Hackathon

This implementation is designed for a 12-hour solo hackathon:
- ✅ Simple, focused functionality
- ✅ No complex dependencies
- ✅ Easy to understand and modify
- ✅ Works with basic Omi integration

## How It Works

1. **Voice Command**: Omi sends HTTP POST to `/webhook` with transcript segments
2. **Command Processing**: Server parses voice commands from transcript text
3. **Command Queue**: Valid commands are added to HTTP queue with timestamps
4. **Extension Polling**: Chrome extension polls `/commands` every 500ms
5. **JavaScript Execution**: Commands execute directly on YouTube video elements
6. **Status Updates**: Side panel shows real-time command status (Pending → Executed)
7. **Auto-clear**: Successful commands disappear after 2 seconds


## Testing

1. **Start the Flask server:**
    ```bash
    python3 app.py
    ```

2. **Test webhook manually:**
   ```bash
   curl -X POST -H "Content-Type: application/json" \
        -d '{"segments":[{"text":"play the video","start":0,"end":2}]}' \
        "http://localhost:3001/webhook?uid=test&session_id=123"
   ```

3. **Check queued commands:**
   ```bash
   curl http://localhost:3001/commands
   ```

4. **Install extension and open YouTube** to test full flow

5. **Test with Python script:**
   ```bash
   python3 test_webhook.py
   ```

## Omi App Setup

1. Create new app in Omi platform
2. Set webhook URL to your public server endpoint (use ngrok for local testing)
3. Configure voice commands in Omi
4. Test voice commands through Omi interface

## Files

- `app.py` - Flask server with HTTP API
- `requirements.txt` - Python dependencies
- `extension/` - Chrome extension (manifest, content script, background script, side panel)
- `test_webhook.py` - Python test script for webhook testing
- `README.md` - This documentation