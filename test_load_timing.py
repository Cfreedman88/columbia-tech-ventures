#!/usr/bin/env python3
"""Test how long ChatTranscriptBox takes to load for each technology"""
import asyncio
import time
from playwright.async_api import async_playwright

async def test_load_times():
    techs = [
        ('CU24362', 'safer-ibogaine--CU24362'),
        ('CU23132', 'two-photon--CU23132'),
        ('CU24301', 'adaptive-soft-robot--CU24301'),
        ('CU24073', 'self-assembling-dna--CU24073'),
        ('CU24199', 'software-tool-for--CU24199'),
    ]

    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=False)

        print("\n" + "="*80)
        print("ChatTranscriptBox Load Time Test")
        print("="*80 + "\n")

        for tech_id, slug in techs:
            context = await browser.new_context()
            page = await context.new_page()

            url = f"https://inventions.techventures.columbia.edu/technologies/{slug}"

            # Navigate
            await page.goto(url, wait_until='networkidle', timeout=60000)

            # Time how long it takes for ChatTranscriptBox to appear
            start = time.time()
            try:
                await page.wait_for_selector('div[class*="ChatTranscriptBox"]', timeout=20000)
                load_time = time.time() - start
                print(f"{tech_id}: ChatTranscriptBox loaded in {load_time:.2f} seconds ✅")
            except:
                load_time = time.time() - start
                print(f"{tech_id}: No ChatTranscriptBox after {load_time:.2f} seconds ❌")

            await context.close()

        await browser.close()

        print("\n" + "="*80)

if __name__ == '__main__':
    asyncio.run(test_load_times())
