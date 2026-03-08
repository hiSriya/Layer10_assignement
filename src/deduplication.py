"""
Deduplication and Canonicalization Module

Handles entity/claim deduplication, merging, canonicalization, and conflict resolution
while maintaining reversibility and audit trails.
"""

import difflib
from typing import List, Dict, Optional, Tuple, Set
from datetime import datetime
import hashlib

from ontology import (
    Entity, Claim, Evidence, EntityType, MemoryGraph,
    MergeRecord, ConflictRecord
)


class EntityDeduplicator:
    """Handles entity deduplication and canonicalization"""
    
    def __init__(self, similarity_threshold: float = 0.85):
        self.similarity_threshold = similarity_threshold
    
    def deduplicate_entities(self, memory: MemoryGraph) -> Tuple[MemoryGraph, List[MergeRecord]]:
        """Find and merge duplicate entities"""
        merge_records = []
        entities_by_type = self._group_by_type(memory.entities)
        
        for entity_type, entities in entities_by_type.items():
            # Find potential duplicates within type
            duplicates = self._find_duplicates(list(entities.values()))
            
            for dup_group in duplicates:
                if len(dup_group) > 1:
                    # Merge group into canonical entity
                    merged = self._merge_entity_group(dup_group, memory)
                    merge_records.append(merged)
        
        return memory, merge_records
    
    def _group_by_type(self, entities: Dict[str, Entity]) -> Dict[str, Dict[str, Entity]]:
        """Group entities by type"""
        groups = {}
        for entity in entities.values():
            entity_type = entity.entity_type.value
            if entity_type not in groups:
                groups[entity_type] = {}
            groups[entity_type][entity.entity_id] = entity
        return groups
    
    def _find_duplicates(self, entities: List[Entity]) -> List[List[Entity]]:
        """Find groups of duplicate entities using similarity"""
        groups = []
        used = set()
        
        for i, entity1 in enumerate(entities):
            if entity1.entity_id in used:
                continue
            
            group = [entity1]
            used.add(entity1.entity_id)
            
            for j, entity2 in enumerate(entities[i+1:], i+1):
                if entity2.entity_id in used:
                    continue
                
                similarity = self._entity_similarity(entity1, entity2)
                if similarity >= self.similarity_threshold:
                    group.append(entity2)
                    used.add(entity2.entity_id)
            
            if len(group) > 1:
                groups.append(group)
        
        return groups
    
    def _entity_similarity(self, e1: Entity, e2: Entity) -> float:
        """Calculate similarity between two entities"""
        if e1.entity_type != e2.entity_type:
            return 0.0
        
        # Check exact match
        if e1.name.lower() == e2.name.lower():
            return 1.0
        
        # Check if one is in other's aliases
        if e2.name.lower() in [alias.lower() for alias in e1.aliases]:
            return 0.95
        if e1.name.lower() in [alias.lower() for alias in e2.aliases]:
            return 0.95
        
        # String similarity
        name_sim = difflib.SequenceMatcher(None, e1.name.lower(), e2.name.lower()).ratio()
        
        # Attribute similarity
        attr_sim = self._attribute_similarity(e1.attributes, e2.attributes)
        
        return 0.7 * name_sim + 0.3 * attr_sim
    
    @staticmethod
    def _attribute_similarity(a1: Dict, a2: Dict) -> float:
        """Calculate similarity between attribute dictionaries"""
        if not a1 or not a2:
            return 0.5
        
        common_keys = set(a1.keys()) & set(a2.keys())
        if not common_keys:
            return 0.0
        
        matches = 0
        for key in common_keys:
            if str(a1[key]).lower() == str(a2[key]).lower():
                matches += 1
        
        return matches / len(common_keys)
    
    def _merge_entity_group(self, entities: List[Entity], 
                           memory: MemoryGraph) -> MergeRecord:
        """Merge a group of entities into canonical"""
        
        # Choose canonical (earliest created, or longest name)
        canonical = max(entities, key=lambda e: (e.created_at, len(e.name)))
        merged_ids = [e.entity_id for e in entities if e.entity_id != canonical.entity_id]
        
        # Update canonical with merged data
        for entity in entities:
            if entity.entity_id != canonical.entity_id:
                # Add to aliases
                canonical.aliases.extend([entity.name] + entity.aliases)
                # Merge attributes
                for key, val in entity.attributes.items():
                    if key not in canonical.attributes:
                        canonical.attributes[key] = val
        
        # Remove duplicates from canonical
        canonical.aliases = list(set(canonical.aliases))
        canonical.merged_ids = merged_ids
        canonical.is_canonical = True
        
        # Update all claims referencing old IDs to point to canonical
        for entity_id in merged_ids:
            for claim in memory.claims.values():
                if claim.subject_id == entity_id:
                    claim.subject_id = canonical.entity_id
                if claim.object_id == entity_id:
                    claim.object_id = canonical.entity_id
            
            # Mark old entity as merged
            if entity_id in memory.entities:
                memory.entities[entity_id].canonical_id = canonical.entity_id
                memory.entities[entity_id].is_canonical = False
        
        # Create merge record
        merge_record = MergeRecord(
            merge_id=self._gen_id(f"merge_{canonical.entity_id}"),
            merged_items=merged_ids,
            canonical_item=canonical.entity_id,
            merge_reason="Duplicate entity deduplication",
            merged_at=datetime.utcnow(),
            reversible=True,
            reverse_data={
                "canonical_id": canonical.entity_id,
                "merged_ids": merged_ids,
                "canonical_snapshot": canonical.dict()
            }
        )
        
        return merge_record
    
    @staticmethod
    def _gen_id(base: str) -> str:
        """Generate deterministic ID"""
        return hashlib.md5(base.encode()).hexdigest()[:12]


