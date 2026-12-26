# TruClaim — UI/UX Design Specification

## 1. Approved Brand Identity

- **Project Name:** TruClaim
- **Tagline:** *Intelligence. Integrity. Trust.*
- **Brand Personality:** Premium, Intelligent, Trustworthy, Professional, Analytical, Modern.
- **Visual Direction:** **Golden Intelligence + Blue Horizon** concept.
- **Theme:** Light dashboard theme with high-contrast navy/gold accents.

### 1.1 Color Palette & Typography
- **Primary Palette:**
  - **Midnight Navy** (authority, navigation anchors, primary typography)
  - **Antique Gold** (intelligence highlights, active indicators, premium accents)
  - **Corporate Blue** (analytical clarity, interactive states, data links)
  - **Light Surface Neutrals** (clean, readable enterprise canvas for main content)
- **Typography:**
  - **Headings:** `Sora`
  - **Body & UI Text:** `Inter`
- **Logo Specification (to be created as custom SVG in Phase 2):**
  - **Signature Shield** logo
  - **Shield Shape:** Approved **Shape D**
  - **Gold Finish:** Approved **Finish B**
  - **Logo Direction:** Approved **Direction A**
  - **Animation:** **Particle formation animation**

> **Constraint:** Do not redesign the brand or replace the approved identity. Exact hex tokens and the custom SVG logo will be formalized in Phase 2.

---

## 2. Login Experience

Approved design decisions:
- **Layout:** **Executive Split** layout.
- **Card Style:** **Floating login card**.
- **Primary Heading:** `"Your intelligence workspace awaits."`
- **Visual Effects:** Particle animation and subtle glow effects.
- **Quality Bar:** Professional, premium presentation with full responsive design across desktop and tablet/mobile viewports.

---

## 3. Admin Dashboard

Approved design decisions:
- **Main Direction:** **Direction A**.
- **Sidebar:** **Sidebar A** — Dark navy background with Antique Gold active indicator.
- **Visual Sophistication:** **A + C + D** (refined enterprise hierarchy, analytical clarity, subtle premium depth).
- **Analytics Layout:** **Balanced** grid.
- **Main Content Theme:** Light theme.

### 3.1 Required Modules
1. **Overview** — Executive KPIs, active alerts, recent escalations.
2. **Claims Analytics** — Hospitalization claim volume, financial exposure, trends.
3. **Risk Distribution** — Breakdown across `Low`, `Medium`, `High`, `Critical`.
4. **Investigation Monitoring** — Investigator workload, SLA/status tracking, escalations.
5. **User Management** — Create/edit/deactivate Admin and Investigator accounts.
6. **AI Insights** — Model performance, engine hit rates, drift/version overview.
7. **System Activity** — Operational health and recent system events.
8. **Audit Logs** — Searchable, immutable security and action log viewer.
9. **Settings** — Risk thresholds, engine weights, and system configuration.

---

## 4. Investigator Dashboard

Approved design decisions:
- **Main Direction:** **Direction D** — Unified Investigator Command Centre.
- **Sidebar:** **Sidebar B** — White sidebar with Midnight Navy icons.
- **Visual Sophistication:** **Option B** — Premium and analytical.

### 4.1 Required Modules
1. **Overview** — Assigned queue summary, priority alerts, recent activity.
2. **My Assigned Claims** — Filterable list of assigned hospitalization claims by risk/status.
3. **Investigations** — Active and closed investigation cases.
4. **Evidence Review** — Cross-checked evidence items and verification queue.
5. **Documents** — Uploaded bills, discharge summaries, and OCR status.
6. **Network Explorer** — Interactive Cytoscape.js graph exploration.
7. **AI Copilot** — Dedicated or quick-launch Copilot assistant view.
8. **My Reports** — Generated investigation reports and drafts.
9. **Profile and Settings** — Investigator preferences and account details.

---

## 5. Claim Investigation Workspace

Approved design decisions:
- **Workspace Layout:** **Layout D** — Hybrid Intelligence Workspace.
- **Floating AI Copilot:** **Option B** — Persistent floating assistant panel/drawer scoped to the active claim.
- **AI Risk Assessment:** **Option C** — Premium Intelligence Card showing overall score, risk category (`Low`/`Medium`/`High`/`Critical`), model confidence, and explainable summary.
- **Detected Indicators:** **Option A** — Compact List displaying individual signals across Rule, ML, Anomaly, and Graph engines.
- **Investigation Progress:** **Option C** — Combined horizontal progress tracker and vertical activity timeline.
- **Claim Information:** **Option B** — Two-column detail layout tailored to hospitalization fields (patient/provider, admission/discharge, diagnosis/procedures, financials).

### 5.1 Required Investigation Tabs
1. **Overview** — Claim summary, Risk Intelligence Card, compact indicators, progress tracker/timeline.
2. **AI Detection** — Deep dive into Rule hits, ML/SHAP attributions, Anomaly scores, and Graph indicators.
3. **Documents** — Original document viewer, OCR text/confidence, structured extraction, manual verification/correction.
4. **Network** — Embedded Cytoscape.js sub-graph for the claim's patient, provider, and related claims.
5. **Findings** — Investigation notes, evidence links, escalation controls, and report drafting.
