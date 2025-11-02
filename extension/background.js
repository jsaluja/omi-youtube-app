// Background script for polling MCP server and executing YouTube commands
console.log('Omi YouTube Controller background script loaded');

// Poll the webhook server for pending commands
async function pollCommands() {
  try {
    const response = await fetch('http://localhost:3001/commands', {
      method: 'GET',
      headers: {
        'Accept': 'application/json'
      }
    });

    if (!response.ok) {
      console.error('Failed to fetch commands:', response.status, response.statusText);
      return;
    }

    const data = await response.json();
    const commands = data.commands || [];

    if (commands.length > 0) {
      console.log('Received commands:', commands);

      // Notify side panel about new commands
      chrome.runtime.sendMessage({
        type: 'COMMAND_RECEIVED',
        command: commands[0] // Send first command for logging
      }).catch(err => console.log('Side panel not available:', err));

      // Execute commands on active YouTube tabs
      const tabs = await chrome.tabs.query({ url: '*://*.youtube.com/*' });
      console.log('Found YouTube tabs:', tabs.length);

      for (const command of commands) {
        for (const tab of tabs) {
          try {
            console.log('Sending command to tab', tab.id, ':', command.action);

            // Send command to content script for execution
            const result = await chrome.tabs.sendMessage(tab.id, {
              type: 'EXECUTE_COMMAND',
              action: command.action,
              jsCommand: command.jsCommand
            });

            console.log('Command executed on tab', tab.id, ':', command.action, 'Result:', result);

            // Notify side panel about successful execution
            chrome.runtime.sendMessage({
              type: 'COMMAND_EXECUTED',
              commandId: command.timestamp, // Use timestamp as ID
              action: command.action,
              human_readable: command.human_readable || command.action
            }).catch(err => console.log('Side panel not available:', err));

            // Also dispatch custom event for visual feedback
            await chrome.scripting.executeScript({
              target: { tabId: tab.id },
              func: (action) => {
                document.dispatchEvent(new CustomEvent('omi-youtube-command', {
                  detail: { action }
                }));
              },
              args: [command.action]
            });

          } catch (error) {
            console.error('Error executing command on tab', tab.id, ':', error);

            // Notify side panel about failed execution
            chrome.runtime.sendMessage({
              type: 'COMMAND_FAILED',
              commandId: command.timestamp,
              action: command.action,
              human_readable: command.human_readable || command.action,
              error: error.message
            }).catch(err => console.log('Side panel not available:', err));
          }
        }
      }
    }
  } catch (error) {
    console.error('Error polling commands:', error);
  }
}

// Poll every 500ms for responsive control
setInterval(pollCommands, 500);

// Also poll immediately when extension starts
pollCommands();

// Handle extension icon click - open side panel
chrome.action.onClicked.addListener(async (tab) => {
  console.log('Extension icon clicked, opening side panel');

  try {
    // Open side panel
    await chrome.sidePanel.open({ tabId: tab.id });
    console.log('Side panel opened successfully');
  } catch (error) {
    console.error('Error opening side panel:', error);
  }
});