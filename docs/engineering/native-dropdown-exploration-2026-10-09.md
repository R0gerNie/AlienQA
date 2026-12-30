# Native dropdown exploration — 2026-10-09

The planner now offers every enabled, unselected native select value, including
an empty optional filter value. Required empty placeholders, disabled/readonly
controls and duplicate values remain excluded. Already-populated selects are
browsing alternatives rather than missing form preparation: submit/open actions
are not starved by attempts to keep changing a valid value.

Successful or uncertain selections are covered once per URL/control/value for a
planner run, so DOM changes do not make the same selection cycle indefinitely.
Known failed executions retain the existing finite retry behavior. This is bounded
exploration, not exhaustive coverage of combinations of dependent dropdowns.

Verification: 65 focused offline tests passed, including a real local Chromium
switching/termination flow and the existing three-step required-form submission.
Planner-package statement coverage: 83.99%. Providers in these tests are substitutes;
no real model calls were made by this verification. The changed regression keeps
required-checkbox-before-submit behavior while allowing alternate select candidates.
