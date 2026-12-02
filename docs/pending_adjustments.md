# FRAMEO — Pending Adjustments

**Developed by CntrlZ**

Phase 33 · Full Stack Integration — Corrections and Polish

---

## 1. Project Baseline

| Item | Value |
|---|---|
| Application version | 0.1.0 |
| Git branch | main |
| Baseline commit | 3180d64 |
| Last completed Phase 32 step | 32.63 |
| Current phase | 33 |
| Baseline automated tests passed | 5400 |
| New automated test cases | 24 |
| Latest full regression result | 5424 passed |
| Total recorded adjustments | 24 |
| Active adjustments | 23 |
| Validated adjustments | 22 |
| Pending adjustments | 1 |
| Dismissed adjustments | 1 |
| Development cost | EUR 0.00 |

---

## 2. Objective

Consolidate the visual, functional, technical, usability,
and responsive adjustments identified during Phase 32.

Preserve the existing architecture, validated functionality,
visual identity, and application behavior.

Avoid unnecessary changes and redundant development work.

---

## 3. Adjustment Register

### 3.1. Visual and Interface Adjustments

| ID | Section | Description | Status |
|---|---|---|---|
| ADJ-001 | Explore | Improve the horizontal spacing of the movie search input text. | Validated |
| ADJ-002 | Register | Reduce excessive form height and improve left panel space utilization. | Validated |
| ADJ-003 | Login | Improve the layout balance between the left panel and the login form. | Validated |
| ADJ-004 | Favorites | Align the heart icon with the page title. | Validated |
| ADJ-005 | Watchlist | Align the bookmark icon with the page title. | Validated |
| ADJ-006 | Watchlist | Prevent the added date from wrapping unnecessarily beside the Remove button. | Validated |
| ADJ-007 | Profile | Reduce excessive profile header height. | Validated |
| ADJ-008 | Profile | Display the four statistics cards in a single row on desktop screens. | Validated |
| ADJ-009 | Profile | Reduce excessive vertical spacing between sections. | Validated |
| ADJ-010 | Header | Resolve the misleading user dropdown indicator that currently redirects to Profile. | Validated |

### 3.2. Functional and Technical Adjustments

| ID | Section | Description | Status |
|---|---|---|---|
| ADJ-011 | Global Search | Support natural and inverted movie titles, including The Matrix and Matrix, The. | Validated |
| ADJ-012 | FRAMEO AI | Improve the default minimum vote threshold when the user does not specify one. | Validated |
| ADJ-013 | FRAMEO AI | Add dedicated automated tests for the new assistant functionality. | Validated |
| ADJ-014 | Authentication | Verify effective session token invalidation after logout. | Validated |
| ADJ-015 | CSS | Consolidate accumulated CSS corrections while preserving the validated design. | Pending |

### 3.3. Additional Validation Adjustments

| ID | Section | Description | Status |
|---|---|---|---|
| ADJ-016 | For You | Add appropriate spacing between the statistics and the Your movie preferences panel. | Validated |
| ADJ-017 | Footer | Correct the unintended turquoise line above the footer while retaining a main-content focus indicator. | Validated |
| ADJ-018 | TMDB | Investigate movies displaying fallback posters instead of available official artwork. | Validated |
| ADJ-019 | Movie Details | Replace the visible rating slider with the approved interactive star selector while preserving half-star selection and keyboard access. | Validated |
| ADJ-020 | Authentication | Resolve intermittent password visibility toggle behavior. | Validated |

### 3.4. Responsive Adjustments

| ID | Section | Description | Status |
|---|---|---|---|
| ADJ-021 | Global Search | Prevent search input text clipping on mobile devices. | Validated |
| ADJ-022 | Explore | Improve mobile pagination and prevent the Next button from appearing alone on a second row. | Validated |
| ADJ-023 | Movie Details | Improve mobile layout consistency for Favorites, Watchlist, and Watch Trailer buttons. | Validated |

### 3.5. Dismissed Adjustments

