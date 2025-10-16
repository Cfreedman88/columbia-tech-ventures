#!/usr/bin/env python3
"""
Phase 1: Basic Data Scraper (Headless, Fast)
Captures all basic information WITHOUT AI recommendations:
- Unmet Need
- Technology Description
- Benefits
- Applications
- Lead Inventor
- Patents
- Publications
- Stage of Development
"""

import asyncio
import sqlite3
import re
from typing import Dict, Any, Optional
from playwright.async_api import async_playwright, Page
import logging

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


class BasicScraper:
    def __init__(self, db_path="columbia_ventures.db"):
        self.db_path = db_path

    async def fetch_basic_data(self, page: Page, tech_id: str, slug: str) -> Optional[Dict[str, Any]]:
        """Fetch basic technology data (no AI recommendations)"""
        url = f"https://inventions.techventures.columbia.edu/technologies/{slug}"

        try:
            # Navigate to page
            await page.goto(url, wait_until='networkidle', timeout=60000)

            # Get the full HTML content
            content = await page.content()

            # Initialize results
            details = {
                'technology_id': tech_id,
                'patents': [],
                'publications': [],
                'unmet_need': None,
                'stage_of_development': None,
                'benefits': None,
                'applications': None,
                'lead_inventor': None,
                'contact_email': None,
                'detailed_description': None
            }

            # Extract sections by looking for h2/h3 headers and their content
            sections = await page.evaluate('''() => {
                const result = {};
                const headers = document.querySelectorAll('h2, h3');

                headers.forEach(header => {
                    const headerText = header.textContent.trim();
                    let content = '';
                    let nextElem = header.nextElementSibling;

                    // Collect content until next header
                    while (nextElem && !['H2', 'H3'].includes(nextElem.tagName)) {
                        if (nextElem.tagName === 'UL') {
                            const items = Array.from(nextElem.querySelectorAll('li')).map(li => li.textContent.trim());
                            content += items.join('|||');
                        } else if (nextElem.tagName === 'P') {
                            content += nextElem.textContent.trim() + '\\n';
                        }
                        nextElem = nextElem.nextElementSibling;
                    }

                    if (content) {
                        result[headerText.toLowerCase()] = content;
                    }
                });

                return result;
            }''')

            # Parse sections
            for key, value in sections.items():
                # Patents
                if 'patent' in key:
                    patent_numbers = re.findall(r'[A-Z]{2}\d{8,}', value)
                    for pnum in patent_numbers:
                        status = 'Patent Pending' if 'pending' in value.lower() else 'Granted' if 'granted' in value.lower() else 'Unknown'
                        details['patents'].append({
                            'patent_number': pnum,
                            'status': status
                        })

                # Publications
                elif 'publication' in key:
                    if '|||' in value:
                        for pub in value.split('|||'):
                            if pub.strip():
                                details['publications'].append({
                                    'title': pub.strip()[:500],
                                    'journal': None,
                                    'publication_date': None,
                                    'url': None
                                })
                    else:
                        details['publications'].append({
                            'title': value.strip()[:500],
                            'journal': None,
                            'publication_date': None,
                            'url': None
                        })

                # Unmet Need
                elif 'unmet need' in key:
                    details['unmet_need'] = value.strip()

                # Advantages/Benefits
                elif 'advantage' in key or 'benefit' in key:
                    if '|||' in value:
                        details['benefits'] = value.replace('|||', '; ')
                    else:
                        details['benefits'] = value.strip()

                # Applications
                elif 'application' in key:
                    if '|||' in value:
                        details['applications'] = value.replace('|||', '; ')
                    else:
                        details['applications'] = value.strip()

                # Stage of Development
                elif 'stage' in key or 'validation' in key:
                    details['stage_of_development'] = value.strip()

                # Lead Inventor
                elif 'lead inventor' in key:
                    details['lead_inventor'] = value.strip()

            # Extract contact email
            full_text = await page.evaluate('() => document.body.textContent')
            email_match = re.search(r'[\w\.-]+@[\w\.-]+\.\w+', full_text)
            if email_match:
                details['contact_email'] = email_match.group(0)

            return details

        except Exception as e:
            logger.error(f"Error fetching {tech_id}: {e}")
            return None

    def save_basic_data(self, conn: sqlite3.Connection, details: Dict[str, Any]):
        """Save basic data to database"""
        cursor = conn.cursor()
        tech_id = details['technology_id']

        # Save main details
        cursor.execute('''
            INSERT OR REPLACE INTO technology_details
            (technology_id, unmet_need, stage_of_development, benefits, applications,
             lead_inventor, contact_email, detailed_description, last_scraped)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, datetime('now'))
        ''', (
            tech_id,
            details.get('unmet_need'),
            details.get('stage_of_development'),
            details.get('benefits'),
            details.get('applications'),
            details.get('lead_inventor'),
            details.get('contact_email'),
            details.get('detailed_description')
        ))

        # Save patents
        cursor.execute('DELETE FROM patents WHERE technology_id = ?', (tech_id,))
        for patent in details.get('patents', []):
            cursor.execute('''
                INSERT INTO patents (technology_id, patent_number, status)
                VALUES (?, ?, ?)
            ''', (tech_id, patent['patent_number'], patent['status']))

        # Save publications
        cursor.execute('DELETE FROM publications WHERE technology_id = ?', (tech_id,))
        for pub in details.get('publications', []):
            cursor.execute('''
                INSERT INTO publications (technology_id, title, journal, publication_date, url)
                VALUES (?, ?, ?, ?, ?)
            ''', (tech_id, pub['title'], pub.get('journal'), pub.get('publication_date'), pub.get('url')))

        conn.commit()

    async def scrape_all(self, limit: Optional[int] = None, max_concurrent: int = 8):
        """Scrape basic data for all technologies"""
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
        logger.info(f"Scraping basic data for {total} technologies (headless mode)...")

        async with async_playwright() as p:
            browser = await p.chromium.launch(headless=True)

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

        logger.info("Basic data scraping complete!")
        self.print_stats()

    async def process_technology(self, page: Page, context, tech_id: str, slug: str, num: int, total: int):
        """Process a single technology"""
        try:
            details = await self.fetch_basic_data(page, tech_id, slug)

            if details:
                conn = sqlite3.connect(self.db_path)
                self.save_basic_data(conn, details)
                conn.close()

                extra_info = []
                if details.get('patents'):
                    extra_info.append(f"{len(details['patents'])} patents")
                if details.get('publications'):
                    extra_info.append(f"{len(details['publications'])} pubs")

                info_str = ", ".join(extra_info) if extra_info else "basic info"
                logger.info(f"✓ {num}/{total} {tech_id}: {info_str}")
            else:
                logger.warning(f"✗ {num}/{total} {tech_id}: Failed")

        except Exception as e:
            logger.error(f"✗ {num}/{total} {tech_id}: {e}")
        finally:
            await context.close()

        await asyncio.sleep(0.3)  # Small delay

    def print_stats(self):
        """Print statistics"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()

        cursor.execute('SELECT COUNT(*) FROM technology_details')
        total = cursor.fetchone()[0]

        cursor.execute('SELECT COUNT(*) FROM patents')
        patents = cursor.fetchone()[0]

        cursor.execute('SELECT COUNT(*) FROM publications')
        pubs = cursor.fetchone()[0]

        cursor.execute('SELECT COUNT(*) FROM technology_details WHERE unmet_need IS NOT NULL')
        unmet = cursor.fetchone()[0]

        cursor.execute('SELECT COUNT(*) FROM technology_details WHERE benefits IS NOT NULL')
        benefits = cursor.fetchone()[0]

        conn.close()

        logger.info("="*80)
        logger.info("BASIC DATA STATISTICS")
        logger.info("="*80)
        logger.info(f"Technologies scraped: {total}")
        logger.info(f"Patents: {patents}")
        logger.info(f"Publications: {pubs}")
        logger.info(f"Unmet needs: {unmet}")
        logger.info(f"Benefits: {benefits}")
        logger.info("="*80)


if __name__ == '__main__':
    import sys

    scraper = BasicScraper()

    if len(sys.argv) > 1 and sys.argv[1] == '--test':
        logger.info("TEST MODE: First 50 technologies")
        asyncio.run(scraper.scrape_all(limit=50))
    else:
        logger.info("PHASE 1: Basic Data Scraping")
        logger.info("Mode: Headless (fast, no browser windows)")
        logger.info("Concurrency: 8 pages at a time")
        logger.info("Estimated time: 10-15 minutes for all 1,175 technologies")
        logger.info("")
        asyncio.run(scraper.scrape_all())
