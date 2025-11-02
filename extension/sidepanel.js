// Side panel script for Omi YouTube control
console.log('Omi YouTube side panel loaded');

let currentCommand = null;
let searchInput, searchBtn, searchStatus, currentCommand_element;

// Initialize side panel
document.addEventListener('DOMContentLoaded', function() {
    console.log('Side panel DOM loaded');
    
    // Get DOM elements
    searchInput = document.getElementById('search-input');
    searchBtn = document.getElementById('search-btn');
    searchStatus = document.getElementById('search-status');
    currentCommand_element = document.getElementById('current-command');
    
    // Add search event listeners
    if (searchBtn) {
        searchBtn.addEventListener('click', performManualSearch);
    }
    
    if (searchInput) {
        searchInput.addEventListener('keypress', (e) => {
            if (e.key === 'Enter') {
                performManualSearch();
            }
        });
        // Auto-focus search input
        searchInput.focus();
    }
    
    updateConnectionStatus(true);
    // No longer showing idle state - side panel focuses on search results only
});

// Listen for messages from background script
chrome.runtime.onMessage.addListener((message, sender, sendResponse) => {
  console.log('Side panel received message:', message);

  if (message.type === 'COMMAND_RECEIVED') {
    // Check if this is a search command from Omi
    if (message.command.action && message.command.action.startsWith('search_')) {
      handleOmiSearchCommand(message.command);
    }
    // Don't show command status for any commands - let content script handle feedback
  } else if (message.type === 'showSearchResults') {
    console.log('🔍 Showing search results in side panel:', message.data);
    showSearchResults(message.data);
  } else if (message.type === 'updateActiveResult') {
    console.log('🎯 Updating active result to:', message.resultIndex);
    activeResultIndex = message.resultIndex;
    updateActiveResultHighlight();
  }
});

// Function to handle Omi search commands
function handleOmiSearchCommand(command) {
    console.log('🔍 Handling Omi search command:', command);
    
    // Extract search term from action and remove trailing punctuation
    let searchTerm = command.action.replace('search_', '').replace(/_/g, ' ');
    searchTerm = searchTerm.replace(/[.,!?;:]$/, '').trim(); // Remove trailing punctuation
    
    // Update search input with the cleaned term
    if (searchInput) {
        searchInput.value = searchTerm;
    }
    
    // Don't show command pending state for search - go straight to search results
    // showCurrentCommand(command, 'pending');
    
    // Perform the search automatically
    performSearch(searchTerm);
}

// Function to perform manual search (from search button/enter)
function performManualSearch() {
    const query = searchInput ? searchInput.value.trim() : '';
    console.log('🔍 Manual search query:', `"${query}"`);
    
    if (!query) {
        showSearchStatus('Please enter a search term', 'error');
        return;
    }
    
    performSearch(query);
}

// Main search function
async function performSearch(query) {
    console.log('🔍 Performing search for:', query);
    
    showSearchStatus(`Searching for "${query}"...`, 'loading');
    
    try {
        // Get current video ID from the active tab
        const videoId = await getCurrentVideoId();
        if (!videoId) {
            showSearchStatus('No YouTube video found in current tab', 'error');
            return;
        }
        
        console.log('🔍 Searching in video:', videoId);
        
        // Search in the current video
        const response = await fetch(`http://127.0.0.1:3001/search/${videoId}/${encodeURIComponent(query)}`);
        
        if (!response.ok) {
            throw new Error(`Search failed: ${response.status}`);
        }
        
        const data = await response.json();
        
        if (data.success && data.results && data.results.length > 0) {
            showSearchStatus(`Found ${data.results.length} result${data.results.length > 1 ? 's' : ''}`, 'success');
            showSearchResults({
                query: query,
                results: data.results,
                videoId: videoId,
                totalChunks: data.total_chunks || 0
            });
            
            // Auto-jump to first result
            if (data.results[0]) {
                jumpToTimestamp(data.results[0].start);
            }
        } else {
            showSearchStatus('No results found', 'error');
            showNoResults(query);
        }
        
    } catch (error) {
        console.error('Search error:', error);
        showSearchStatus(`Search failed: ${error.message}`, 'error');
    }
}

// Function to get current video ID from active tab
function getCurrentVideoId() {
    return new Promise((resolve) => {
        chrome.tabs.query({ active: true, currentWindow: true }, (tabs) => {
            if (tabs[0] && tabs[0].url) {
                const url = new URL(tabs[0].url);
                if (url.hostname.includes('youtube.com')) {
                    const videoId = url.searchParams.get('v');
                    resolve(videoId);
                } else {
                    resolve(null);
                }
            } else {
                resolve(null);
            }
        });
    });
}

