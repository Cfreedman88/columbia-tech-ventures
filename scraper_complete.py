#!/usr/bin/env python3
"""
Complete Columbia Tech Ventures Scraper
Captures ALL information including dynamically loaded content:
- Patent information
- Publications
- Benefits & Applications
- Stage of development
- Related technologies (AI recommendations)
"""

import asyncio
import sqlite3
import json
import re
from typing import Dict, Any, Optional, List
from playwright.async_api import async_playwright, Page
from bs4 import BeautifulSoup
import logging
from concurrent.futures import ThreadPoolExecutor
import time

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


class CompleteScraper:
    def __init__(self, db_path="columbia_ventures.db"):
        self.db_path = db_path
        self.init_complete_tables()

    def init_complete_tables(self):
        """Initialize all tables including related technologies"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()

        # Patents table
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS patents (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                technology_id TEXT,
                patent_number TEXT,
                status TEXT,
                FOREIGN KEY (technology_id) REFERENCES technologies(id)
            )
        ''')

        # Publications table
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS publications (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                technology_id TEXT,
                title TEXT,
                journal TEXT,
                publication_date TEXT,
                url TEXT,
                FOREIGN KEY (technology_id) REFERENCES technologies(id)
            )
        ''')

        # Technology details table
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS technology_details (
                technology_id TEXT PRIMARY KEY,
                unmet_need TEXT,
                stage_of_development TEXT,
                benefits TEXT,
                applications TEXT,
                lead_inventor TEXT,
                contact_email TEXT,
                detailed_description TEXT,
                last_scraped TEXT,
                FOREIGN KEY (technology_id) REFERENCES technologies(id)
            )
        ''')

        # Related technologies table (AI recommendations)
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS related_technologies (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                technology_id TEXT,
                related_tech_id TEXT,
                related_tech_title TEXT,
                relationship_type TEXT,
                relationship_description TEXT,
                FOREIGN KEY (technology_id) REFERENCES technologies(id)
            )
        ''')

        # Create indexes
        cursor.execute('CREATE INDEX IF NOT EXISTS idx_patent_tech ON patents(technology_id)')
        cursor.execute('CREATE INDEX IF NOT EXISTS idx_pub_tech ON publications(technology_id)')
        cursor.execute('CREATE INDEX IF NOT EXISTS idx_related_tech ON related_technologies(technology_id)')

        conn.commit()
        conn.close()
        logger.info("Complete tables initialized")

    async def fetch_technology_page(self, page: Page, tech_id: str, slug: str, basic_only: bool = False) -> Optional[Dict[str, Any]]:
        """Fetch and parse individual technology page with dynamic content

        Args:
            page: Playwright page object
            tech_id: Technology ID
            slug: URL slug
            basic_only: If True, skip AI recommendations for speed
        """
        url = f"https://inventions.techventures.columbia.edu/technologies/{slug}"

        try:
            # Navigate to page
            await page.goto(url, wait_until='networkidle', timeout=60000)

            # Wait for AI recommendations (unless in basic_only mode)
            if not basic_only:
                try:
                    # Wait up to 12 seconds for the ChatTranscriptBox to appear
                    # Most load within 3-8 seconds; some take longer
                    await page.wait_for_selector('div[class*="ChatTranscriptBox"]', timeout=12000)
                    # Give a small buffer for content to fully render after box appears
                    await asyncio.sleep(1)
                except:
                    # No ChatTranscriptBox found - this technology likely doesn't have AI recommendations
                    # No need to wait further
                    pass

            # Get the full HTML content
            content = await page.content()

            # Parse with basic string operations and regex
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
                'detailed_description': None,
                'related_technologies': []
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

            # Parse Patent Information
            for key, value in sections.items():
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
                    # Split by ||| which we used as separator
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

            # Extract related technologies from ChatTranscriptBox (AI recommendations)
            # Skip in basic_only mode
            if not basic_only:
                try:
                    # Get the full HTML content
                    full_content = await page.content()

                    # Parse with BeautifulSoup to find ChatTranscriptBox
                    soup = BeautifulSoup(full_content, 'html.parser')

                    # Find ChatTranscriptBox div
                    chat_box = soup.find('div', class_=lambda x: x and 'ChatTranscriptBox' in x and 'assistantTranscriptBox' in x)

                    # Debug: check what classes we're finding
                    if not chat_box:
                        # Look for any div with ChatTranscriptBox in the class name
                        all_chat_divs = soup.find_all('div', class_=lambda x: x and 'ChatTranscript' in str(x))
                        if all_chat_divs:
                            logger.debug(f"  {tech_id}: Found {len(all_chat_divs)} ChatTranscript divs but none matched")

                    if chat_box:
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

                            # Skip self-references
                            if related_tech_id == tech_id:
                                continue

                            # Get the parent <li> to find the description
                            li_parent = link.find_parent('li')
                            description = ""
                            relationship_type = None

                            if li_parent:
                                # Get full text from li
                                full_text = li_parent.get_text().strip()

                                # Extract relationship type (text between — and :)
                                rel_match = re.search(r'—\s*([^:]+):', full_text)
                                if rel_match:
                                    relationship_type = rel_match.group(1).strip()

                                description = full_text

                            details['related_technologies'].append({
                                'related_tech_id': related_tech_id,
                                'related_tech_title': title,
                                'relationship_type': relationship_type,
                                'relationship_description': description[:1000] if description else None
                            })

                    # Remove duplicates - prioritize entries with tech_id
                    # Some technologies without IDs in slug, keep them but deduplicate by title
                    seen_ids = set()
                    seen_titles = set()
                    unique_related = []

                    for rel in details['related_technologies']:
                        tech_id_key = rel['related_tech_id']
                        title_key = rel['related_tech_title']

                        # If has tech ID, use that for deduplication
                        if tech_id_key:
                            if tech_id_key not in seen_ids:
                                seen_ids.add(tech_id_key)
                                unique_related.append(rel)
                        # Otherwise use title
                        elif title_key not in seen_titles:
                            seen_titles.add(title_key)
                            unique_related.append(rel)

                    details['related_technologies'] = unique_related

                    if unique_related:
                        logger.info(f"  {tech_id}: Found {len(unique_related)} related technologies")
                    else:
                        logger.debug(f"  {tech_id}: No ChatTranscriptBox found in HTML")

                except Exception as e:
                    logger.debug(f"  {tech_id}: Error extracting related techs: {e}")

            return details

        except Exception as e:
            logger.error(f"Error fetching {tech_id}: {e}")
            return None

    def save_technology_details(self, conn: sqlite3.Connection, details: Dict[str, Any]):
        """Save complete detailed information to database"""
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

        # Save related technologies
        cursor.execute('DELETE FROM related_technologies WHERE technology_id = ?', (tech_id,))
        for rel in details.get('related_technologies', []):
            cursor.execute('''
                INSERT INTO related_technologies
                (technology_id, related_tech_id, related_tech_title, relationship_type, relationship_description)
                VALUES (?, ?, ?, ?, ?)
            ''', (tech_id, rel.get('related_tech_id'), rel['related_tech_title'],
                  rel.get('relationship_type'), rel.get('relationship_description')))

        conn.commit()

    async def scrape_all_details(self, limit: Optional[int] = None, max_concurrent: int = 3, basic_only: bool = False):
        """Scrape detailed information for all technologies using Playwright

        Args:
            limit: Limit number of technologies to scrape
            max_concurrent: Number of concurrent browser contexts
            basic_only: If True, skip AI recommendations (faster, headless mode)
        """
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
        logger.info(f"Scraping details for {total} technologies...")
        if basic_only:
            logger.info("BASIC MODE: Skipping AI recommendations for speed")

        async with async_playwright() as p:
            # Use headless mode for basic-only scraping (faster)
            # Use visible browser for AI recommendations (required for ChatTranscriptBox)
            headless_mode = basic_only
            browser = await p.chromium.launch(headless=headless_mode)

            # Process in batches to limit concurrent pages
            completed = 0
            for i in range(0, len(technologies), max_concurrent):
                batch = technologies[i:i+max_concurrent]

                # Create contexts for this batch
                tasks = []
                for tech_id, slug in batch:
                    context = await browser.new_context()
                    page = await context.new_page()
                    tasks.append(self.process_technology(page, context, tech_id, slug, completed + len(tasks) + 1, total, basic_only))

                # Wait for batch to complete
                results = await asyncio.gather(*tasks, return_exceptions=True)

                for result in results:
                    if isinstance(result, Exception):
                        logger.error(f"Error in batch: {result}")

                completed += len(batch)

            await browser.close()

        logger.info("Detail scraping complete!")
        self.print_detail_stats()

    async def process_technology(self, page: Page, context, tech_id: str, slug: str, num: int, total: int, basic_only: bool = False):
        """Process a single technology"""
        try:
            details = await self.fetch_technology_page(page, tech_id, slug, basic_only)

            if details:
                conn = sqlite3.connect(self.db_path)
                self.save_technology_details(conn, details)
                conn.close()

                # Log interesting findings
                extra_info = []
                if details.get('patents'):
                    extra_info.append(f"{len(details['patents'])} patents")
                if details.get('related_technologies'):
                    extra_info.append(f"{len(details['related_technologies'])} related")

                info_str = ", ".join(extra_info) if extra_info else "basic info"
                logger.info(f"✓ {num}/{total} {tech_id}: {info_str}")
            else:
                logger.warning(f"✗ {num}/{total} {tech_id}: Failed")

        except Exception as e:
            logger.error(f"✗ {num}/{total} {tech_id}: {e}")
        finally:
            await context.close()

        # Small delay to be respectful
        await asyncio.sleep(0.5)

    def print_detail_stats(self):
        """Print statistics about detailed data"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()

        stats = {}
        cursor.execute('SELECT COUNT(*) FROM technology_details')
        stats['details'] = cursor.fetchone()[0]

        cursor.execute('SELECT COUNT(*) FROM patents')
        stats['patents'] = cursor.fetchone()[0]

        cursor.execute('SELECT COUNT(*) FROM publications')
        stats['publications'] = cursor.fetchone()[0]

        cursor.execute('SELECT COUNT(*) FROM related_technologies')
        stats['related'] = cursor.fetchone()[0]

        cursor.execute('SELECT COUNT(*) FROM technology_details WHERE unmet_need IS NOT NULL')
        stats['unmet_needs'] = cursor.fetchone()[0]

        cursor.execute('SELECT COUNT(*) FROM technology_details WHERE benefits IS NOT NULL')
        stats['benefits'] = cursor.fetchone()[0]

        cursor.execute('SELECT COUNT(*) FROM technology_details WHERE applications IS NOT NULL')
        stats['applications'] = cursor.fetchone()[0]

        conn.close()

        logger.info("="*80)
        logger.info("COMPLETE DATA STATISTICS")
        logger.info("="*80)
        logger.info(f"Technologies with details: {stats['details']}")
        logger.info(f"Patent records: {stats['patents']}")
        logger.info(f"Publication records: {stats['publications']}")
        logger.info(f"Related technology links: {stats['related']}")
        logger.info(f"Unmet needs captured: {stats['unmet_needs']}")
        logger.info(f"Benefits captured: {stats['benefits']}")
        logger.info(f"Applications captured: {stats['applications']}")
        logger.info("="*80)


