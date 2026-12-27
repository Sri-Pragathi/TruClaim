# TruClaim — Report Data Traceability & Limitations

**Phase:** 17 (Advanced Reporting & Export Centre)

Every generated report includes:
- Exact UTC generation timestamp (`generated_at`), author (`generated_by`), and applied filters.
- Record IDs (`Claim ID`, `Investigation ID`, `Evidence ID`, `Assessment ID`, `Signal ID`, `Finding UID`, `Document ID`).
- Explicit separation of verified database records from AI-generated hypotheses.
- Mandatory dataset limitation notice confirming CMS DE-SynPUF has no verified fraud ground-truth labels and that scores do not represent confirmed fraud probability.
