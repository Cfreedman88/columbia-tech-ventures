#!/usr/bin/env python3
"""Test script to fetch data from Columbia Tech Ventures API"""

import requests
import json

# The API endpoint discovered
base_url = "https://inventions.techventures.columbia.edu/api/v1/chat/ai_overview"

# Try different endpoints to find the real data API
test_endpoints = [
    "/api/v1/chat/ai_overview",
    "/api/v1/search",
    "/api/v1/techtransfer",
    "/api/v1/inventions"
]

params = {
    "qs": "",  # query string
    "fs": "",  # filter string
    "p": 1,  # page number
    "sortby": "_relevance",
    "sortdir": "desc",
    "dataset": "techtransfer",
    "timezone": "America/New_York",
    "results_per_page": 100  # Try to get more results per page
}

headers = {
    "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36",
    "Accept": "application/json",
    "Referer": "https://inventions.techventures.columbia.edu/search"
}

print("Testing API endpoints...")
print("="*80)

for endpoint in test_endpoints:
    url = f"https://inventions.techventures.columbia.edu{endpoint}"
    print(f"\nTrying: {url}")

    try:
        # Try GET request
        response = requests.get(url, params=params, headers=headers, timeout=10)
        print(f"GET Status: {response.status_code}")

        if response.status_code == 200:
            print(f"Success! Content-Type: {response.headers.get('content-type')}")

            try:
                data = response.json()
                print(f"\nResponse structure:")
                print(json.dumps(data, indent=2)[:2000])  # First 2000 chars

                # Save full response
                with open(f'api_test_{endpoint.replace("/", "_")}.json', 'w') as f:
                    json.dump(data, f, indent=2)
                print(f"\n✓ Saved to api_test_{endpoint.replace('/', '_')}.json")

            except json.JSONDecodeError:
                print(f"Response is not JSON. First 500 chars:")
                print(response.text[:500])

    except Exception as e:
        print(f"Error: {e}")

print("\n" + "="*80)
print("API testing complete!")
