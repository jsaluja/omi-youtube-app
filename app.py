#!/usr/bin/env python3
"""
Omi YouTube Webhook Server
A Flask server that receives voice commands from Omi and queues them for Chrome extension execution.
"""

from flask import Flask, request, jsonify
from flask_cors import CORS
import json
import time
from threading import Lock
import logging
import yt_dlp
import os
import re
import requests
from functools import lru_cache

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

app = Flask(__name__)
CORS(app)  # Enable CORS for extension communication

# Global command queue with thread safety
command_queue = []
queue_lock = Lock()

# Transcript cache
transcript_cache = {}
transcript_lock = Lock()

@app.route('/', methods=['POST'])
@app.route('/webhook', methods=['POST'])
def handle_webhook():
    """Handle webhook POST requests from Omi following their contract"""
    try:
        # Get query parameters as per Omi contract
        uid = request.args.get('uid')
        session_id = request.args.get('session_id')

        if not uid:
            return jsonify({
                'success': False,
                'error': 'Missing required uid parameter'
            }), 400

        # Use consistent session_id per user
        if not session_id:
            session_id = f"omi_session_{uid}"

        logger.info(f"Received webhook from Omi - uid: {uid}, session_id: {session_id}")

        # Parse payload from OMI
        try:
            payload = request.get_json()
        except Exception as e:
            return jsonify({
                'success': False,
                'error': f'Invalid JSON payload: {str(e)}'
            }), 400

        # Handle Omi payload format with segments array
        segments = []
        if isinstance(payload, dict):
            segments = payload.get("segments", [])
            if not session_id and "session_id" in payload:
                session_id = payload["session_id"]
        elif isinstance(payload, list):
            segments = payload

        # Log received data
        logger.info(f"📥 Received {len(segments) if segments else 0} segment(s) from OMI")
        if segments:
            for i, seg in enumerate(segments[:3]):
                text = seg.get('text', 'NO TEXT') if isinstance(seg, dict) else str(seg)
                logger.info(f"   Segment {i}: {text[:100]}")

        if not segments or not isinstance(segments, list):
            return jsonify({'status': 'ok'})

        # Extract voice commands from transcript segments
        # Only process segments that are from user (is_user: true) and speaker_id: 0
        voice_commands = []
        for segment in segments:
            if isinstance(segment, dict):
                # More robust checking for user speech
                is_user = segment.get('is_user')
                speaker_id = segment.get('speaker_id')
                
                # Convert is_user to boolean (handle string "true"/"false" and boolean True/False)
                if isinstance(is_user, str):
                    is_user_bool = is_user.lower() == 'true'
                else:
                    is_user_bool = bool(is_user)
                
                # Convert speaker_id to int (handle string "0" and int 0)
                try:
                    speaker_id_int = int(speaker_id) if speaker_id is not None else -1
                except (ValueError, TypeError):
                    speaker_id_int = -1
                
                # Check if this is user speech from speaker 0
                if is_user_bool and speaker_id_int == 0:
                    text = segment.get('text', '').strip()
                    if text:
                        voice_commands.append(text)

        # Combine all user speech into one command string
        combined_command = ' '.join(voice_commands).strip()

        if not combined_command:
            logger.info("No user speech found in segments (is_user=true, speaker_id=0)")
            return jsonify({'status': 'ok'})

        logger.info(f"Combined voice command: '{combined_command}'")

        # Parse command to action - only YouTube prefixed commands
        final_action, human_readable = parse_command_to_action(combined_command)

        if final_action:
            # Add to pending commands queue for extension
            with queue_lock:
                command_queue.append({
                    'action': final_action,
                    'jsCommand': final_action,
                    'human_readable': human_readable,
                    'timestamp': int(time.time() * 1000),
                    'source': 'omi_webhook',
                    'session_id': session_id,
                    'uid': uid
                })

            logger.info(f"Queued command: {human_readable} for user {uid}")
            return jsonify({
                'success': True,
                'message': f'Command "{human_readable}" queued for execution',
                'action': final_action,
                'human_readable': human_readable,
                'session_id': session_id
            })
        else:
            logger.warning(f"No valid action found in command: '{combined_command}'")
            return jsonify({
                'success': False,
                'error': 'No valid action found in voice command',
                'command_received': combined_command
            }), 400

    except Exception as e:
        logger.error(f"Webhook error: {e}")
        return jsonify({'success': False, 'error': 'Internal server error'}), 500

