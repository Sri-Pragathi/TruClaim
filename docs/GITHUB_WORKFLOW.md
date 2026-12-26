# TruClaim — GitHub Workflow & Checkpoint Standard

## 1. Repository Details

- **Repository:** `Sri-Pragathi/TruClaim`
- **Default Branch:** `main`
- **Remote (`origin`):** `https://github.com/Sri-Pragathi/TruClaim.git`

---

## 2. Mandatory 11-Step Phase Workflow

Every development phase (Phases 0–20) **must** follow this sequence:

1. **Plan:** Review phase objectives, dependencies, and acceptance criteria.
2. **Prepare:** Define the detailed implementation plan and file scope.
3. **Implement:** Write clean, modular, documented code/docs adhering to project standards.
4. **Inspect:** Review all generated/modified files for correctness, security, and consistency.
5. **Test:** Run all relevant backend (`pytest`) and frontend tests/builds.
6. **Fix Failures:** Resolve any test, lint, type, or security issues before proceeding.
7. **Verify Acceptance Criteria:** Confirm every acceptance criterion for the phase passes.
8. **Commit Changes:** Stage intended files and create a clear, meaningful commit.
9. **Push Changes to GitHub:** Push to `origin main` (or approved feature branch merged to `main`).
10. **Confirm Successful Push:** Verify `git status` is clean and remote commit matches local `HEAD`.
11. **Proceed:** Only advance to the next phase after checkpoint confirmation.

---

## 3. Commit & Safety Rules

- **Meaningful Commit Messages:** Use clear prefixes, e.g.:
  - `docs(phase-0): establish TruClaim master specification and architecture`
  - `feat(phase-3): implement Executive Split login and JWT auth`
  - `fix(phase-10): refine duplicate billing rule date-overlap check`
- **Never Commit Secrets:** Never stage or commit `.env`, API keys, passwords, tokens, or private keys.
- **Preserve Working Code:** Never delete or overwrite existing files without clear justification and approval.
- **No Unverified Checkpoints:** Never declare a phase complete or push a checkpoint with failing tests or unmet acceptance criteria.