| ID | Section | Description | Status |
|---|---|---|---|
| ADJ-024 | Forms | Investigate the browser autocomplete attribute warning. | Dismissed |

ADJ-024 was reviewed during Phase 32 and dismissed
following the project owner's decision.

No implementation is required unless explicitly reopened.

---

## 4. Implementation Workflow

1. Consolidate the pending adjustment register.
2. Resolve functional issues.
3. Validate functional changes through regression testing.
4. Create an intermediate restoration checkpoint.
5. Implement visual and interface corrections.
6. Implement usability improvements.
7. Resolve responsive layout issues.
8. Consolidate CSS corrections.
9. Perform final automated and manual regression testing.
10. Create the final Phase 33 GitHub restoration checkpoint.

Documentation is updated at the completion of each
development block rather than after every individual change.

---

## 5. Development Constraints

- Preserve the existing application architecture.
- Preserve all validated functionality.
- Preserve the FRAMEO visual identity.
- Maintain the existing project structure.
- Maintain English technical documentation.
- Avoid unnecessary dependencies.
- Avoid unrelated refactoring.
- Avoid unapproved features.
- Maintain a zero-cost development strategy.
- Validate each adjustment before proceeding.
- Preserve external provider request limits.
- Never expose credentials or private access tokens.

---

## 6. Status Definitions

- Pending: Registered but not implemented.
- In Progress: Currently being addressed.
- Implemented: Changes applied, awaiting validation.
- Validated: Changes applied or existing functionality
  reviewed and verified within the defined scope.
- Blocked: Implementation requires further investigation.
- Dismissed: Explicitly excluded from implementation.

---

## 7. Progress Tracking

| Status | Count |
|---|---:|
| Pending | 1 |
| In Progress | 0 |
| Implemented | 0 |
| Validated | 22 |
| Blocked | 0 |
| Dismissed | 1 |
| Total | 24 |

### 7.1. Active Adjustment Progress

| Metric | Value |
|---|---|
| Total active adjustments | 23 |
| Validated adjustments | 22 |
| Remaining adjustments | 1 |
| Completion percentage | 95.65% |

Dismissed adjustments are excluded from the active
implementation completion percentage.

### 7.2. Development Blocks

| Block | Status |
|---|---|
| Adjustment register | Completed |
| Functional corrections | Completed |
| Functional regression testing | Passed |
| Intermediate GitHub checkpoint | Completed (functional block) |
| Visual and interface corrections | Completed |
| Usability improvements | Completed |
| Visual regression testing | Passed (5424 tests) |
| Visual GitHub checkpoint | Completed (main synchronized) |
| Responsive corrections | Completed |
| Responsive regression testing | Passed (5424 tests) |
| Responsive GitHub checkpoint | Pending |
| CSS consolidation | Pending |
| Final regression testing | Pending |
| Final GitHub checkpoint | Pending |

---

## 8. Implementation and Validation History

### 8.1. ADJ-011 — Natural and Inverted Title Search

**Status:** Validated

#### Modified Files

- `src/frameo/storage/repository.py`
- `tests/test_repository.py`

#### Implementation

The movie repository search method generates alternative
title representations for the English articles The, A,
and An.

The original literal partial title search remains available.
Alternative representations support natural and inverted
movie titles.

Examples:

| Natural Title | Inverted Title |
|---|---|
| The Matrix | Matrix, The |
| The Godfather | Godfather, The |
| A Beautiful Mind | Beautiful Mind, A |
| An American Tail | American Tail, An |

#### Validation

- 17 new automated test cases.
- Targeted automated testing: 127 passed.
- Manual interface validation: passed.
- SQL wildcard escaping preserved.
- Existing filtering, sorting, and pagination preserved.

Article conversion is limited to the supported English
articles and does not guarantee every possible incomplete
title representation.

---

### 8.2. ADJ-012 — FRAMEO AI Minimum Vote Threshold

**Status:** Validated

#### Modified Files