class ClaimDeduplicator:
    """Handles claim deduplication"""
    
    def __init__(self, similarity_threshold: float = 0.90):
        self.similarity_threshold = similarity_threshold
    
    def deduplicate_claims(self, memory: MemoryGraph) -> Tuple[MemoryGraph, List[MergeRecord]]:
        """Find and merge duplicate claims"""
        merge_records = []
        
        # Group claims by subject, predicate, object
        claim_groups = self._group_claims(memory.claims)
        
        for (subject, pred, obj), claims in claim_groups.items():
            if len(claims) > 1:
                # Merge duplicate claims
                merged = self._merge_claim_group(claims, memory)
                merge_records.append(merged)
        
        return memory, merge_records
    
    def _group_claims(self, claims: Dict[str, Claim]) -> Dict[Tuple, List[Claim]]:
        """Group claims by subject, predicate, object"""
        groups = {}
        
        for claim in claims.values():
            key = (claim.subject_id, claim.predicate, claim.object_id)
            if key not in groups:
                groups[key] = []
            groups[key].append(claim)
        
        return groups
    
    def _merge_claim_group(self, claims: List[Claim], 
                          memory: MemoryGraph) -> MergeRecord:
        """Merge duplicate claims, combining evidence"""
        
        # Choose canonical (highest confidence)
        canonical = max(claims, key=lambda c: (c.confidence, c.created_at))
        merged_ids = [c.claim_id for c in claims if c.claim_id != canonical.claim_id]
        
        # Combine evidence from all claims
        all_evidence = []
        for claim in claims:
            all_evidence.extend(claim.evidence)
        
        # Deduplicate evidence
        canonical.evidence = self._deduplicate_evidence(all_evidence)
        
        # Update confidence based on evidence count
        canonical.confidence = min(1.0, 0.5 + len(canonical.evidence) * 0.1)
        
        # Remove old claims
        for claim_id in merged_ids:
            if claim_id in memory.claims:
                del memory.claims[claim_id]
        
        # Create merge record
        merge_record = MergeRecord(
            merge_id=self._gen_id(f"merge_{canonical.claim_id}"),
            merged_items=merged_ids,
            canonical_item=canonical.claim_id,
            merge_reason="Duplicate claim deduplication",
            merged_at=datetime.utcnow()
        )
        
        return merge_record
    
    @staticmethod
    def _deduplicate_evidence(evidence_list: List[Evidence]) -> List[Evidence]:
        """Remove duplicate evidence items"""
        unique = {}
        
        for evidence in evidence_list:
            key = (evidence.source_id, evidence.offset_start, evidence.offset_end)
            if key not in unique:
                unique[key] = evidence
            else:
                # Keep evidence with higher confidence
                if evidence.confidence > unique[key].confidence:
                    unique[key] = evidence
        
        return list(unique.values())
    
    @staticmethod
    def _gen_id(base: str) -> str:
        """Generate deterministic ID"""
        return hashlib.md5(base.encode()).hexdigest()[:12]


class Canonicalizer:
    """Manages canonicalization and normalization"""
    
    @staticmethod
    def canonicalize_names(memory: MemoryGraph) -> None:
        """Normalize entity names and aliases"""
        for entity in memory.entities.values():
            entity.name = Canonicalizer._normalize_string(entity.name)
            entity.aliases = [Canonicalizer._normalize_string(a) for a in entity.aliases]
    
    @staticmethod
    def _normalize_string(s: str) -> str:
        """Normalize a string"""
        # Remove extra whitespace
        s = ' '.join(s.split())
        # Convert to title case for names
        if len(s) < 30:  # Names typically short
            s = s.title()
        return s
    
    @staticmethod
    def resolve_conflicts(memory: MemoryGraph) -> List[ConflictRecord]:
        """Resolve conflicting claims"""
        conflicts = []
        
        # Find claims with same subject/object but different predicates
        claim_pairs = Canonicalizer._find_contradictory_claims(memory.claims)
        
        for claim1, claim2 in claim_pairs:
            # Resolve based on confidence and evidence recency
            winner = claim1 if claim1.confidence > claim2.confidence else claim2
            
            conflict = ConflictRecord(
                conflict_id=hashlib.md5(
                    f"{claim1.claim_id}_{claim2.claim_id}".encode()
                ).hexdigest()[:12],
                entities_or_claims=[claim1.claim_id, claim2.claim_id],
                resolution="confidence_based",
                resolved_to=winner.claim_id,
                resolved_at=datetime.utcnow()
            )
            conflicts.append(conflict)
            memory.conflicts[conflict.conflict_id] = conflict
        
        return conflicts
    
    @staticmethod
    def _find_contradictory_claims(claims: Dict[str, Claim]) -> List[Tuple[Claim, Claim]]:
        """Find potentially contradictory claims"""
        contradictions = []
        claims_list = list(claims.values())
        
        for i, claim1 in enumerate(claims_list):
            for claim2 in claims_list[i+1:]:
                # Same subjects/objects but different predicates might conflict
                if (claim1.subject_id == claim2.subject_id and
                    claim1.object_id == claim2.object_id and
                    claim1.predicate != claim2.predicate):
                    # Could be conflicting, depend on predicate types
                    contradictions.append((claim1, claim2))
        
        return contradictions
