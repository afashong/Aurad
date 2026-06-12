# Review Findings Implementation Plan

## Overview

This plan turns the current review findings into ordered implementation work. The immediate priority is to finish and verify the Flask-based OTP login path for UAT while keeping AD login out of scope until a later phase. Django is treated as a future architecture decision, not something to inject into the current Flask runtime.

## Scope

In scope:
- Harden and verify the email OTP login implementation.
- Make the OTP migration, configuration, and deployment steps repeatable.
- Add missing automated test coverage and run it in a working test environment.
- Document operational checks for SMTP, OTP expiry, rate limits, and audit logs.
- Record the decision point for a future Django or Django REST Framework migration.

Out of scope for this plan:
- AD login implementation.
- Rewriting the Flask backend in Django.
- Replacing the existing React/Vite frontend.

## Architecture Decisions

- Keep the current backend on Flask for this release.
  - Rationale: OTP is already implemented in the Flask auth stack, and a framework migration would delay UAT.
- Store OTPs hashed and single-use.
  - Rationale: Plain OTP values should only exist transiently for email delivery.
- Use the existing JWT and refresh-cookie login contract after OTP verification.
  - Rationale: OTP login should behave like the existing authenticated session flow.
- Treat Django as a post-UAT migration decision.
  - Rationale: Django may be a stronger long-term fit, but mixing Flask and Django inside one app would create unnecessary operational risk.

## Dependency Order

1. Test environment readiness.
2. Backend OTP verification.
3. Frontend login behavior verification.
4. Deployment and migration readiness.
5. Operational monitoring and runbook updates.
6. Post-UAT architecture decision.

## Phase 1: Test Environment Readiness

### Task 1: Install and confirm backend test dependencies

**Description:** Ensure the active backend Python environment can run the existing pytest suite and the new OTP tests.

**Acceptance criteria:**
- [ ] `pytest` is available in the backend environment.
- [ ] Test dependencies from `backend/requirements-dev.txt` or the project-approved equivalent are installed.
- [ ] `python -m pytest --version` returns a version successfully.

**Verification:**
- [ ] Run `python -m pytest --version`.
- [ ] Run `python -m pytest backend/tests/test_otp_login.py -q`.

**Dependencies:** None

**Files likely touched:**
- `backend/requirements-dev.txt`
- Environment setup documentation, if needed.

**Estimated scope:** Small

### Task 2: Confirm migration chain and database upgrade behavior

**Description:** Validate that the OTP migration has the correct `down_revision` and applies cleanly from the current migration head.

**Acceptance criteria:**
- [ ] Alembic reports a single expected head, or documented multiple heads if the project intentionally has them.
- [ ] `flask db upgrade` applies the OTP migration without errors in a disposable database.
- [ ] The `login_otps` table has the expected columns and indexes.

**Verification:**
- [ ] Run `flask db heads`.
- [ ] Run `flask db upgrade` against a disposable/local database.
- [ ] Inspect the resulting `login_otps` table.

**Dependencies:** Task 1

**Files likely touched:**
- `backend/migrations/versions/b6c7d8e9f0a1_add_login_otps.py`
- `backend/src/models/login_otp.py`

**Estimated scope:** Small

## Phase 2: Backend OTP Hardening

### Task 3: Run and fix OTP backend tests

**Description:** Execute the OTP test file and fix any failures found in the backend implementation.

**Acceptance criteria:**
- [ ] Unknown emails return the same generic response as known emails.
- [ ] OTP values are stored only as hashes.
- [ ] Resending invalidates previous unused OTPs.
- [ ] OTP verification issues access and refresh tokens.
- [ ] Expired, reused, invalid, and over-attempt OTPs are rejected.

**Verification:**
- [ ] Run `python -m pytest backend/tests/test_otp_login.py -q`.
- [ ] Run the broader auth tests: `python -m pytest backend/tests/test_auth.py backend/tests/test_otp_login.py -q`.

**Dependencies:** Tasks 1 and 2

**Files likely touched:**
- `backend/src/api/auth.py`
- `backend/src/models/login_otp.py`
- `backend/tests/test_otp_login.py`

**Estimated scope:** Medium

### Task 4: Validate OTP security configuration

**Description:** Confirm OTP settings are production-safe and documented for UAT and production.

**Acceptance criteria:**
- [ ] OTP TTL is configurable through `OTP_TTL_MINUTES`.
- [ ] Maximum attempts are configurable through `OTP_MAX_ATTEMPTS`.
- [ ] OTP logging cannot be enabled in production.
- [ ] Rate limits are applied to send and verify endpoints.

