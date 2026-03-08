"""
Structured Extraction Pipeline

This module handles extracting typed entities and claims from unstructured sources
using an LLM with a defined schema and grounding requirements.
"""

import json
import re
from typing import List, Dict, Any, Optional, Tuple
from datetime import datetime
from pathlib import Path
import hashlib

from ontology import (
    Entity, Claim, Evidence, EntityType, RelationType, 
    SourceType, MemoryGraph
)


class ExtractionValidator:
    """Validates extracted outputs against schema"""
    
    @staticmethod
    def validate_entity(entity: Dict[str, Any]) -> Tuple[bool, List[str]]:
        """Validate entity structure"""
        errors = []
        
        if not entity.get("entity_id"):
            errors.append("Missing entity_id")
        if not entity.get("entity_type"):
            errors.append("Missing entity_type")
        if not entity.get("name"):
            errors.append("Missing name")
        
        # Validate entity_type
        try:
            EntityType[entity.get("entity_type", "").upper()]
        except KeyError:
            errors.append(f"Invalid entity_type: {entity.get('entity_type')}")
        
        return len(errors) == 0, errors
    
    @staticmethod
    def validate_claim(claim: Dict[str, Any]) -> Tuple[bool, List[str]]:
        """Validate claim structure"""
        errors = []
        
        if not claim.get("claim_id"):
            errors.append("Missing claim_id")
        if not claim.get("subject_id"):
            errors.append("Missing subject_id")
        if not claim.get("object_id"):
            errors.append("Missing object_id")
        if not claim.get("predicate"):
            errors.append("Missing predicate")
        if not claim.get("evidence") or len(claim.get("evidence", [])) == 0:
            errors.append("Claim has no evidence")
        
        # Validate predicate
        try:
            RelationType[claim.get("predicate", "").upper()]
        except KeyError:
            errors.append(f"Invalid predicate: {claim.get('predicate')}")
        
        return len(errors) == 0, errors


