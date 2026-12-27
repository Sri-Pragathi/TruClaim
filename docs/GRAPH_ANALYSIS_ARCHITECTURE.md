# TruClaim — Graph Analysis Architecture

**Phase:** 12 (Graph-Based Fraud Network Analysis)
**Engine Location:** `backend/app/engines/graph/`
**Frontend Explorer:** `frontend/src/pages/NetworkExplorerPage.tsx` (`/network`)

## 1. Overview
TruClaim models hospitalization claims and their surrounding healthcare entities as an undirected typed graph in **NetworkX** (`networkx==3.4.2`) without introducing a separate graph database. Every node and edge retains database provenance and strict privacy boundaries.

## 2. Typed Nodes & Provenance Edges
- **Node Types (`NODE_TYPES`):** `patient`, `provider`, `hospital`, `policy`, `claim`
- **Edge Types (`EDGE_TYPES`):**
  - `PATIENT_SUBMITTED_CLAIM` (`claims.id`)
  - `CLAIM_AT_HOSPITAL` (`claims.id`)
  - `CLAIM_BILLED_PROVIDER` (`claim_provider_links.id`)
  - `PROVIDER_AFFILIATED_HOSPITAL` (`healthcare_providers.id`)
  - `CLAIM_UNDER_POLICY` (`claims.id`)
  - `PATIENT_HOLDS_POLICY` (`insurance_policies.id`)
  - `SHARED_CONTACT_LINK` (`patients.shared_contact_hash`, non-PII hash only)

## 3. Algorithms & Large-Graph Safeguards
- **Connected Components:** `nx.connected_components` sorted deterministically by cluster size and canonical node ID.
- **Centrality:** `nx.degree_centrality` and `nx.betweenness_centrality`. For graphs exceeding `max_exact_betweenness_nodes = 400`, exact all-pairs betweenness is replaced with deterministic `k = min(100, node_count)` pivot sampling (`seed=42`).
- **Community Detection:** `nx.community.greedy_modularity_communities` on connected components with at least 3 nodes.
- **Density:** `nx.density` on connected components and detected modularity communities.

## 4. Persistence & Deduplication
- `GraphAnalysisRun` (`graph_analysis_runs`) stores run metadata, node/edge/component counts, thresholds, and a SHA-256 `graph_fingerprint`.
- `GraphNetworkFinding` (`graph_network_findings`) stores explainable findings, involved entities, related claim IDs, and provenance evidence.
- `GraphRelationshipRef` (`graph_relationship_refs`) stores claim-scoped edge provenance linked to `analysis_run_id`.
- Repeat `POST /api/v1/graph/analyze` calls on an unchanged `graph_fingerprint` and threshold configuration return the existing run (`deduplicated: true`) unless `force: true` is passed.

## 5. Privacy & Investigative Integrity
- Patient nodes expose only `external_patient_ref`, `age_band`, and `region` — never names, emails, or SSNs.
- Investigators can access only networks, entities, and findings connected to their assigned claims.
- Graph findings are **investigative leads only** and never constitute proof of fraud or trigger automatic claim decisions.
