# Quick Start Guide

## Getting Started in 3 Steps

### Step 1: Setup (Already Done! ✅)
```bash
# All dependencies installed
# Database created with 1,175 technologies
# All exports generated
```

### Step 2: Search for Technologies
```python
from query import TechVenturesDB

db = TechVenturesDB()

# Search by keyword
results = db.search_by_keyword('artificial intelligence')
print(f"Found {len(results)} AI technologies")

# Search by tag
results = db.search_by_tag('Machine learning')

# Search by inventor
results = db.search_by_inventor('Smith')

# Get a technology's details
tech = results[0]
print(f"Title: {tech.title}")
print(f"File: {tech.file_number}")
print(f"Inventors: {', '.join(tech.inventors)}")
print(f"Tags: {', '.join(tech.tags[:5])}")
```

### Step 3: Export or Integrate

**Option A: Use CSV (Spreadsheet)**
```python
db.export_to_csv('my_technologies.csv')
# Open in Excel/Google Sheets
```

**Option B: Use Direct SQL**
```python
import sqlite3

conn = sqlite3.connect('columbia_ventures.db')
cursor = conn.cursor()

# Find cancer technologies from 2024+
cursor.execute('''
    SELECT title, file_number, date_released
    FROM technologies
    WHERE description LIKE '%cancer%'
    AND date_released >= '2024-01-01'
    ORDER BY date_released DESC
''')

for title, file_num, date in cursor.fetchall():
    print(f"{file_num}: {title}")
```

**Option C: Setup AI Search**
```bash
# Local embeddings (no API keys!)
pip install sentence-transformers chromadb

# Then run the code from ai_search_example.py, Example 5
```

## Common Queries

### Find Technologies by Field
```python
# Biotechnology
results = db.search_by_keyword('biotech')

# Drug development
results = db.search_by_keyword('drug')

# Medical devices
results = db.search_by_tag('Medical device')

# Software/AI
results = db.search_by_tag('Artificial intelligence')
```

### Find by Department
```python
import sqlite3

conn = sqlite3.connect('columbia_ventures.db')
cursor = conn.cursor()

cursor.execute('''
    SELECT t.title, t.file_number
    FROM technologies t
    JOIN technology_departments td ON t.id = td.technology_id
    JOIN departments d ON td.department_id = d.id
    WHERE d.name = 'Computer Science'
''')
```

### Get Recent Technologies
```python
cursor.execute('''
    SELECT title, file_number, date_released
    FROM technologies
    WHERE date_released >= '2025-01-01'
    ORDER BY date_released DESC
    LIMIT 20
''')
```

## What Each File Contains

| File | What It Is | When to Use |
|------|-----------|-------------|
| `columbia_ventures.db` | SQLite database | Complex queries, relationships |
| `technologies.json` | Full JSON export | General purpose, programming |
| `technologies.csv` | Spreadsheet format | Excel, filtering, sorting |
| `technologies_for_embeddings.jsonl` | AI-ready format | Vector search, embeddings |
| `query.py` | Python query helper | Quick searches, exports |
| `scraper.py` | Main scraper | Re-run to update data |
| `ai_search_example.py` | AI integration code | Setting up semantic search |

## Example Use Cases

### For Startups: Find Licensable Tech
```python
# 1. Find relevant technologies
results = db.search_by_keyword('your_technology_area')

# 2. Export to CSV for review
db.export_to_csv('potential_licenses.csv')

# 3. Open CSV, filter, and note file numbers
# 4. Visit URLs and contact managers
```

### For Researchers: Find Collaborators
```python
# Find technologies in your area
results = db.search_by_tag('your_research_tag')

# See who's working on similar things
for tech in results:
    print(f"\n{tech.title}")
    print(f"Inventors: {', '.join(tech.inventors)}")
    print(f"Dept: {', '.join(tech.departments)}")
```

### For Investors: Track Innovation
```python
# See recent technologies by department
cursor.execute('''
    SELECT d.name, COUNT(*) as tech_count
    FROM technologies t
    JOIN technology_departments td ON t.id = td.technology_id
    JOIN departments d ON td.department_id = d.id
    WHERE t.date_released >= '2024-01-01'
    GROUP BY d.name
    ORDER BY tech_count DESC
''')
```

## Key Statistics

- **1,175** total technologies
- **139** released in 2025
- **89** cancer-related
- **262** AI/ML-related
- **57** with Machine Learning tag
- **1,904** unique inventors
- **3,402** unique tags

## Top Departments

1. Biomedical Engineering - 147 techs
2. Electrical Engineering - 141 techs
3. Medicine - 135 techs
4. Computer Science - 85 techs
5. Mechanical Engineering - 76 techs

## Need Help?

1. Check `README.md` for full documentation
2. See `SUMMARY.md` for project overview
3. Review `ai_search_example.py` for AI integration
4. Inspect `query.py` source code for more methods

## Update the Database

To get the latest technologies:
```bash
python3 scraper.py
```

This will:
- Re-download all technologies (~5 seconds)
- Update existing records
- Add new technologies
- Regenerate all exports

---

**You're ready to go! Start searching for Columbia's innovations. 🚀**