class Extractor:
    """Main extraction pipeline"""
    
    def __init__(self, use_local_model: bool = True):
        """Initialize extractor with optional local LLM"""
        self.use_local_model = use_local_model
        self.validator = ExtractionValidator()
        self.extraction_history = []
    
    def extract_from_corpus(self, corpus: Dict[str, List[Dict]], 
                           use_simple_rules: bool = True) -> MemoryGraph:
        """Extract memory graph from corpus"""
        memory = MemoryGraph()
        
        # Process issues
        for issue in corpus.get('issues', []):
            self._extract_from_issue(issue, memory, use_simple_rules)
        
        # Process PRs
        for pr in corpus.get('pull_requests', []):
            self._extract_from_pr(pr, memory, use_simple_rules)
        
        # Process comments
        for comment in corpus.get('comments', []):
            self._extract_from_comment(comment, memory, use_simple_rules)
        
        return memory
    
    def _extract_from_issue(self, issue: Dict, memory: MemoryGraph, 
                           use_simple_rules: bool = True) -> None:
        """Extract entities and claims from an issue"""
        
        # Create evidence record
        evidence = Evidence(
            source_id=f"github_issue_{issue['id']}",
            source_type=SourceType.GITHUB_ISSUE,
            excerpt=issue['title'],
            url=issue.get('url', ''),
            timestamp=datetime.fromisoformat(issue['created_at'].replace('Z', '+00:00')),
            offset_start=0,
            offset_end=len(issue['title'])
        )
        
        # Create issue entity
        issue_entity = Entity(
            entity_id=f"issue_{issue['id']}",
            entity_type=EntityType.ISSUE,
            name=issue['title'],
            attributes={
                "description": issue.get('body', ''),
                "state": issue['state'],
                "comments_count": issue['comments_count'],
                "labels": issue.get('labels', [])
            }
        )
        memory.entities[issue_entity.entity_id] = issue_entity
        
        # Create author entity
        author_entity = Entity(
            entity_id=f"person_{issue['user']}",
            entity_type=EntityType.PERSON,
            name=issue['user'],
            aliases=[issue['user']]
        )
        
        # Check if person already exists
        if author_entity.entity_id not in memory.entities:
            memory.entities[author_entity.entity_id] = author_entity
        else:
            author_entity = memory.entities[author_entity.entity_id]
        
        # Create "authored" claim
        author_claim = Claim(
            claim_id=self._gen_id(f"claim_{issue['id']}_author"),
            subject_id=author_entity.entity_id,
            predicate=RelationType.AUTHOR_OF,
            object_id=issue_entity.entity_id,
            evidence=[evidence],
            confidence=1.0,
            claim_text=f"{issue['user']} authored issue #{issue['id']}"
        )
        memory.claims[author_claim.claim_id] = author_claim
        
        # Process labels as claims
        for label in issue.get('labels', []):
            label_entity = Entity(
                entity_id=f"label_{label.lower()}",
                entity_type=EntityType.LABEL,
                name=label
            )
            
            if label_entity.entity_id not in memory.entities:
                memory.entities[label_entity.entity_id] = label_entity
            
            label_claim = Claim(
                claim_id=self._gen_id(f"claim_{issue['id']}_label_{label}"),
                subject_id=issue_entity.entity_id,
                predicate=RelationType.ASSIGNED_LABEL,
                object_id=label_entity.entity_id,
                evidence=[evidence],
                confidence=0.95
            )
            memory.claims[label_claim.claim_id] = label_claim
        
        # Extract mentions of other entities (simple rule-based)
        if use_simple_rules:
            self._extract_mentions(issue_entity, issue.get('body', ''), evidence, memory)
    
    def _extract_from_pr(self, pr: Dict, memory: MemoryGraph,
                        use_simple_rules: bool = True) -> None:
        """Extract entities and claims from a PR"""
        
        evidence = Evidence(
            source_id=f"github_pr_{pr['id']}",
            source_type=SourceType.GITHUB_PR,
            excerpt=pr['title'],
            url=pr.get('url', ''),
            timestamp=datetime.fromisoformat(pr['created_at'].replace('Z', '+00:00')),
            offset_start=0,
            offset_end=len(pr['title'])
        )
        
        # Create PR entity
        pr_entity = Entity(
            entity_id=f"pr_{pr['id']}",
            entity_type=EntityType.PULL_REQUEST,
            name=pr['title'],
            attributes={
                "description": pr.get('body', ''),
                "state": pr['state'],
                "merged": pr.get('merged', False),
                "merged_at": pr.get('merged_at'),
                "labels": pr.get('labels', [])
            }
        )
        memory.entities[pr_entity.entity_id] = pr_entity
        
        # Create author entity
        author_entity = Entity(
            entity_id=f"person_{pr['user']}",
            entity_type=EntityType.PERSON,
            name=pr['user'],
            aliases=[pr['user']]
        )
        
        if author_entity.entity_id not in memory.entities:
            memory.entities[author_entity.entity_id] = author_entity
        
        # Author claim
        author_claim = Claim(
            claim_id=self._gen_id(f"claim_{pr['id']}_author"),
            subject_id=author_entity.entity_id,
            predicate=RelationType.AUTHOR_OF,
            object_id=pr_entity.entity_id,
            evidence=[evidence],
            confidence=1.0
        )
        memory.claims[author_claim.claim_id] = author_claim
    
    def _extract_from_comment(self, comment: Dict, memory: MemoryGraph,
                             use_simple_rules: bool = True) -> None:
        """Extract entities and claims from a comment"""
        
        issue_id = comment.get('issue_id')
        if not issue_id:
            return
        
        evidence = Evidence(
            source_id=f"github_comment_{comment['comment_id']}",
            source_type=SourceType.GITHUB_COMMENT,
            excerpt=comment['body'][:200],
            url=comment.get('url', ''),
            timestamp=datetime.fromisoformat(comment['created_at'].replace('Z', '+00:00')),
            offset_start=0,
            offset_end=min(200, len(comment['body']))
        )
        
        # Create or get issue entity
        issue_entity_id = f"issue_{issue_id}"
        if issue_entity_id not in memory.entities:
            # Create minimal issue entity
            memory.entities[issue_entity_id] = Entity(
                entity_id=issue_entity_id,
                entity_type=EntityType.ISSUE,
                name=f"Issue #{issue_id}",
                attributes={}
            )
        
        # Create author entity
        author_entity = Entity(
            entity_id=f"person_{comment['user']}",
            entity_type=EntityType.PERSON,
            name=comment['user'],
            aliases=[comment['user']]
        )
        
        if author_entity.entity_id not in memory.entities:
            memory.entities[author_entity.entity_id] = author_entity
        
        # Create mentioned claim
        mention_claim = Claim(
            claim_id=self._gen_id(f"claim_comment_{comment['comment_id']}"),
            subject_id=author_entity.entity_id,
            predicate=RelationType.MENTIONED_IN,
            object_id=issue_entity_id,
            evidence=[evidence],
            confidence=0.9
        )
        memory.claims[mention_claim.claim_id] = mention_claim
    
    def _extract_mentions(self, entity: Entity, text: str, 
                         evidence: Evidence, memory: MemoryGraph) -> None:
        """Extract entity mentions using simple rules"""
        
        # Look for issue references like #123
        issue_refs = re.findall(r'#(\d+)', text)
        for issue_num in issue_refs:
            ref_entity_id = f"issue_{issue_num}"
            
            # Create reference claim
            ref_claim = Claim(
                claim_id=self._gen_id(f"claim_{entity.entity_id}_refs_{issue_num}"),
                subject_id=entity.entity_id,
                predicate=RelationType.REFERENCES,
                object_id=ref_entity_id,
                evidence=[evidence],
                confidence=0.85
            )
            memory.claims[ref_claim.claim_id] = ref_claim
        
        # Look for person mentions like @username
        person_refs = re.findall(r'@([a-zA-Z0-9_-]+)', text)
        for person in person_refs:
            person_entity_id = f"person_{person}"
            
            if person_entity_id not in memory.entities:
                memory.entities[person_entity_id] = Entity(
                    entity_id=person_entity_id,
                    entity_type=EntityType.PERSON,
                    name=person,
                    aliases=[person]
                )
            
            mention_claim = Claim(
                claim_id=self._gen_id(f"claim_{entity.entity_id}_mentions_{person}"),
                subject_id=entity.entity_id,
                predicate=RelationType.MENTIONED_IN,
                object_id=person_entity_id,
                evidence=[evidence],
                confidence=0.8
            )
            memory.claims[mention_claim.claim_id] = mention_claim
    
    @staticmethod
    def _gen_id(base: str) -> str:
        """Generate deterministic ID from base string"""
        return hashlib.md5(base.encode()).hexdigest()[:12]
    
    def validate_extraction(self, memory: MemoryGraph) -> Dict[str, Any]:
        """Validate extraction quality"""
        stats = {
            "total_entities": len(memory.entities),
            "total_claims": len(memory.claims),
            "total_evidence": sum(len(c.evidence) for c in memory.claims.values()),
            "entity_types": {},
            "predicate_types": {},
            "validation_errors": []
        }
        
        # Count entity types
        for entity in memory.entities.values():
            entity_type = entity.entity_type.value
            stats["entity_types"][entity_type] = stats["entity_types"].get(entity_type, 0) + 1
        
        # Count predicates
        for claim in memory.claims.values():
            pred = claim.predicate.value
            stats["predicate_types"][pred] = stats["predicate_types"].get(pred, 0) + 1
        
        return stats
