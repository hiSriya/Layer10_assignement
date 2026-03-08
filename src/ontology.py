"""
Ontology and Schema Definition for Layer10 Memory System

This module defines the entities, relationships, and claims that constitute
the memory graph. The schema is designed to handle GitHub issues/PRs while
being extensible to email, chat, and other structured systems.
"""

from enum import Enum
from typing import List, Optional, Dict, Any
from datetime import datetime
from pydantic import BaseModel, Field


class SourceType(str, Enum):
    """Types of sources for evidence grounding"""
    GITHUB_ISSUE = "github_issue"
    GITHUB_PR = "github_pr"
    GITHUB_COMMENT = "github_comment"
    EMAIL = "email"
    SLACK_MESSAGE = "slack_message"
    JIRA_TICKET = "jira_ticket"
    DOCUMENT = "document"


class EntityType(str, Enum):
    """Entity types in the memory graph"""
    PERSON = "person"
    TEAM = "team"
    PROJECT = "project"
    COMPONENT = "component"
    ISSUE = "issue"
    PULL_REQUEST = "pull_request"
    DECISION = "decision"
    BUG = "bug"
    FEATURE = "feature"
    LABEL = "label"
    REPOSITORY = "repository"


class RelationType(str, Enum):
    """Types of relationships and claims"""
    AUTHOR_OF = "author_of"
    ASSIGNED_TO = "assigned_to"
    MENTIONED_IN = "mentioned_in"
    DEPENDS_ON = "depends_on"
    BLOCKS = "blocks"
    RELATED_TO = "related_to"
    FIXES = "fixes"
    DUPLICATES = "duplicates"
    PARENT_OF = "parent_of"
    PART_OF = "part_of"
    RESOLVES = "resolves"
    REFERENCES = "references"
    CONTRIBUTED_TO = "contributed_to"
    ASSIGNED_LABEL = "assigned_label"
    CHANGED_STATE = "changed_state"
    MERGED_ENTITY = "merged_entity"


class Evidence(BaseModel):
    """Evidence pointing to a specific claim"""
    source_id: str = Field(..., description="Unique ID of the source")
    source_type: SourceType = Field(..., description="Type of source")
    excerpt: str = Field(..., description="Exact text excerpt supporting the claim")
    url: Optional[str] = Field(None, description="URL to the source")
    offset_start: int = Field(0, description="Character offset start")
    offset_end: int = Field(0, description="Character offset end")
    timestamp: datetime = Field(default_factory=datetime.utcnow, description="When the evidence was created")
    extracted_at: datetime = Field(default_factory=datetime.utcnow, description="When evidence was extracted")
    line_number: Optional[int] = Field(None, description="Line number in source")
    confidence: float = Field(default=1.0, ge=0.0, le=1.0, description="Confidence in this evidence")


class Entity(BaseModel):
    """A node in the memory graph representing an entity"""
    entity_id: str = Field(..., description="Unique identifier")
    entity_type: EntityType = Field(..., description="Type of entity")
    name: str = Field(..., description="Primary name/label")
    aliases: List[str] = Field(default_factory=list, description="Alternative names")
    attributes: Dict[str, Any] = Field(default_factory=dict, description="Flexible attributes")
    canonical_id: Optional[str] = Field(None, description="If merged, canonical entity ID")
    merged_ids: List[str] = Field(default_factory=list, description="IDs merged into this entity")
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)
    is_canonical: bool = Field(default=True, description="Whether this is the canonical version")
    version: int = Field(default=1, description="Schema version number")


class Claim(BaseModel):
    """A relationship or statement in the memory graph"""
    claim_id: str = Field(..., description="Unique identifier")
    subject_id: str = Field(..., description="Subject entity ID")
    predicate: RelationType = Field(..., description="Type of relationship")
    object_id: str = Field(..., description="Object entity ID")
    evidence: List[Evidence] = Field(..., description="Evidence supporting this claim")
    confidence: float = Field(default=1.0, ge=0.0, le=1.0, description="Confidence score")
    claim_text: Optional[str] = Field(None, description="Human-readable claim statement")
    created_at: datetime = Field(default_factory=datetime.utcnow)
    valid_from: datetime = Field(default_factory=datetime.utcnow)
    valid_until: Optional[datetime] = Field(None, description="When claim became invalid")
    is_current: bool = Field(default=True)
    superseded_by: Optional[str] = Field(None, description="Newer claim that supersedes this")
    version: int = Field(default=1)


class ConflictRecord(BaseModel):
    """Records conflicting claims or entities"""
    conflict_id: str
    entities_or_claims: List[str] = Field(..., description="IDs of conflicting items")
    resolution: Optional[str] = Field(None, description="How conflict was resolved")
    resolved_to: Optional[str] = Field(None, description="ID of winning item")
    resolved_at: Optional[datetime] = Field(None)


class MergeRecord(BaseModel):
    """Audit trail for entity/claim merges"""
    merge_id: str
    merged_items: List[str] = Field(..., description="Items that were merged")
    canonical_item: str = Field(..., description="The canonical item")
    merge_reason: str = Field(..., description="Why they were merged")
    merged_by: Optional[str] = Field(None, description="User or system that performed merge")
    merged_at: datetime = Field(default_factory=datetime.utcnow)
    reversible: bool = Field(default=True)
    reverse_data: Optional[Dict[str, Any]] = Field(None, description="Data to reverse merge")


class MemoryGraph(BaseModel):
    """Complete memory graph structure"""
    entities: Dict[str, Entity] = Field(default_factory=dict)
    claims: Dict[str, Claim] = Field(default_factory=dict)
    conflicts: Dict[str, ConflictRecord] = Field(default_factory=dict)
    merges: Dict[str, MergeRecord] = Field(default_factory=dict)
    
    # Metadata
    created_at: datetime = Field(default_factory=datetime.utcnow)
    last_updated: datetime = Field(default_factory=datetime.utcnow)
    extraction_version: str = Field(default="1.0")
    ontology_version: str = Field(default="1.0")
    corpus_name: str = Field(default="github")
    total_evidence_items: int = Field(default=0)


class RetrievalContext(BaseModel):
    """Context returned from retrieval"""
    question: str
    matched_entities: List[Entity] = Field(default_factory=list)
    matched_claims: List[Claim] = Field(default_factory=list)
    ranked_evidence: List[Evidence] = Field(default_factory=list)
    confidence_score: float = Field(default=0.0)
    retrieved_at: datetime = Field(default_factory=datetime.utcnow)
    sources: List[str] = Field(default_factory=list, description="Unique source IDs")


# Extraction ontology validation
VALID_ENTITY_RELATIONSHIPS = {
    EntityType.PERSON: [RelationType.AUTHOR_OF, RelationType.ASSIGNED_TO, RelationType.MENTIONED_IN, 
                        RelationType.CONTRIBUTED_TO],
    EntityType.ISSUE: [RelationType.DEPENDS_ON, RelationType.BLOCKS, RelationType.RELATED_TO, 
                       RelationType.DUPLICATES, RelationType.REFERENCES, RelationType.ASSIGNED_LABEL,
                       RelationType.CHANGED_STATE],
    EntityType.PULL_REQUEST: [RelationType.RELATED_TO, RelationType.DEPENDS_ON, RelationType.BLOCKS,
                              RelationType.FIXES],
    EntityType.COMPONENT: [RelationType.PART_OF],
    EntityType.DECISION: [RelationType.REFERENCES, RelationType.RELATED_TO],
}
