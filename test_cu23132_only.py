#!/usr/bin/env python3
"""Test scraper on CU23132 specifically"""
import asyncio
import sqlite3
from scraper_complete import CompleteScraper
from playwright.async_api import async_playwright

async def test():
    scraper = CompleteScraper()

    # Clear existing data for CU23132
    conn = sqlite3.connect(scraper.db_path)
    cursor = conn.cursor()
    cursor.execute('DELETE FROM related_technologies WHERE technology_id = ?', ('CU23132',))
    conn.commit()
    conn.close()

    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=False)
        context = await browser.new_context()
        page = await context.new_page()

        print("\n" + "="*80)
        print("Testing CU23132 with improved scraper")
        print("="*80 + "\n")

        details = await scraper.fetch_technology_page(page, 'CU23132', 'two-photon--CU23132')

        if details:
            print(f"\n✅ Scraper Results:")
            print(f"   Related Technologies: {len(details.get('related_technologies', []))}")

            if details.get('related_technologies'):
                print(f"\n   Details:")
                for rel in details['related_technologies']:
                    tech_id = rel.get('related_tech_id') or 'NO_ID'
                    print(f"      • {tech_id}: {rel['related_tech_title']}")

                # Save to database
                conn = sqlite3.connect(scraper.db_path)
                scraper.save_technology_details(conn, details)
                conn.close()
                print(f"\n   ✅ Saved to database")
        else:
            print("❌ Failed")

        await browser.close()

if __name__ == '__main__':
    asyncio.run(test())
