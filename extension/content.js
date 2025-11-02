// Content script for YouTube control injection
console.log('Omi YouTube Controller content script loaded');

// Global variables for search functionality
let currentVideoId = null;
let transcriptCache = null;

// Listen for messages from background script
chrome.runtime.onMessage.addListener((message, sender, sendResponse) => {
  if (message.type === 'EXECUTE_COMMAND') {
    try {
      const video = document.querySelector('video');
      if (!video) {
        sendResponse({ success: false, error: 'No video element found' });
        return;
      }

      const action = message.action;
      console.log('Content script: Executing YouTube command:', action);

      // Handle search commands
      if (action.startsWith('search_')) {
        console.log('🔍 Search command detected:', action);
        const searchTerm = action.replace('search_', '').replace(/_/g, ' ').replace(/[.,!?;:]$/, '').trim();
        handleSearchCommand(searchTerm, sendResponse);
        return true; // Keep channel open for async response
      }

      // Handle play result commands
      if (action.startsWith('play_result_')) {
        console.log('🎯 Play result command detected:', action);
        const resultNumber = parseInt(action.replace('play_result_', ''));
        handlePlayResultCommand(resultNumber, sendResponse);
        return true; // Keep channel open for async response
      }

      // Execute command directly on video element (like main repo)
      switch (action) {
        case 'play':
          video.play();
          showCommandFeedback('▶️ Playing');
          break;
        case 'pause':
          video.pause();
          showCommandFeedback('⏸️ Paused');
          break;
        case 'mute':
          video.muted = true;
          showCommandFeedback('🔇 Muted');
          break;
        case 'unmute':
          video.muted = false;
          showCommandFeedback('🔊 Unmuted');
          break;
        case 'faster':
          video.playbackRate = Math.min(video.playbackRate + 0.25, 2);
          showCommandFeedback(`⚡ ${video.playbackRate.toFixed(2)}x`);
          break;
        case 'slower':
          video.playbackRate = Math.max(video.playbackRate - 0.25, 0.25);
          showCommandFeedback(`🐌 ${video.playbackRate.toFixed(2)}x`);
          break;
        case 'skip_30':
          video.currentTime = Math.min(video.currentTime + 30, video.duration);
          showCommandFeedback('⏭️ +30s');
          break;
        case 'back_30':
          video.currentTime = Math.max(video.currentTime - 30, 0);
          showCommandFeedback('⏮️ -30s');
          break;
        case 'jump_to_time':
          // Parse seconds from jsCommand (format: "jump_to_123")
          const secondsMatch = message.jsCommand.match(/jump_to_(\d+)/);
          if (secondsMatch) {
            const seconds = parseInt(secondsMatch[1]);
            video.currentTime = Math.min(seconds, video.duration);
            const formattedTime = formatTime(seconds);
            showCommandFeedback(`⏰ ${formattedTime}`);
          }
          break;
        default:
          // Handle timestamp commands like "jump_to_30" or "jump_to_120s"
          if (action.startsWith('jump_to_')) {
            const timeStr = action.replace('jump_to_', '').replace('s', '');
            const seconds = parseInt(timeStr);
            if (seconds >= 0 && seconds <= video.duration) {
              video.currentTime = seconds;
              const formattedTime = formatTime(seconds);
              showCommandFeedback(`⏰ ${formattedTime}`);
            } else {
              showCommandFeedback(`⏰ Time beyond video`);
            }
          } else {
            console.error('Unknown action:', action);
            sendResponse({ success: false, error: 'Unknown action' });
            return;
          }
          break;
      }

      sendResponse({ success: true });
    } catch (error) {
      console.error('Error executing YouTube command:', error);
      sendResponse({ success: false, error: error.message });
    }
  } else if (message.type === 'jumpToTimestamp') {
    // Handle timestamp jump from side panel search results
    try {
      const video = document.querySelector('video');
      if (!video) {
        sendResponse({ success: false, error: 'No video element found' });
        return;
      }

      const timestamp = message.timestamp;
      if (timestamp >= 0 && timestamp <= video.duration) {
        video.currentTime = timestamp;
        
        // Auto-unmute when jumping to search results so user can hear the content
        if (video.muted) {
          video.muted = false;
          console.log('🔊 Auto-unmuted video for search result playback');
        }
        
        const formattedTime = formatTime(timestamp);
        showCommandFeedback(`⏰ Jumped to ${formattedTime}`);
        sendResponse({ success: true });
      } else {
        sendResponse({ success: false, error: 'Invalid timestamp' });
      }
    } catch (error) {
      console.error('Error jumping to timestamp:', error);
      sendResponse({ success: false, error: error.message });
    }
  }
  return true; // Keep message channel open for async response
});

