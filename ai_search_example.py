#!/usr/bin/env python3
"""
Example: Using Columbia Tech Ventures data with AI for semantic search

This shows how to integrate the scraped data with:
1. OpenAI embeddings for vector search
2. Claude/GPT for natural language queries
3. RAG (Retrieval Augmented Generation) pipeline

Note: You'll need to set your API keys as environment variables.
"""

import json
import os
from typing import List, Dict, Any


def load_technologies() -> List[Dict[str, Any]]:
    """Load technologies from JSONL file"""
    technologies = []
    with open('technologies_for_embeddings.jsonl', 'r') as f:
        for line in f:
            technologies.append(json.loads(line))
    return technologies


def example_openai_embeddings():
    """
    Example: Create embeddings using OpenAI
    Requires: pip install openai
    """
    print("\n" + "="*80)
    print("EXAMPLE 1: Creating Embeddings with OpenAI")
    print("="*80)

    print("""
# Install OpenAI SDK
pip install openai

# Set your API key
export OPENAI_API_KEY='your-api-key'

# Create embeddings
from openai import OpenAI

client = OpenAI()
technologies = load_technologies()

for tech in technologies[:5]:  # First 5 for demo
    response = client.embeddings.create(
        input=tech['text'],
        model="text-embedding-3-small"
    )

    embedding = response.data[0].embedding
    print(f"Created embedding for: {tech['title']}")
    print(f"  Vector dimensions: {len(embedding)}")

# Store embeddings in a vector database (Pinecone, Weaviate, etc.)
""")


def example_claude_rag():
    """Example: RAG pipeline with Claude"""
    print("\n" + "="*80)
    print("EXAMPLE 2: RAG Pipeline with Claude")
    print("="*80)

    print("""
# Simple RAG pipeline
import anthropic
from query import TechVenturesDB

def search_technologies(query: str, top_k: int = 5):
    '''Search for relevant technologies'''
    db = TechVenturesDB()

    # Simple keyword search (you'd use vector search in production)
    results = db.search_by_keyword(query)[:top_k]

    # Format context for Claude
    context = "\\n\\n".join([
        f"Technology: {tech.title}\\n"
        f"Description: {tech.description}\\n"
        f"Inventors: {', '.join(tech.inventors)}\\n"
        f"Tags: {', '.join(tech.tags[:5])}"
        for tech in results
    ])

    return context

def ask_claude(question: str):
    '''Ask Claude about Columbia technologies'''
    client = anthropic.Anthropic()

    # Get relevant context
    context = search_technologies(question)

    # Query Claude
    message = client.messages.create(
        model="claude-3-5-sonnet-20241022",
        max_tokens=1024,
        messages=[{
            "role": "user",
            "content": f\"\"\"Based on these Columbia technologies:

{context}

Answer this question: {question}

Provide specific technology recommendations and file numbers.\"\"\"
        }]
    )

    return message.content[0].text

# Example usage
response = ask_claude("What technologies could help with drug discovery?")
print(response)
""")


def example_vector_db_setup():
    """Example: Setting up a vector database"""
    print("\n" + "="*80)
    print("EXAMPLE 3: Vector Database Setup (Chroma)")
    print("="*80)

    print("""
# Install Chroma
pip install chromadb

# Setup vector database
import chromadb
from chromadb.utils import embedding_functions

# Create client
client = chromadb.Client()

# Create collection with embeddings
openai_ef = embedding_functions.OpenAIEmbeddingFunction(
    api_key=os.environ.get('OPENAI_API_KEY'),
    model_name="text-embedding-3-small"
)

collection = client.create_collection(
    name="columbia_technologies",
    embedding_function=openai_ef
)

# Load and add technologies
technologies = load_technologies()

collection.add(
    documents=[tech['text'] for tech in technologies],
    metadatas=[{
        'title': tech['title'],
        'id': tech['id'],
        'file_number': tech['file_number'],
        'date_released': tech['date_released']
    } for tech in technologies],
    ids=[tech['id'] for tech in technologies]
)

# Now you can do semantic search!
def semantic_search(query: str, n_results: int = 5):
    results = collection.query(
        query_texts=[query],
        n_results=n_results
    )

    for i, (doc, metadata) in enumerate(zip(
        results['documents'][0],
        results['metadatas'][0]
    )):
        print(f"\\n{i+1}. {metadata['title']}")
        print(f"   File: {metadata['file_number']}")
        print(f"   Relevance: {results['distances'][0][i]:.4f}")

# Example searches
semantic_search("cancer immunotherapy treatments")
semantic_search("AI and machine learning applications")
semantic_search("renewable energy storage solutions")
""")


