#!/usr/bin/env python3
"""
Enhanced Columbia Tech Ventures Scraper
Fetches additional details from individual technology pages including:
- Patent information (status, numbers)
- Publications (title, journal, date)
- Stage of development
- Benefits and applications
"""

import requests
from bs4 import BeautifulSoup
import sqlite3
import json
import time
from typing import Dict, Any, Optional
from concurrent.futures import ThreadPoolExecutor, as_completed
import logging
import re

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


class DetailedScraper:
    def __init__(self, db_path="columbia_ventures.db"):
        self.db_path = db_path
        self.session = requests.Session()
        self.session.headers.update({
            "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36",
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8"
        })
        self.init_detail_tables()

    def init_detail_tables(self):
        """Add tables for detailed information"""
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

        # Additional details table
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS technology_details (
                technology_id TEXT PRIMARY KEY,
                stage_of_development TEXT,
                benefits TEXT,
                applications TEXT,
                contact_email TEXT,
                detailed_description TEXT,
                last_scraped TEXT,
                FOREIGN KEY (technology_id) REFERENCES technologies(id)
            )
        ''')

        cursor.execute('CREATE INDEX IF NOT EXISTS idx_patent_tech ON patents(technology_id)')
        cursor.execute('CREATE INDEX IF NOT EXISTS idx_pub_tech ON publications(technology_id)')

        conn.commit()
        conn.close()
        logger.info("Detail tables initialized")

    def fetch_technology_page(self, tech_id: str, slug: str) -> Optional[Dict[str, Any]]:
        """Fetch and parse individual technology page"""
        url = f"https://inventions.techventures.columbia.edu/technologies/{slug}"

        try:
            response = self.session.get(url, timeout=30)
            response.raise_for_status()

            soup = BeautifulSoup(response.text, 'html.parser')
            details = {
                'technology_id': tech_id,
                'patents': [],
                'publications': [],
                'stage_of_development': None,
                'benefits': None,
                'applications': None,
                'contact_email': None,
                'detailed_description': None
            }

            # Extract patent information by finding h2 headers
            for header in soup.find_all('h2'):
                header_text = header.get_text().strip()

                # Patent Information
                if 'patent' in header_text.lower():
                    next_elem = header.find_next_sibling()
                    if next_elem:
                        content = next_elem.get_text()
                        # Extract patent numbers (US20230382919 format)
                        patent_numbers = re.findall(r'[A-Z]{2}\d{8,}', content)
                        for pnum in patent_numbers:
                            status = 'Patent Pending' if 'pending' in content.lower() else 'Granted' if 'granted' in content.lower() else 'Unknown'
                            details['patents'].append({
                                'patent_number': pnum,
                                'status': status
                            })

                # Related Publications
                elif 'publication' in header_text.lower():
                    # Find ul/li list after header
                    next_ul = header.find_next_sibling('ul')
                    if next_ul:
                        for li in next_ul.find_all('li'):
                            pub_text = li.get_text().strip()
                            pub_link = li.find('a')

                            # Try to parse publication details
                            # Format: "Title, Journal, Date"
                            parts = [p.strip() for p in pub_text.split(',')]
                            details['publications'].append({
                                'title': parts[0] if parts else pub_text[:200],
                                'journal': parts[1] if len(parts) > 1 else None,
                                'publication_date': parts[2] if len(parts) > 2 else None,
                                'url': pub_link['href'] if pub_link and pub_link.has_attr('href') else None
                            })

                # Advantages/Benefits
                elif 'advantage' in header_text.lower() or 'benefit' in header_text.lower():
                    next_ul = header.find_next_sibling('ul')
                    if next_ul:
                        benefits_list = [li.get_text().strip() for li in next_ul.find_all('li')]
                        details['benefits'] = '; '.join(benefits_list)
                    else:
                        next_p = header.find_next_sibling('p')
                        if next_p:
                            details['benefits'] = next_p.get_text().strip()

                # Applications
                elif 'application' in header_text.lower():
                    next_ul = header.find_next_sibling('ul')
                    if next_ul:
                        apps_list = [li.get_text().strip() for li in next_ul.find_all('li')]
                        details['applications'] = '; '.join(apps_list)
                    else:
                        next_p = header.find_next_sibling('p')
                        if next_p:
                            details['applications'] = next_p.get_text().strip()

                # Stage of Development
                elif 'stage' in header_text.lower() or ('development' in header_text.lower() and 'stage' not in header_text.lower()):
                    next_elem = header.find_next_sibling()
                    if next_elem:
                        details['stage_of_development'] = next_elem.get_text().strip()

            # Extract contact email
            email_match = re.search(r'[\w\.-]+@[\w\.-]+\.\w+', soup.get_text())
            if email_match:
                details['contact_email'] = email_match.group(0)

            # Get detailed description from Overview section or first substantial paragraph
            overview_header = soup.find('h2', string=re.compile(r'overview', re.I))
            if overview_header:
                next_p = overview_header.find_next_sibling('p')
                if next_p:
                    details['detailed_description'] = next_p.get_text().strip()
            else:
                # Fallback: first substantial paragraph
                for p in soup.find_all('p'):
                    text = p.get_text().strip()
                    if len(text) > 100 and not any(x in text.lower() for x in ['cookie', 'javascript', 'search']):
                        details['detailed_description'] = text
                        break

            return details

        except Exception as e:
            logger.error(f"Error fetching {tech_id}: {e}")
            return None

    def save_technology_details(self, conn: sqlite3.Connection, details: Dict[str, Any]):
        """Save detailed information to database"""
        cursor = conn.cursor()
        tech_id = details['technology_id']

        # Save main details
        cursor.execute('''
            INSERT OR REPLACE INTO technology_details
            (technology_id, stage_of_development, benefits, applications,
             contact_email, detailed_description, last_scraped)
            VALUES (?, ?, ?, ?, ?, ?, datetime('now'))
        ''', (
            tech_id,
            details.get('stage_of_development'),
            details.get('benefits'),
            details.get('applications'),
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
                INSERT INTO publications (technology_id, title, journal, publication_date)
                VALUES (?, ?, ?, ?)
            ''', (tech_id, pub['title'], pub['journal'], pub.get('publication_date')))

        conn.commit()

    def scrape_all_details(self, max_workers: int = 5, limit: Optional[int] = None):
        """Scrape detailed information for all technologies"""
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

        with ThreadPoolExecutor(max_workers=max_workers) as executor:
            future_to_tech = {
                executor.submit(self.fetch_technology_page, tech_id, slug): (tech_id, slug)
                for tech_id, slug in technologies
            }

            completed = 0
            for future in as_completed(future_to_tech):
                tech_id, slug = future_to_tech[future]
                completed += 1

                try:
                    details = future.result()
                    if details:
                        conn = sqlite3.connect(self.db_path)
                        self.save_technology_details(conn, details)
                        conn.close()

                        # Log interesting findings
                        if details.get('patents'):
                            logger.info(f"✓ {completed}/{total} {tech_id}: Found {len(details['patents'])} patents")
                        else:
                            logger.info(f"✓ {completed}/{total} {tech_id}")
                    else:
                        logger.warning(f"✗ {completed}/{total} {tech_id}: Failed")

                except Exception as e:
                    logger.error(f"✗ {completed}/{total} {tech_id}: {e}")

                # Rate limiting
                time.sleep(0.1)

        logger.info("Detail scraping complete!")
        self.print_detail_stats()

    def print_detail_stats(self):
        """Print statistics about detailed data"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()

        cursor.execute('SELECT COUNT(*) FROM technology_details')
        detail_count = cursor.fetchone()[0]

        cursor.execute('SELECT COUNT(*) FROM patents')
        patent_count = cursor.fetchone()[0]

        cursor.execute('SELECT COUNT(*) FROM publications')
        pub_count = cursor.fetchone()[0]

        cursor.execute('SELECT COUNT(*) FROM technology_details WHERE stage_of_development IS NOT NULL')
        stage_count = cursor.fetchone()[0]

        cursor.execute('SELECT COUNT(*) FROM technology_details WHERE contact_email IS NOT NULL')
        email_count = cursor.fetchone()[0]

        conn.close()

        logger.info("="*80)
        logger.info("DETAILED DATA STATISTICS")
        logger.info("="*80)
        logger.info(f"Technologies with details: {detail_count}")
        logger.info(f"Patent records: {patent_count}")
        logger.info(f"Publication records: {pub_count}")
        logger.info(f"Stage of development info: {stage_count}")
        logger.info(f"Contact emails: {email_count}")
        logger.info("="*80)


if __name__ == '__main__':
    import sys

    scraper = DetailedScraper()

    # Test with first 10 technologies
    if len(sys.argv) > 1 and sys.argv[1] == '--test':
        logger.info("TEST MODE: Scraping first 10 technologies")
        scraper.scrape_all_details(max_workers=3, limit=10)
    else:
        logger.info("Scraping details for ALL technologies (this will take a while...)")
        logger.info("Run with --test flag to test with first 10")

        response = input("Continue with full scrape? (yes/no): ")
        if response.lower() == 'yes':
            scraper.scrape_all_details(max_workers=5)
        else:
            logger.info("Cancelled. Run with --test flag to try a small sample.")