- `src/frameo/integrations/gemini/prompts.py`
- `src/frameo/integrations/gemini/service.py`
- `tests/test_gemini_prompts.py`

#### New Files

- `tests/test_gemini_assistant_votes.py`

#### Implementation

FRAMEO AI applies a default minimum threshold of 10 votes
to recommendation requests when the user does not specify
a minimum.

Explicit user requirements remain supported, including
an explicit minimum of zero votes.

The existing recommendation filtering architecture,
provider integration, cache, and request quotas are
preserved.

#### Validation

- 7 new automated test cases.
- Targeted automated testing: 1465 passed.
- Three manual assistant queries completed successfully.
- Existing prompt expectations updated.

The automated tests verify the filtering behavior.
The manual interface does not expose the effective
minimum vote threshold, so the exact filters applied
during those live queries were not visually verified.

---

### 8.3. ADJ-013 — Dedicated Assistant Tests

**Status:** Validated

#### Implementation

Existing assistant tests were reviewed to avoid redundant
test development.

Thirty-five relevant test functions were identified,
covering areas including:

- Assistant workflows.
- User preferences.
- Minimum vote thresholds.
- Conversation history.
- Movie identifiers.
- Spoiler preferences.
- Response validation.
- Serialization.
- Clarification requests.
- Invalid responses.

The seven new test cases introduced by ADJ-012 provide
additional validation of minimum vote behavior.

#### Validation

- Relevant targeted suite: 1465 passed.
- No additional source modifications required.

The review was based on identified test functions and
successful test execution. Exhaustive coverage was not
independently measured.

---

### 8.4. ADJ-014 — Session Token Invalidation

**Status:** Validated

#### Implementation

The existing authentication system already implements
individual and global session logout operations.

Existing tests cover session revocation, invalid tokens,
expired sessions, and password-related session invalidation.

No authentication source modifications were required.

#### Validation

    python -m pytest -k "logout or session or password_update_revokes" -q

Result:

    23 passed, 5401 deselected

End-to-end browser session invalidation remains part of
the final manual regression checklist.

---

### 8.5. ADJ-018 — TMDB Poster Recovery

**Status:** Validated

#### Modified Files

- `frontend/js/components/movieCollection.js`
- `frontend/js/pages/movieDetails.js`

#### Root Cause

New movie recommendation collections were created before
the cleanup of previous collections.

The cleanup operation also removed collections that had
not yet been connected to the document.

Consequently, newly created collections could be destroyed
and their cancellation signals aborted before activation.

#### Implementation

- Clean up previous collections before creating new ones
  in the Similar movies section.
- Preserve collection cancellation and navigation cleanup.
- Introduce bounded artwork recovery attempts.
- Preserve viewport-based artwork prioritization.
- Preserve existing TMDB request budgets.
- Preserve existing metadata caching.
- Retain generic posters when artwork is unavailable.

#### Artwork Configuration

| Setting | Value |
|---|---|
| Maximum concurrent TMDB requests | 1 |
| Maximum requests per minute | 8 |
| Maximum artwork attempts | 3 |
| Failed artwork retry delay | 60 seconds |
| Successful metadata cache | 24 hours |

#### Validation

- JavaScript syntax checks passed.
- Simulated artwork behavior checks passed.
- Catalog TMDB identifiers verified.
- Recommendation TMDB identifiers verified.
- Direct metadata endpoint verified.
- Metadata cache reuse observed.
- Automatic poster loading verified in Similar movies.

The initial retry correction alone did not resolve the
issue. The collection lifecycle correction subsequently
resolved the observed Similar movies failure.

Other movie collections remain included in the final
manual regression checklist.

---

### 8.6. ADJ-020 — Password Visibility Controls

**Status:** Validated

#### Modified Files

- `frontend/css/pages.css`

#### Implementation

The password visibility control CSS was reinforced to
improve button positioning and pointer interaction.

Changes include:

- Explicit stacking order.
- Pointer interaction settings.
- Stable active-state positioning.
- Decorative SVG pointer event handling.

