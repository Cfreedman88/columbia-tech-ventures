#!/usr/bin/env python3
"""
Parse stored HTML to extract detailed technology information
Reads from technologies.raw_html and populates technology_details, patents, publications
"""

import sqlite3
import re
from bs4 import BeautifulSoup
from typing import Dict, Any, List, Optional
import logging

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


class HTMLParser:
    def __init__(self, db_path="columbia_ventures.db"):
        self.db_path = db_path

    def parse_technology_html(self, tech_id: str, html: str) -> Dict[str, Any]:
        """Parse HTML for a single technology"""
        soup = BeautifulSoup(html, 'html.parser')

        details = {
            'technology_id': tech_id,
            'unmet_need': None,
            'detailed_description': None,
            'benefits': None,
            'applications': None,
            'stage_of_development': None,
            'lead_inventor': None,
            'contact_email': None,
            'patents': [],
            'publications': []
        }

        # Find all H2 headers
        headers = soup.find_all('h2')

        for header in headers:
            header_text = header.get_text().strip().lower()

            # Get content after header
            content_parts = []
            next_elem = header.find_next_sibling()

            while next_elem and next_elem.name not in ['h1', 'h2', 'h3']:
                if next_elem.name == 'p':
                    text = next_elem.get_text().strip()
                    if text:
                        content_parts.append(text)
                elif next_elem.name == 'ul':
                    items = next_elem.find_all('li')
                    for li in items:
                        text = li.get_text().strip()
                        if text:
                            content_parts.append(text)
                next_elem = next_elem.find_next_sibling()

            content = '\n'.join(content_parts) if content_parts else None

            # Match sections
            if 'unmet need' in header_text:
                details['unmet_need'] = content

            elif 'the technology' in header_text or 'technology:' in header_text:
                details['detailed_description'] = content

            elif 'advantage' in header_text or 'benefit' in header_text:
                # Store as semicolon-separated list
                if content_parts:
                    details['benefits'] = '; '.join(content_parts)

            elif 'application' in header_text:
                # Store as semicolon-separated list
                if content_parts:
                    details['applications'] = '; '.join(content_parts)

            elif 'stage' in header_text or 'validation' in header_text:
                details['stage_of_development'] = content

            elif 'lead inventor' in header_text:
                details['lead_inventor'] = content

            elif 'patent' in header_text:
                # Extract patent numbers
                if content:
                    patent_numbers = re.findall(r'[A-Z]{2}[\s\-]?\d{7,}', content)
                    for pnum in patent_numbers:
                        pnum_clean = pnum.replace(' ', '').replace('-', '')
                        status = 'Unknown'
                        if 'pending' in content.lower():
                            status = 'Pending'
                        elif 'granted' in content.lower():
                            status = 'Granted'
                        details['patents'].append({
                            'patent_number': pnum_clean,
                            'status': status
                        })

            elif 'publication' in header_text:
                # Each bullet or paragraph is a publication
                for pub_text in content_parts:
                    if pub_text:
                        details['publications'].append({
                            'title': pub_text[:500]  # Limit length
                        })

        # Extract contact email from entire page
        full_text = soup.get_text()
        email_match = re.search(r'[\w\.-]+@[\w\.-]+\.\w+', full_text)
        if email_match:
            details['contact_email'] = email_match.group(0)

        return details

    def save_parsed_data(self, details: Dict[str, Any]):
        """Save parsed data to database"""
        conn = sqlite3.connect(self.db_path)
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
            ''', (tech_id, pub['title'], None, None, None))

        conn.commit()
        conn.close()

    def parse_all(self, limit: Optional[int] = None, reparse: bool = False):
        """Parse all technologies with stored HTML"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()

        # Get technologies to parse
        if reparse:
            query = 'SELECT id, raw_html FROM technologies WHERE raw_html IS NOT NULL'
        else:
            query = '''
                SELECT t.id, t.raw_html
                FROM technologies t
                LEFT JOIN technology_details td ON t.id = td.technology_id
                WHERE t.raw_html IS NOT NULL
                AND (td.technology_id IS NULL OR td.last_scraped IS NULL)
            '''

        if limit:
            query += f' LIMIT {limit}'

        cursor.execute(query)
        technologies = cursor.fetchall()
        conn.close()

        total = len(technologies)
        if total == 0:
            logger.info("No technologies to parse (all done or no HTML available)")
            return

        logger.info(f"Parsing HTML for {total} technologies...")

        success_count = 0
        for i, (tech_id, html) in enumerate(technologies, 1):
            try:
                details = self.parse_technology_html(tech_id, html)
                self.save_parsed_data(details)

                # Log what was found
                found = []
                if details.get('unmet_need'):
                    found.append('unmet_need')
                if details.get('benefits'):
                    found.append('benefits')
                if details.get('applications'):
                    found.append('applications')
                if details.get('patents'):
                    found.append(f"{len(details['patents'])} patents")
                if details.get('publications'):
                    found.append(f"{len(details['publications'])} pubs")

                info = ', '.join(found) if found else 'basic info'
                logger.info(f"✓ {i}/{total} {tech_id}: {info}")
                success_count += 1

            except Exception as e:
                logger.error(f"✗ {i}/{total} {tech_id}: {e}")

        logger.info("="*80)
        logger.info(f"Parsing complete! Successfully parsed {success_count}/{total} technologies")
        self.print_stats()

    def print_stats(self):
        """Print parsing statistics"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()

        cursor.execute('SELECT COUNT(*) FROM technology_details WHERE unmet_need IS NOT NULL')
        unmet = cursor.fetchone()[0]

        cursor.execute('SELECT COUNT(*) FROM technology_details WHERE benefits IS NOT NULL')
        benefits = cursor.fetchone()[0]

        cursor.execute('SELECT COUNT(*) FROM technology_details WHERE applications IS NOT NULL')
        apps = cursor.fetchone()[0]

        cursor.execute('SELECT COUNT(*) FROM technology_details WHERE detailed_description IS NOT NULL')
        desc = cursor.fetchone()[0]

        cursor.execute('SELECT COUNT(*) FROM technology_details WHERE lead_inventor IS NOT NULL')
        inventors = cursor.fetchone()[0]

        cursor.execute('SELECT COUNT(*) FROM patents')
        patents = cursor.fetchone()[0]

        cursor.execute('SELECT COUNT(*) FROM publications')
        pubs = cursor.fetchone()[0]

        cursor.execute('SELECT COUNT(*) FROM technology_details WHERE contact_email IS NOT NULL')
        emails = cursor.fetchone()[0]

        conn.close()

        logger.info("="*80)
        logger.info("PARSING STATISTICS")
        logger.info("="*80)
        logger.info(f"Technologies with unmet_need: {unmet}")
        logger.info(f"Technologies with benefits: {benefits}")
        logger.info(f"Technologies with applications: {apps}")
        logger.info(f"Technologies with detailed_description: {desc}")
        logger.info(f"Technologies with lead_inventor: {inventors}")
        logger.info(f"Technologies with contact_email: {emails}")
        logger.info(f"Total patents: {patents}")
        logger.info(f"Total publications: {pubs}")
        logger.info("="*80)


if __name__ == '__main__':
    import sys

    parser = HTMLParser()

    if len(sys.argv) > 1 and sys.argv[1] == '--test':
        logger.info("TEST MODE: Parsing first 10 technologies")
        parser.parse_all(limit=10)
    elif len(sys.argv) > 1 and sys.argv[1] == '--reparse':
        logger.info("REPARSE MODE: Re-parsing all technologies")
        parser.parse_all(reparse=True)
    else:
        logger.info("PARSING MODE: Parse new technologies")
        parser.parse_all()
