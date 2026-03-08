# Layer10 Considerations - Adapting to Production Environment

## Executive Summary

This document outlines how the Layer10 memory system, demonstrated on GitHub Issues, would be adapted for Layer10's target environment of email, Slack/Teams, docs, and structured systems like Jira/Linear.

## 1. Corpus Characteristics & Extraction

### GitHub (Current Implementation)

**Strengths:**
- Structured metadata (issue state, assignees, labels, timestamps)
- Clear hierarchy (repo → issue/PR → comment)
- Built-in identity resolution (GitHub usernames)
- Immutable history (edits tracked)

**Ontology:**
```
Entities: PERSON, ISSUE, PR, COMPONENT, LABEL, TEAM, PROJECT
Claims: AUTHOR_OF, ASSIGNED_TO, LABELS, REFERENCES, BLOCKS, DEPENDS_ON
```

### Email → Adapted Ontology

**Key Challenges:**
- Unstructured text with complex quoting/forwarding
- Identity sprawl (firstname@company, first.last@company, etc.)
- Thread fragmentation across systems
- Forwarding creates duplicate content
- Deletions/redactions common

**Extraction Changes:**
```
Entities: 
  + EMAIL_THREAD, EMAIL_MESSAGE (new)
  + PERSON (enhanced with email addresses, LDAP mapping)
  + DECISION, ACTION_ITEM (extracted from text)

Claims:
  + FORWARDED_TO, REPLIED_TO, IN_THREAD
  + DECISION_MADE_AT, ACTION_ASSIGNED_TO
  + PERSON_MENTIONED (via name/email regex)
```

**Identity Resolution:**
- Unified person entity from multiple email addresses
- LDAP/directory integration for canonical names
- Alias tracking (Mary Smith = mary.smith@company.com = msmith@internal.com)
- Confidence scores for uncertain matches

**Extraction Process:**
1. Parse email headers (From, To, CC, BCC, Date, Message-ID, In-Reply-To)
2. Extract quoted text boundaries ("> " pattern recognition)
3. Identify forwarding chains
4. Extract decisions and action items using patterns or NLP
5. Link to external entities (Jira tickets, URLs, people)

### Slack/Teams → Adapted Ontology

**Key Challenges:**
- Ephemeral nature (users delete messages, threads disappear)
- Structured reactions but unstructured content
- User mentions (@user) but identity resolution already done
- Channel reorganizations and renames
- Multiple workspaces/teams

**Extraction Changes:**
```
Entities:
  + SLACK_WORKSPACE, SLACK_CHANNEL, SLACK_MESSAGE, SLACK_THREAD
  + MESSAGE_REACTION (emoji reactions as entities)
  
Claims:
  + REACTED_WITH (person → emoji on message)
  + IN_CHANNEL, THREADED_IN, REPLIED_TO
  + MENTIONED, REFERENCED
```

**Key Differences from Email:**
- Reactions provide sentiment/agreement signals
- Threading is first-class (not threaded = separate thread per message)
- User presence/status can inform temporal context
- Channels themselves are entities (team organization)

**Extraction Process:**
1. Stream messages from API (not batch like email)
2. Parse markdown and mentions
3. Extract emoji reactions as implicit claims
4. Track message edits as version history
5. Handle deletions with anonymization

### Jira/Linear → Structured Fusion

**Key Strengths:**
- Audit log is authoritative (no "truth" ambiguity)
- Structured transitions (Open → In Progress → Done)
- Relationships explicit (blocks, depends_on, duplicates)
- Custom fields for domain-specific data

**Ontology Enhancement:**
```
Entities:
  + TICKET, EPIC, SPRINT, VERSION
  + STATUS_TRANSITION (new entity type)
  + COMPONENT (component hierarchy)

Claims:
  + STATUS_CHANGE, ASSIGNEE_CHANGE (implicit from audit)
  + PLANNED_IN, COMPLETED_IN, BLOCKED_BY, DEPENDS_ON
```

**Extraction Guarantees:**
- Extraction is deterministic from audit log
- 100% correctness (structured data, no NLP)
- Time ordering guaranteed
- Identity resolution done by system

## 2. Unstructured + Structured Fusion

### Challenge: Connecting Discussions to Tickets