@app.route('/commands', methods=['GET'])
def get_commands():
    """Return pending commands for extension polling"""
    with queue_lock:
        commands = command_queue.copy()
        command_queue.clear()  # Clear after sending

    return jsonify({'commands': commands})

@app.route('/test-command', methods=['POST'])
def test_command():
    """Test endpoint to manually queue commands"""
    try:
        data = request.get_json()
        action = data.get('action', '').strip()

        if action:
            with queue_lock:
                command_queue.append({
                    'action': action,
                    'jsCommand': action,
                    'timestamp': int(time.time() * 1000),
                    'source': 'test'
                })

            return jsonify({
                'success': True,
                'message': f'Command "{action}" queued for execution'
            })
        else:
            return jsonify({'success': False, 'error': 'No action provided'}), 400

    except Exception as e:
        logger.error(f"Test command error: {e}")
        return jsonify({'success': False, 'error': 'Internal server error'}), 500

@app.route('/health', methods=['GET'])
def health_check():
    """Health check endpoint"""
    return jsonify({
        'status': 'healthy',
        'timestamp': int(time.time() * 1000),
        'queue_size': len(command_queue)
    })

@app.route('/transcript/<video_id>', methods=['GET'])
def get_transcript(video_id):
    """Get transcript for a video ID"""
    try:
        # Check cache first
        with transcript_lock:
            if video_id in transcript_cache:
                logger.info(f"Using cached transcript for {video_id}")
                return jsonify({
                    'success': True,
                    'transcript': transcript_cache[video_id],
                    'cached': True
                })

        # Download transcript chunks
        transcript_chunks = download_transcript(video_id)
        if transcript_chunks:
            logger.info(f"Transcript downloaded for {video_id}, caching it.")
            with transcript_lock:
                transcript_cache[video_id] = transcript_chunks

            return jsonify({
                'success': True,
                'transcript': transcript_chunks,
                'cached': False
            })
        else:
            return jsonify({
                'success': False,
                'error': 'No transcript available'
            }), 404

    except Exception as e:
        logger.error(f"Transcript error: {e}")
        return jsonify({'success': False, 'error': str(e)}), 500

@app.route('/last-search-results', methods=['GET'])
def get_last_search_results():
    """Get the last search results for play result commands"""
    with search_results_lock:
        return jsonify({
            'success': True,
            'results': last_search_results
        })

@app.route('/search/<video_id>/<path:query>', methods=['GET'])
def search_transcript(video_id, query):
    """Search within a video's transcript"""
    try:
        # Get transcript chunks first
        transcript_chunks = None
        
        # Check cache first
        with transcript_lock:
            if video_id in transcript_cache:
                logger.info(f"Using cached transcript chunks for {video_id}")
                transcript_chunks = transcript_cache[video_id]
        
        # Download if not cached
        if not transcript_chunks:
            transcript_chunks = download_transcript(video_id)
            if transcript_chunks:
                logger.info(f"Transcript chunks downloaded for {video_id}, caching them.")
                with transcript_lock:
                    transcript_cache[video_id] = transcript_chunks
        
        if not transcript_chunks:
            return jsonify({
                'success': False,
                'error': 'No transcript available'
            }), 404

        # Perform search on chunks
        results = search_in_transcript(transcript_chunks, query)

        # Store results globally for "play Nth result" commands
        with search_results_lock:
            global last_search_results
            last_search_results = results

        return jsonify({
            'success': True,
            'query': query,
            'video_id': video_id,
            'total_chunks': len(transcript_chunks),
            'results': results
        })

    except Exception as e:
        logger.error(f"Search error: {e}")
        return jsonify({'success': False, 'error': str(e)}), 500

# Supported YouTube commands with "youtube" prefix
YOUTUBE_COMMANDS = {
    'youtube play': 'play',
    'youtube pause': 'pause',
    'youtube stop': 'pause',  # Map stop to pause
    'youtube faster': 'faster',
    'youtube slower': 'slower',
    'youtube forward': 'skip_30',
    'youtube backward': 'back_30',  # Note: user said "backward" not "back"
    'youtube mute': 'mute',
    'youtube unmute': 'unmute'
}

# Global variable to store last search results
last_search_results = []
search_results_lock = Lock()

