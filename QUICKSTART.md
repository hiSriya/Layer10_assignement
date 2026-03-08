# Layer10 Memory System - Quick Start Guide

## Installation & Running

### Method 1: Automated Setup (Recommended)

```bash
cd layer10_memory
bash setup.sh
```

This will:
- Create virtual environment
- Install dependencies
- Run full pipeline with example corpus
- Display completion message

### Method 2: Manual Setup

```bash
cd layer10_memory

# Create and activate virtual environment
python3 -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt

# Create directories
mkdir -p data/corpus

# Run pipeline
python src/pipeline.py --output data

# Or with real GitHub data (takes longer)
# python src/pipeline.py --output data --no-example --corpus-type github
```

### Method 3: Interactive Notebook

```bash
# After setup.sh or manual install
jupyter notebook notebooks/layer10_demo.ipynb
```

## What Gets Generated

```
data/
├── corpus/                          # Downloaded corpus
│   ├── issues.jsonl                # GitHub issues
│   ├── pull_requests.jsonl         # Pull requests
│   └── comments.jsonl              # Comments
├── memory_graph.db                 # SQLite database
├── memory_graph.json               # JSON export
├── dashboard.html                  # Main dashboard
├── graph_visualization.html        # Interactive graph
├── retrieval_examples.json         # Sample queries
└── entity_*.html                   # Individual entity views
```

## Exploring the Results

### Dashboard (Start Here)
```bash
open data/dashboard.html
```
Shows:
- Statistics (entities, claims, evidence)
- Entity type distribution
- Relationship types
- Interactive graph

### Interactive Graph
Click entities to explore relationships, filter by type/confidence

### Retrieval Examples
View sample questions and retrieved context in `retrieval_examples.json`

## Example Queries

Try these searches in your own extension:

```python
from src.memory_store import MemoryGraphStore
from src.retrieval import Retriever

# Load
store = MemoryGraphStore("data/memory_graph.db")
memory = store.load_memory_graph()

# Create retriever
retriever = Retriever(memory)

# Query 1: Find all contributors
context = retriever.retrieve("Who contributed?", top_k=10)
for entity in context.matched_entities[:3]:
    print(f"- {entity.name}")

# Query 2: Find decisions
context = retriever.retrieve("What were the main decisions?")
for claim in context.matched_claims[:3]:
    grounded = retriever.ground_claim(claim)
    print(f"{grounded['subject']} {grounded['predicate']} {grounded['object']}")

# Query 3: Find related issues
context = retriever.retrieve("What issues were blocking?")
```

## Architecture Overview

```
Input Corpus (GitHub/Email/Slack)
    ↓
[Extraction] → Entities + Claims with Evidence
    ↓
[Deduplication] → Merge duplicates, canonicalize names
    ↓
[Storage] → SQLite database with audit trail
    ↓
[Retrieval] → Answer questions with grounded context
    ↓
[Visualization] → Interactive graphs and dashboards
```

## Key Files to Understand

| File | Purpose |
|------|---------|
| `ontology.py` | Schema: entities, claims, evidence types |
| `corpus_loader.py` | Download/load GitHub issues corpus |
| `extraction.py` | Extract typed entities and claims |
| `deduplication.py` | Remove duplicates, merge entities |
| `memory_store.py` | Persistent storage (SQLite) |
| `retrieval.py` | Query and ground results |
| `visualization.py` | Create interactive visualizations |
| `pipeline.py` | Orchestrate full pipeline |

## Customization

### Use Different Corpus

```python
# In pipeline.py, modify:
loader = GitHubCorpusLoader(repo="your/favorite/repo")
```

### Adjust Deduplication Sensitivity

```python
entity_dedup = EntityDeduplicator(similarity_threshold=0.90)  # More aggressive
```

### Change Visualization Output

```python
visualizer.visualize_graph("custom_output.html")
```

## Performance

On example corpus:
- Extraction: <1 second
- Deduplication: <1 second
- Database storage: <1 second
- Visualization: 2-3 seconds
- Total: ~5 seconds

On larger corpus (500 issues, 1000 comments):
- Extraction: ~5 seconds
- Deduplication: ~2 seconds
- Database: ~3 seconds
- Visualization: ~5 seconds
- Total: ~15 seconds

## Troubleshooting

### Import Errors
```
pip install -r requirements.txt
python -c "import torch; print(torch.__version__)"
```

### Database Locked
```
rm data/memory_graph.db
# Rerun pipeline
```

### Out of Memory
Reduce `top_k` in retrieval or process in batches

### Missing Visualizations
Ensure Plotly is installed:
```
pip install plotly>=5.17.0
```

## Next Steps

1. **Explore the dashboard** - Understand the memory structure
2. **Run queries** - Test retrieval on sample questions
3. **Read the writeup** - See [LAYER10_CONSIDERATIONS.md](LAYER10_CONSIDERATIONS.md)
4. **Adapt the ontology** - Add custom entity/relationship types
5. **Connect your data** - Replace example corpus with real data

## Support

For questions about:
- **Schema design** → See `ontology.py` comments
- **Extraction logic** → See `extraction.py`
- **Deduplication strategy** → See `deduplication.py` and LAYER10_CONSIDERATIONS.md
- **Retrieval** → See `retrieval.py`
- **Production deployment** → See LAYER10_CONSIDERATIONS.md sections 3-6