**Verification:**
- [ ] Inspect config values in `backend/src/config/config.py`.
- [ ] Run tests for production config rejection when OTP logging is enabled.
- [ ] Manually attempt repeated send and verify requests in local/UAT.

**Dependencies:** Task 3

**Files likely touched:**
- `backend/src/config/config.py`
- `backend/src/api/auth.py`
- `backend/tests/test_otp_login.py`

**Estimated scope:** Small

### Task 5: Confirm audit logging and privacy behavior

**Description:** Review OTP audit events so successful, failed, and unknown-user attempts are visible without exposing OTP values.

**Acceptance criteria:**
- [ ] OTP request events are logged.
- [ ] OTP login success and failure events are logged.
- [ ] No OTP code appears in application logs, audit logs, or database rows.
- [ ] Unknown-user attempts do not reveal account existence to the client.

**Verification:**
- [ ] Run OTP request and verify flows locally.
- [ ] Inspect application logs and `audit_access_logs`.
- [ ] Confirm client responses remain generic for unknown emails.

**Dependencies:** Task 3

**Files likely touched:**
- `backend/src/api/auth.py`
- `backend/src/models/audit_access_log.py`
- `backend/tests/test_otp_login.py`

**Estimated scope:** Small

## Phase 3: Frontend Login Verification

### Task 6: Test the email-code login UI

**Description:** Verify the React login page supports the intended OTP flow from first email entry through dashboard navigation.

**Acceptance criteria:**
- [ ] Email code login is the primary visible flow.
- [ ] Users can request a code, enter a 6-digit OTP, and reach the dashboard.
- [ ] Resend countdown works and does not block changing the email.
- [ ] Invalid or expired OTP messages are shown clearly.
- [ ] Password login remains available for existing local/TOTP accounts.

**Verification:**
- [ ] Run `npm.cmd run build`.
- [ ] Run the app locally and complete the OTP flow manually.
- [ ] Add or update frontend tests for OTP login UI behavior.

**Dependencies:** Task 3

**Files likely touched:**
- `src/app/pages/LoginPage.tsx`
- `src/contexts/AuthContext.tsx`
- `src/services/auth.service.ts`
- `src/services/api.ts`
- `src/types/auth.ts`

**Estimated scope:** Medium

### Task 7: Verify auth API client behavior

**Description:** Ensure login endpoint failures do not trigger session refresh redirects, while protected API calls still refresh tokens normally.

**Acceptance criteria:**
- [ ] Invalid OTP responses surface as login errors.
- [ ] Invalid password responses surface as login errors.
- [ ] Protected-route `401` responses still attempt refresh once.
- [ ] Failed refresh clears/redirects as expected.

**Verification:**
- [ ] Add unit tests for `src/services/api.ts` 401 behavior.
- [ ] Run frontend test suite.
- [ ] Manually submit an invalid OTP and confirm the page stays on login.

**Dependencies:** Task 6

**Files likely touched:**
- `src/services/api.ts`
- `src/__tests__/api.test.ts`

**Estimated scope:** Small

## Phase 4: Email Delivery Readiness

### Task 8: Validate SMTP configuration in UAT

**Description:** Confirm the existing email service can deliver OTP emails in the target environment.

**Acceptance criteria:**
- [ ] SMTP host, port, username, password, sender, and TLS settings are configured.
- [ ] OTP email arrives in a real test inbox.
- [ ] Email content includes the code, expiry window, and a warning to ignore unexpected requests.
- [ ] Failed email delivery does not expose whether a user account exists.

**Verification:**
- [ ] Send an OTP to a UAT test account.
- [ ] Inspect backend logs for SMTP success or failure.
- [ ] Confirm the browser response remains generic on delivery failure.

**Dependencies:** Task 4

**Files likely touched:**
- Environment configuration.
- `backend/src/services/email_service.py`, only if delivery issues require code changes.

**Estimated scope:** Small

### Task 9: Decide whether to add durable email retry

**Description:** Determine whether OTP email delivery should remain synchronous for UAT or move to a queued retry mechanism.

**Acceptance criteria:**
- [ ] Decision is recorded before production release.
- [ ] If synchronous delivery remains, operational monitoring covers SMTP failures.
- [ ] If retry is required, a queue-backed implementation plan is created.

**Verification:**
- [ ] Review SMTP reliability in UAT.
- [ ] Confirm product/security owner accepts the chosen behavior.

**Dependencies:** Task 8

**Files likely touched:**
- `docs/RUNBOOK.md`
- Queue/task files only if retry is implemented.

**Estimated scope:** Small for decision, Medium if implemented

## Phase 5: Deployment and Runbook

