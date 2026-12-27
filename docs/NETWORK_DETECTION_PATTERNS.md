# TruClaim — Network Detection Patterns

**Phase:** 12 (Graph-Based Fraud Network Analysis)
**Implementation:** `backend/app/engines/graph/analyzer.py`

## Implemented Patterns

| Pattern Type | Description | Default Threshold |
|---|---|---|
| `shared_provider_concentration` | Provider linked to multiple distinct patients and elevated hospitalization claim volume. | `>= 3` patients and `>= 4` claims |
| `repeated_patient_provider_billing` | Same patient-provider pair appearing repeatedly across distinct hospitalization claims. | `>= 3` claims |
| `multi_provider_hospital_cluster` | Connected component uniting multiple providers and claims around shared facilities/patients. | `>= 3` providers and `>= 4` claims |
| `dense_relationship_cluster` | Modularity community exhibiting dense cross-entity connectivity. | `>= 4` nodes, `>= 2` claims, density `>= 0.35` |
| `shared_policy_or_contact_cluster` | Multiple distinct synthetic patients linked to the same insurance policy or non-PII `shared_contact_hash`. | `>= 2` distinct patients |
| `high_betweenness_bridge` | Provider or hospital acting as a structural bridge between otherwise separate claim pathways. | Betweenness `>= 0.15` and degree `>= 3` |

## Limitations
- A shared hospital or high-volume specialist can occur naturally in normal clinical care.
- Patterns reflect structural graph topology on available database records and do not establish intent or fraud.