def parse_command_to_action(command_text):
    """Parse YouTube prefixed commands to actions - flexible matching"""
    if not command_text:
        return None, None

    # Convert to lowercase for matching
    text_lower = command_text.lower().strip()

    # Check for exact YouTube command matches (case insensitive, handle periods)
    for youtube_cmd, action in YOUTUBE_COMMANDS.items():
        # More flexible matching: handle "youtube", "YouTube.", "youtube.", etc.
        cmd_part = youtube_cmd.replace('youtube', '').strip()
        text_without_youtube = text_lower.replace('youtube', '').replace('YouTube', '').strip()

        # Use word boundaries to prevent partial matches (e.g., "unmute" shouldn't match "mute")
        import re
        if re.search(r'\b' + re.escape(cmd_part) + r'\b', text_without_youtube):
            human_readable = youtube_cmd.replace('youtube ', '').title()  # e.g., "play" -> "Play"
            logger.info(f"YouTube command matched: '{youtube_cmd}' -> '{action}' ({human_readable})")
            return action, human_readable

    # Check for timestamp commands (jump to X seconds/minutes/hours)
    import re

    # More flexible patterns: handle "youtube", "YouTube.", periods, case insensitive
    timestamp_patterns = [
        r'youtube\.?\s*(?:go\s+to|jump\s+to|seek\s+to)\s+(\d+)\s+(second|minute|hour)s?',
        r'youtube\.?\s*(?:go\s+to|jump\s+to|seek\s+to)\s+(\d+):(\d+)',  # MM:SS format
        r'youtube\.?\s*(?:go\s+to|jump\s+to|seek\s+to)\s+(\d+):(\d+):(\d+)',  # HH:MM:SS format
    ]

    for pattern in timestamp_patterns:
        match = re.search(pattern, text_lower, re.IGNORECASE)
        if match:
            groups = match.groups()
            if len(groups) == 2:  # X unit format (number, unit)
                number = int(groups[0])
                unit = groups[1]

                if unit.startswith('second'):
                    seconds = number
                    human_readable = f"Go to {number} second{'s' if number != 1 else ''}"
                elif unit.startswith('minute'):
                    seconds = number * 60
                    human_readable = f"Go to {number} minute{'s' if number != 1 else ''}"
                elif unit.startswith('hour'):
                    seconds = number * 3600
                    human_readable = f"Go to {number} hour{'s' if number != 1 else ''}"
                else:
                    continue

                action = f"jump_to_{seconds}"
                logger.info(f"Timestamp command matched: '{command_text}' -> '{action}' ({human_readable})")
                return action, human_readable

            elif len(groups) == 2:  # MM:SS format (should be 2 groups for MM:SS)
                minutes = int(groups[0])
                seconds = int(groups[1])
                total_seconds = minutes * 60 + seconds
                human_readable = f"Go to {minutes}:{seconds:02d}"
                action = f"jump_to_{total_seconds}"
                logger.info(f"Timestamp command matched: '{command_text}' -> '{action}' ({human_readable})")
                return action, human_readable

            elif len(groups) == 3:  # HH:MM:SS format
                hours = int(groups[0])
                minutes = int(groups[1])
                seconds = int(groups[2])
                total_seconds = hours * 3600 + minutes * 60 + seconds
                human_readable = f"Go to {hours}:{minutes:02d}:{seconds:02d}"
                action = f"jump_to_{total_seconds}"
                logger.info(f"Timestamp command matched: '{command_text}' -> '{action}' ({human_readable})")
                return action, human_readable

    # Check for search commands (find/search within video)
    search_patterns = [
        r'youtube\.?\s*(?:find|search|look for)\s+(.+)',
        r'youtube\.?\s*(?:where is|show me)\s+(.+)'
    ]

    for pattern in search_patterns:
        match = re.search(pattern, text_lower, re.IGNORECASE)
        if match:
            search_term = match.group(1).strip()
            human_readable = f"Search for '{search_term}'"
            action = f"search_{search_term.replace(' ', '_')}"
            logger.info(f"Search command matched: '{command_text}' -> '{action}' ({human_readable})")
            return action, human_readable

    # Check for "Nth result" commands (word-based ordinals only)
    nth_result_patterns = [
        r'youtube\.?\s+(first|second|third|fourth|fifth|sixth|seventh|eighth|ninth|tenth)[.,]?(?:\s|$)'  # "youtube third", "youtube third.", etc.
    ]

    for pattern in nth_result_patterns:
        match = re.search(pattern, text_lower, re.IGNORECASE)
        if match:
            word_to_number = {
                'first': 1, 'second': 2, 'third': 3, 'fourth': 4, 'fifth': 5,
                'sixth': 6, 'seventh': 7, 'eighth': 8, 'ninth': 9, 'tenth': 10
            }
            result_number = word_to_number.get(match.group(1).lower())
            if result_number:
                human_readable = f"Play {result_number}{get_ordinal_suffix(result_number)} result"
                action = f"play_result_{result_number}"
                logger.info(f"Nth result command matched: '{command_text}' -> '{action}' ({human_readable})")
                return action, human_readable

    logger.info(f"No YouTube command match found in: '{text_lower}'")
    return None, None  # Only YouTube prefixed commands are supported