**Problem:**
- Slack discussion about feature X
- Jira ticket #123 exists for feature X
- Email thread discusses implementation
- Need to unify these as single decision

**Solution: Multi-system Entity Linking**

```
Email Thread → Extract decision/action → Link to Jira ticket
                    ↓
Slack Thread → Extract mentions → Link to same decision
                    ↓
Jira Ticket → Extract status/discussion → Linked evidence
```

### Implementation Approach

1. **Cross-system Entity Recognition:**
   ```python
   class CrossSystemEntityLinker:
       def link_entities(self, 
                        email_entities,
                        slack_entities, 
                        jira_entities):
           # Match on: name similarity, timestamp proximity, 
           # direct mentions, ID patterns
           # Return: canonical entity + confidence
   ```

2. **Evidence Hierarchy:**
   - **Primary**: Structured data (Jira audit log, email headers)
   - **Supporting**: Unstructured discussion (Slack, email body)
   - **Contextual**: Reactions, status indicators

3. **Confidence Calculation:**
   - Structured source = 0.95+ confidence
   - Multiple mentions = increased confidence
   - Cross-system consistency = increased confidence
   - Time gap = decreased confidence

### Example: Product Decision Lifecycle

```
Email Thread (Jan 1):
  Alice: "Let's move to async processing"
  → Extract: DECISION "async_processing"
  → Confidence: 0.7 (unstructured)

Slack Discussion (Jan 2):
  @alice @bob discussing async approach
  → Link to existing decision (same topic)
  → Confidence increases to 0.8

Jira Ticket #456 (Jan 3):
  Status: "In Progress"
  Description: "Implement async processing"
  → Link to decision (exact name match)
  → Confidence: 0.95 (structured + linked)
  
Final Memory:
  DECISION "async_processing"
  - Evidence: Email (decision made), Slack (discussion), 
    Jira #456 (implementation)
  - Confidence: 0.95
  - Timeline: Jan 1 (decision) → Jan 3 (started)
```

## 3. Deduplication Strategy Across Systems

### Entity-Level Deduplication

**People:**
```
Email: mary.smith@company.com
Slack: @mary_smith
Jira: Mary Smith (mary_smith)
Directory: Mary Ann Smith (Employee #12345)

→ Canonical: PERSON "mary-smith"
  Aliases: [mary.smith@company.com, mary_smith, Mary Smith, Mary Ann Smith]
  Links: [email, slack, jira, directory]
```

**Rooms/Channels:**
```
Slack: #backend-team
Jira Project: "Backend"
Email Distribution: backend@company.com

→ Canonical: TEAM "backend"
  Aliases: [#backend-team, Backend, backend@company.com]
```

**Documents/Tickets:**
```
Email Subject: "RFC: Cache invalidation strategy"
Slack Thread: Same discussion started
Jira Epic: "CACHE-101: Caching Infrastructure"
Google Doc: Link shared in Slack

→ Single entity linking all
  Evidence from each source
```

### Claim-Level Deduplication

**Repeated Decisions:**
```
Email (Jan): "Let's use Redis for caching"
Slack (Jan): "Decision: Redis for caching"
Jira (Jan): Status comment: "Decided on Redis"

→ Single claim with 3 supporting evidence items
  Confidence: 0.99 (multiple systems agree)
```

### Artifact-Level Deduplication

**Email Forwarding:**
```
Original: From: alice@company.com, Date: Jan 1
Forwarded: Fwd: [Original] From: bob@company.com, Date: Jan 2
Re-forwarded: Fwd: Fwd: [Original] To: carol@company.com, Date: Jan 3

→ Deduplicate to single artifact
  Maintain chain: ALICE → BOB → CAROL
  Use timestamp from original
```

## 4. Long-Term Memory & Correctness Over Time

### The "Current" vs "Historical" Problem

In dynamic organizations:
- Person roles change (Developer → Manager → Consultant)
- Teams reorganize (Backend Team → Platform Team)
- Decisions get reversed (use Redis → use Memcached → use Redis again)
- Issues move between projects

**Solution: Versioned Claims with Temporal Validity**

```python
class TemporalClaim:
    claim_id: str
    subject_id: str
    predicate: str
    object_id: str
    evidence: List[Evidence]
    
    valid_from: datetime      # When claim became true
    valid_until: Optional[datetime]  # When claim stopped being true
    is_current: bool          # Is this the current state?
    superseded_by: Optional[str]  # Newer claim that replaces this
```

