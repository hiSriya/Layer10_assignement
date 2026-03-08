"""
Retrieval and Grounding Module

Implements retrieval of relevant memory items for queries with proper grounding
and evidence citation.
"""

from typing import List, Dict, Optional, Set
from datetime import datetime
import math

from ontology import (
    Entity, Claim, Evidence, EntityType, RelationType,
    RetrievalContext, MemoryGraph
)


class Retriever:
    """Retrieves and grounds context from memory graph"""
    
    def __init__(self, memory: MemoryGraph):
        self.memory = memory
        self.build_indexes()
    
    def build_indexes(self) -> None:
        """Build search indexes"""
        self.entity_name_index = {}
        self.entity_text_index = {}
        
        for entity in self.memory.entities.values():
            # Name index
            key = entity.name.lower()
            if key not in self.entity_name_index:
                self.entity_name_index[key] = []
            self.entity_name_index[key].append(entity)
            
            # Alias index
            for alias in entity.aliases:
                key = alias.lower()
                if key not in self.entity_name_index:
                    self.entity_name_index[key] = []
                if entity not in self.entity_name_index[key]:
                    self.entity_name_index[key].append(entity)
    
    def retrieve(self, question: str, top_k: int = 10, 
                min_confidence: float = 0.0) -> RetrievalContext:
        """Retrieve relevant context for a question"""
        context = RetrievalContext(question=question)
        
        # Parse question for entity mentions and predicates
        entities = self._extract_entities_from_question(question)
        context.matched_entities = entities[:top_k]
        
        # Find related claims
        claims = self._find_related_claims(entities, min_confidence)
        context.matched_claims = claims[:top_k]
        
        # Collect evidence
        all_evidence = []
        for claim in claims:
            all_evidence.extend(claim.evidence)
        
        # Rank evidence
        ranked_evidence = self._rank_evidence(all_evidence, question)
        context.ranked_evidence = ranked_evidence[:top_k]
        
        # Calculate overall confidence
        if context.matched_claims:
            context.confidence_score = sum(
                c.confidence for c in context.matched_claims
            ) / len(context.matched_claims)
        
        # Collect unique sources
        context.sources = list(set(e.source_id for e in context.ranked_evidence))
        
        return context
    
    def _extract_entities_from_question(self, question: str) -> List[Entity]:
        """Extract entity references from question"""
        matches = []
        question_lower = question.lower()
        
        # Search by name and aliases
        for entity in self.memory.entities.values():
            score = 0.0
            
            # Exact match
            if entity.name.lower() in question_lower:
                score = 1.0
            
            # Partial match
            elif any(alias.lower() in question_lower for alias in entity.aliases):
                score = 0.8
            
            # Fuzzy match
            elif self._fuzzy_match(entity.name, question_lower):
                score = 0.5
            
            if score > 0:
                matches.append((entity, score))
        
        # Sort by score
        matches.sort(key=lambda x: -x[1])
        return [entity for entity, _ in matches]
    
    def _find_related_claims(self, entities: List[Entity], 
                            min_confidence: float) -> List[Claim]:
        """Find claims related to entities"""
        related_claims = []
        entity_ids = {e.entity_id for e in entities}
        
        for claim in self.memory.claims.values():
            # Check if entity is subject or object
            if claim.subject_id in entity_ids or claim.object_id in entity_ids:
                if claim.confidence >= min_confidence and claim.is_current:
                    related_claims.append(claim)
        
        # Sort by confidence
        related_claims.sort(key=lambda c: -c.confidence)
        return related_claims
    
    def _rank_evidence(self, evidence_list: List[Evidence], 
                      question: str) -> List[Evidence]:
        """Rank evidence by relevance"""
        scores = []
        
        for evidence in evidence_list:
            score = self._evidence_relevance(evidence, question)
            scores.append((evidence, score))
        
        scores.sort(key=lambda x: -x[1])
        return [ev for ev, _ in scores]
    
    def _evidence_relevance(self, evidence: Evidence, question: str) -> float:
        """Calculate evidence relevance score"""
        score = 0.0
        
        # Confidence
        score += evidence.confidence * 0.3
        
        # Recency (recent evidence is more relevant)
        from datetime import datetime
        now = datetime.utcnow()
        ev_time = evidence.timestamp
        
        # Handle timezone-aware datetime
        if ev_time.tzinfo is not None:
            now = datetime.now(ev_time.tzinfo)
        
        age_days = (now - ev_time).days
        recency = max(0, 1.0 - age_days / 365)
        score += recency * 0.3
        
        # Text relevance
        excerpt_lower = evidence.excerpt.lower()
        question_lower = question.lower()
        
        # Keyword matching
        question_words = set(question_lower.split())
        excerpt_words = set(excerpt_lower.split())
        overlap = len(question_words & excerpt_words) / max(len(question_words), 1)
        score += overlap * 0.4
        
        return score
    
    @staticmethod
    def _fuzzy_match(text: str, query: str, threshold: float = 0.7) -> bool:
        """Simple fuzzy matching"""
        text_lower = text.lower()
        words = text_lower.split()
        
        for word in words:
            if query in word or word in query:
                return True
        
        return False
    
    def ground_claim(self, claim: Claim) -> Dict:
        """Ground a claim with its supporting evidence"""
        return {
            'claim_id': claim.claim_id,
            'claim_text': claim.claim_text,
            'confidence': claim.confidence,
            'subject': self.memory.entities.get(claim.subject_id).name 
                       if claim.subject_id in self.memory.entities else claim.subject_id,
            'predicate': claim.predicate.value,
            'object': self.memory.entities.get(claim.object_id).name 
                     if claim.object_id in self.memory.entities else claim.object_id,
            'supporting_evidence': [
                self._format_evidence(ev) for ev in claim.evidence
            ],
            'evidence_count': len(claim.evidence)
        }
    
    @staticmethod
    def _format_evidence(evidence: Evidence) -> Dict:
        """Format evidence for presentation"""
        return {
            'source_id': evidence.source_id,
            'source_type': evidence.source_type.value,
            'excerpt': evidence.excerpt,
            'url': evidence.url,
            'timestamp': evidence.timestamp.isoformat(),
            'confidence': evidence.confidence,
            'offset': f"{evidence.offset_start}-{evidence.offset_end}"
        }


