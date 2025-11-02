# Omi YouTube Voice Control System Architecture

## Overview
The Omi YouTube Voice Control system enables voice-controlled YouTube playback through Omi's webhook integration. Users can search within videos, navigate results, and control playback using natural voice commands.

## System Components

### 1. Flask Webhook Server (`app.py`)
**Purpose**: Receives voice commands from Omi and manages YouTube transcript processing
**Key Features**:
- Webhook endpoint for Omi voice commands
- YouTube transcript download and caching
- Advanced VTT parsing with word-level timestamps
- Search functionality within transcripts
- Command queue management

**Endpoints**:
- `POST /` - Main webhook for Omi commands
- `GET /commands` - Extension polling for pending commands
- `GET /search/<video_id>/<query>` - Search within video transcript
- `GET /transcript/<video_id>` - Get cached transcript
- `GET /last-search-results` - Get last search results for navigation

### 2. Chrome Extension (`extension/`)

#### Background Script (`background.js`)
**Purpose**: Polls Flask server for commands and executes them on YouTube tabs
**Responsibilities**:
- Poll `/commands` endpoint every 500ms
- Find active YouTube tabs
- Send commands to content script for execution
- Handle extension lifecycle events

#### Content Script (`content.js`)
**Purpose**: Executes YouTube control commands on the actual video player
**Key Functions**:
- Video playback controls (play, pause, mute, etc.)
- Search command handling with auto-playback
- Timestamp jumping for search results
- Visual feedback overlays
- Communication with side panel

#### Side Panel (`sidepanel.html` + `sidepanel.js`)
**Purpose**: User interface for search results and manual controls
**Features**:
- Search input and results display
- Clickable result navigation
- Active result highlighting (green border)
- Connection status monitoring
- Manual search functionality

### 3. Transcript Processing System

#### VTT Parser (`extract_word_timestamps_from_content()`)
**Input**: Raw VTT subtitle content from YouTube
**Output**: Word-level timestamps with start/end times
**Features**:
- Handles multiple VTT formats (manual/auto captions)
- Cleans placeholder text ([Music], [Applause], etc.)
- Preserves accurate word timing for precise search results

#### Chunk Creator (`create_transcript_chunks()`)
**Input**: Word timestamps
**Output**: Time-based chunks (45-second duration)
**Purpose**: Efficient search and context preservation

#### Search Engine (`search_in_transcript()`)
**Input**: Transcript chunks + search query
**Output**: Ranked results with context
**Features**:
- Word-based context extraction (5 words before, 3 after)
- Duplicate removal within 1-second windows
- Highlighted search terms in results

## Data Flow

### Voice Command Flow
```
Omi → Webhook → Command Parsing → Queue → Extension Poll →
Content Script → Video Control + Side Panel Update
```

### Search Flow
```
Voice: "YouTube search term" → Webhook → yt-dlp Download →
VTT Parsing → Chunk Creation → Search → Results Display →
Auto-play First Result + Side Panel Highlight
```

### Navigation Flow
```
Voice: "YouTube second" → Webhook → Get Last Results →
Jump to Timestamp → Update Active Highlight
```

## Key Technologies

- **Flask**: Web server and API
- **yt-dlp**: YouTube transcript downloading
- **Chrome Extension Manifest V3**: Browser integration
- **WebVTT Parsing**: Subtitle format handling
- **Threading**: Concurrent transcript processing
- **LRU Caching**: Timestamp conversion optimization

## File Structure
```
omi-youtube-app/
├── app.py                    # Main Flask server
├── requirements.txt          # Python dependencies
├── test_webhook.py          # Testing utilities
├── README.md                # Documentation
├── transcripts/             # Cached VTT files
└── extension/
    ├── manifest.json        # Extension configuration
    ├── background.js        # Command polling
    ├── content.js          # Video controls
    ├── sidepanel.html      # UI template
    ├── sidepanel.js        # UI logic
    └── omi.jpg             # Extension icon
```

## Voice Commands Supported

### Basic Controls
- "YouTube play/pause/stop"
- "YouTube mute/unmute"
- "YouTube faster/slower"
- "YouTube forward/backward"

### Search & Navigation
- "YouTube search [term]" - Search within current video
- "YouTube first/second/third/etc." - Jump to search result

### Timestamps
- "YouTube go to 30 seconds"
- "YouTube jump to 2 minutes"
- "YouTube seek to 1:30"

## Performance Optimizations

- **File-based caching**: Transcripts cached to disk
- **LRU caching**: Timestamp conversions cached in memory
- **Chunk-based search**: Efficient searching of large transcripts
- **Background polling**: Responsive command execution
- **Connection monitoring**: Automatic server status detection

## Error Handling

- **Transcript availability**: Graceful fallback when no captions
- **Network failures**: Retry logic for downloads
- **Invalid commands**: Clear error feedback
- **Video boundaries**: Validation before timestamp jumps
- **Extension communication**: Timeout handling for messages