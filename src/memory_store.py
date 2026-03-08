"""
Memory Graph Store - Database/persistence layer

Stores and manages the memory graph with support for querying, versioning,
and incremental updates.
"""

import json
import sqlite3
from pathlib import Path
from typing import Dict, List, Optional, Any
from datetime import datetime

from ontology import (
    MemoryGraph, Entity, Claim, Evidence, EntityType, 
    RelationType, SourceType
)


class MemoryGraphStore:
    """Persistent store for memory graphs"""
    
    def __init__(self, db_path: str = "data/memory_graph.db"):
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self.init_db()
    
    def init_db(self) -> None:
        """Initialize database schema"""
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            
            # Entities table
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS entities (
                    entity_id TEXT PRIMARY KEY,
                    entity_type TEXT NOT NULL,
                    name TEXT NOT NULL,
                    aliases TEXT,
                    attributes TEXT,
                    canonical_id TEXT,
                    merged_ids TEXT,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL,
                    is_canonical BOOLEAN DEFAULT 1,
                    version INTEGER DEFAULT 1
                )
            """)
            
            # Claims table
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS claims (
                    claim_id TEXT PRIMARY KEY,
                    subject_id TEXT NOT NULL,
                    predicate TEXT NOT NULL,
                    object_id TEXT NOT NULL,
                    evidence TEXT NOT NULL,
                    confidence REAL,
                    claim_text TEXT,
                    created_at TEXT NOT NULL,
                    valid_from TEXT NOT NULL,
                    valid_until TEXT,
                    is_current BOOLEAN DEFAULT 1,
                    superseded_by TEXT,
                    version INTEGER DEFAULT 1
                )
            """)
            
            # Evidence table
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS evidence (
                    evidence_id TEXT PRIMARY KEY,
                    claim_id TEXT NOT NULL,
                    source_id TEXT NOT NULL,
                    source_type TEXT NOT NULL,
                    excerpt TEXT,
                    url TEXT,
                    offset_start INTEGER,
                    offset_end INTEGER,
                    timestamp TEXT,
                    extracted_at TEXT,
                    line_number INTEGER,
                    confidence REAL,
                    FOREIGN KEY (claim_id) REFERENCES claims(claim_id)
                )
            """)
            
            # Merges table
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS merges (
                    merge_id TEXT PRIMARY KEY,
                    merged_items TEXT NOT NULL,
                    canonical_item TEXT NOT NULL,
                    merge_reason TEXT,
                    merged_by TEXT,
                    merged_at TEXT NOT NULL,
                    reversible BOOLEAN,
                    reverse_data TEXT
                )
            """)
            
            # Create indexes
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_subject ON claims(subject_id)")
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_object ON claims(object_id)")
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_predicate ON claims(predicate)")
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_entity_type ON entities(entity_type)")
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_source ON evidence(source_id)")
            
            conn.commit()
    
    def save_memory_graph(self, memory: MemoryGraph) -> None:
        """Save memory graph to database"""
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            
            # Save entities
            for entity in memory.entities.values():
                cursor.execute("""
                    INSERT OR REPLACE INTO entities
                    (entity_id, entity_type, name, aliases, attributes, canonical_id,
                     merged_ids, created_at, updated_at, is_canonical, version)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """, (
                    entity.entity_id,
                    entity.entity_type.value,
                    entity.name,
                    json.dumps(entity.aliases),
                    json.dumps(entity.attributes),
                    entity.canonical_id,
                    json.dumps(entity.merged_ids),
                    entity.created_at.isoformat(),
                    entity.updated_at.isoformat(),
                    entity.is_canonical,
                    entity.version
                ))
            
            # Save claims
            for claim in memory.claims.values():
                cursor.execute("""
                    INSERT OR REPLACE INTO claims
                    (claim_id, subject_id, predicate, object_id, evidence, confidence,
                     claim_text, created_at, valid_from, valid_until, is_current,
                     superseded_by, version)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """, (
                    claim.claim_id,
                    claim.subject_id,
                    claim.predicate.value,
                    claim.object_id,
                    json.dumps([e.dict() for e in claim.evidence], default=str),
                    claim.confidence,
                    claim.claim_text,
                    claim.created_at.isoformat(),
                    claim.valid_from.isoformat(),
                    claim.valid_until.isoformat() if claim.valid_until else None,
                    claim.is_current,
                    claim.superseded_by,
                    claim.version
                ))
                
                # Save evidence
                for ev in claim.evidence:
                    ev_id = f"{claim.claim_id}_{ev.source_id}"
                    cursor.execute("""
                        INSERT OR REPLACE INTO evidence
                        (evidence_id, claim_id, source_id, source_type, excerpt, url,
                         offset_start, offset_end, timestamp, extracted_at, line_number,
                         confidence)
                        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """, (
                        ev_id,
                        claim.claim_id,
                        ev.source_id,
                        ev.source_type.value,
                        ev.excerpt,
                        ev.url,
                        ev.offset_start,
                        ev.offset_end,
                        ev.timestamp.isoformat(),
                        ev.extracted_at.isoformat(),
                        ev.line_number,
                        ev.confidence
                    ))
            
            # Save merges
            for merge in memory.merges.values():
                cursor.execute("""
                    INSERT OR REPLACE INTO merges
                    (merge_id, merged_items, canonical_item, merge_reason, merged_by,
                     merged_at, reversible, reverse_data)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """, (
                    merge.merge_id,
                    json.dumps(merge.merged_items),
                    merge.canonical_item,
                    merge.merge_reason,
                    merge.merged_by,
                    merge.merged_at.isoformat(),
                    merge.reversible,
                    json.dumps(merge.reverse_data)
                ))
            
            conn.commit()
    
    def load_memory_graph(self) -> MemoryGraph:
        """Load memory graph from database"""
        memory = MemoryGraph()
        
        with sqlite3.connect(self.db_path) as conn:
            conn.row_factory = sqlite3.Row
            cursor = conn.cursor()
            
            # Load entities
            cursor.execute("SELECT * FROM entities")
            for row in cursor.fetchall():
                entity = Entity(
                    entity_id=row['entity_id'],
                    entity_type=EntityType[row['entity_type'].upper()],
                    name=row['name'],
                    aliases=json.loads(row['aliases']) if row['aliases'] else [],
                    attributes=json.loads(row['attributes']) if row['attributes'] else {},
                    canonical_id=row['canonical_id'],
                    merged_ids=json.loads(row['merged_ids']) if row['merged_ids'] else [],
                    created_at=datetime.fromisoformat(row['created_at']),
                    updated_at=datetime.fromisoformat(row['updated_at']),
                    is_canonical=bool(row['is_canonical']),
                    version=row['version']
                )
                memory.entities[entity.entity_id] = entity
            
            # Load claims
            cursor.execute("SELECT * FROM claims")
            for row in cursor.fetchall():
                evidence_data = json.loads(row['evidence'])
                evidence_list = [
                    Evidence(**ev) for ev in evidence_data
                ]
                
                claim = Claim(
                    claim_id=row['claim_id'],
                    subject_id=row['subject_id'],
                    predicate=RelationType[row['predicate'].upper()],
                    object_id=row['object_id'],
                    evidence=evidence_list,
                    confidence=row['confidence'],
                    claim_text=row['claim_text'],
                    created_at=datetime.fromisoformat(row['created_at']),
                    valid_from=datetime.fromisoformat(row['valid_from']),
                    valid_until=datetime.fromisoformat(row['valid_until']) if row['valid_until'] else None,
                    is_current=bool(row['is_current']),
                    superseded_by=row['superseded_by'],
                    version=row['version']
                )
                memory.claims[claim.claim_id] = claim
        
        return memory
    
    def query_entities_by_type(self, entity_type: EntityType) -> List[Entity]:
        """Query entities by type"""
        memory = self.load_memory_graph()
        return [e for e in memory.entities.values() if e.entity_type == entity_type]
    
    def query_claims_by_subject(self, subject_id: str) -> List[Claim]:
        """Query claims by subject"""
        memory = self.load_memory_graph()
        return [c for c in memory.claims.values() if c.subject_id == subject_id]
    
    def query_claims_by_predicate(self, predicate: RelationType) -> List[Claim]:
        """Query claims by predicate type"""
        memory = self.load_memory_graph()
        return [c for c in memory.claims.values() if c.predicate == predicate]
    
    def query_evidence_by_source(self, source_id: str) -> List[Evidence]:
        """Query all evidence from a source"""
        with sqlite3.connect(self.db_path) as conn:
            conn.row_factory = sqlite3.Row
            cursor = conn.cursor()
            
            cursor.execute(
                "SELECT * FROM evidence WHERE source_id = ?",
                (source_id,)
            )
            
            evidence_list = []
            for row in cursor.fetchall():
                evidence_list.append(Evidence(
                    source_id=row['source_id'],
                    source_type=SourceType[row['source_type'].upper()],
                    excerpt=row['excerpt'],
                    url=row['url'],
                    offset_start=row['offset_start'],
                    offset_end=row['offset_end'],
                    timestamp=datetime.fromisoformat(row['timestamp']),
                    extracted_at=datetime.fromisoformat(row['extracted_at']),
                    line_number=row['line_number'],
                    confidence=row['confidence']
                ))
            
            return evidence_list
    
    def export_to_json(self, output_path: str) -> None:
        """Export memory graph to JSON"""
        memory = self.load_memory_graph()
        
        data = {
            'entities': {k: v.dict() for k, v in memory.entities.items()},
            'claims': {k: v.dict() for k, v in memory.claims.items()},
            'metadata': {
                'created_at': memory.created_at.isoformat(),
                'last_updated': memory.last_updated.isoformat(),
                'extraction_version': memory.extraction_version,
                'ontology_version': memory.ontology_version,
                'corpus_name': memory.corpus_name,
                'total_evidence_items': memory.total_evidence_items
            }
        }
        
        with open(output_path, 'w') as f:
            json.dump(data, f, indent=2, default=str)
