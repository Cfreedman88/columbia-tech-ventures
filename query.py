#!/usr/bin/env python3
"""
Query helper for Columbia Tech Ventures database
Provides easy-to-use functions to search and retrieve technology data
"""

import sqlite3
import json
from typing import List, Dict, Any
from dataclasses import dataclass
import csv


@dataclass
class Technology:
    """Technology data model"""
    id: str
    title: str
    description: str
    tags: List[str]
    inventors: List[str]
    departments: List[str]
    divisions: List[str]
    manager: str
    date_released: str
    file_number: str


class TechVenturesDB:
    def __init__(self, db_path="columbia_ventures.db"):
        self.db_path = db_path

    def _get_connection(self):
        return sqlite3.connect(self.db_path)

    def search_by_keyword(self, keyword: str) -> List[Technology]:
        """Search technologies by keyword in title or description"""
        conn = self._get_connection()
        cursor = conn.cursor()

        cursor.execute('''
            SELECT id, title, description, manager, date_released, file_number
            FROM technologies
            WHERE title LIKE ? OR description LIKE ?
            ORDER BY date_released DESC
        ''', (f'%{keyword}%', f'%{keyword}%'))

        results = []
        for row in cursor.fetchall():
            tech_id = row[0]
            tech = Technology(
                id=tech_id,
                title=row[1],
                description=row[2],
                manager=row[3],
                date_released=row[4],
                file_number=row[5],
                tags=self._get_tags(conn, tech_id),
                inventors=self._get_inventors(conn, tech_id),
                departments=self._get_departments(conn, tech_id),
                divisions=self._get_divisions(conn, tech_id)
            )
            results.append(tech)

        conn.close()
        return results

    def search_by_tag(self, tag: str) -> List[Technology]:
        """Search technologies by tag"""
        conn = self._get_connection()
        cursor = conn.cursor()

        cursor.execute('''
            SELECT DISTINCT t.id, t.title, t.description, t.manager, t.date_released, t.file_number
            FROM technologies t
            JOIN technology_tags tt ON t.id = tt.technology_id
            JOIN tags tag ON tt.tag_id = tag.id
            WHERE tag.name LIKE ?
            ORDER BY t.date_released DESC
        ''', (f'%{tag}%',))

        results = []
        for row in cursor.fetchall():
            tech_id = row[0]
            tech = Technology(
                id=tech_id,
                title=row[1],
                description=row[2],
                manager=row[3],
                date_released=row[4],
                file_number=row[5],
                tags=self._get_tags(conn, tech_id),
                inventors=self._get_inventors(conn, tech_id),
                departments=self._get_departments(conn, tech_id),
                divisions=self._get_divisions(conn, tech_id)
            )
            results.append(tech)

        conn.close()
        return results

    def search_by_inventor(self, inventor: str) -> List[Technology]:
        """Search technologies by inventor name"""
        conn = self._get_connection()
        cursor = conn.cursor()

        cursor.execute('''
            SELECT DISTINCT t.id, t.title, t.description, t.manager, t.date_released, t.file_number
            FROM technologies t
            JOIN technology_inventors ti ON t.id = ti.technology_id
            JOIN inventors i ON ti.inventor_id = i.id
            WHERE i.name LIKE ?
            ORDER BY t.date_released DESC
        ''', (f'%{inventor}%',))

        results = []
        for row in cursor.fetchall():
            tech_id = row[0]
            tech = Technology(
                id=tech_id,
                title=row[1],
                description=row[2],
                manager=row[3],
                date_released=row[4],
                file_number=row[5],
                tags=self._get_tags(conn, tech_id),
                inventors=self._get_inventors(conn, tech_id),
                departments=self._get_departments(conn, tech_id),
                divisions=self._get_divisions(conn, tech_id)
            )
            results.append(tech)

        conn.close()
        return results

    def get_all_tags(self) -> List[str]:
        """Get all unique tags"""
        conn = self._get_connection()
        cursor = conn.cursor()
        cursor.execute('SELECT name FROM tags ORDER BY name')
        tags = [row[0] for row in cursor.fetchall()]
        conn.close()
        return tags

    def get_all_inventors(self) -> List[str]:
        """Get all unique inventors"""
        conn = self._get_connection()
        cursor = conn.cursor()
        cursor.execute('SELECT name FROM inventors ORDER BY name')
        inventors = [row[0] for row in cursor.fetchall()]
        conn.close()
        return inventors

    def get_all_departments(self) -> List[str]:
        """Get all unique departments"""
        conn = self._get_connection()
        cursor = conn.cursor()
        cursor.execute('SELECT name FROM departments ORDER BY name')
        depts = [row[0] for row in cursor.fetchall()]
        conn.close()
        return depts

    def _get_tags(self, conn, tech_id: str) -> List[str]:
        cursor = conn.cursor()
        cursor.execute('''
            SELECT tag.name
            FROM tags tag
            JOIN technology_tags tt ON tag.id = tt.tag_id
            WHERE tt.technology_id = ?
        ''', (tech_id,))
        return [row[0] for row in cursor.fetchall()]

    def _get_inventors(self, conn, tech_id: str) -> List[str]:
        cursor = conn.cursor()
        cursor.execute('''
            SELECT i.name
            FROM inventors i
            JOIN technology_inventors ti ON i.id = ti.inventor_id
            WHERE ti.technology_id = ?
        ''', (tech_id,))
        return [row[0] for row in cursor.fetchall()]

    def _get_departments(self, conn, tech_id: str) -> List[str]:
        cursor = conn.cursor()
        cursor.execute('''
            SELECT d.name
            FROM departments d
            JOIN technology_departments td ON d.id = td.department_id
            WHERE td.technology_id = ?
        ''', (tech_id,))
        return [row[0] for row in cursor.fetchall()]

    def _get_divisions(self, conn, tech_id: str) -> List[str]:
        cursor = conn.cursor()
        cursor.execute('''
            SELECT div.name
            FROM divisions div
            JOIN technology_divisions td ON div.id = td.division_id
            WHERE td.technology_id = ?
        ''', (tech_id,))
        return [row[0] for row in cursor.fetchall()]

    def export_to_csv(self, filename="technologies.csv"):
        """Export all technologies to a CSV file"""
        conn = self._get_connection()
        cursor = conn.cursor()

        cursor.execute('''
            SELECT id, title, description, meta_description, file_number,
                   date_released, manager, marketing_active
            FROM technologies
            ORDER BY date_released DESC
        ''')

        with open(filename, 'w', newline='', encoding='utf-8') as csvfile:
            writer = csv.writer(csvfile)
            writer.writerow([
                'ID', 'Title', 'Description', 'Meta Description', 'File Number',
                'Date Released', 'Manager', 'Marketing Active',
                'Inventors', 'Tags', 'Departments', 'Divisions'
            ])

            for row in cursor.fetchall():
                tech_id = row[0]
                writer.writerow([
                    row[0],  # id
                    row[1],  # title
                    row[2],  # description
                    row[3],  # meta_description
                    row[4],  # file_number
                    row[5],  # date_released
                    row[6],  # manager
                    row[7],  # marketing_active
                    '; '.join(self._get_inventors(conn, tech_id)),
                    '; '.join(self._get_tags(conn, tech_id)),
                    '; '.join(self._get_departments(conn, tech_id)),
                    '; '.join(self._get_divisions(conn, tech_id))
                ])

        conn.close()
        print(f"✓ Exported to {filename}")

    def export_for_embeddings(self, filename="technologies_for_embeddings.jsonl"):
        """
        Export technologies in JSONL format optimized for creating embeddings.
        Each line is a JSON object with text suitable for vector search.
        """
        conn = self._get_connection()
        cursor = conn.cursor()

        cursor.execute('''
            SELECT id, title, description, meta_description, file_number,
                   date_released, manager
            FROM technologies
            ORDER BY date_released DESC
        ''')

        with open(filename, 'w', encoding='utf-8') as f:
            for row in cursor.fetchall():
                tech_id = row[0]

                # Create a rich text representation for embedding
                inventors = self._get_inventors(conn, tech_id)
                tags = self._get_tags(conn, tech_id)
                depts = self._get_departments(conn, tech_id)

                # Clean HTML from description
                import re
                description = re.sub(r'<[^>]+>', '', row[2] or '')

                # Create combined text for embedding
                combined_text = f"{row[1]}. {description} {row[3] or ''}"

                doc = {
                    "id": tech_id,
                    "title": row[1],
                    "description": description,
                    "text": combined_text,  # For embedding
                    "meta_description": row[3],
                    "file_number": row[4],
                    "date_released": row[5],
                    "manager": row[6],
                    "inventors": inventors,
                    "tags": tags[:10],  # Top 10 tags
                    "departments": depts,
                    "url": f"https://inventions.techventures.columbia.edu/technologies/{row[0]}"
                }

                f.write(json.dumps(doc) + '\n')

        conn.close()
        print(f"✓ Exported to {filename}")


