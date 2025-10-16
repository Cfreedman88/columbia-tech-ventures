#!/usr/bin/env python3
"""
Quick test of scraper_complete on a single technology
"""

import asyncio
from scraper_complete import CompleteScraper

async def test_single():
    scraper = CompleteScraper()

    from playwright.async_api import async_playwright

    async with async_playwright() as p:
        # Try both headless modes
        for headless_mode in [False, True]:
            print(f"\n{'='*80}")
            print(f"Testing with headless={headless_mode}")
            print(f"{'='*80}\n")

            browser = await p.chromium.launch(headless=headless_mode)
            context = await browser.new_context()
            page = await context.new_page()

            details = await scraper.fetch_technology_page(
                page,
                'CU24073',
                'self-assembling-dna--CU24073'
            )

            if details:
                print(f"\n✅ Results:")
                print(f"   Unmet Need: {len(details.get('unmet_need', '') or '')} chars")
                print(f"   Benefits: {len(details.get('benefits', '') or '')} chars")
                print(f"   Applications: {len(details.get('applications', '') or '')} chars")
                print(f"   Publications: {len(details.get('publications', []))} found")
                print(f"   Patents: {len(details.get('patents', []))} found")
                print(f"   Related Technologies: {len(details.get('related_technologies', []))} found")

                if details.get('related_technologies'):
                    print(f"\n   Related Technologies:")
                    for rel in details['related_technologies']:
                        print(f"      • {rel['related_tech_id']}: {rel['related_tech_title']}")
            else:
                print("❌ Failed to fetch details")

            await browser.close()

if __name__ == '__main__':
    asyncio.run(test_single())
