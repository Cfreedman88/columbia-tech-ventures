# Columbia Tech Ventures Scraper

A fast, efficient scraper for downloading all available technologies from Columbia University's Technology Ventures database.

## Features

- **Fast parallel scraping**: Downloads all 1,175 technologies in ~5 seconds
- **Structured SQLite database**: Normalized schema with proper relationships
- **Multiple export formats**: JSON, JSONL (for embeddings), and CSV
- **Easy querying**: Python API for searching by keyword, tag, inventor, etc.
- **AI-ready**: Pre-formatted exports for vector search and embeddings

## Quick Start

### 1. Setup

```bash
# Create virtual environment with uv
uv venv
source .venv/bin/activate

# Install dependencies
uv pip install playwright aiohttp requests
playwright install chromium
```

### 2. Run the Scraper

```bash
python3 scraper.py
```

This will:
- Create a SQLite database (`columbia_ventures.db`)
- Download all 1,175 technologies
- Export to JSON (`technologies.json`)
- Complete in ~5 seconds

### 3. Query the Data

```bash
python3 query.py
```

This will:
- Run example searches
- Export to CSV (`technologies.csv`)
- Create embeddings-ready JSONL (`technologies_for_embeddings.jsonl`)

## Database Schema

The SQLite database includes the following tables:

- **technologies**: Main table with technology details
- **inventors**: All inventors (many-to-many with technologies)
- **tags**: All tags/keywords (many-to-many with technologies)
- **departments**: Academic departments (many-to-many with technologies)
- **divisions**: University divisions (many-to-many with technologies)

## Data Statistics

- **1,175** technologies
- **1,904** unique inventors
- **3,402** unique tags
- **170** departments
- **61** divisions

## Usage Examples

### Python API

```python
from query import TechVenturesDB

db = TechVenturesDB()

# Search by keyword
results = db.search_by_keyword('machine learning')
for tech in results:
    print(f"{tech.title} - {tech.file_number}")

# Search by tag
results = db.search_by_tag('AI')

# Search by inventor
results = db.search_by_inventor('Smith')

# Get all tags
tags = db.get_all_tags()

# Export to CSV
db.export_to_csv('my_export.csv')

# Export for embeddings/vector search
db.export_for_embeddings('embeddings.jsonl')
```

### Direct SQL Queries

```python
import sqlite3

conn = sqlite3.connect('columbia_ventures.db')
cursor = conn.cursor()

# Find all AI-related technologies
cursor.execute('''
    SELECT t.title, t.description
    FROM technologies t
    JOIN technology_tags tt ON t.id = tt.technology_id
    JOIN tags tag ON tt.tag_id = tag.id
    WHERE tag.name = 'Artificial intelligence'
''')

for row in cursor.fetchall():
    print(row)

conn.close()
```

## Export Formats

### 1. SQLite Database (`columbia_ventures.db`)
- Full relational database
- Best for complex queries and filtering
- Normalized schema for data integrity

### 2. JSON (`technologies.json`)
- Complete raw data export
- All fields included
- Good for general-purpose processing

### 3. CSV (`technologies.csv`)
- Flat file export
- Suitable for Excel/spreadsheet analysis
- All relationships flattened into columns

### 4. JSONL for Embeddings (`technologies_for_embeddings.jsonl`)
- One JSON object per line
- Optimized for creating embeddings
- Includes combined text field for vector search
- HTML tags stripped from descriptions

## AI Search Integration

The JSONL export is designed for easy integration with:

### Vector Databases
- **Pinecone**: Upload JSONL directly
- **Weaviate**: Import with schema mapping
- **Qdrant**: Batch upload with embeddings
- **Chroma**: Load for semantic search

### Example: Create Embeddings with OpenAI

```python
import json
import openai

with open('technologies_for_embeddings.jsonl') as f:
    for line in f:
        doc = json.loads(line)

        # Create embedding
        response = openai.Embedding.create(
            input=doc['text'],
            model="text-embedding-ada-002"
        )

        embedding = response['data'][0]['embedding']

        # Store in your vector database
        # ...
```

## API Endpoint Details

The scraper uses Columbia's public API:
```
https://inventions.techventures.columbia.edu/api/v1/search
```

Parameters:
- `p`: Page number (1-indexed)
- `results_per_page`: Results per page (max 100)
- `sortby`: Sort field (default: `_relevance`)
- `sortdir`: Sort direction (`asc` or `desc`)
- `dataset`: Dataset name (`techtransfer`)
- `qs`: Query string (for search)
- `fs`: Filter string (for faceted search)

## Files

- `scraper.py`: Main scraper with database creation
- `query.py`: Query helper and export utilities
- `discover_api.py`: API discovery script using Playwright
- `test_api.py`: API endpoint testing script
- `requirements.txt`: Python dependencies
- `columbia_ventures.db`: SQLite database (created by scraper)
- `technologies.json`: Full JSON export
- `technologies.csv`: CSV export
- `technologies_for_embeddings.jsonl`: Embeddings-ready export

## Advanced Usage

### Custom Results Per Page

```python
from scraper import ColumbiaVenturesScraper

scraper = ColumbiaVenturesScraper(max_workers=10)
scraper.scrape_all(results_per_page=50)  # Smaller batches
```

### Filter by Date Range

```python
conn = sqlite3.connect('columbia_ventures.db')
cursor = conn.cursor()

cursor.execute('''
    SELECT * FROM technologies
    WHERE date_released >= '2024-01-01'
    ORDER BY date_released DESC
''')
```

### Get Technologies by Department

```python
conn = sqlite3.connect('columbia_ventures.db')
cursor = conn.cursor()

cursor.execute('''
    SELECT t.title, d.name as department
    FROM technologies t
    JOIN technology_departments td ON t.id = td.technology_id
    JOIN departments d ON td.department_id = d.id
    WHERE d.name = 'Computer Science'
''')
```

## Rate Limiting

The scraper uses:
- 10 concurrent workers by default
- Session persistence for connection reuse
- Automatic error handling and retry logic

To be more conservative:
```python
scraper = ColumbiaVenturesScraper(max_workers=3)  # Slower but gentler
```

## License

This tool is for educational and research purposes. Please respect Columbia University's terms of service when using this data.

## Contributing

Feel free to submit issues or pull requests for improvements!