if __name__ == '__main__':
    # Example usage
    db = TechVenturesDB()

    print("\n" + "="*80)
    print("COLUMBIA TECH VENTURES DATABASE QUERY EXAMPLES")
    print("="*80)

    # Example 1: Search by keyword
    print("\n1. Searching for 'AI' technologies...")
    results = db.search_by_keyword('AI')
    print(f"   Found {len(results)} results")
    if results:
        print(f"   Example: {results[0].title}")

    # Example 2: Search by tag
    print("\n2. Searching for 'Machine learning' tag...")
    results = db.search_by_tag('Machine learning')
    print(f"   Found {len(results)} results")

    # Example 3: Get all tags
    print("\n3. Getting all tags...")
    tags = db.get_all_tags()
    print(f"   Total tags: {len(tags)}")
    print(f"   Sample tags: {', '.join(tags[:10])}")

    # Export options
    print("\n" + "="*80)
    print("EXPORTING DATA")
    print("="*80)
    db.export_to_csv()
    db.export_for_embeddings()

    print("\n" + "="*80)
    print("Query examples complete! You can now:")
    print("  - Use the database directly: columbia_ventures.db")
    print("  - Query via Python: from query import TechVenturesDB")
    print("  - Use CSV export: technologies.csv")
    print("  - Use JSON exports: technologies.json, technologies_for_embeddings.jsonl")
    print("="*80 + "\n")
