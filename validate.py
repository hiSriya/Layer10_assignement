#!/usr/bin/env python3
"""
Validation Script for Layer10 Memory System

Tests all components to ensure they work correctly
"""

import sys
from pathlib import Path
import json

# Add src to path
sys.path.insert(0, str(Path(__file__).parent / 'src'))

def test_imports():
    """Test that all modules can be imported"""
    print("Testing imports...")
    try:
        from ontology import *
        from corpus_loader import GitHubCorpusLoader
        from extraction import Extractor
        from deduplication import EntityDeduplicator, ClaimDeduplicator
        from memory_store import MemoryGraphStore
        from retrieval import Retriever
        from visualization import MemoryGraphVisualizer
        print("  ✓ All imports successful")
        return True
    except Exception as e:
        print(f"  ✗ Import failed: {e}")
        return False


def test_ontology():
    """Test ontology and schema"""
    print("Testing ontology...")
    try:
        from ontology import (
            Entity, Claim, Evidence, EntityType, RelationType, 
            MemoryGraph, SourceType
        )
        
        # Create test entities
        person = Entity(
            entity_id="test_person_1",
            entity_type=EntityType.PERSON,
            name="Alice"
        )
        
        issue = Entity(
            entity_id="test_issue_1",
            entity_type=EntityType.ISSUE,
            name="Fix Bug"
        )
        
        # Create test claim
        evidence = Evidence(
            source_id="test_source_1",
            source_type=SourceType.GITHUB_ISSUE,
            excerpt="Alice fixed the bug",
            offset_start=0,
            offset_end=20
        )
        
        claim = Claim(
            claim_id="test_claim_1",
            subject_id=person.entity_id,
            predicate=RelationType.AUTHOR_OF,
            object_id=issue.entity_id,
            evidence=[evidence]
        )
        
        # Create graph
        memory = MemoryGraph()
        memory.entities[person.entity_id] = person
        memory.entities[issue.entity_id] = issue
        memory.claims[claim.claim_id] = claim
        
        assert len(memory.entities) == 2
        assert len(memory.claims) == 1
        
        print("  ✓ Ontology working")
        return True
    except Exception as e:
        print(f"  ✗ Ontology test failed: {e}")
        return False


def test_extraction():
    """Test extraction pipeline"""
    print("Testing extraction...")
    try:
        from extraction import Extractor
        from corpus_loader import GitHubCorpusLoader
        
        # Create example corpus
        GitHubCorpusLoader.download_public_example("data/test_corpus")
        
        # Load
        loader = GitHubCorpusLoader(output_dir="data/test_corpus")
        corpus = loader.load_corpus()
        
        # Extract
        extractor = Extractor()
        memory = extractor.extract_from_corpus(corpus)
        
        assert len(memory.entities) > 0
        assert len(memory.claims) > 0
        
        print(f"  ✓ Extraction working ({len(memory.entities)} entities, {len(memory.claims)} claims)")
        return True
    except Exception as e:
        print(f"  ✗ Extraction test failed: {e}")
        return False


def test_deduplication():
    """Test deduplication pipeline"""
    print("Testing deduplication...")
    try:
        from deduplication import EntityDeduplicator, ClaimDeduplicator
        from ontology import Entity, Claim, Evidence, EntityType, RelationType, SourceType, MemoryGraph
        
        # Create memory with duplicates
        memory = MemoryGraph()
        
        # Two similar entities
        person1 = Entity(
            entity_id="person_1",
            entity_type=EntityType.PERSON,
            name="Alice Smith"
        )
        
        person2 = Entity(
            entity_id="person_2",
            entity_type=EntityType.PERSON,
            name="Alice Smith",
            aliases=["alice.smith@company.com"]
        )
        
        memory.entities[person1.entity_id] = person1
        memory.entities[person2.entity_id] = person2
        
        # Deduplicate
        dedup = EntityDeduplicator(similarity_threshold=0.85)
        memory, merges = dedup.deduplicate_entities(memory)
        
        assert len(merges) > 0, "Should have found duplicates"
        
        print(f"  ✓ Deduplication working ({len(merges)} merges)")
        return True
    except Exception as e:
        print(f"  ✗ Deduplication test failed: {e}")
        return False