# Define placeholders to remove from transcript text
PLACEHOLDERS = [
    '[Music]', '[Applause]', '[Laughter]', '[Silence]', 
    '♪', '♫', '♬', '>>', '<<', '<c>', '</c>',
    '<c.colorCCCCCC>', '<c.yellow>', '<c.white>', '<c.cyan>', '<c.magenta>'
]

@lru_cache(maxsize=128)
def time_to_seconds(time_str):
    """Convert VTT timestamp to seconds with caching"""
    h, m, s = map(float, time_str.replace(',', '.').split(':'))
    return round(h * 3600 + m * 60 + s, 2)

def extract_word_timestamps_from_content(vtt_content):
    """Extract word timestamps from VTT content string (not file)"""
    word_timestamps = []
    prev_text = ""

    # Regex pattern to match caption blocks with timings
    caption_pattern = re.compile(
        r"(\d{2}:\d{2}:\d{2}\.\d{3}) --> (\d{2}:\d{2}:\d{2}\.\d{3}).*?\n(.*?)(?=\n\n|\Z)", 
        re.DOTALL
    )

    # Regex pattern to match words and their timestamps within a caption
    word_pattern = re.compile(
        r"([^<>\s]+)<(\d{2}:\d{2}:\d{2}\.\d{3})>|<c>(.*?)</c>(?:<(\d{2}:\d{2}:\d{2}\.\d{3})>)?"
    )

    # Iterate through each caption block
    for match in caption_pattern.finditer(vtt_content):
        start_time, end_time, text = match.groups()
        start_seconds = time_to_seconds(start_time)
        end_seconds = time_to_seconds(end_time)
        if '[ਸੰਗੀਤ]\n' == text or '\n[ਸੰਗੀਤ]' == text:
            continue

        if text.strip() and not re.search(r"<\d{2}:\d{2}:\d{2}\.\d{3}>", text) and ' ' not in text.strip():
            if text.startswith(' \n'):
                prev_text = text.lstrip(' \n').strip()
                word_timestamps.append({
                    "text": prev_text,
                    "start": start_seconds,
                    "end": end_seconds
                })
            elif text.endswith('\n ') and text.rstrip('\n ').strip() == prev_text:
                word_timestamps[-1]["end"] = end_seconds 
            elif text.startswith(f'{prev_text}\n'):
                prev_text = text.lstrip(prev_text).lstrip('\n').strip()
                word_timestamps.append({
                    "text": prev_text,
                    "start": start_seconds,
                    "end": end_seconds
                }) 
            else:
                prev_text = text.strip()
                word_timestamps.append({
                    "text": prev_text,
                    "start": start_seconds,
                    "end": end_seconds
                })
            continue

        # Find all words with their timestamps
        words = word_pattern.findall(text)
        previous_end_seconds = start_seconds  # Initialize for the first word

        for i, word_match in enumerate(words):
            if word_match[0]:  # Standalone word followed by a timestamp
                word = word_match[0]
                end_time_word = time_to_seconds(word_match[1])
            elif word_match[2]:  # Word inside <c> tags
                word = word_match[2]
                end_time_word = time_to_seconds(word_match[3]) if word_match[3] else end_seconds
            else:
                continue

            # Append word with start and end timestamps
            word_timestamps.append({
                "text": word.strip(),
                "start": previous_end_seconds,
                "end": end_time_word
            })

            # Update previous_end_seconds for the next word
            previous_end_seconds = end_time_word

    cleaned_entries = []
    for entry in word_timestamps:
        for substring in PLACEHOLDERS:
            entry['text'] = entry['text'].replace(substring, '')
        entry['text'] = entry['text'].strip()
        if entry['text']:
            cleaned_entries.append(entry)

    return cleaned_entries