The original JavaScript password visibility functions
and authentication architecture remain unchanged.

#### Manual Validation

- Login password visibility: passed.
- Register password visibility: passed.
- Register confirmation password visibility: passed.

The CSS correction is preventive. The exact original
cause of the intermittent behavior was not conclusively
established.

---

## 9. Functional Regression Testing

### 9.1. Full Automated Test Suite

Command:

    python -m pytest -q

Result:

    5424 passed

### 9.2. Test Suite Comparison

| Metric | Baseline | Current |
|---|---:|---:|
| Automated test cases | 5400 | 5424 |
| Passed tests | 5400 | 5424 |
| Failed tests | 0 | 0 |
| Success rate | 100% | 100% |

### 9.3. Functional Block Result

| Adjustment | Result |
|---|---|
| ADJ-011 | PASS |
| ADJ-012 | PASS |
| ADJ-013 | PASS |
| ADJ-014 | PASS |
| ADJ-018 | PASS |
| ADJ-020 | PASS |

All six functional adjustments have been completed within
their defined validation scopes.

No failures were detected in the full automated test suite.

The final manual regression checklist will include
browser-level authentication, artwork loading across
collections, and general frontend behavior.

---

## 10. Visual and Usability Block — Implementation and Validation

### 10.1. Implementation Summary

| ID | Implementation | Validation |
|---|---|---|
| ADJ-001 | Adjust Explore search input sizing and horizontal padding. | Desktop screenshot accepted. |
| ADJ-002 | Compact the Register form and align the heading icon and guest link. | Desktop layout accepted. |
| ADJ-003 | Improve Login layout balance and heading alignment. | Desktop layout accepted. |
| ADJ-004 | Align the Favorites heart icon with the title. | Desktop screenshot reviewed. |
| ADJ-005 | Align the Watchlist bookmark icon with the title. | Desktop screenshot reviewed. |
| ADJ-006 | Keep the Watchlist added date on one line and allow the Remove action to wrap. | Desktop screenshot reviewed. |
| ADJ-007 | Reduce Profile header height and adjust avatar sizing. | Desktop screenshot reviewed. |
| ADJ-008 | Display four Profile statistics cards in a single desktop row. | Desktop screenshot reviewed. |
| ADJ-009 | Reduce Profile section spacing and organize settings into two desktop columns. | Desktop screenshot reviewed. |
| ADJ-010 | Remove the misleading account chevron while retaining the Profile link. | Home and Profile screenshots reviewed. |
| ADJ-016 | Restore three equal-width For You statistics cards, remove spacing from the empty notice container, and restyle Edit preferences as a subtle secondary action. | Final desktop screenshot reviewed. |
| ADJ-017 | Review footer appearance; no dedicated source change required. | Home and AI Assistant screenshots show no unintended turquoise line. Original issue not reproduced. |
| ADJ-019 | Replace the visible slider with five rounded star buttons, direct half-star selection, a prominent rating value, and centered actions. Retain the internal range control for keyboard access. | Project owner confirmed correct operation. |

### 10.2. Modified Frontend Files

- `frontend/css/pages.css`
- `frontend/js/components/header.js`
- `frontend/js/components/rating.js`

The working-tree file list was confirmed before the visual checkpoint was committed and pushed.

### 10.3. Full Automated Regression

Command:

    python -m pytest -q

Result reported after the visual block:

    5424 passed

No test failures were reported. The automated test count remains unchanged from the functional checkpoint. All thirteen visual and usability adjustments are validated within their recorded scopes.

### 10.4. Outstanding Final Manual Checks

- Verify responsive layouts, including authentication, library, Profile, For You, and the personal rating component.
- Verify keyboard navigation and visible focus for the rating selector, as well as Profile settings navigation order.
- Verify the Edit preferences link and account Profile navigation.
- Verify browser-level session invalidation after logout.
- Verify artwork loading across movie collections within the existing request budgets; some For You posters were still placeholders during an earlier visual review.
- Recheck footer appearance and verify that the main-content focus indicator remains sufficiently visible during keyboard navigation (ADJ-017).

