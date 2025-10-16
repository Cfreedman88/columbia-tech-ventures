#!/usr/bin/env python3
"""
API Discovery Script for Columbia Tech Ventures
Uses Playwright to intercept network requests and discover the API endpoint
"""

import asyncio
import json
from playwright.async_api import async_playwright

async def discover_api():
    """Discover the API endpoint by intercepting network requests"""
    api_calls = []

    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        page = await browser.new_page()

        # Intercept all network requests
        async def handle_request(route, request):
            api_calls.append({
                'url': request.url,
                'method': request.method,
                'headers': dict(request.headers),
                'post_data': request.post_data
            })
            await route.continue_()

        # Intercept all responses to capture response data
        async def handle_response(response):
            if 'api' in response.url or 'search' in response.url or 'techtransfer' in response.url:
                try:
                    content_type = response.headers.get('content-type', '')
                    if 'json' in content_type:
                        data = await response.json()
                        print(f"\n{'='*80}")
                        print(f"Found JSON API endpoint!")
                        print(f"URL: {response.url}")
                        print(f"Status: {response.status}")
                        print(f"Method: {response.request.method}")
                        print(f"\nResponse structure:")
                        print(json.dumps(data, indent=2)[:1000])  # First 1000 chars
                        print(f"{'='*80}\n")

                        # Save full response for analysis
                        with open('api_response_sample.json', 'w') as f:
                            json.dump({
                                'url': response.url,
                                'status': response.status,
                                'method': response.request.method,
                                'data': data
                            }, f, indent=2)
                except Exception as e:
                    print(f"Error parsing response: {e}")

        page.on('response', handle_response)
        await page.route('**/*', handle_request)

        print("Loading Columbia Tech Ventures search page...")
        await page.goto('https://inventions.techventures.columbia.edu/search', wait_until='networkidle')

        # Wait a bit more to ensure all requests are captured
        await asyncio.sleep(3)

        # Try to trigger a search to see more API calls
        print("\nAttempting to trigger search...")
        try:
            # Wait for search to be ready and trigger it
            await page.wait_for_selector('input[type="search"], input[placeholder*="search" i]', timeout=5000)
            await page.fill('input[type="search"], input[placeholder*="search" i]', 'technology')
            await asyncio.sleep(2)
        except Exception as e:
            print(f"Could not trigger search: {e}")

        await browser.close()

    # Save all captured API calls
    print(f"\nCaptured {len(api_calls)} network requests")
    with open('api_calls.json', 'w') as f:
        json.dump(api_calls, f, indent=2)

    # Filter and display potential API endpoints
    potential_apis = [
        call for call in api_calls
        if any(keyword in call['url'].lower() for keyword in ['api', 'search', 'techtransfer', 'query', 'graphql'])
    ]

    print(f"\nFound {len(potential_apis)} potential API endpoints:")
    for call in potential_apis:
        print(f"  {call['method']} {call['url']}")

    return potential_apis

if __name__ == '__main__':
    print("Columbia Tech Ventures API Discovery")
    print("="*80)
    asyncio.run(discover_api())
    print("\nAPI discovery complete!")
    print("Check 'api_calls.json' and 'api_response_sample.json' for details")
