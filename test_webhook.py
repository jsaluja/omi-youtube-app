#!/usr/bin/env python3
"""
Test script for Omi YouTube webhook endpoint
Tests the webhook with sample Omi payload format
"""

import requests
import json
import time

# Sample Omi webhook payload based on the example provided
SAMPLE_OMI_PAYLOAD = {
  "session_id": "YLAxHwdpAtNI7wPRwnufnsM13Gq1",
  "segments": [
    {
      "id": "d09bc801-4faa-4043-b1bb-c64561b22c70",
      "text": "play YouTube video",
      "speaker": "SPEAKER_0",
      "speaker_id": 0,
      "is_user": True,
      "person_id": None,
      "start": 13.840020000000038,
      "end": 21.39500000000004,
      "translations": [],
      "speech_profile_processed": True
    }
  ]
}

# Test YouTube prefixed commands (only these are supported)
YOUTUBE_TEST_COMMANDS = [
    {
        "name": "YouTube pause",
        "expected_action": "pause",
        "payload": {
            "session_id": "test_session_2",
            "segments": [{
                "id": "test-2",
                "text": "YouTube pause",
                "speaker": "SPEAKER_0",
                "speaker_id": 0,
                "is_user": True,
                "person_id": None,
                "start": 0.0,
                "end": 2.0,
                "translations": [],
                "speech_profile_processed": True
            }]
        }
    },
    {
        "name": "YouTube play",
        "expected_action": "play",
        "payload": {
            "session_id": "test_session_3",
            "segments": [{
                "id": "test-3",
                "text": "YouTube play",
                "speaker": "SPEAKER_0",
                "speaker_id": 0,
                "is_user": True,
                "person_id": None,
                "start": 0.0,
                "end": 2.0,
                "translations": [],
                "speech_profile_processed": True
            }]
        }
    },
    {
        "name": "YouTube faster",
        "expected_action": "faster",
        "payload": {
            "session_id": "test_session_4",
            "segments": [{
                "id": "test-4",
                "text": "YouTube faster",
                "speaker": "SPEAKER_0",
                "speaker_id": 0,
                "is_user": True,
                "person_id": None,
                "start": 0.0,
                "end": 2.0,
                "translations": [],
                "speech_profile_processed": True
            }]
        }
    },
    {
        "name": "YouTube slower",
        "expected_action": "slower",
        "payload": {
            "session_id": "test_session_5",
            "segments": [{
                "id": "test-5",
                "text": "YouTube slower",
                "speaker": "SPEAKER_0",
                "speaker_id": 0,
                "is_user": True,
                "person_id": None,
                "start": 0.0,
                "end": 2.0,
                "translations": [],
                "speech_profile_processed": True
            }]
        }
    },
    {
        "name": "YouTube forward",
        "expected_action": "skip_30",
        "payload": {
            "session_id": "test_session_6",
            "segments": [{
                "id": "test-6",
                "text": "YouTube forward",
                "speaker": "SPEAKER_0",
                "speaker_id": 0,
                "is_user": True,
                "person_id": None,
                "start": 0.0,
                "end": 2.0,
                "translations": [],
                "speech_profile_processed": True
            }]
        }
    },
    {
        "name": "YouTube jump to 15 minutes",
        "expected_action": "jump_to_900",
        "payload": {
            "session_id": "test_session_8",
            "segments": [{
                "id": "test-8",
                "text": "YouTube jump to 15 minutes",
                "speaker": "SPEAKER_0",
                "speaker_id": 0,
                "is_user": True,
                "person_id": None,
                "start": 0.0,
                "end": 3.0,
                "translations": [],
                "speech_profile_processed": True
            }]
        }
    },
    {
        "name": "YouTube backward",
        "expected_action": "back_10",
        "payload": {
            "session_id": "test_session_7",
            "segments": [{
                "id": "test-7",
                "text": "YouTube backward",
                "speaker": "SPEAKER_0",
                "speaker_id": 0,
                "is_user": True,
                "person_id": None,
                "start": 0.0,
                "end": 2.0,
                "translations": [],
                "speech_profile_processed": True
            }]
        }
    },    
    {
        "name": "YouTube mute",
        "expected_action": "mute",
        "payload": {
            "session_id": "test_session_9",
            "segments": [{
                "id": "test-9",
                "text": "YouTube mute",
                "speaker": "SPEAKER_0",
                "speaker_id": 0,
                "is_user": True,
                "person_id": None,
                "start": 0.0,
                "end": 2.0,
                "translations": [],
                "speech_profile_processed": True
            }]
        }
    },
    {
        "name": "YouTube unmute",
        "expected_action": "unmute",
        "payload": {
            "session_id": "test_session_10",
            "segments": [{
                "id": "test-10",
                "text": "YouTube unmute",
                "speaker": "SPEAKER_0",
                "speaker_id": 0,
                "is_user": True,
                "person_id": None,
                "start": 0.0,
                "end": 2.0,
                "translations": [],
                "speech_profile_processed": True
            }]
        }
    },
    {
        "name": "YouTube louder",
        "expected_action": "louder",
        "payload": {
            "session_id": "test_session_11",
            "segments": [{
                "id": "test-11",
                "text": "YouTube louder",
                "speaker": "SPEAKER_0",
                "speaker_id": 0,
                "is_user": True,
                "person_id": None,
                "start": 0.0,
                "end": 2.0,
                "translations": [],
                "speech_profile_processed": True
            }]
        }
    },
    {
        "name": "YouTube quieter",
        "expected_action": "quieter",
        "payload": {
            "session_id": "test_session_12",
            "segments": [{
                "id": "test-12",
                "text": "YouTube quieter",
                "speaker": "SPEAKER_0",
                "speaker_id": 0,
                "is_user": True,
                "person_id": None,
                "start": 0.0,
                "end": 2.0,
                "translations": [],
                "speech_profile_processed": True
            }]
        }
    },
    {
        "name": "YouTube search teleprompter",
        "expected_action": "search_teleprompter",
        "payload": {
            "session_id": "test_session_13",
            "segments": [{
                "id": "test-13",
                "text": "YouTube search teleprompter",
                "speaker": "SPEAKER_0",
                "speaker_id": 0,
                "is_user": True,
                "person_id": None,
                "start": 0.0,
                "end": 3.0,
                "translations": [],
                "speech_profile_processed": True
            }]
        }
    },
    {
        "name": "YouTube search escalator",
        "expected_action": "search_escalator",
        "payload": {
            "session_id": "test_session_14",
            "segments": [{
                "id": "test-14",
                "text": "YouTube search escalator",
                "speaker": "SPEAKER_0",
                "speaker_id": 0,
                "is_user": True,
                "person_id": None,
                "start": 0.0,
                "end": 3.0,
                "translations": [],
                "speech_profile_processed": True
            }]
        }
    },
    {
        "name": "YouTube 2nd",
        "expected_action": "play_result_2",
        "payload": {
            "session_id": "test_session_15",
            "segments": [{
                "id": "test-15",
                "text": "YouTube 2nd",
                "speaker": "SPEAKER_0",
                "speaker_id": 0,
                "is_user": True,
                "person_id": None,
                "start": 0.0,
                "end": 2.0,
                "translations": [],
                "speech_profile_processed": True
            }]
        }
    },
    {
        "name": "Unsupported command (should be rejected)",
        "expected_action": None,
        "payload": {
            "session_id": "test_session_10",
            "segments": [{
                "id": "test-10",
                "text": "turn up the volume",
                "speaker": "SPEAKER_0",
                "speaker_id": 0,
                "is_user": True,
                "person_id": None,
                "start": 0.0,
                "end": 2.0,
                "translations": [],
                "speech_profile_processed": True
            }]
        }
    },
    {
        "name": "Non-user speech (should be ignored)",
        "expected_action": None,
        "payload": {
            "session_id": "test_session_11",
            "segments": [{
                "id": "test-11",
                "text": "YouTube play",
                "speaker": "SPEAKER_0",
                "speaker_id": 0,
                "is_user": False,  # Not user speech
                "person_id": None,
                "start": 0.0,
                "end": 2.0,
                "translations": [],
                "speech_profile_processed": True
            }]
        }
    },
    {
        "name": "Wrong speaker ID (should be ignored)",
        "expected_action": None,
        "payload": {
            "session_id": "test_session_16",
            "segments": [{
                "id": "test-16",
                "text": "YouTube play",
                "speaker": "SPEAKER_1",
                "speaker_id": 1,  # Not speaker 0
                "is_user": True,
                "person_id": None,
                "start": 0.0,
                "end": 2.0,
                "translations": [],
                "speech_profile_processed": True
            }]
        }
    }
]

