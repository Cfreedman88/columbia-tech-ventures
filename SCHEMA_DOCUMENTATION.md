# Columbia Tech Ventures Database Schema

## Overview

This document describes the complete database schema for the Columbia Tech Ventures scraping project, based on analysis of 1,175 technologies from https://inventions.techventures.columbia.edu.

## Data Sources

### 1. Search API Data (Primary Source)
**Endpoint:** `https://inventions.techventures.columbia.edu/api/v1/search`

Provides the initial list of all technologies with basic metadata:
- Technology ID (e.g., CU24362)
- Slug (URL path)
- Title
- Brief description
- Meta description
- File number
- Dates (first_seen, last_modified, date_released)
- Marketing status
- Manager name
- Inventors (array)
- Tags (array)
- Departments (array)
- Divisions (array)

**Status:** ✅ Successfully scraped all 1,175 technologies

### 2. Individual Technology Pages (Detailed Data)
**URL Pattern:** `https://inventions.techventures.columbia.edu/technologies/{slug}`

Each technology page contains structured sections with H2 headers:

#### Available Sections (found on most pages):
1. **Unmet Need** - Problem statement (H2 header with descriptive text)
2. **The Technology** - Technical description (H2 header with descriptive text)
3. **Applications** - Use cases (H2 header with bulleted list)
4. **Advantages** - Benefits (H2 header with bulleted list)
5. **Lead Inventor** - Primary inventor name (H2 header with text)
6. **Patent Information** - Patent details (H2 header with text/list)
7. **Related Publications** - Academic citations (H2 header with list)
8. **Tech Ventures Reference** - Internal reference (H2 header)

#### Notes:
- Not all pages have all sections
- Some pages use "Advantages" instead of "Benefits"
- "Stage of Development" section is rare
- Patent status (Pending/Granted) is in text, not structured
- Contact emails appear in various locations

**Status:** ⚠️ Partially scraped - only 1/1,175 successfully parsed (parsing issue identified)

### 3. AI Recommendations ("Discover More With AI")
**Location:** ChatTranscriptBox component (requires visible browser)

Contains AI-generated related technologies with:
- Related technology ID
- Related technology title
- Relationship type (extracted from description)
- Relationship description

**Status:** ❌ Not yet scraped (requires scraper_ai.py)

## Current Database Schema

### Core Tables

#### `technologies`
Primary table with basic metadata from search API.

```sql
CREATE TABLE technologies (
    id TEXT PRIMARY KEY,              -- e.g., "CU24362"
    slug TEXT,                         -- URL slug
    title TEXT,                        -- Technology title
    description TEXT,                  -- Short description
    meta_description TEXT,             -- Meta description
    file_number TEXT,                  -- Internal file number
    first_seen_date TEXT,              -- ISO date
    last_modified_date TEXT,           -- ISO date
    date_released TEXT,                -- ISO date
    marketing_active TEXT,             -- "true"/"false"
    manager TEXT,                      -- Manager name
    raw_json TEXT                      -- Full API response
);
```

**Rows:** 1,175 ✅

#### `technology_details`
Extended details from individual technology pages.

```sql
CREATE TABLE technology_details (
    technology_id TEXT PRIMARY KEY,
    unmet_need TEXT,                   -- Problem statement
    stage_of_development TEXT,         -- Development stage (rare)
    benefits TEXT,                     -- Advantages/benefits (semicolon-separated)
    applications TEXT,                 -- Use cases (semicolon-separated)
    lead_inventor TEXT,                -- Primary inventor name
    contact_email TEXT,                -- Contact email
    detailed_description TEXT,         -- Detailed tech description
    last_scraped TEXT,                 -- Timestamp
    FOREIGN KEY (technology_id) REFERENCES technologies(id)
);
```

**Current Status:**
- Rows: 1,175
- With unmet_need: 1 (0.08%)
- With benefits: 1 (0.08%)
- With applications: 1 (0.08%)
- With lead_inventor: 1 (0.08%)
- With contact_email: 8 (0.68%)

⚠️ **Issue:** Parsing logic in `scraper_basic.py` needs fixing

#### `patents`
Patent information extracted from Patent Information section.

```sql
CREATE TABLE patents (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    technology_id TEXT,
    patent_number TEXT,                -- e.g., "US20240012345"
    status TEXT,                       -- "Pending", "Granted", "Unknown"
    FOREIGN KEY (technology_id) REFERENCES technologies(id)
);
```

**Current rows:** 0 (parsing issue)

#### `publications`
Academic publications extracted from Related Publications section.

```sql
CREATE TABLE publications (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    technology_id TEXT,
    title TEXT,                        -- Publication title/citation (up to 500 chars)
    journal TEXT,                      -- Journal name (currently NULL)
    publication_date TEXT,             -- Publication date (currently NULL)
    url TEXT,                          -- URL (currently NULL)
    FOREIGN KEY (technology_id) REFERENCES technologies(id)
);
```

**Current rows:** 0 (parsing issue)

#### `related_technologies`
AI-recommended related technologies from ChatTranscriptBox.

```sql
CREATE TABLE related_technologies (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    technology_id TEXT,
    related_tech_id TEXT,              -- Related technology ID
    related_tech_title TEXT,           -- Related technology title
    relationship_type TEXT,            -- Type of relationship
    relationship_description TEXT,     -- Full description (up to 1000 chars)
    FOREIGN KEY (technology_id) REFERENCES technologies(id)
);
```

**Current rows:** 0 (not yet scraped - requires visible browser)

### Relationship Tables

#### `inventors`
Normalized inventor names from API data.

