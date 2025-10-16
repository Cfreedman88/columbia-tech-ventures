#!/usr/bin/env python3
"""
Analyze the HTML structure of technology pages to understand what data is available
"""

import asyncio
import sqlite3
from playwright.async_api import async_playwright
from bs4 import BeautifulSoup
import json

async def analyze_page(url, tech_id):
    """Analyze a single page and extract all sections"""
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        page = await browser.new_page()

        await page.goto(url, wait_until='networkidle', timeout=60000)
        content = await page.content()

        await browser.close()

        soup = BeautifulSoup(content, 'html.parser')

        # Find all headers (h1, h2, h3, h4)
        headers = soup.find_all(['h1', 'h2', 'h3', 'h4'])

        print(f"\n{'='*80}")
        print(f"Technology: {tech_id}")
        print(f"URL: {url}")
        print(f"{'='*80}\n")

        print("Headers found on page:")
        print("-" * 80)
        for i, header in enumerate(headers, 1):
            text = header.get_text().strip()
            if text:
                print(f"{i:3}. {header.name.upper():4} | {text[:70]}")

        print(f"\nTotal headers: {len(headers)}")

        # Check for specific sections
        print("\n" + "="*80)
        print("Checking for specific sections:")
        print("="*80)

        sections_to_check = [
            'Unmet Need',
            'The Technology',
            'Advantages',
            'Benefits',
            'Applications',
            'Stage of Development',
            'Lead Inventor',
            'Patents',
            'Publications',
            'Discover More'
        ]

        for section in sections_to_check:
            found = any(section.lower() in h.get_text().lower() for h in headers)
            status = "✓ FOUND" if found else "✗ NOT FOUND"
            print(f"  {status:15} | {section}")

        # Extract paragraphs and list items following headers
        print("\n" + "="*80)
        print("Sample content after each header:")
        print("="*80)

        for header in headers[:5]:  # First 5 headers only
            header_text = header.get_text().strip()
            if header_text:
                print(f"\n[{header.name.upper()}] {header_text}")
                print("-" * 40)

                # Get next elements
                next_elem = header.next_sibling
                content_items = []
                count = 0

                while next_elem and count < 3:
                    if hasattr(next_elem, 'name'):
                        if next_elem.name in ['h1', 'h2', 'h3', 'h4']:
                            break
                        elif next_elem.name == 'p':
                            text = next_elem.get_text().strip()
                            if text:
                                content_items.append(f"  <p> {text[:100]}...")
                                count += 1
                        elif next_elem.name == 'ul':
                            items = next_elem.find_all('li')
                            for li in items[:2]:
                                text = li.get_text().strip()
                                if text:
                                    content_items.append(f"  <li> {text[:100]}...")
                                    count += 1
                    next_elem = next_elem.next_sibling

                if content_items:
                    print("\n".join(content_items))
                else:
                    print("  (no content found)")

async def main():
    # Test a few technologies
    conn = sqlite3.connect('columbia_ventures.db')
    cursor = conn.cursor()

    test_ids = ['CU24362', 'CU24073', 'CU23132', 'CU24199']

    cursor.execute(f"SELECT id, slug FROM technologies WHERE id IN ({','.join('?' * len(test_ids))})", test_ids)
    techs = cursor.fetchall()
    conn.close()

    for tech_id, slug in techs:
        url = f"https://inventions.techventures.columbia.edu/technologies/{slug}"
        await analyze_page(url, tech_id)
        await asyncio.sleep(1)  # Be nice to the server

if __name__ == '__main__':
    asyncio.run(main())
