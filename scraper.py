#!/usr/bin/env python3
"""
Columbia Tech Ventures Scraper
Efficiently downloads all technology records from the API and stores them in a SQLite database.
"""

import requests
import sqlite3
import json
import time
from typing import Dict, List, Any
from concurrent.futures import ThreadPoolExecutor, as_completed
import logging

# Setup logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

class ColumbiaVenturesScraper:
    def __init__(self, db_path="columbia_ventures.db", max_workers=5):
        self.db_path = db_path
        self.max_workers = max_workers
        self.base_url = "https://inventions.techventures.columbia.edu/api/v1/search"
        self.headers = {
            "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36",
            "Accept": "application/json",
            "Referer": "https://inventions.techventures.columbia.edu/search"
        }
        self.session = requests.Session()
        self.session.headers.update(self.headers)
        self.init_database()

    def init_database(self):
        """Initialize the SQLite database with proper schema"""
        logger.info(f"Initializing database: {self.db_path}")

        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()

        # Main technologies table
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS technologies (
                id TEXT PRIMARY KEY,
                slug TEXT,
                title TEXT,
                description TEXT,
                meta_description TEXT,
                file_number TEXT,
                first_seen_date TEXT,
                last_modified_date TEXT,
                date_released TEXT,
                marketing_active TEXT,
                manager TEXT,
                raw_json TEXT
            )
        ''')

        # Inventors table (many-to-many relationship)
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS inventors (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT UNIQUE
            )
        ''')

        cursor.execute('''
            CREATE TABLE IF NOT EXISTS technology_inventors (
                technology_id TEXT,
                inventor_id INTEGER,
                FOREIGN KEY (technology_id) REFERENCES technologies(id),
                FOREIGN KEY (inventor_id) REFERENCES inventors(id),
                PRIMARY KEY (technology_id, inventor_id)
            )
        ''')

        # Tags table
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS tags (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT UNIQUE
            )
        ''')

        cursor.execute('''
            CREATE TABLE IF NOT EXISTS technology_tags (
                technology_id TEXT,
                tag_id INTEGER,
                FOREIGN KEY (technology_id) REFERENCES technologies(id),
                FOREIGN KEY (tag_id) REFERENCES tags(id),
                PRIMARY KEY (technology_id, tag_id)
            )
        ''')

        # Departments table
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS departments (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT UNIQUE
            )
        ''')

        cursor.execute('''
            CREATE TABLE IF NOT EXISTS technology_departments (
                technology_id TEXT,
                department_id INTEGER,
                FOREIGN KEY (technology_id) REFERENCES technologies(id),
                FOREIGN KEY (department_id) REFERENCES departments(id),
                PRIMARY KEY (technology_id, department_id)
            )
        ''')

        # Divisions table
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS divisions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT UNIQUE
            )
        ''')

        cursor.execute('''
            CREATE TABLE IF NOT EXISTS technology_divisions (
                technology_id TEXT,
                division_id INTEGER,
                FOREIGN KEY (technology_id) REFERENCES technologies(id),
                FOREIGN KEY (division_id) REFERENCES divisions(id),
                PRIMARY KEY (technology_id, division_id)
            )
        ''')

        # Create indexes for better query performance
        cursor.execute('CREATE INDEX IF NOT EXISTS idx_tech_title ON technologies(title)')
        cursor.execute('CREATE INDEX IF NOT EXISTS idx_tech_date ON technologies(date_released)')
        cursor.execute('CREATE INDEX IF NOT EXISTS idx_inventor_name ON inventors(name)')
        cursor.execute('CREATE INDEX IF NOT EXISTS idx_tag_name ON tags(name)')

        conn.commit()
        conn.close()
        logger.info("Database initialized successfully")

    def fetch_page(self, page: int, results_per_page: int = 100) -> Dict[str, Any]:
        """Fetch a single page of results from the API"""
        params = {
            "qs": "",
            "fs": "",
            "p": page,
            "sortby": "_relevance",
            "sortdir": "desc",
            "dataset": "techtransfer",
            "timezone": "America/New_York",
            "results_per_page": results_per_page
        }

        try:
            response = self.session.get(self.base_url, params=params, timeout=30)
            response.raise_for_status()
            return response.json()
        except Exception as e:
            logger.error(f"Error fetching page {page}: {e}")
            return None

    def get_or_create_id(self, conn: sqlite3.Connection, table: str, name: str) -> int:
        """Get or create an ID for a given table and name"""
        cursor = conn.cursor()
        cursor.execute(f'SELECT id FROM {table} WHERE name = ?', (name,))
        result = cursor.fetchone()

        if result:
            return result[0]
        else:
            cursor.execute(f'INSERT INTO {table} (name) VALUES (?)', (name,))
            conn.commit()
            return cursor.lastrowid

    def save_technology(self, conn: sqlite3.Connection, tech_data: Dict[str, Any]):
        """Save a single technology record to the database"""
        cursor = conn.cursor()
        source = tech_data.get('source', {})

        # Insert or update main technology record
        cursor.execute('''
            INSERT OR REPLACE INTO technologies
            (id, slug, title, description, meta_description, file_number,
             first_seen_date, last_modified_date, date_released, marketing_active,
             manager, raw_json)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        ''', (
            source.get('id'),
            tech_data.get('slug'),
            source.get('title'),
            source.get('description_ingested'),
            source.get('meta_description'),
            source.get('file_number'),
            source.get('first_seen_date'),
            source.get('last_modified_date'),
            source.get('date_released'),
            source.get('marketing_active'),
            source.get('manager'),
            json.dumps(tech_data)
        ))

        tech_id = source.get('id')

        # Save inventors
        for inventor_name in source.get('inventors', []):
            inventor_id = self.get_or_create_id(conn, 'inventors', inventor_name)
            cursor.execute('''
                INSERT OR IGNORE INTO technology_inventors (technology_id, inventor_id)
                VALUES (?, ?)
            ''', (tech_id, inventor_id))

        # Save tags
        for tag_name in source.get('tags', []):
            tag_id = self.get_or_create_id(conn, 'tags', tag_name)
            cursor.execute('''
                INSERT OR IGNORE INTO technology_tags (technology_id, tag_id)
                VALUES (?, ?)
            ''', (tech_id, tag_id))

        # Save departments
        for dept_name in source.get('depts', []):
            dept_id = self.get_or_create_id(conn, 'departments', dept_name)
            cursor.execute('''
                INSERT OR IGNORE INTO technology_departments (technology_id, department_id)
                VALUES (?, ?)
            ''', (tech_id, dept_id))

        # Save divisions
        for div_name in source.get('divs', []):
            div_id = self.get_or_create_id(conn, 'divisions', div_name)
            cursor.execute('''
                INSERT OR IGNORE INTO technology_divisions (technology_id, division_id)
                VALUES (?, ?)
            ''', (tech_id, div_id))

        conn.commit()

    def scrape_all(self, results_per_page: int = 100):
        """Scrape all technologies from the API"""
        logger.info("Starting scrape...")

        # First, get total count
        initial_response = self.fetch_page(1, results_per_page)
        if not initial_response:
            logger.error("Failed to fetch initial page")
            return

        total_results = initial_response['total_results']['value']
        total_pages = (total_results + results_per_page - 1) // results_per_page

        logger.info(f"Total results: {total_results}")
        logger.info(f"Total pages: {total_pages} (@ {results_per_page} per page)")
        logger.info(f"Using {self.max_workers} parallel workers")

        # Save first page results
        conn = sqlite3.connect(self.db_path)
        for tech in initial_response['results']:
            self.save_technology(conn, tech)
        conn.close()
        logger.info(f"✓ Saved page 1/{total_pages}")

        # Fetch remaining pages in parallel
        with ThreadPoolExecutor(max_workers=self.max_workers) as executor:
            future_to_page = {
                executor.submit(self.fetch_page, page, results_per_page): page
                for page in range(2, total_pages + 1)
            }

            for future in as_completed(future_to_page):
                page = future_to_page[future]
                try:
                    response = future.result()
                    if response and 'results' in response:
                        conn = sqlite3.connect(self.db_path)
                        for tech in response['results']:
                            self.save_technology(conn, tech)
                        conn.close()
                        logger.info(f"✓ Saved page {page}/{total_pages}")
                    else:
                        logger.warning(f"✗ Failed to fetch page {page}")
                except Exception as e:
                    logger.error(f"✗ Error processing page {page}: {e}")

        logger.info("Scraping complete!")
        self.print_stats()

    def print_stats(self):
        """Print database statistics"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()

        cursor.execute('SELECT COUNT(*) FROM technologies')
        tech_count = cursor.fetchone()[0]

        cursor.execute('SELECT COUNT(*) FROM inventors')
        inventor_count = cursor.fetchone()[0]

        cursor.execute('SELECT COUNT(*) FROM tags')
        tag_count = cursor.fetchone()[0]

        cursor.execute('SELECT COUNT(*) FROM departments')
        dept_count = cursor.fetchone()[0]

        cursor.execute('SELECT COUNT(*) FROM divisions')
        div_count = cursor.fetchone()[0]

        conn.close()

        logger.info("="*80)
        logger.info("DATABASE STATISTICS")
        logger.info("="*80)
        logger.info(f"Technologies: {tech_count}")
        logger.info(f"Inventors: {inventor_count}")
        logger.info(f"Tags: {tag_count}")
        logger.info(f"Departments: {dept_count}")
        logger.info(f"Divisions: {div_count}")
        logger.info("="*80)

    def export_to_json(self, output_file="technologies.json"):
        """Export all technologies to a JSON file for AI/embeddings"""
        logger.info(f"Exporting to {output_file}...")

        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()

        cursor.execute('SELECT raw_json FROM technologies')
        technologies = [json.loads(row[0]) for row in cursor.fetchall()]

        with open(output_file, 'w') as f:
            json.dump(technologies, f, indent=2)

        conn.close()
        logger.info(f"✓ Exported {len(technologies)} technologies to {output_file}")


if __name__ == '__main__':
    scraper = ColumbiaVenturesScraper(max_workers=10)
    scraper.scrape_all(results_per_page=100)
    scraper.export_to_json()
