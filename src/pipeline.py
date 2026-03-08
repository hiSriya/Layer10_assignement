"""
Main Pipeline - End-to-end Layer10 Memory System

Orchestrates corpus loading, extraction, deduplication, storage, and retrieval.
"""

import sys
from pathlib import Path
import json
from datetime import datetime

# Add src to path
sys.path.insert(0, str(Path(__file__).parent))

from corpus_loader import GitHubCorpusLoader
from extraction import Extractor
from deduplication import EntityDeduplicator, ClaimDeduplicator, Canonicalizer
from memory_store import MemoryGraphStore
from retrieval import Retriever, ContextAggregator
from visualization import MemoryGraphVisualizer
from ontology import MemoryGraph


def run_pipeline(corpus_type: str = "local", 
                 use_example: bool = True,
                 output_dir: str = "data") -> MemoryGraphStore:
    """
    Run complete Layer10 memory pipeline
    
    Steps:
    1. Load/download corpus
    2. Extract entities and claims
    3. Deduplicate and canonicalize
    4. Store in persistent graph
    5. Create visualizations
    """
    
    print("=" * 60)
    print("Layer10 Memory System - Full Pipeline")
    print("=" * 60)
    
    # Step 1: Load corpus
    print("\n[1/6] Loading corpus...")
    corpus_dir = Path(output_dir) / "corpus"
    
    if use_example:
        print("Using example corpus for quick demo...")
        GitHubCorpusLoader.download_public_example(str(corpus_dir))
    else:
        loader = GitHubCorpusLoader(output_dir=str(corpus_dir))
        loader.download_all(issues_limit=50, prs_limit=20, comments_limit=100)
    
    loader = GitHubCorpusLoader(output_dir=str(corpus_dir))
    corpus = loader.load_corpus()
    
    print(f"Loaded {len(corpus['issues'])} issues, "
          f"{len(corpus['pull_requests'])} PRs, "
          f"{len(corpus['comments'])} comments")
    
    # Step 2: Extract
    print("\n[2/6] Extracting entities and claims...")
    extractor = Extractor(use_local_model=False)
    memory = extractor.extract_from_corpus(corpus, use_simple_rules=True)
    
    extraction_stats = extractor.validate_extraction(memory)
    print(f"Extracted {extraction_stats['total_entities']} entities, "
          f"{extraction_stats['total_claims']} claims, "
          f"{extraction_stats['total_evidence']} evidence items")
    
    # Step 3: Deduplicate
    print("\n[3/6] Deduplicating and canonicalizing...")
    
    entity_dedup = EntityDeduplicator(similarity_threshold=0.85)
    memory, entity_merges = entity_dedup.deduplicate_entities(memory)
    print(f"Merged {len(entity_merges)} entity groups")
    
    claim_dedup = ClaimDeduplicator(similarity_threshold=0.90)
    memory, claim_merges = claim_dedup.deduplicate_claims(memory)
    print(f"Merged {len(claim_merges)} claim groups")
    
    # Canonicalize names
    Canonicalizer.canonicalize_names(memory)
    
    # Resolve conflicts
    conflicts = Canonicalizer.resolve_conflicts(memory)
    print(f"Resolved {len(conflicts)} conflicts")
    
    # Add merge records
    memory.merges = {m.merge_id: m for m in entity_merges + claim_merges}
    
    # Update statistics
    memory.total_evidence_items = sum(len(c.evidence) for c in memory.claims.values())
    memory.last_updated = datetime.utcnow()
    
    # Step 4: Store
    print("\n[4/6] Storing memory graph...")
    output_dir_path = Path(output_dir)
    output_dir_path.mkdir(parents=True, exist_ok=True)
    
    store = MemoryGraphStore(str(output_dir_path / "memory_graph.db"))
    store.save_memory_graph(memory)
    
    # Export to JSON
    json_path = output_dir_path / "memory_graph.json"
    store.export_to_json(str(json_path))
    print(f"Stored memory graph in database and JSON")
    
    # Step 5: Retrieve & Demo
    print("\n[5/6] Testing retrieval...")
    retriever = Retriever(memory)
    
    # Sample queries
    queries = [
        "Who fixed bugs?",
        "What are the main features discussed?",
        "Who are the key contributors?"
    ]
    
    retrieved_contexts = []
    for query in queries:
        context = retriever.retrieve(query, top_k=5)
        retrieved_contexts.append(context)
        
        print(f"\nQuery: '{query}'")
        print(f"  - Matched {len(context.matched_entities)} entities")
        print(f"  - Found {len(context.matched_claims)} claims")
        print(f"  - Confidence: {context.confidence_score:.2f}")
        
        # Show sample grounded claims
        for i, claim in enumerate(context.matched_claims[:2]):
            grounded = retriever.ground_claim(claim)
            print(f"    Claim: {grounded['claim_text'] or f'{grounded['subject']} {grounded['predicate']} {grounded['object']}'}")
            print(f"      Evidence: {len(grounded['supporting_evidence'])} sources")
    
    # Save retrieval examples
    contexts_json = []
    for ctx in retrieved_contexts:
        contexts_json.append({
            'question': ctx.question,
            'matched_entities': [e.name for e in ctx.matched_entities[:5]],
            'matched_claims': len(ctx.matched_claims),
            'confidence': ctx.confidence_score,
            'sources': ctx.sources
        })
    
    with open(output_dir_path / "retrieval_examples.json", 'w') as f:
        json.dump(contexts_json, f, indent=2)
    
    # Step 6: Visualize
    print("\n[6/6] Creating visualizations...")
    visualizer = MemoryGraphVisualizer(memory)
    visualizer.visualize_graph(str(output_dir_path / "graph_visualization.html"))
    
    # Sample entity detail view
    if memory.entities:
        first_entity_id = list(memory.entities.keys())[0]
        visualizer.visualize_entity_details(first_entity_id, 
                                          str(output_dir_path / f"entity_{first_entity_id}.html"))
    
    visualizer.create_dashboard_html(str(output_dir_path / "dashboard.html"))
    
    print("\n" + "=" * 60)
    print("Pipeline Complete!")
    print("=" * 60)
    print(f"\nResults saved to: {output_dir}")
    print("\nKey outputs:")
    print(f"  - Database: {output_dir}/memory_graph.db")
    print(f"  - JSON Export: {output_dir}/memory_graph.json")
    print(f"  - Dashboard: {output_dir}/dashboard.html")
    print(f"  - Graph Visualization: {output_dir}/graph_visualization.html")
    print(f"  - Retrieval Examples: {output_dir}/retrieval_examples.json")
    
    return store


if __name__ == "__main__":
    import argparse
    
    parser = argparse.ArgumentParser(description="Layer10 Memory System Pipeline")
    parser.add_argument("--output", default="data", help="Output directory")
    parser.add_argument("--no-example", action="store_true", help="Don't use example corpus")
    parser.add_argument("--corpus-type", default="github", help="Corpus type")
    
    args = parser.parse_args()
    
    store = run_pipeline(
        corpus_type=args.corpus_type,
        use_example=not args.no_example,
        output_dir=args.output
    )