// Function to show search status
function showSearchStatus(message, type) {
    if (!searchStatus) return;
    
    searchStatus.textContent = message;
    searchStatus.className = `search-status ${type}`;
    
    if (type !== 'loading') {
        setTimeout(() => {
            searchStatus.className = 'search-status';
        }, 3000);
    }
}

// Function to show current command (removed - using floating feedback instead)
function showCurrentCommand(command, status = 'pending', error = null, humanReadable = null) {
  // No longer showing command status in side panel - content script handles floating feedback
}

// Function to show idle state (removed - side panel now only shows search results)
function showIdleState() {
  // No longer showing idle state - side panel focuses on search results only
}

// Helper function to get action icons
function getActionIcon(action) {
    const icons = {
        'play': '▶️',
        'pause': '⏸️',
        'mute': '🔇',
        'unmute': '🔊',
        'faster': '⚡',
        'slower': '🐌',
        'skip_30': '⏭️',
        'back_30': '⏮️',
        'jump_to_time': '⏰'
    };

    // Handle timestamp commands
    if (action && action.startsWith('jump_to_')) {
        return '⏰';
    }

    // Handle search commands
    if (action && action.startsWith('search_')) {
        return '🔍';
    }

    // Handle play result commands
    if (action && action.startsWith('play_result_')) {
        return '🎯';
    }

    return icons[action] || '🎵';
}

// Helper function to get human readable action text
function getHumanReadableAction(action) {
    if (!action) return action;

    // Handle search commands
    if (action.startsWith('search_')) {
        const searchTerm = action.replace('search_', '').replace(/_/g, ' ');
        return `Search for '${searchTerm}'`;
    }

    // Handle play result commands
    if (action.startsWith('play_result_')) {
        const resultNumber = parseInt(action.replace('play_result_', ''));
        return `Play ${resultNumber}${getOrdinalSuffix(resultNumber)} result`;
    }

    // Handle timestamp commands
    if (action.startsWith('jump_to_')) {
        const seconds = parseInt(action.replace('jump_to_', ''));
        if (seconds >= 3600) {
            const hours = Math.floor(seconds / 3600);
            const minutes = Math.floor((seconds % 3600) / 60);
            const secs = seconds % 60;
            if (minutes > 0) {
                return `Go to ${hours}:${minutes.toString().padStart(2, '0')}:${secs.toString().padStart(2, '0')}`;
            } else {
                return `Go to ${hours}:${secs.toString().padStart(2, '0')}`;
            }
        } else if (seconds >= 60) {
            const minutes = Math.floor(seconds / 60);
            const secs = seconds % 60;
            return `Go to ${minutes}:${secs.toString().padStart(2, '0')}`;
        } else {
            return `Go to ${seconds} second${seconds !== 1 ? 's' : ''}`;
        }
    }

    // Handle basic commands
    const readableActions = {
        'play': 'Play',
        'pause': 'Pause',
        'mute': 'Mute',
        'unmute': 'Unmute',
        'faster': 'Speed Up',
        'slower': 'Slow Down',
        'skip_30': 'Skip 30s',
        'back_30': 'Back 30s'
    };

    return readableActions[action] || action;
}

// Helper function to get status text
function getStatusText(status) {
    const texts = {
        'pending': 'Pending',
        'executed': 'Executed',
        'failed': 'Failed'
    };
    return texts[status] || status;
}

// Helper function to get ordinal suffix
function getOrdinalSuffix(number) {
    if (number === 1) return 'st';
    if (number === 2) return 'nd';
    if (number === 3) return 'rd';
    return 'th';
}

// Global variable to track currently active result
let activeResultIndex = 0;

// Function to show search results
function showSearchResults(data) {
    if (!currentCommand_element) return;

    const { query, results, videoId, totalChunks } = data;

    if (!results || results.length === 0) {
        showNoResults(query);
        return;
    }

    // Reset active result to first result when showing new search results
    activeResultIndex = 0;

    // Create enhanced results HTML
    let resultsHtml = `
        <div class="search-results">
            <div class="results-list">
    `;

    results.forEach((result, index) => {
        const isActive = index === activeResultIndex;
        const timestamp = formatTimestamp(result.start);
        const highlightedText = highlightSearchTerm(result.match_context || result.text, query);

        resultsHtml += `
            <div class="search-result-item ${isActive ? 'active-result' : ''}" data-timestamp="${result.start}" data-index="${index}">
                <div class="result-header">
                    <div class="result-number">${index + 1}. 🎯</div>
                    <div class="result-timestamp">⏰ ${timestamp}</div>
                </div>
                <div class="result-text">${highlightedText}</div>
            </div>
        `;
    });

    resultsHtml += `
            </div>
        </div>
    `;

    currentCommand_element.innerHTML = resultsHtml;

    // Add click handlers for results
    document.querySelectorAll('.search-result-item').forEach(item => {
        item.addEventListener('click', () => {
            const timestamp = parseFloat(item.dataset.timestamp);
            const index = parseInt(item.dataset.index);
            activeResultIndex = index; // Update active result
            updateActiveResultHighlight();
            jumpToTimestamp(timestamp);
        });
    });
}