if __name__ == '__main__':
    import sys

    scraper = CompleteScraper()

    if len(sys.argv) > 1 and sys.argv[1] == '--test':
        logger.info("TEST MODE: Scraping first 5 technologies")
        asyncio.run(scraper.scrape_all_details(limit=5, max_concurrent=1))
    elif len(sys.argv) > 1 and sys.argv[1] == '--test50':
        logger.info("TEST MODE: Scraping first 50 technologies")
        logger.info("Estimated time: ~4-5 minutes")
        asyncio.run(scraper.scrape_all_details(limit=50, max_concurrent=2))
    elif len(sys.argv) > 1 and sys.argv[1] == '--basic-only':
        logger.info("PHASE 1: Basic data scraping (no AI recommendations)")
        logger.info("This will scrape ALL 1,175 technologies for basic data")
        logger.info("Mode: Headless (no browser windows)")
        logger.info("Estimated time: 10-15 minutes")
        logger.info("Concurrency: 8 at a time")

        response = input("Continue? (yes/no): ")
        if response.lower() == 'yes':
            asyncio.run(scraper.scrape_all_details(max_concurrent=8, basic_only=True))
        else:
            logger.info("Cancelled.")
    else:
        logger.info("Full scrape mode (with AI recommendations)")
        logger.info("This will scrape ALL 1,175 technologies with dynamic content")
        logger.info("Estimated time: 45-60 minutes")
        logger.info("Note: Browser windows will be visible. Concurrency: 2 at a time.")

        response = input("Continue? (yes/no): ")
        if response.lower() == 'yes':
            asyncio.run(scraper.scrape_all_details(max_concurrent=2))
        else:
            logger.info("Cancelled. Use --test or --basic-only flags.")
