---
phase: 04-dynamic-insights-hints-career-roadmaps
plan: 02
status: complete
branch: checkpoint/phase-1-4
commits:
  - 60799ea
requirements:
  - API-03
---

# Plan 04-02 Summary — Problem- and Level-Aware AI Coding Hints (`API-03`)

## Tasks Completed

1. **Implement `CodingService.generate_hint` and wire `POST /api/coding/hint` (`API-03`)**
   - Implemented `CodingService.generate_hint` in `backend/services_py/coding_service.py` and wired `POST /api/coding/hint` in `backend/routers/coding.py`, preserving `Depends(get_current_user)` (`HTTP 401` when unauthenticated) and the existing `45 req/min` rate limit.
   - Enforced strict integer `hint_level` validation (`1..3`, rejecting booleans, floats, numeric strings, explicit `null`, and out-of-range values), bounded `code` input to `16,384` UTF-8 bytes, and rejected unknown problem IDs/slugs with `HTTP 404` without invoking Gemini or heuristic fallback.
   - Constructed delimited prompts treating submitted `code` as untrusted data to defend against prompt injection, validated AI output via `_is_valid_hint_response` (rejecting full implementations with or without Markdown code fences and empty responses), and fell back to deterministic problem- and level-aware `_build_heuristic_hint` (`source: "heuristic"`) whenever Gemini is unavailable or returns invalid output.
2. **Add `API-03` automated tests with mocked Gemini**
   - Added `API-03` tests in `backend/tests/test_phase4_dynamic_apis.py` covering unauthenticated `401`, invalid problem ID `404`, strict `hint_level` validation, prompt-injection / full-solution filtering, mocked `ai_provider.generate` (`source: "ai"`), and deterministic heuristic fallback (`source: "heuristic"`).

## Files Created and Modified

- Modified: `backend/services_py/coding_service.py`
- Modified: `backend/routers/coding.py`
- Created: `backend/tests/test_phase4_dynamic_apis.py`

## Important Implementation Decisions

- Unknown problem IDs/slugs fail closed with `404` rather than synthesizing generic hints, preventing Gemini or heuristic fallback from running on nonexistent problems.
- AI hint validation rejects substantial code-like or full-function responses even without Markdown fences, falling back to `source: "heuristic"` rather than leaking full solutions or falsely claiming AI generation.

## Automated Test Results

- Focused Phase 4 backend suite (`.venv\Scripts\python.exe -m pytest -c backend/pytest.ini backend/tests/test_phase4_dynamic_apis.py -v`, `interview_ai_test`, post-`a36bb00`): **9 passed in 6.21s** (zero live Gemini calls).
- Full backend suite including Playwright browser tests (post-`a36bb00`, `interview_ai_test`): **835 passed, 0 failed, 1 skipped** in `398.45s`.

## Known Limitations and Deviations

- Live Gemini API calls were mocked in automated tests; real-browser Playwright E2E testing of the Coding Arena hint UI was not separately performed.
- Deviations from approved plan: None.