// Function to update which result has the active highlight
function updateActiveResultHighlight() {
    // Remove active class from all items
    document.querySelectorAll('.search-result-item').forEach(item => {
        item.classList.remove('active-result');
    });

    // Add active class to current active result
    const activeItem = document.querySelector(`.search-result-item[data-index="${activeResultIndex}"]`);
    if (activeItem) {
        activeItem.classList.add('active-result');
    }
}

// Function to show no results
function showNoResults(query) {
    if (!currentCommand_element) return;
    
    currentCommand_element.innerHTML = `
        <div class="search-results">
            <div class="no-results">
                <div class="icon">😕</div>
                <div>No results found for "${query}"</div>
                <div style="margin-top: 12px; font-size: 13px; color: #888;">
                    Try different keywords or check if the video has captions
                </div>
            </div>
        </div>
    `;
}

// Function to format timestamp
function formatTimestamp(seconds) {
    const hours = Math.floor(seconds / 3600);
    const minutes = Math.floor((seconds % 3600) / 60);
    const secs = Math.floor(seconds % 60);
    
    if (hours > 0) {
        return `${hours.toString().padStart(2, '0')}:${minutes.toString().padStart(2, '0')}:${secs.toString().padStart(2, '0')}`;
    } else {
        return `${minutes.toString().padStart(2, '0')}:${secs.toString().padStart(2, '0')}`;
    }
}

// Function to highlight search terms in text
function highlightSearchTerm(text, query) {
    if (!text || !query) return text;

    const terms = query.toLowerCase().split(/\s+/).filter(term => term.length > 2);
    let highlighted = text;

    terms.forEach(term => {
        const regex = new RegExp(`(${escapeRegex(term)})`, 'gi');
        highlighted = highlighted.replace(regex, '<mark>$1</mark>');
    });

    return highlighted;
}

// Function to jump to timestamp (communicate with content script)
function jumpToTimestamp(timestamp) {
    console.log(`🔍 Jumping to timestamp: ${timestamp}s in current video`);

    // Send message to content script to jump to timestamp
    chrome.tabs.query({ active: true, currentWindow: true }, (tabs) => {
        if (tabs[0]) {
            chrome.tabs.sendMessage(tabs[0].id, {
                type: 'jumpToTimestamp',
                timestamp: timestamp
            }, (response) => {
                if (chrome.runtime.lastError) {
                    console.error('Failed to jump to timestamp:', chrome.runtime.lastError);
                    showSearchStatus('Failed to jump to timestamp', 'error');
                } else {
                    console.log('Successfully jumped to timestamp');
                    showSearchStatus(`Jumped to ${formatTimestamp(timestamp)}`, 'success');
                }
            });
        }
    });
}

// Helper function to escape regex special characters
function escapeRegex(string) {
    return string.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
}

// Function to clear commands (no longer needed)
function clearCommands() {
  // No longer clearing to idle state - search results persist
  console.log('Commands cleared');
}

// Function to update connection status
function updateConnectionStatus(connected) {
    const statusElement = document.getElementById('connection-status');
    if (statusElement) {
        if (connected) {
            statusElement.className = 'status connected';
            statusElement.textContent = '✅ Connected to Server';
        } else {
            statusElement.className = 'status disconnected';
            statusElement.textContent = '❌ Disconnected from Server';
        }
    }
}

// Check server connection periodically
setInterval(() => {
    fetch('http://localhost:3001/health')
        .then(response => {
            updateConnectionStatus(response.ok);
        })
        .catch(() => {
            updateConnectionStatus(false);
        });
}, 10000);

// Initial connection check
setTimeout(() => {
    fetch('http://localhost:3001/health')
        .then(response => {
            updateConnectionStatus(response.ok);
        })
        .catch(() => {
            updateConnectionStatus(false);
        });
}, 1000);