def create_transcript_chunks(transcript_content, chunk_duration=10):
    """Split transcript into timestamped chunks using improved VTT parsing"""
    try:
        if not transcript_content:
            return []
        
        # Use improved VTT parsing to extract clean word timestamps
        word_timestamps = extract_word_timestamps_from_content(transcript_content)
        
        if not word_timestamps:
            logger.info("[CHUNKS] No valid timestamps found in VTT content")
            return []
        
        chunks = []
        current_chunk = {
            'start_time': word_timestamps[0]['start'],
            'end_time': word_timestamps[0]['end'],
            'text': '',
            'word_count': 0
        }
        
        for entry in word_timestamps:
            # Add text to current chunk
            if current_chunk['text']:
                current_chunk['text'] += ' ' + entry['text']
            else:
                current_chunk['text'] = entry['text']
            
            current_chunk['end_time'] = entry['end']
            current_chunk['word_count'] = len(current_chunk['text'].split())
            
            # Check if chunk should be finalized
            chunk_length = current_chunk['end_time'] - current_chunk['start_time']
            
            if (chunk_length >= chunk_duration or 
                current_chunk['word_count'] >= 100):  # Max 100 words per chunk
                
                if current_chunk['text'].strip():
                    chunks.append({
                        'start_time': current_chunk['start_time'],
                        'end_time': current_chunk['end_time'],
                        'text': current_chunk['text'].strip(),
                        'word_count': current_chunk['word_count'],
                        'duration': chunk_length
                    })
                
                # Start new chunk
                current_chunk = {
                    'start_time': entry['end'],
                    'end_time': entry['end'],
                    'text': '',
                    'word_count': 0
                }
        
        # Add final chunk if it has content
        if current_chunk['text'].strip():
            chunks.append({
                'start_time': current_chunk['start_time'],
                'end_time': current_chunk['end_time'],
                'text': current_chunk['text'].strip(),
                'word_count': current_chunk['word_count'],
                'duration': current_chunk['end_time'] - current_chunk['start_time']
            })
        
        logger.info(f"[CHUNKS] Created {len(chunks)} chunks from {len(word_timestamps)} word timestamps")
        return chunks
        
    except Exception as e:
        logger.error(f"[CHUNKS] Error creating chunks: {e}")
        return []

def download_transcript(video_id):
    """Download transcript using yt-dlp with file caching like parent folder"""
    import requests
    transcripts_dir = os.path.join(os.path.dirname(__file__), 'transcripts')
    os.makedirs(transcripts_dir, exist_ok=True)
    
    vtt_path = os.path.join(transcripts_dir, f"{video_id}.vtt")

    # Check if cached file exists and is valid
    if os.path.exists(vtt_path) and os.path.getsize(vtt_path) > 0:
        logger.info(f"[CACHE] Using existing transcript for {video_id}")
        try:
            with open(vtt_path, 'r', encoding='utf-8') as f:
                vtt_content = f.read()
            # Parse cached VTT content into the format expected by existing code
            return create_transcript_chunks(vtt_content, chunk_duration=10)
        except Exception as e:
            logger.error(f"[CACHE] Error reading cached file: {e}")
            # Continue to download fresh copy
    
    # Download new transcript
    logger.info(f"[DOWNLOAD] Fetching transcript for {video_id}")
    
    try:
        url = f"https://www.youtube.com/watch?v={video_id}"
        ydl_opts = {
            'writesubtitles': True,
            'writeautomaticsub': True,
            'subtitleslangs': ['en'],
            'skip_download': True,
            'quiet': True,
            'no_warnings': True
        }
        
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(url, download=False)
            subtitles = info.get('subtitles', {})
            auto_captions = info.get('automatic_captions', {})
            captions_data = subtitles.get('en') or auto_captions.get('en')
            
            if not captions_data:
                logger.warning(f"[ERROR] No captions available for {video_id}")
                return None
                
            vtt_subtitle = None
            for subtitle in captions_data:
                if subtitle.get('ext') == 'vtt':
                    vtt_subtitle = subtitle
                    break
                    
            if not vtt_subtitle:
                logger.warning(f"[ERROR] No VTT captions found for {video_id}")
                return None
                
            subtitle_url = vtt_subtitle['url']
            
            # Download and cache the VTT content
            try:
                resp = requests.get(subtitle_url, timeout=10)
                if resp.status_code == 200 and resp.text.strip():
                    with open(vtt_path, 'w', encoding='utf-8') as f:
                        f.write(resp.text)
                    logger.info(f"[CACHE] Saved transcript for {video_id}")
                    
                    # Parse VTT content into chunks
                    chunks = create_transcript_chunks(resp.text, chunk_duration=45)
                    logger.info(f"Downloaded transcript for {video_id}: {len(chunks)} chunks")
                    return chunks
                else:
                    logger.error(f"[ERROR] Failed to download VTT content for {video_id}")
                    return None
            except Exception as e:
                logger.error(f"[ERROR] Error downloading VTT: {e}")
                return None
                
    except Exception as e:
        logger.error(f"[ERROR] Error extracting transcript for {video_id}: {e}")
        return None