The automated regression does not replace these manual checks. The visual checkpoint was committed and pushed; the project owner confirmed that main was synchronized with origin/main and the working tree was clean.

---

## 11. Responsive Block — Implementation and Validation

### 11.1. ADJ-021 — Mobile Global Search

**Status:** Validated

Modified file: `frontend/css/layout.css`.

- Allow the mobile header to wrap at widths up to 640 px.
- Give guest account controls and the search area separate rows.
- Allow the search input to shrink within its available space.
- Preserve the existing desktop header layout.

Validation: guest layout reviewed at 320, 390, and 430 px; authenticated layout reviewed at 390 px. Long search titles were visible within the available space. Wider authenticated coverage remains part of final responsive regression.

### 11.2. ADJ-017 — Footer Focus Indicator (Reopened)

**Status:** Validated

The turquoise line recurred during mobile Explore validation, including with an authenticated session. A controlled browser-console test reproduced the visual effect by applying an accent-colored outline to the main element. This supports the main-content focus-outline explanation; the exact original focus transition was not independently confirmed.

Modified file: `frontend/css/layout.css`.

- Scope the focus-visible correction to `main.app-main`.
- Move the outline inside the main container and use the border color.
- Preserve the global focus rules for interactive controls.

The project owner confirmed that the remaining line is gray and less prominent. The original turquoise appearance is no longer reported. Keyboard focus visibility and contrast remain subject to final accessibility validation.

### 11.3. ADJ-022 — Mobile Explore Pagination

**Status:** Validated

Modified file: `frontend/css/pages.css`.

- Use a three-column grid for Explore pagination at widths up to 640 px.
- Allow the central pagination information to wrap within its column.
- Keep Previous and Next aligned and preserve minimum 44 px button dimensions.
- Preserve existing JavaScript pagination behavior.

The project owner confirmed correct alignment at 320 and 390 px, forward and backward navigation, and no horizontal overflow.

### 11.4. ADJ-023 — Mobile Movie Details Actions

**Status:** Validated

Modified file: `frontend/css/pages.css`.

- Expand the separate trailer container and its link to the available width on mobile.
- Center trailer content and preserve a minimum 44 px button height.
- Preserve the existing Favorites and Watchlist sizing, button colors, and desktop layout.

The project owner confirmed correct layout at 320, 390, and 430 px, working actions, and unchanged desktop presentation.

### 11.5. Responsive Regression and Checkpoint

Command:

    python -m pytest -q

Result reported after the responsive block:

    5424 passed

All three responsive adjustments and the reopened footer adjustment are validated within their recorded scopes. Later visual checks were confirmed by the project owner in text because the attachment limit was reached; they were not independently reviewed through new screenshots.

Expected source changes: `frontend/css/layout.css` and `frontend/css/pages.css`. The documentation update is also included. The responsive checkpoint remains pending until Git status, commit, and push are confirmed.

---

## 12. Next Development Block

### ADJ-015 — CSS Consolidation

The only remaining active adjustment is CSS consolidation. Review the current stylesheets, integrate accumulated corrections into appropriate sections, and remove redundant declarations only where cascade behavior can be preserved.

Do not redesign the application or introduce unrelated refactoring. Verify the resulting layout and functionality through final automated and manual regression testing, including the outstanding checks in Section 10.4. Then create the final Phase 33 GitHub checkpoint.

---

## 13. Completion Criteria

Phase 33 will be considered complete when:

- All active adjustments have been resolved and validated.
- Existing application functionality remains operational.
- Automated regression tests pass.
- Manual interface validation is complete.
- Responsive corrections have been verified.
- CSS corrections have been consolidated.
- No unresolved critical regressions remain.
- The resulting project state is committed and pushed
  to GitHub.

---

**FRAMEO — Your next favorite movie.**

Developed by CntrlZ
