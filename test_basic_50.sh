#!/bin/bash
# Test Phase 1 (basic-only mode) on 50 technologies

echo "Testing Phase 1: Basic data scraping (headless, no AI recs)"
echo "============================================================"
echo ""

# Modify scraper temporarily for test
python3 << 'EOF'
import asyncio
from scraper_complete import CompleteScraper

scraper = CompleteScraper()
print("Testing basic-only mode on first 50 technologies...")
print("Headless: True, Concurrency: 8, AI recs: Skipped")
print()

asyncio.run(scraper.scrape_all_details(limit=50, max_concurrent=8, basic_only=True))
EOF

echo ""
echo "Test complete! Checking results..."
echo ""

# Check results
sqlite3 columbia_ventures.db << 'SQL'
SELECT
    COUNT(*) as total,
    SUM(CASE WHEN unmet_need IS NOT NULL THEN 1 ELSE 0 END) as has_unmet_need,
    SUM(CASE WHEN benefits IS NOT NULL THEN 1 ELSE 0 END) as has_benefits,
    SUM(CASE WHEN applications IS NOT NULL THEN 1 ELSE 0 END) as has_applications
FROM technology_details;
SQL
