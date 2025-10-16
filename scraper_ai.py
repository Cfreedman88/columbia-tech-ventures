#!/usr/bin/env python3
"""
Phase 2: AI Recommendations Scraper
Captures ONLY AI recommendations (requires visible browser)
"""

import asyncio
import sqlite3
import re
from typing import Dict, Any, Optional, List
from playwright.async_api import async_playwright, Page
from bs4 import BeautifulSoup
import logging

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


class AIScraper:
    def __init__(self, db_path="columbia_ventures.db"):
        self.db_path = db_path

    async def fetch_ai_recommendations(self, page: Page, tech_id: str, slug: str) -> Optional[List[Dict[str, Any]]]:
        """Fetch AI recommendations for a single technology"""
        url = f"https://inventions.techventures.columbia.edu/technologies/{slug}"

        try:
            # Navigate to page
            await page.goto(url, wait_until='networkidle', timeout=60000)

            # Wait for ChatTranscriptBox to appear
            try:
                await page.wait_for_selector('div[class*="ChatTranscriptBox"]', timeout=20000)
                await asyncio.sleep(1)  # Buffer for content to render
            except:
                logger.warning(f"  {tech_id}: ChatTranscriptBox timeout after 20s")
                return []

            # Get HTML and parse with BeautifulSoup
            content = await page.content()
            soup = BeautifulSoup(content, 'html.parser')

            # Find ChatTranscriptBox
            chat_box = soup.find('div', class_=lambda x: x and 'ChatTranscriptBox' in x and 'assistantTranscriptBox' in x)

            if not chat_box:
                logger.debug(f"  {tech_id}: No ChatTranscriptBox found")
                return []

            related_technologies = []

            # Extract all links to related technologies
            for link in chat_box.find_all('a', href=lambda x: x and '/technologies/' in x):
                href = link['href']
                title = link.get_text().strip()

                # Extract tech ID from href
                match = re.search(r'/technologies/([^/]+)$', href)
                if match:
                    slug_part = match.group(1)
                    tech_id_match = re.search(r'(CU\d{5})', slug_part)
                    related_tech_id = tech_id_match.group(1) if tech_id_match else None

                    # Skip self-references
                    if related_tech_id == tech_id:
                        continue

                    # Get parent <li> for description
                    li_parent = link.find_parent('li')
                    description = ""
                    relationship_type = None

                    if li_parent:
                        full_text = li_parent.get_text().strip()

                        # Extract relationship type (text between — and :)
                        rel_match = re.search(r'—\s*([^:]+):', full_text)
                        if rel_match:
                            relationship_type = rel_match.group(1).strip()

                        description = full_text

                    related_technologies.append({
                        'related_tech_id': related_tech_id,
                        'related_tech_title': title,
                        'relationship_type': relationship_type,
                        'relationship_description': description[:1000] if description else None
                    })

            # Deduplicate
            seen_ids = set()
            seen_titles = set()
            unique_related = []

            for rel in related_technologies:
                tech_id_key = rel['related_tech_id']
                title_key = rel['related_tech_title']

                if tech_id_key:
                    if tech_id_key not in seen_ids:
                        seen_ids.add(tech_id_key)
                        unique_related.append(rel)
                elif title_key not in seen_titles:
                    seen_titles.add(title_key)
                    unique_related.append(rel)

            return unique_related

        except Exception as e:
            logger.error(f"Error fetching AI recs for {tech_id}: {e}")
            return []

    def save_ai_recommendations(self, tech_id: str, related_technologies: List[Dict[str, Any]]):
        """Save AI recommendations to database"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()

        # Clear existing AI recommendations for this technology
        cursor.execute('DELETE FROM related_technologies WHERE technology_id = ?', (tech_id,))

        # Insert new recommendations
        for rel in related_technologies:
            cursor.execute('''
                INSERT INTO related_technologies
                (technology_id, related_tech_id, related_tech_title, relationship_type, relationship_description)
                VALUES (?, ?, ?, ?, ?)
            ''', (tech_id, rel.get('related_tech_id'), rel['related_tech_title'],
                  rel.get('relationship_type'), rel.get('relationship_description')))

        conn.commit()
        conn.close()

    async def scrape_all(self, limit: Optional[int] = None, max_concurrent: int = 2):
        """Scrape AI recommendations for all technologies"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()

        # Get all technologies
        query = 'SELECT id, slug FROM technologies WHERE slug IS NOT NULL'
        if limit:
            query += f' LIMIT {limit}'

        cursor.execute(query)
        technologies = cursor.fetchall()
        conn.close()

        total = len(technologies)
        logger.info(f"Scraping AI recommendations for {total} technologies...")
        logger.info("Note: Browser windows will be visible (required for AI recs)")

        async with async_playwright() as p:
            browser = await p.chromium.launch(headless=False)

            completed = 0
            for i in range(0, len(technologies), max_concurrent):
                batch = technologies[i:i+max_concurrent]

                tasks = []
                for tech_id, slug in batch:
                    context = await browser.new_context()
                    page = await context.new_page()
                    tasks.append(self.process_technology(page, context, tech_id, slug, completed + len(tasks) + 1, total))

                results = await asyncio.gather(*tasks, return_exceptions=True)

                for result in results:
                    if isinstance(result, Exception):
                        logger.error(f"Error in batch: {result}")

                completed += len(batch)

            await browser.close()

        logger.info("AI recommendations scraping complete!")
        self.print_stats()

    async def process_technology(self, page: Page, context, tech_id: str, slug: str, num: int, total: int):
        """Process a single technology"""
        try:
            related = await self.fetch_ai_recommendations(page, tech_id, slug)

            if related:
                self.save_ai_recommendations(tech_id, related)
                logger.info(f"✓ {num}/{total} {tech_id}: {len(related)} AI recommendations")
            else:
                logger.info(f"○ {num}/{total} {tech_id}: No AI recommendations found")

        except Exception as e:
            logger.error(f"✗ {num}/{total} {tech_id}: {e}")
        finally:
            await context.close()

        await asyncio.sleep(0.5)  # Small delay

    def print_stats(self):
        """Print statistics"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()

        cursor.execute('SELECT COUNT(DISTINCT technology_id) FROM related_technologies')
        techs_with_recs = cursor.fetchone()[0]

        cursor.execute('SELECT COUNT(*) FROM related_technologies')
        total_recs = cursor.fetchone()[0]

        conn.close()

        logger.info("="*80)
        logger.info("AI RECOMMENDATIONS STATISTICS")
        logger.info("="*80)
        logger.info(f"Technologies with AI recommendations: {techs_with_recs}")
        logger.info(f"Total AI recommendation links: {total_recs}")
        logger.info("="*80)


if __name__ == '__main__':
    import sys

    scraper = AIScraper()

    if len(sys.argv) > 1 and sys.argv[1] == '--test':
        logger.info("TEST MODE: First 50 technologies")
        asyncio.run(scraper.scrape_all(limit=50))
    else:
        logger.info("PHASE 2: AI Recommendations Scraping")
        logger.info("Mode: Visible browser (required for ChatTranscriptBox)")
        logger.info("Concurrency: 2 pages at a time")
        logger.info("Estimated time: 30-40 minutes for all 1,175 technologies")
        logger.info("")
        response = input("Continue? (yes/no): ")
        if response.lower() == 'yes':
            asyncio.run(scraper.scrape_all())
        else:
            logger.info("Cancelled")