class ContextAggregator:
    """Aggregates and expands context"""
    
    def __init__(self, memory: MemoryGraph):
        self.memory = memory
    
    def expand_context(self, initial_context: RetrievalContext,
                      expansion_depth: int = 1,
                      max_items: int = 50) -> RetrievalContext:
        """Expand context to related entities and claims"""
        
        # Find related entities through claims
        expanded_entities = set(e.entity_id for e in initial_context.matched_entities)
        expanded_claims = set(c.claim_id for c in initial_context.matched_claims)
        
        for depth in range(expansion_depth):
            new_entities = set()
            new_claims = set()
            
            # Expand through claims
            for claim_id in expanded_claims:
                if claim_id in self.memory.claims:
                    claim = self.memory.claims[claim_id]
                    new_entities.add(claim.subject_id)
                    new_entities.add(claim.object_id)
            
            # Find new claims through new entities
            for entity_id in new_entities - expanded_entities:
                for claim in self.memory.claims.values():
                    if (claim.subject_id == entity_id or claim.object_id == entity_id):
                        new_claims.add(claim.claim_id)
            
            expanded_entities.update(new_entities)
            expanded_claims.update(new_claims)
            
            if len(expanded_claims) >= max_items:
                break
        
        # Build expanded context
        expanded_context = RetrievalContext(question=initial_context.question)
        expanded_context.matched_entities = [
            self.memory.entities[eid] for eid in expanded_entities
            if eid in self.memory.entities
        ][:max_items]
        
        expanded_context.matched_claims = [
            self.memory.claims[cid] for cid in expanded_claims
            if cid in self.memory.claims
        ][:max_items]
        
        if expanded_context.matched_claims:
            expanded_context.confidence_score = sum(
                c.confidence for c in expanded_context.matched_claims
            ) / len(expanded_context.matched_claims)
        
        return expanded_context