### Task 10: Document OTP deployment steps

**Description:** Add deployment steps for the OTP migration and environment variables.

**Acceptance criteria:**
- [ ] Deployment docs list OTP environment variables.
- [ ] Migration command is documented.
- [ ] Rollback considerations are documented.
- [ ] Smoke test steps are documented.

**Verification:**
- [ ] Review `docs/DEPLOYMENT.md` or UAT package docs.
- [ ] Run the documented smoke test in UAT.

**Dependencies:** Tasks 2 and 8

**Files likely touched:**
- `docs/DEPLOYMENT.md`
- `AURA-uat-ready-package/README-UAT.md`
- `docs/RUNBOOK.md`

**Estimated scope:** Small

### Task 11: Add UAT acceptance checklist

**Description:** Create a concise checklist for testers to confirm OTP behavior before sign-off.

**Acceptance criteria:**
- [ ] Checklist covers happy path, unknown email, wrong OTP, expired OTP, resend, and password fallback.
- [ ] Checklist identifies the test accounts and expected audit log evidence.
- [ ] Checklist includes what to capture when reporting failures.

**Verification:**
- [ ] UAT tester can execute the checklist without developer assistance.

**Dependencies:** Tasks 6 and 10

**Files likely touched:**
- `AURA-uat-ready-package/README-UAT.md`
- `docs/RUNBOOK.md`

**Estimated scope:** Small

## Phase 6: Post-UAT Architecture Decision

### Task 12: Record Flask-vs-Django decision

**Description:** Create an architecture decision record that compares staying on Flask, adding a separate Django service, and migrating to Django REST Framework.

**Acceptance criteria:**
- [ ] ADR states that Django will not be injected into the current Flask app.
- [ ] ADR identifies the trigger for revisiting Django after UAT.
- [ ] ADR lists migration prerequisites if Django REST Framework is selected later.

**Verification:**
- [ ] Architecture owner reviews and accepts the ADR.

**Dependencies:** UAT feedback

**Files likely touched:**
- `docs/ADR-*.md` or `docs/ARCHITECTURE.md`

**Estimated scope:** Small

## Checkpoints

### Checkpoint A: Backend Ready

Complete after Tasks 1-5.

- [ ] OTP migration applies cleanly.
- [ ] OTP backend tests pass.
- [ ] OTP security settings are production-safe.
- [ ] OTP audit logs contain events but no OTP values.

### Checkpoint B: User Flow Ready

Complete after Tasks 6-8.

- [ ] Frontend build passes.
- [ ] User can complete OTP login manually.
- [ ] Invalid OTP stays on the login page and shows a useful error.
- [ ] OTP email delivery works in UAT.

### Checkpoint C: Release Ready

Complete after Tasks 9-11.

- [ ] Deployment docs are updated.
- [ ] UAT checklist is executable.
- [ ] Email retry decision is recorded.
- [ ] Product/security owner signs off on OTP behavior.

### Checkpoint D: Architecture Follow-Up

Complete after Task 12.

- [ ] Django decision is recorded.
- [ ] AD login remains scheduled separately.
- [ ] No unplanned framework mixing is introduced.

## Risks and Mitigations

| Risk | Impact | Mitigation |
| --- | --- | --- |
| Backend tests cannot run in the current Python environment | High | Install dev test dependencies and make `pytest` part of the release gate. |
| SMTP works locally but fails in UAT | High | Smoke test real inbox delivery before UAT sign-off. |
| OTP migration is not applied before deployment | High | Add migration command to deployment checklist and runbook. |
| Invalid login errors trigger session refresh behavior | Medium | Keep login endpoints excluded from automatic refresh-on-401 behavior and test it. |
| OTP codes leak into logs | High | Keep only hashed codes in the database and disable OTP logging in production. |
| Django migration distracts from UAT | Medium | Record Django as a post-UAT ADR, not an immediate implementation task. |

## Open Questions

- Which SMTP provider and sender address should UAT use for OTP delivery?
- Should OTP email delivery be synchronous for UAT, or should production require queue-backed retry?
- What OTP expiry window does the business want: the current 30 minutes or a shorter value?
- Should unknown-email OTP requests be included in security monitoring dashboards?
- Who owns the post-UAT Django/DRF architecture decision?

## Suggested Implementation Order

1. Finish test environment readiness.
2. Run and fix OTP backend tests.
3. Verify the OTP migration on a disposable database.
4. Test the frontend OTP flow manually and with automated tests.
5. Validate SMTP in UAT.
6. Update deployment and runbook documentation.
7. Execute UAT checklist.
8. Record the Django decision after UAT feedback.