def test_storage():
    """Test memory graph storage"""
    print("Testing storage...")
    try:
        from memory_store import MemoryGraphStore
        from ontology import Entity, Claim, Evidence, EntityType, RelationType, SourceType, MemoryGraph
        
        # Create memory
        memory = MemoryGraph()
        
        person = Entity(
            entity_id="person_1",
            entity_type=EntityType.PERSON,
            name="Alice"
        )
        memory.entities[person.entity_id] = person
        
        issue = Entity(
            entity_id="issue_1",
            entity_type=EntityType.ISSUE,
            name="Bug Fix"
        )
        memory.entities[issue.entity_id] = issue
        
        evidence = Evidence(
            source_id="source_1",
            source_type=SourceType.GITHUB_ISSUE,
            excerpt="test"
        )
        
        claim = Claim(
            claim_id="claim_1",
            subject_id=person.entity_id,
            predicate=RelationType.AUTHOR_OF,
            object_id=issue.entity_id,
            evidence=[evidence]
        )
        memory.claims[claim.claim_id] = claim
        
        # Store
        store = MemoryGraphStore("data/test_store.db")
        store.save_memory_graph(memory)
        
        # Load
        loaded = store.load_memory_graph()
        
        assert len(loaded.entities) == 2
        assert len(loaded.claims) == 1
        
        print("  ✓ Storage working")
        return True
    except Exception as e:
        print(f"  ✗ Storage test failed: {e}")
        return False


def test_retrieval():
    """Test retrieval"""
    print("Testing retrieval...")
    try:
        from memory_store import MemoryGraphStore
        from retrieval import Retriever
        from ontology import Entity, Claim, Evidence, EntityType, RelationType, SourceType, MemoryGraph
        
        # Create memory
        memory = MemoryGraph()
        
        person = Entity(
            entity_id="person_1",
            entity_type=EntityType.PERSON,
            name="Alice"
        )
        memory.entities[person.entity_id] = person
        
        issue = Entity(
            entity_id="issue_1",
            entity_type=EntityType.ISSUE,
            name="Bug Fix"
        )
        memory.entities[issue.entity_id] = issue
        
        evidence = Evidence(
            source_id="source_1",
            source_type=SourceType.GITHUB_ISSUE,
            excerpt="Alice fixed bug"
        )
        
        claim = Claim(
            claim_id="claim_1",
            subject_id=person.entity_id,
            predicate=RelationType.AUTHOR_OF,
            object_id=issue.entity_id,
            evidence=[evidence]
        )
        memory.claims[claim.claim_id] = claim
        
        # Retrieve
        retriever = Retriever(memory)
        context = retriever.retrieve("Who fixed bugs?", top_k=5)
        
        assert len(context.matched_entities) > 0 or len(context.matched_claims) > 0
        
        print(f"  ✓ Retrieval working ({len(context.matched_entities)} entities, {len(context.matched_claims)} claims)")
        return True
    except Exception as e:
        print(f"  ✗ Retrieval test failed: {e}")
        return False


def test_pipeline():
    """Test full pipeline"""
    print("Testing full pipeline...")
    try:
        from pipeline import run_pipeline
        
        store = run_pipeline(use_example=True, output_dir="data/test_output")
        
        print("  ✓ Pipeline working")
        return True
    except Exception as e:
        print(f"  ✗ Pipeline test failed: {e}")
        return False


def main():
    print("\n" + "="*60)
    print("Layer10 Memory System - Validation Tests")
    print("="*60 + "\n")
    
    tests = [
        test_imports,
        test_ontology,
        test_extraction,
        test_deduplication,
        test_storage,
        test_retrieval,
    ]
    
    results = []
    for test in tests:
        results.append(test())
    
    print("\n" + "="*60)
    print(f"Results: {sum(results)}/{len(results)} tests passed")
    print("="*60 + "\n")
    
    if all(results):
        print("✓ All tests passed!")
        return 0
    else:
        print("✗ Some tests failed")
        return 1


if __name__ == "__main__":
    sys.exit(main())