**Example: Team Membership Change**

```
Time: Jan 1, 2024
Claim: PERSON "alice" MEMBER_OF TEAM "backend"
valid_from: 2024-01-01
valid_until: None
is_current: True
Evidence: Jira audit log entry, organizational chart

↓ (6 months pass)

Time: Jul 1, 2024  
Claim: PERSON "alice" MEMBER_OF TEAM "platform"
valid_from: 2024-07-01
valid_until: None
is_current: True
superseded_by: None

Previous claim becomes:
is_current: False
valid_until: 2024-07-01
superseded_by: new_claim_id
```

### Handling Deletion & Redaction

**Email Compliance:**
```
Original email from alice@company.com:
  Subject: Salary discussion
  
Employee leaves company → Privacy deletion requested

Actions:
1. Mark evidence as REDACTED (not deleted, for audit)
2. Remove claims that relied ONLY on this evidence
3. Keep claims with other supporting evidence
4. Track: WHO deleted, WHEN, REASON
```

**Implementation:**
```python
class RedactionAudit:
    redacted_source_id: str
    redaction_reason: str
    redacted_by: str
    redacted_at: datetime
    claims_affected: List[str]
    
    # Queries on this source will return empty
    # But audit trail preserved
```

### Incremental Updates Without Reprocessing

**Problem:**
- Original ontology: No STATUS_CHANGE entities
- 6 months later: Add STATUS_CHANGE entities
- Can't reprocess all historical data (cost, API limits)

**Solution: Lazy Backfilling**

```python
class LazyBackfill:
    # When schema version incremented:
    # 1. Mark old claims as version v1
    # 2. On query, check if newer extraction exists
    # 3. Backfill on-demand for frequently-queried items
    # 4. Cache results
    
    def get_claims(self, subject_id):
        # Returns best of:
        # - v2 claims (new schema)
        # - v1 claims with v2 fallback
        # - Both if analysis needed
```

## 5. Permissions & Access Control

### Source-Based Filtering

**Principle:**
Users only see memory grounded in sources they can access

**Implementation:**

```python
class PermissionFilter:
    def filter_claims(self, 
                     claims: List[Claim],
                     user_id: str) -> List[Claim]:
        # For each claim, check if user can access
        # ANY of its supporting evidence sources
        
        allowed = []
        for claim in claims:
            for evidence in claim.evidence:
                if can_access(evidence.source_id, user_id):
                    allowed.append(claim)
                    break  # Don't re-add
        return allowed
    
    def can_access(self, source_id: str, user_id: str) -> bool:
        # Check: Is email/message/ticket visible to this user?
        # For Jira: Check project permissions
        # For Slack: Check channel membership
        # For Email: Check recipient list
        pass
```

### Evidence Masking

```python
class MaskedEvidence:
    def mask_for_user(self, 
                     evidence: Evidence,
                     user_id: str) -> Optional[Evidence]:
        if not can_access(evidence.source_id, user_id):
            return None
        
        # Or partial mask:
        if is_sensitive(evidence):
            evidence.excerpt = "[REDACTED]"
            evidence.confidence = 0.0  # Can't verify
            return evidence
        
        return evidence
```

## 6. Operational Reality

### Scaling Considerations

**Volume:**
- 10K+ employees × 100 messages/day × 250 days/year = 250M messages/year
- 10K issues × comments/edits = 100K+ artifacts/day

**Storage:**
- Average evidence: 200 bytes → 50GB/year raw
- Deduplicated + compressed: ~10GB/year
- Metadata + indices: ~5GB/year

**Processing:**
- Real-time extraction: 100-1000 messages/sec
- Batch deduplication: 1-2x/day
- Lazy backfill: Background jobs

### Cost Optimization

**LLM Calls (if using models):**
```
Option 1: Cache extraction per message
- First time: LLM call for any new message
- Repeated messages: Return cached extraction
- Cost: Depends on dedup ratio (estimated 80-90% of email is duplicates)

Option 2: Offline processing
- Batch process every 6 hours
- Use cheaper batch APIs
- Cost: ~$0.01 per 1K tokens
- 100M messages × 500 tokens avg = 50B tokens/year = $500K
```