def test_webhook_endpoint():
    """Test the webhook endpoint with YouTube prefixed commands"""
    # Use localhost for testing (change to ngrok URL when deploying)
    base_url = "http://localhost:3001"  # Local development
    # base_url = "https://fa62ba8388ee.ngrok-free.app"  # Update this with your current ngrok URL
    test_user_id = "test_user_123"

    print("🧪 Testing Omi YouTube Webhook Endpoint")
    print("=" * 50)
    print(f"🌐 Using webhook URL: {base_url}")
    print(f"👤 Test user ID: {test_user_id}")
    print()

    # Test health check first
    try:
        response = requests.get(f"{base_url}/health")
        if response.status_code == 200:
            print("✅ Server is running and healthy")
        else:
            print("❌ Server health check failed")
            print(f"Status: {response.status_code}")
            return
    except Exception as e:
        print(f"❌ Cannot connect to server: {e}")
        print("💡 Make sure Flask server is running: python3 app.py")
        print("💡 For production, run ngrok: ngrok http 3001")
        return

    # Test each YouTube command
    passed_tests = 0
    total_tests = len(YOUTUBE_TEST_COMMANDS)
    time.sleep(5)
    for i, test_case in enumerate(YOUTUBE_TEST_COMMANDS, 1):
        print(f"\n🧪 Test {i}/{total_tests}: {test_case['name']}")
        print("-" * 40)

        try:
            # Send webhook request with uid query parameter
            params = {'uid': test_user_id}
            response = requests.post(
                f"{base_url}/webhook",
                params=params,
                json=test_case['payload'],
                headers={'Content-Type': 'application/json'},
                timeout=10
            )

            print(f"Status Code: {response.status_code}")

            if response.status_code == 200:
                result = response.json()
                print(f"Response: {json.dumps(result, indent=2)}")

                expected_action = test_case.get('expected_action')
                actual_action = result.get('action')

                if expected_action is None:
                    # Test case expects rejection
                    if not result.get('success'):
                        print("✅ Command correctly rejected")
                        passed_tests += 1
                    else:
                        print(f"❌ Expected rejection but got action: {actual_action}")
                elif result.get('success') and actual_action == expected_action:
                    print(f"✅ Command processed successfully - Action: {actual_action}")

                    # Check if command was queued
                    time.sleep(0.5)  # Small delay
                    queue_response = requests.get(f"{base_url}/commands", timeout=5)
                    if queue_response.status_code == 200:
                        queue_data = queue_response.json()
                        commands = queue_data.get('commands', [])
                        if commands:
                            latest_cmd = commands[-1]
                            queued_action = latest_cmd.get('action')
                            if queued_action == expected_action:
                                print(f"📋 Command correctly queued: {queued_action}")
                                
                                # For search commands, simulate what the Chrome extension does
                                if queued_action.startswith('search_'):
                                    search_term = queued_action.replace('search_', '').replace('_', ' ')
                                    print(f"🔍 Simulating search execution for: {search_term}")
                                    
                                    # Use the test video ID that has transcripts
                                    test_video_id = "RLoxCqc3Tro"  # Known working video
                                    search_url = f"{base_url}/search/{test_video_id}/{search_term}"
                                    
                                    search_response = requests.get(search_url, timeout=10)
                                    if search_response.status_code == 200:
                                        search_data = search_response.json()
                                        if search_data.get('success') and search_data.get('results'):
                                            num_results = len(search_data['results'])
                                            print(f"🔍 Search executed successfully: {num_results} results found")
                                            passed_tests += 1
                                        else:
                                            print(f"❌ Search executed but no results found")
                                    else:
                                        print(f"❌ Search execution failed: {search_response.status_code}")
                                else:
                                    passed_tests += 1
                            else:
                                print(f"❌ Wrong action queued: {queued_action} (expected: {expected_action})")
                        else:
                            print("❌ No commands in queue")
                    else:
                        print("❌ Could not check command queue")
                else:
                    print(f"❌ Expected action '{expected_action}' but got '{actual_action}'")
                    if not result.get('success'):
                        error = result.get('error', 'Unknown error')
                        print(f"Error: {error}")
            else:
                print(f"❌ HTTP Error: {response.status_code}")
                print(f"Response: {response.text}")

        except Exception as e:
            print(f"❌ Request failed: {e}")

        # Delay between tests so you can see extension pick up commands
        print(f"⏳ Waiting 5 seconds before next test (watch Chrome extension logs)...")
        time.sleep(5)

    print("\n" + "=" * 50)
    print(f"🧪 Testing completed: {passed_tests}/{total_tests} tests passed")

    if passed_tests == total_tests:
        print("🎉 All tests passed! Your Omi YouTube webhook is working perfectly.")
        print("\n🎬 Now test the Chrome extension:")
        print("   1. Open YouTube in Chrome with a video playing")
        print("   2. Run: python3 test_webhook.py")
        print("   3. Watch YouTube video respond to commands!")
        print("   4. Check extension logs in chrome://extensions → Details → Inspect")
        print("   5. Look for visual feedback overlays on YouTube")
    else:
        print(f"⚠️ {total_tests - passed_tests} tests failed. Check the output above.")
        print("\n🔧 Troubleshooting:")
        print("   • Make sure server is running: python3 app.py")
        print("   • Check extension is loaded in chrome://extensions")
        print("   • Verify YouTube tab is active")

    print("\n📋 Supported YouTube Commands:")
    print("   • YouTube play → play")
    print("   • YouTube pause → pause")
    print("   • YouTube stop → pause")
    print("   • YouTube faster → faster")
    print("   • YouTube slower → slower")
    print("   • YouTube forward → skip_30")
    print("   • YouTube backward → back_30")
    print("   • YouTube mute → mute")
    print("   • YouTube unmute → unmute")
    print("   • YouTube go to 30 seconds → jump_to_30")
    print("   • YouTube jump to 2 minutes → jump_to_120")
    print("   • YouTube seek 1 hour → jump_to_3600")

    print("\n🔍 To see extension logs:")
    print("   1. Go to chrome://extensions")
    print("   2. Click 'Details' on Omi YouTube Controller")
    print("   3. Click 'Inspect views: background page'")
    print("   4. Watch console as commands are picked up")
    print("   5. Look for 'Executed YouTube command' messages")

    print("\n🎯 Test Commands Summary:")
    print("   • Basic: play, pause, mute, faster, slower")
    print("   • Navigation: skip_30, back_30")
    print("   • Timestamps: jump_to_30, jump_to_120, jump_to_3600")
    print("   • Visual feedback appears as overlays on YouTube")

if __name__ == "__main__":
    test_webhook_endpoint()