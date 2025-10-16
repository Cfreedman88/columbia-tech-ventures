#!/usr/bin/env python3
"""
Complete test script - fetches RSC response to get AI recommendations
"""

import asyncio
import requests
from bs4 import BeautifulSoup
import re
import json

def test_technology_complete(tech_id='CU24073', slug='self-assembling-dna--CU24073'):
    """Test scraping including RSC response for AI recommendations"""

    print(f"\n{'='*80}")
    print(f"COMPLETE TEST FOR {tech_id}")
    print(f"{'='*80}\n")

    url = f"https://inventions.techventures.columbia.edu/technologies/{slug}"
    print(f"🌐 Fetching: {url}\n")

    # Fetch the regular page
    headers = {
        "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15",
        "Accept": "text/html"
    }

    response = requests.get(url, headers=headers, timeout=30)
    soup = BeautifulSoup(response.text, 'html.parser')

    results = {
        'tech_id': tech_id,
        'basic_data': {},
        'ai_recommendations': []
    }

    print("📋 Parsing page sections...")

    # (Same parsing logic as before for basic sections)
    for header in soup.find_all(['h2', 'h3']):
        header_text = header.get_text().strip()

        # Just capture that we found the sections
        if 'unmet need' in header_text.lower():
            results['basic_data']['has_unmet_need'] = True
        elif 'advantage' in header_text.lower():
            results['basic_data']['has_benefits'] = True
        elif 'application' in header_text.lower():
            results['basic_data']['has_applications'] = True

    # Now fetch the RSC response to get AI recommendations
    print(f"\n🤖 Fetching RSC response for AI recommendations...")

    # Try different RSC hash values (they change)
    rsc_url = f"{url}?_rsc=gxdmb"  # Common hash, might need to vary

    rsc_headers = {
        "User-Agent": "Mozilla/5.0",
        "Accept": "*/*",
        "RSC": "1"
    }

    try:
        rsc_response = requests.get(rsc_url, headers=rsc_headers, timeout=30)
        rsc_content = rsc_response.text

        print(f"   Status: {rsc_response.status_code}")
        print(f"   Content-Type: {rsc_response.headers.get('Content-Type')}")
        print(f"   Content length: {len(rsc_content)} bytes")

        # Save the RSC content for inspection
        with open(f'rsc_full_{tech_id}.txt', 'w') as f:
            f.write(rsc_content)
        print(f"   💾 Saved full RSC to: rsc_full_{tech_id}.txt")

        # Check what keywords exist
        print(f"   Contains 'Discover': {'Discover' in rsc_content}")
        print(f"   Contains 'ChatTranscript': {'ChatTranscript' in rsc_content}")
        print(f"   Contains 'related': {'related' in rsc_content}")
        print(f"   Contains 'technologies': {'technologies' in rsc_content}")

        # Check if ChatTranscriptBox is in the response
        if 'ChatTranscriptBox' in rsc_content:
            print("   ✅ Found ChatTranscriptBox in RSC response!")

            # Parse the RSC HTML
            rsc_soup = BeautifulSoup(rsc_content, 'html.parser')

            # Find the ChatTranscriptBox div
            chat_box = rsc_soup.find('div', class_=lambda x: x and 'ChatTranscriptBox' in x and 'assistantTranscriptBox' in x)

            if chat_box:
                print("   ✅ Parsed ChatTranscriptBox successfully!")

                # Extract related technologies
                for link in chat_box.find_all('a', href=lambda x: x and '/technologies/' in x):
                    href = link['href']
                    title = link.get_text().strip()

                    # Extract tech ID
                    match = re.search(r'/technologies/([^/]+)$', href)
                    if match:
                        slug_part = match.group(1)
                        tech_id_match = re.search(r'(CU\d{5})', slug_part)
                        related_tech_id = tech_id_match.group(1) if tech_id_match else None

                        # Get description from parent <li>
                        li_parent = link.find_parent('li')
                        description = ""
                        if li_parent:
                            description = li_parent.get_text().strip()

                        results['ai_recommendations'].append({
                            'tech_id': related_tech_id,
                            'title': title,
                            'description': description[:300]
                        })

                print(f"\n   📎 Found {len(results['ai_recommendations'])} AI recommendations:")
                for rec in results['ai_recommendations']:
                    print(f"      • {rec['tech_id']}: {rec['title']}")
            else:
                print("   ❌ Could not parse ChatTranscriptBox")

            # Save a sample of the RSC HTML for debugging
            with open(f'rsc_sample_{tech_id}.html', 'w') as f:
                f.write(rsc_content[:5000])  # First 5000 chars
            print(f"\n   💾 Saved RSC sample to: rsc_sample_{tech_id}.html")

        elif 'Discover More' in rsc_content:
            print("   ⚠️  Found 'Discover More' text but not ChatTranscriptBox class")
        else:
            print("   ❌ No AI recommendations found in RSC response")

    except Exception as e:
        print(f"   ❌ Error fetching RSC: {e}")

    # Summary
    print(f"\n{'='*80}")
    print("📊 FINAL RESULTS:")
    print("-" * 80)
    print(f"AI Recommendations Found: {len(results['ai_recommendations'])}")

    if results['ai_recommendations']:
        print("\nRelated Technologies:")
        for i, rec in enumerate(results['ai_recommendations'], 1):
            print(f"\n{i}. {rec['title']}")
            print(f"   ID: {rec['tech_id']}")
            print(f"   Description: {rec['description'][:150]}...")

    # Save results
    with open(f'complete_test_{tech_id}.json', 'w') as f:
        json.dump(results, f, indent=2)

    print(f"\n💾 Full results saved to: complete_test_{tech_id}.json")
    print(f"{'='*80}\n")

    return results

if __name__ == '__main__':
    test_technology_complete()
