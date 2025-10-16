#!/usr/bin/env python3
"""
Test script to verify complete data capture for a single technology
"""

import asyncio
import sqlite3
from playwright.async_api import async_playwright
from bs4 import BeautifulSoup
import re
import json

async def test_technology(tech_id='CU24073', slug='self-assembling-dna--CU24073'):
    """Test scraping a single technology page"""

    print(f"\n{'='*80}")
    print(f"TESTING DATA CAPTURE FOR {tech_id}")
    print(f"{'='*80}\n")

    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=False)
        page = await browser.new_page()

        # Navigate to the page
        url = f"https://inventions.techventures.columbia.edu/technologies/{slug}"
        print(f"Loading: {url}\n")
        await page.goto(url, wait_until='networkidle', timeout=60000)

        # Wait a bit for any dynamic content
        await asyncio.sleep(3)

        # Get the page content
        content = await page.content()
        soup = BeautifulSoup(content, 'html.parser')

        # Initialize results
        results = {
            'tech_id': tech_id,
            'unmet_need': None,
            'technology_description': None,
            'stage_of_development': None,
            'benefits': [],
            'applications': [],
            'lead_inventor': None,
            'patents': [],
            'publications': [],
            'ai_recommendations': []
        }

        # Extract all h2 and h3 headers and their content
        print("📋 SECTIONS FOUND:")
        print("-" * 80)

        for header in soup.find_all(['h2', 'h3']):
            header_text = header.get_text().strip()
            print(f"\n🏷️  {header_text}")

            # Get content after this header
            content_parts = []
            sibling = header.find_next_sibling()

            while sibling and sibling.name not in ['h2', 'h3']:
                if sibling.name == 'p':
                    text = sibling.get_text().strip()
                    if text:
                        content_parts.append(text)
                        print(f"   {text[:100]}...")
                elif sibling.name == 'ul':
                    items = [li.get_text().strip() for li in sibling.find_all('li')]
                    for item in items:
                        content_parts.append(item)
                        print(f"   • {item[:80]}...")

                sibling = sibling.find_next_sibling()

            full_content = '\n'.join(content_parts)

            # Map to fields
            header_lower = header_text.lower()

            if 'unmet need' in header_lower:
                results['unmet_need'] = full_content
            elif 'technology' in header_lower or 'the technology' in header_lower:
                results['technology_description'] = full_content
            elif 'advantage' in header_lower or 'benefit' in header_lower:
                results['benefits'] = content_parts
            elif 'application' in header_lower:
                results['applications'] = content_parts
            elif 'lead inventor' in header_lower:
                results['lead_inventor'] = full_content
            elif 'patent' in header_lower:
                # Extract patent numbers
                patent_nums = re.findall(r'[A-Z]{2}\d{8,}', full_content)
                for pnum in patent_nums:
                    status = 'Patent Pending' if 'pending' in full_content.lower() else 'Granted' if 'granted' in full_content.lower() else 'Unknown'
                    results['patents'].append({'number': pnum, 'status': status})
            elif 'publication' in header_lower:
                # Publications are in the content parts
                for part in content_parts:
                    if part:
                        results['publications'].append(part)

        # Look for validation/stage text
        body_text = soup.get_text()
        if 'validated' in body_text.lower():
            # Find the sentence containing "validated"
            for p in soup.find_all('p'):
                text = p.get_text()
                if 'validated' in text.lower():
                    results['stage_of_development'] = text.strip()
                    break

        # Extract AI Recommendations from ChatTranscriptBox
        print(f"\n{'='*80}")
        print("🤖 AI RECOMMENDATIONS:")
        print("-" * 80)

        chat_box = soup.find('div', class_=lambda x: x and 'ChatTranscriptBox' in x and 'assistantTranscriptBox' in x)
        if chat_box:
            print("✅ Found ChatTranscriptBox!")

            # Find all links to related technologies
            for link in chat_box.find_all('a', href=lambda x: x and '/technologies/' in x):
                href = link['href']
                title = link.get_text().strip()

                # Extract tech ID from href
                match = re.search(r'/technologies/([^/]+)$', href)
                if match:
                    slug_part = match.group(1)
                    # Try to extract CU##### from slug
                    tech_id_match = re.search(r'(CU\d{5})', slug_part)
                    related_tech_id = tech_id_match.group(1) if tech_id_match else None

                    # Get the parent <li> to find the description
                    li_parent = link.find_parent('li')
                    description = ""
                    if li_parent:
                        # Get all text from the li, not just the link
                        description = li_parent.get_text().strip()

                    results['ai_recommendations'].append({
                        'tech_id': related_tech_id,
                        'title': title,
                        'slug': slug_part,
                        'description': description[:500]  # First 500 chars
                    })

                    print(f"\n   📎 {title}")
                    if related_tech_id:
                        print(f"      ID: {related_tech_id}")
                    print(f"      Description: {description[:150]}...")
        else:
            print("❌ ChatTranscriptBox not found")

        await browser.close()

        # Print summary
        print(f"\n{'='*80}")
        print("📊 CAPTURE SUMMARY:")
        print("-" * 80)
        print(f"Unmet Need: {'✅' if results['unmet_need'] else '❌'} ({len(results['unmet_need'] or '')} chars)")
        print(f"Technology Description: {'✅' if results['technology_description'] else '❌'} ({len(results['technology_description'] or '')} chars)")
        print(f"Stage of Development: {'✅' if results['stage_of_development'] else '❌'}")
        print(f"Benefits: {'✅' if results['benefits'] else '❌'} ({len(results['benefits'])} items)")
        print(f"Applications: {'✅' if results['applications'] else '❌'} ({len(results['applications'])} items)")
        print(f"Lead Inventor: {'✅' if results['lead_inventor'] else '❌'}")
        print(f"Patents: {'✅' if results['patents'] else '❌'} ({len(results['patents'])} found)")
        print(f"Publications: {'✅' if results['publications'] else '❌'} ({len(results['publications'])} found)")
        print(f"AI Recommendations: {'✅' if results['ai_recommendations'] else '❌'} ({len(results['ai_recommendations'])} found)")

        # Save results to JSON for inspection
        with open(f'test_{tech_id}_results.json', 'w') as f:
            json.dump(results, f, indent=2)
        print(f"\n💾 Full results saved to: test_{tech_id}_results.json")
        print(f"{'='*80}\n")

        return results

if __name__ == '__main__':
    asyncio.run(test_technology())