def example_pinecone_setup():
    """Example: Setting up Pinecone vector database"""
    print("\n" + "="*80)
    print("EXAMPLE 4: Pinecone Vector Database")
    print("="*80)

    print("""
# Install Pinecone
pip install pinecone-client openai

# Setup Pinecone
from pinecone import Pinecone, ServerlessSpec
from openai import OpenAI

pc = Pinecone(api_key=os.environ.get('PINECONE_API_KEY'))
openai_client = OpenAI()

# Create index
index_name = "columbia-tech-ventures"
pc.create_index(
    name=index_name,
    dimension=1536,  # OpenAI embedding dimension
    metric="cosine",
    spec=ServerlessSpec(
        cloud="aws",
        region="us-east-1"
    )
)

index = pc.Index(index_name)

# Upload technologies with embeddings
technologies = load_technologies()
batch_size = 100

for i in range(0, len(technologies), batch_size):
    batch = technologies[i:i+batch_size]

    # Create embeddings
    texts = [tech['text'] for tech in batch]
    response = openai_client.embeddings.create(
        input=texts,
        model="text-embedding-3-small"
    )

    # Prepare vectors
    vectors = [
        {
            'id': tech['id'],
            'values': emb.embedding,
            'metadata': {
                'title': tech['title'],
                'description': tech['description'][:200],
                'file_number': tech['file_number'],
                'tags': tech['tags'][:5],
                'url': tech['url']
            }
        }
        for tech, emb in zip(batch, response.data)
    ]

    # Upsert to Pinecone
    index.upsert(vectors=vectors)
    print(f"Uploaded batch {i//batch_size + 1}")

# Query the index
def search_technologies(query: str, top_k: int = 5):
    # Create query embedding
    response = openai_client.embeddings.create(
        input=query,
        model="text-embedding-3-small"
    )

    query_embedding = response.data[0].embedding

    # Search
    results = index.query(
        vector=query_embedding,
        top_k=top_k,
        include_metadata=True
    )

    for match in results['matches']:
        print(f"\\nScore: {match['score']:.4f}")
        print(f"Title: {match['metadata']['title']}")
        print(f"File: {match['metadata']['file_number']}")
        print(f"URL: {match['metadata']['url']}")

# Example
search_technologies("novel drug delivery mechanisms for cancer")
""")


def example_local_embeddings():
    """Example: Using local embeddings (no API keys needed)"""
    print("\n" + "="*80)
    print("EXAMPLE 5: Local Embeddings with Sentence Transformers")
    print("="*80)

    print("""
# Install sentence-transformers
pip install sentence-transformers chromadb

# Use local embeddings (no API keys!)
from sentence_transformers import SentenceTransformer
import chromadb

# Load model (runs locally)
model = SentenceTransformer('all-MiniLM-L6-v2')

# Create Chroma client
client = chromadb.Client()

# Create collection with custom embeddings
from chromadb.utils import embedding_functions

class LocalEmbeddingFunction(embedding_functions.EmbeddingFunction):
    def __init__(self, model):
        self.model = model

    def __call__(self, texts):
        return self.model.encode(texts).tolist()

collection = client.create_collection(
    name="columbia_tech_local",
    embedding_function=LocalEmbeddingFunction(model)
)

# Load and index technologies
technologies = load_technologies()

collection.add(
    documents=[tech['text'] for tech in technologies],
    metadatas=[{
        'title': tech['title'],
        'file_number': tech['file_number']
    } for tech in technologies],
    ids=[tech['id'] for tech in technologies]
)

# Search (all local, no API calls!)
results = collection.query(
    query_texts=["cancer treatment technologies"],
    n_results=5
)

for metadata in results['metadatas'][0]:
    print(f"{metadata['file_number']}: {metadata['title']}")
""")


def main():
    """Show all examples"""
    print("\n" + "="*80)
    print("COLUMBIA TECH VENTURES AI SEARCH EXAMPLES")
    print("="*80)
    print("\nThis file shows 5 different ways to use AI with the scraped data:")
    print("1. OpenAI Embeddings")
    print("2. RAG Pipeline with Claude")
    print("3. Vector Database (Chroma)")
    print("4. Pinecone Vector Database")
    print("5. Local Embeddings (no API keys)")
    print("\nAll examples are ready to copy and run!")

    example_openai_embeddings()
    example_claude_rag()
    example_vector_db_setup()
    example_pinecone_setup()
    example_local_embeddings()

    print("\n" + "="*80)
    print("RECOMMENDED APPROACH FOR STARTUPS")
    print("="*80)
    print("""
For a startup looking to search Columbia technologies, I recommend:

1. **Quick Start**: Use Example 5 (Local Embeddings)
   - No API costs
   - Runs entirely on your machine
   - Good search quality
   - Fast to setup

2. **Production**: Use Example 4 (Pinecone) + Claude
   - Best search quality
   - Scalable
   - Can combine with RAG for natural language queries
   - Estimated cost: $10-20/month

3. **Budget Option**: SQLite + keyword search (query.py)
   - Already included
   - Free
   - Fast for exact matches
   - Good for structured queries

Example workflow:
1. Run scraper to get all 1,175 technologies
2. Setup local embeddings (Example 5) in <5 minutes
3. Query with natural language: "Find drug delivery technologies for cancer"
4. Get file numbers and contact Columbia Tech Ventures
""")

    print("\n" + "="*80)
    print("\nReady to get started!")
    print("="*80 + "\n")


if __name__ == '__main__':
    main()
