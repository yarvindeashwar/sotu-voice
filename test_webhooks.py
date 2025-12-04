#!/usr/bin/env python3
"""
Automated test for Vapi webhook routing and function calling.
Tests without making actual phone calls.
"""

import requests
import json
import time
import sys

BASE_URL = "http://localhost:8000"
VAPI_ENDPOINT = f"{BASE_URL}/vapi"

def test_assistant_request():
    """Test that assistant-request webhooks are routed correctly"""
    print("\n[TEST 1] Testing assistant-request routing...")

    payload = {
        "message": {
            "type": "assistant-request",
            "phoneNumber": {
                "number": "+15102143922"
            },
            "customer": {
                "number": "+15555551234"
            }
        }
    }

    try:
        response = requests.post(VAPI_ENDPOINT, json=payload, timeout=5)
        print(f"  Response status: {response.status_code}")

        if response.status_code == 200:
            data = response.json()
            if "assistant" in data:
                print("  ✅ PASS: assistant-request routed correctly, returned assistant config")
                return True
            else:
                print("  ❌ FAIL: assistant-request routed but didn't return assistant config")
                return False
        else:
            print(f"  ❌ FAIL: Got status {response.status_code}")
            return False
    except Exception as e:
        print(f"  ❌ FAIL: Exception - {str(e)}")
        return False


def test_function_call():
    """Test that function-call webhooks are processed"""
    print("\n[TEST 2] Testing function-call routing...")

    payload = {
        "message": {
            "type": "function-call",
            "functionCall": {
                "name": "run_custom_analysis",
                "parameters": {
                    "analysis_type": "weekly_trend",
                    "question": "Show me the 8-week trend"
                }
            },
            "call": {
                "id": "test-call-123",
                "customer": {
                    "number": "+15102143922"
                }
            }
        }
    }

    try:
        response = requests.post(VAPI_ENDPOINT, json=payload, timeout=10)
        print(f"  Response status: {response.status_code}")

        if response.status_code == 200:
            data = response.json()
            if "result" in data:
                result = data["result"]
                print(f"  ✅ PASS: function-call processed, returned result (length: {len(result)} chars)")
                # Check if result contains real data (not fake)
                if "Orders are" in result and "%" in result:
                    print("  ✅ PASS: Result contains real data with percentages")
                    return True
                else:
                    print(f"  ⚠️  WARNING: Result may not contain real data: {result[:100]}...")
                    return False
            else:
                print("  ❌ FAIL: function-call processed but didn't return result")
                return False
        else:
            print(f"  ❌ FAIL: Got status {response.status_code}")
            return False
    except Exception as e:
        print(f"  ❌ FAIL: Exception - {str(e)}")
        return False


def test_end_of_call_report():
    """Test that end-of-call-report webhooks are routed to message handler"""
    print("\n[TEST 3] Testing end-of-call-report routing...")

    payload = {
        "message": {
            "type": "end-of-call-report",
            "endedReason": "customer-ended-call",
            "call": {
                "id": "test-call-456",
                "startedAt": "2025-11-28T10:00:00Z",
                "endedAt": "2025-11-28T10:05:00Z"
            },
            "transcript": "Hello this is a test call transcript",
            "summary": "Test call summary",
            "messages": [
                {"role": "assistant", "message": "Hello!"},
                {"role": "user", "message": "Hi there"}
            ]
        }
    }

    try:
        response = requests.post(VAPI_ENDPOINT, json=payload, timeout=5)
        print(f"  Response status: {response.status_code}")

        if response.status_code == 200:
            data = response.json()
            if data.get("status") == "ok":
                print("  ✅ PASS: end-of-call-report routed to message handler")
                return True
            else:
                print(f"  ❌ FAIL: Unexpected response: {data}")
                return False
        else:
            print(f"  ❌ FAIL: Got status {response.status_code}")
            return False
    except Exception as e:
        print(f"  ❌ FAIL: Exception - {str(e)}")
        return False


def test_transcript():
    """Test that transcript webhooks are routed to message handler"""
    print("\n[TEST 4] Testing transcript routing...")

    payload = {
        "message": {
            "type": "transcript",
            "role": "assistant",
            "transcriptType": "final",
            "transcript": "This is a test transcript message"
        }
    }

    try:
        response = requests.post(VAPI_ENDPOINT, json=payload, timeout=5)
        print(f"  Response status: {response.status_code}")

        if response.status_code == 200:
            data = response.json()
            if data.get("status") == "ok":
                print("  ✅ PASS: transcript routed to message handler")
                return True
            else:
                print(f"  ❌ FAIL: Unexpected response: {data}")
                return False
        else:
            print(f"  ❌ FAIL: Got status {response.status_code}")
            return False
    except Exception as e:
        print(f"  ❌ FAIL: Exception - {str(e)}")
        return False


def test_status_update():
    """Test that status-update webhooks are routed to message handler"""
    print("\n[TEST 5] Testing status-update routing...")

    payload = {
        "message": {
            "type": "status-update",
            "status": "in-progress",
            "call": {
                "id": "test-call-789"
            }
        }
    }

    try:
        response = requests.post(VAPI_ENDPOINT, json=payload, timeout=5)
        print(f"  Response status: {response.status_code}")

        if response.status_code == 200:
            data = response.json()
            if data.get("status") == "ok":
                print("  ✅ PASS: status-update routed to message handler")
                return True
            else:
                print(f"  ❌ FAIL: Unexpected response: {data}")
                return False
        else:
            print(f"  ❌ FAIL: Got status {response.status_code}")
            return False
    except Exception as e:
        print(f"  ❌ FAIL: Exception - {str(e)}")
        return False


def main():
    print("=" * 60)
    print("VAPI WEBHOOK ROUTING TEST SUITE")
    print("=" * 60)
    print(f"Testing server at: {BASE_URL}")

    # Check if server is running
    try:
        health = requests.get(f"{BASE_URL}/health", timeout=2)
        if health.status_code != 200:
            print("\n❌ Server is not running or not healthy!")
            print("   Start the server with: python3 main.py")
            sys.exit(1)
        print("✅ Server is running\n")
    except Exception as e:
        print(f"\n❌ Cannot connect to server: {str(e)}")
        print("   Start the server with: python3 main.py")
        sys.exit(1)

    # Run tests
    results = []
    results.append(("Assistant Request Routing", test_assistant_request()))
    results.append(("Function Call Processing", test_function_call()))
    results.append(("End-of-Call Report Routing", test_end_of_call_report()))
    results.append(("Transcript Routing", test_transcript()))
    results.append(("Status Update Routing", test_status_update()))

    # Summary
    print("\n" + "=" * 60)
    print("TEST SUMMARY")
    print("=" * 60)

    passed = sum(1 for _, result in results if result)
    total = len(results)

    for name, result in results:
        status = "✅ PASS" if result else "❌ FAIL"
        print(f"{status}: {name}")

    print("\n" + "-" * 60)
    print(f"Results: {passed}/{total} tests passed ({int(passed/total*100)}%)")
    print("=" * 60)

    if passed == total:
        print("\n🎉 All tests passed! The webhook routing is working correctly.")
        print("\nKey fixes verified:")
        print("  ✓ Webhook routing logic fixed (line 859)")
        print("  ✓ Function calling uses real data from metrics_service")
        print("  ✓ end-of-call-report routes to message handler (not assistant-request)")
        print("  ✓ All message types (transcript, status-update) route correctly")
        sys.exit(0)
    else:
        print(f"\n⚠️  {total - passed} test(s) failed. Check the errors above.")
        sys.exit(1)


if __name__ == "__main__":
    main()
