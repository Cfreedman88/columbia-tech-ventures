#!/usr/bin/env python3
"""
Download raw HTML for all technology pages and store in database
This allows us to parse the data later without re-scraping
"""

import asyncio
import sqlite3
from playwright.async_api import async_playwright
import logging

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


class HTMLDownloader:
    def __init__(self, db_path="columbia_ventures.db"):
        self.db_path = db_path
        self._setup_database()

    def _setup_database(self):
        """Add raw_html column to technologies table if it doesn't exist"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()

        # Check if raw_html column exists
        cursor.execute("PRAGMA table_info(technologies)")
        columns = [col[1] for col in cursor.fetchall()]

        if 'raw_html' not in columns:
            logger.info("Adding raw_html column to technologies table...")
            cursor.execute('ALTER TABLE technologies ADD COLUMN raw_html TEXT')
            conn.commit()

        conn.close()

    async def download_html(self, page, tech_id, slug):
        """Download raw HTML for a single technology"""
        url = f"https://inventions.techventures.columbia.edu/technologies/{slug}"

        try:
            await page.goto(url, wait_until='networkidle', timeout=60000)
            html = await page.content()
            return html
        except Exception as e:
            logger.error(f"Error downloading {tech_id}: {e}")
            return None

    def save_html(self, tech_id, html):
        """Save HTML to database"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()

        cursor.execute(
            'UPDATE technologies SET raw_html = ? WHERE id = ?',
            (html, tech_id)
        )

        conn.commit()
        conn.close()

    async def download_all(self, limit=None, max_concurrent=8, resume=True):
        """Download HTML for all technologies"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()

        # Get technologies to download
        if resume:
            # Skip already downloaded
            query = 'SELECT id, slug FROM technologies WHERE slug IS NOT NULL AND raw_html IS NULL'
        else:
            query = 'SELECT id, slug FROM technologies WHERE slug IS NOT NULL'

        if limit:
            query += f' LIMIT {limit}'

        cursor.execute(query)
        technologies = cursor.fetchall()
        conn.close()

        total = len(technologies)
        if total == 0:
            logger.info("No technologies to download (all done or none available)")
            return

        logger.info(f"Downloading HTML for {total} technologies...")
        logger.info(f"Mode: Headless, Concurrency: {max_concurrent}")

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

        logger.info("HTML download complete!")
        self.print_stats()

    async def process_technology(self, page, context, tech_id, slug, num, total):
        """Download HTML for a single technology"""
        try:
            html = await self.download_html(page, tech_id, slug)

            if html:
                self.save_html(tech_id, html)
                html_size = len(html) / 1024  # KB
                logger.info(f"✓ {num}/{total} {tech_id}: {html_size:.1f} KB")
            else:
                logger.warning(f"✗ {num}/{total} {tech_id}: Failed to download")

        except Exception as e:
            logger.error(f"✗ {num}/{total} {tech_id}: {e}")
        finally:
            await context.close()

        await asyncio.sleep(0.2)  # Small delay

    def print_stats(self):
        """Print download statistics"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()

        cursor.execute('SELECT COUNT(*) FROM technologies WHERE raw_html IS NOT NULL')
        downloaded = cursor.fetchone()[0]

        cursor.execute('SELECT COUNT(*) FROM technologies WHERE slug IS NOT NULL')
        total = cursor.fetchone()[0]

        cursor.execute('SELECT SUM(length(raw_html)) FROM technologies WHERE raw_html IS NOT NULL')
        total_size = cursor.fetchone()[0] or 0
        total_size_mb = total_size / (1024 * 1024)

        conn.close()

        logger.info("="*80)
        logger.info("HTML DOWNLOAD STATISTICS")
        logger.info("="*80)
        logger.info(f"Technologies with HTML: {downloaded}/{total}")
        logger.info(f"Total HTML size: {total_size_mb:.2f} MB")
        logger.info("="*80)


if __name__ == '__main__':
    import sys

    downloader = HTMLDownloader()

    if len(sys.argv) > 1 and sys.argv[1] == '--test':
        logger.info("TEST MODE: First 10 technologies")
        asyncio.run(downloader.download_all(limit=10))
    elif len(sys.argv) > 1 and sys.argv[1] == '--resume':
        logger.info("RESUME MODE: Downloading remaining technologies")
        asyncio.run(downloader.download_all(resume=True))
    else:
        logger.info("HTML DOWNLOAD: All technologies")
        logger.info("Mode: Headless (fast, no browser windows)")
        logger.info("Concurrency: 8 pages at a time")
        logger.info("Estimated time: 3-5 minutes for all 1,175 technologies")
        logger.info("")
        asyncio.run(downloader.download_all())