// Visual feedback function
function showCommandFeedback(message) {
  // Create a temporary overlay to show command execution
  const overlay = document.createElement('div');
  overlay.style.cssText = `
    position: fixed;
    top: 20px;
    right: 20px;
    background: rgba(0, 0, 0, 0.8);
    color: white;
    padding: 10px 15px;
    border-radius: 5px;
    font-family: Arial, sans-serif;
    font-size: 14px;
    z-index: 10000;
    pointer-events: none;
    opacity: 0;
    transition: opacity 0.3s;
  `;
  overlay.textContent = message;
  document.body.appendChild(overlay);

  // Fade in
  setTimeout(() => overlay.style.opacity = '1', 10);

  // Fade out and remove
  setTimeout(() => {
    overlay.style.opacity = '0';
    setTimeout(() => overlay.remove(), 300);
  }, 2000);
}

// Helper function to format time
function formatTime(seconds) {
  const hours = Math.floor(seconds / 3600);
  const minutes = Math.floor((seconds % 3600) / 60);
  const secs = Math.floor(seconds % 60);

  if (hours > 0) {
    return `${hours}:${minutes.toString().padStart(2, '0')}:${secs.toString().padStart(2, '0')}`;
  } else {
    return `${minutes}:${secs.toString().padStart(2, '0')}`;
  }
}

// Get current video ID from URL
function getCurrentVideoId() {
  const url = window.location.href;
  const match = url.match(/[?&]v=([^&]+)/);
  return match ? match[1] : null;
}

// Handle search commands
async function handleSearchCommand(searchTerm, sendResponse) {
  try {
    console.log('🔍 Handling search command:', searchTerm);

    // Get current video ID
    const videoId = getCurrentVideoId();
    console.log('🔍 Current video ID:', videoId);
    if (!videoId) {
      sendResponse({ success: false, error: 'No video ID found' });
      return;
    }

    // Show loading feedback
    showCommandFeedback('🔍 Searching...');

    // Search transcript via Flask server
    const searchUrl = `http://127.0.0.1:3001/search/${videoId}/${encodeURIComponent(searchTerm)}`;
    console.log('🔍 Search URL:', searchUrl);

    const response = await fetch(searchUrl);
    const data = await response.json();

    if (data.success && data.results && data.results.length > 0) {
      console.log('🔍 Search results:', data.results);

      // Send results to side panel (don't wait for response to avoid timeout)
      chrome.runtime.sendMessage({
        type: 'showSearchResults',
        data: {
          query: searchTerm,
          results: data.results,
          videoId: videoId
        }
      }).catch(err => console.log('Side panel not available:', err));

      // Jump to first result
      const firstResult = data.results[0];
      const video = document.querySelector('video');
      if (video && firstResult.start <= video.duration) {
        video.currentTime = firstResult.start;
        const formattedTime = formatTime(firstResult.start);
        showCommandFeedback(`🔍 Found at ${formattedTime}`);
      }

      sendResponse({ success: true, resultsCount: data.results.length });
    } else {
      showCommandFeedback(`🔍 "${searchTerm}" not found`);
      sendResponse({ success: false, error: 'No results found' });
    }

  } catch (error) {
    console.error('Search failed:', error);
    showCommandFeedback('🔍 Search failed');
    sendResponse({ success: false, error: error.message });
  }
}

// Handle play result commands
async function handlePlayResultCommand(resultNumber, sendResponse) {
  try {
    console.log('🎯 Handling play result command:', resultNumber);

    // Get last search results from Flask server
    const response = await fetch('http://127.0.0.1:3001/last-search-results');
    const data = await response.json();

    if (data.success && data.results && data.results.length >= resultNumber) {
      const result = data.results[resultNumber - 1]; // 0-indexed
      const video = document.querySelector('video');

      if (video && result.start <= video.duration) {
        video.currentTime = result.start;

        // Auto-unmute when jumping to search results
        if (video.muted) {
          video.muted = false;
          console.log('🔊 Auto-unmuted video for search result playback');
        }

        // Update active result highlight in side panel
        chrome.runtime.sendMessage({
          type: 'updateActiveResult',
          resultIndex: resultNumber - 1  // 0-indexed
        }).catch(err => console.log('Side panel not available:', err));

        const formattedTime = formatTime(result.start);
        showCommandFeedback(`🎯 Playing ${resultNumber}${getOrdinalSuffix(resultNumber)} result at ${formattedTime}`);
        sendResponse({ success: true });
      } else {
        showCommandFeedback(`🎯 Result ${resultNumber} is beyond video duration`);
        sendResponse({ success: false, error: 'Result beyond video duration' });
      }
    } else {
      showCommandFeedback(`🎯 No search results available or invalid result number`);
      sendResponse({ success: false, error: 'No search results available' });
    }

  } catch (error) {
    console.error('Play result failed:', error);
    showCommandFeedback('🎯 Failed to play result');
    sendResponse({ success: false, error: error.message });
  }
}

// Helper function to get ordinal suffix
function getOrdinalSuffix(number) {
  if (number === 1) return 'st';
  if (number === 2) return 'nd';
  if (number === 3) return 'rd';
  return 'th';
}