def format_timestamp(seconds):
    """Format seconds to MM:SS"""
    minutes = int(seconds // 60)
    secs = int(seconds % 60)
    return f"{minutes}:{secs:02d}"

def parse_vtt_time(time_str):
    """Parse VTT timestamp to seconds"""
    parts = time_str.replace(',', '.').split(':')
    if len(parts) >= 2:
        seconds = float(parts[-1])
        minutes = int(parts[-2]) if len(parts) >= 2 else 0
        hours = int(parts[-3]) if len(parts) >= 3 else 0
        return hours * 3600 + minutes * 60 + seconds
    return 0

def search_in_transcript(transcript_chunks, query):
    """Search for query in transcript chunks"""
    if not transcript_chunks or not query:
        return []

    query_lower = query.lower().strip()
    # Remove trailing punctuation that may come from speech-to-text
    query_lower = re.sub(r'[.,!?;:]+$', '', query_lower)
    results = []

    for chunk in transcript_chunks:
        text_lower = chunk['text'].lower()
        if query_lower in text_lower:
            # Find the position of the match
            match_start = text_lower.find(query_lower)
            match_end = match_start + len(query_lower)

            # Get context: up to 4 words before and 4 words after the match
            words = chunk['text'].split()
            match_word_index = None

            # Find which word contains the match
            char_pos = 0
            for i, word in enumerate(words):
                word_start = char_pos
                word_end = char_pos + len(word)
                if match_start >= word_start and match_start < word_end:
                    match_word_index = i
                    break
                char_pos += len(word) + 1  # +1 for space

            if match_word_index is not None:
                # Get up to 5 words before and up to 3 words after
                start_idx = max(0, match_word_index - 5)
                end_idx = min(len(words), match_word_index + len(query_lower.split()) + 3)
                context_words = words[start_idx:end_idx]
                context_text = ' '.join(context_words)
            else:
                # Fallback: use character-based context
                context_start = max(0, match_start - 50)
                context_end = min(len(chunk['text']), match_end + 50)
                context_text = chunk['text'][context_start:context_end]

            results.append({
                'start': chunk['start_time'],
                'end': chunk['end_time'],
                'text': chunk['text'],
                'match_context': context_text,
                'timestamp': format_timestamp(chunk['start_time'])
            })

    # Remove duplicates (within 1 second) - be more conservative
    deduplicated = []
    for result in results:
        is_duplicate = False
        for existing in deduplicated:
            if abs(result['start'] - existing['start']) < 1:
                is_duplicate = True
                break
        if not is_duplicate:
            deduplicated.append(result)

    return deduplicated[:10]  # Limit to 10 results

def get_ordinal_suffix(number):
    """Get ordinal suffix for a number (1st, 2nd, 3rd, etc.)"""
    if 10 <= number % 100 <= 20:
        suffix = 'th'
    else:
        suffix = {1: 'st', 2: 'nd', 3: 'rd'}.get(number % 10, 'th')
    return suffix

def format_timestamp(seconds):
    """Format seconds to MM:SS"""
    minutes = int(seconds // 60)
    secs = int(seconds % 60)
    return f"{minutes}:{secs:02d}"

if __name__ == '__main__':
    logger.info("🎥 Omi YouTube Webhook Server starting...")
    logger.info("📡 Webhook endpoint: POST /webhook")
    logger.info("🔌 Extension polling: GET /commands")
    logger.info("🧪 Test endpoint: POST /test-command")
    logger.info("💚 Health check: GET /health")
    logger.info("📄 Transcript endpoint: GET /transcript/<video_id>")
    logger.info("🔍 Search endpoint: GET /search/<video_id>/<query>")
    logger.info("🎯 Last search results: GET /last-search-results")

    app.run(host='0.0.0.0', port=3001, debug=True)