```sql
CREATE TABLE inventors (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT UNIQUE
);

CREATE TABLE technology_inventors (
    technology_id TEXT,
    inventor_id INTEGER,
    PRIMARY KEY (technology_id, inventor_id),
    FOREIGN KEY (technology_id) REFERENCES technologies(id),
    FOREIGN KEY (inventor_id) REFERENCES inventors(id)
);
```

**Status:** ✅ Populated from API data

#### `tags`
Technology categories/tags from API data.

```sql
CREATE TABLE tags (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT UNIQUE
);

CREATE TABLE technology_tags (
    technology_id TEXT,
    tag_id INTEGER,
    PRIMARY KEY (technology_id, tag_id),
    FOREIGN KEY (technology_id) REFERENCES technologies(id),
    FOREIGN KEY (tag_id) REFERENCES tags(id)
);
```

**Status:** ✅ Populated from API data

#### `departments`
Academic departments from API data.

```sql
CREATE TABLE departments (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT UNIQUE
);

CREATE TABLE technology_departments (
    technology_id TEXT,
    department_id INTEGER,
    PRIMARY KEY (technology_id, department_id),
    FOREIGN KEY (technology_id) REFERENCES technologies(id),
    FOREIGN KEY (department_id) REFERENCES departments(id)
);
```

**Status:** ✅ Populated from API data

#### `divisions`
Organizational divisions from API data.

```sql
CREATE TABLE divisions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT UNIQUE
);

CREATE TABLE technology_divisions (
    technology_id TEXT,
    division_id INTEGER,
    PRIMARY KEY (technology_id, division_id),
    FOREIGN KEY (technology_id) REFERENCES technologies(id),
    FOREIGN KEY (division_id) REFERENCES divisions(id)
);
```

**Status:** ✅ Populated from API data

## Indexes

```sql
CREATE INDEX idx_tech_title ON technologies(title);
CREATE INDEX idx_tech_date ON technologies(date_released);
CREATE INDEX idx_inventor_name ON inventors(name);
CREATE INDEX idx_tag_name ON tags(name);
CREATE INDEX idx_patent_tech ON patents(technology_id);
CREATE INDEX idx_pub_tech ON publications(technology_id);
CREATE INDEX idx_related_tech ON related_technologies(technology_id);
```

## Data Completeness Analysis

### From Search API (Complete)
| Field | Coverage |
|-------|----------|
| id | 100% |
| title | 100% |
| description | ~95% |
| inventors | ~90% |
| tags | ~85% |
| departments | ~70% |

### From Individual Pages (Incomplete - Needs Re-scraping)
| Field | Current | Expected |
|-------|---------|----------|
| unmet_need | 0.08% | ~80% |
| benefits/advantages | 0.08% | ~95% |
| applications | 0.08% | ~90% |
| lead_inventor | 0.08% | ~85% |
| patents | 0% | ~40% |
| publications | 0% | ~30% |

### AI Recommendations (Not Yet Scraped)
| Field | Current | Expected |
|-------|---------|----------|
| related_technologies | 0% | 100% (per user confirmation) |

## Recommended Schema Enhancements

### 1. Separate "The Technology" description
The current `technology_details.detailed_description` should be populated with "The Technology" section content.

### 2. Add full-text search capability
```sql
CREATE VIRTUAL TABLE technologies_fts USING fts5(
    id,
    title,
    description,
    unmet_need,
    detailed_description,
    benefits,
    applications
);
```

### 3. Add vector embeddings table (for AI search)
```sql
CREATE TABLE technology_embeddings (
    technology_id TEXT PRIMARY KEY,
    embedding_model TEXT,           -- e.g., "text-embedding-3-small"
    embedding BLOB,                 -- Vector embedding as binary
    created_at TEXT,
    FOREIGN KEY (technology_id) REFERENCES technologies(id)
);
```

### 4. Better publication parsing
Split publications into structured fields:
```sql
ALTER TABLE publications ADD COLUMN authors TEXT;
ALTER TABLE publications ADD COLUMN year INTEGER;
ALTER TABLE publications ADD COLUMN doi TEXT;
```

### 5. Patent details
Add more patent fields:
```sql
ALTER TABLE patents ADD COLUMN title TEXT;
ALTER TABLE patents ADD COLUMN filing_date TEXT;
ALTER TABLE patents ADD COLUMN grant_date TEXT;
ALTER TABLE patents ADD COLUMN patent_office TEXT; -- USPTO, EPO, etc.
```

## Next Steps

1. **Fix scraper_basic.py parsing** - Update the JavaScript evaluation and content extraction logic to properly capture:
   - Unmet Need sections
   - Applications (list items)
   - Advantages/Benefits (list items)
   - Patents
   - Publications
   - Lead Inventor

2. **Re-run scraper_basic.py** on all 1,175 technologies

3. **Run scraper_ai.py** to capture AI recommendations (requires visible browser, ~30-40 minutes)

4. **Implement full-text search** using SQLite FTS5

5. **Generate vector embeddings** for semantic AI search

6. **Create export formats**:
   - JSON API
   - CSV for analysis
   - Vector database format (Pinecone, Weaviate, etc.)

## File Structure

```
columbia_tech_ventures/
├── columbia_ventures.db          # SQLite database
├── scraper.py                     # API scraper (complete)
├── scraper_basic.py               # Page scraper (needs fixing)
├── scraper_ai.py                  # AI recommendations scraper
├── analyze_page_structure.py     # Diagnostic tool
├── test_single_tech.py            # Single page test
└── SCHEMA_DOCUMENTATION.md        # This file
```

## Database Size

- Current size: ~3.6 MB
- Expected final size: ~15-20 MB (with all data)
- Expected with embeddings: ~50-100 MB (depending on embedding model)