**Storage Optimization:**
```
- Compress text fields (4:1 compression typical)
- Archive old evidence (>1 year) to cold storage
- Partial dedup at database level (content-addressable)
- Bloom filters for duplicate detection
```

### Incremental Updates

**Architecture:**

```
Message Stream → Queue (Kafka/SQS)
              ↓
        Extraction Service (horizontally scaled)
              ↓
        Local dedup (fast, in-memory)
              ↓
        Insert to graph (atomic transaction)
              ↓
    Background Dedup Job (1-2x daily)
              ↓
    Global Canonicalization
```

**Idempotency:**
```python
def insert_claim(claim: Claim):
    # If claim_id already exists: SKIP
    # If same content, different ID: Merge during background job
    # Guarantees: Multiple insertions = same result
    
    existing = store.get_claim(claim.claim_id)
    if existing:
        return  # Idempotent
    
    store.insert(claim)
```

### Evaluation & Regression Testing

**Quality Metrics:**

```python
class QualityMetrics:
    # During extraction
    extraction_confidence: float  # % of claims with conf > 0.8
    schema_compliance: float  # % valid against ontology
    
    # Post-deduplication
    merge_precision: float  # % of merges correct (human verified sample)
    merge_recall: float  # % of actual duplicates found
    
    # On retrieval
    retrieval_accuracy: float  # % of results relevant to query
    evidence_traceability: float  # % of claims with evidence
    
    # Long-term
    churn_rate: float  # % of claims that change each month
    stale_evidence: float  # % evidence from >1 year ago
```

**Regression Testing:**

```python
def test_corpus(gold_standard: Dict):
    # Gold standard: manually verified extraction for sample
    
    extracted = run_pipeline_v2(corpus)
    
    metrics = compare(extracted, gold_standard)
    
    assert metrics['entity_precision'] >= 0.95
    assert metrics['claim_recall'] >= 0.90
    assert metrics['evidence_completeness'] >= 0.99
    
    # If any drop: Alert, don't deploy
```

### Observability & Monitoring

**Key Dashboards:**

1. **Extraction Health:**
   - Messages processed/sec
   - Extraction error rate
   - Average confidence scores

2. **Memory Quality:**
   - Total entities/claims
   - Duplicates found/merged
   - Merge success rate

3. **Retrieval Performance:**
   - Query latency (p50, p99)
   - Cache hit rate
   - Results per query

4. **Data Quality:**
   - Churn rate (claims changed)
   - Evidence staleness
   - Source coverage (% of messages indexed)

## 7. Proof-of-Concept Path

### Phase 1: Single System (4 weeks)
- Start with Jira (simplest, most structured)
- Implement extraction, dedup, storage
- User feedback on visualization
- Cost: ~$5K (compute + LLM if used)

### Phase 2: Email Integration (6 weeks)
- Add email ontology
- Implement identity resolution
- Email ↔ Jira linking
- User testing with email archives
- Cost: ~$10K (compute)

### Phase 3: Slack Integration (4 weeks)
- Streaming message processing
- Cross-system deduplication
- Real-time linking to decisions
- Cost: ~$8K (streaming infrastructure)

### Phase 4: Production Deployment (8 weeks)
- Permissions layer
- Observability/monitoring
- Performance tuning
- Cost: ~$15K (infrastructure, testing)

**Total: 5 months, ~$40K**

## 8. Success Metrics

After 6 months of deployment:

- **Accuracy**: ≥95% of claims grounded with correct evidence
- **Completeness**: ≥90% of organizational decisions captured
- **Usability**: Users find answer to question in <30 seconds
- **Cost**: <$0.01 per message processed
- **Latency**: Query results in <500ms
- **Adoption**: >50% of employees use system ≥1x/month

## Conclusion

The Layer10 memory system can be successfully deployed across email, Slack, Jira, and other organizational systems by:

1. **Adapting the ontology** for each system's characteristics
2. **Fusion at entity level** across systems through careful linking
3. **Temporal validity tracking** for correctness over time
4. **Permission-aware filtering** for compliance and privacy
5. **Incremental, idempotent operations** for practical scaling

The core architecture remains constant; only the extractors, deduplication strategies, and visualization layers change per system. The result is a unified, queryable view of organizational knowledge that grows more valuable over time.
