# Backend API

Base URL `http://localhost:8000`. Interactive docs: http://localhost:8000/docs (FastAPI/OpenAPI).

Calls that may use a paid provider need the header `X-Assessment-Id` (8–64 chars, random per assessment; the frontend uses a UUID). In mock mode, `X-Mock-Scenario` selects a fixture: `normal`, `visible_damage` (default), `suspected_risk`, `unknown_model`, `missing_market_data`, `provider_failure`. Live mode ignores it.

Error bodies look like `{"detail": {"message": "...", "issue": {"step", "code", "message"}}}`. Codes: `timeout`, `quota`, `auth`, `invalid_response`, `budget_limit`, `not_configured`, `provider_error`.

## GET /api/health

Mode and readiness without secrets.

```bash
curl -s http://localhost:8000/api/health
```

```json
{"status":"ok","mode":"mock","openai":{"key_configured":false,"model":"gpt-6.1-terra","connection_verified":false},
 "google_places":{"key_configured":false,"connection_verified":false},"mock_scenarios":{"normal":"..."}, "limits":{...}}
```

## GET /api/usage

Project budget summary from the ledger (estimates).

## POST /api/photos/preview

`multipart/form-data` with one `file`. Returns a JPEG preview (longest side ≤ 800 px, `Cache-Control: no-store`) for formats the browser cannot display, mainly HEIC. Processing is local only: no provider call, no budget use, nothing stored. Returns 422 for unreadable or oversized files.

## POST /api/photos/check

`multipart/form-data`: `file`, `view` (slot id) and optional `device_type`. Runs the same checks as the analysis on one photo, as soon as it is added: format, size, resolution, exposure, then the local **sharpness model** and **device detector** (ONNX, free, no provider call). Returns `{"quality": PhotoQuality | null, "issues": ImageQualityIssue[]}`:

- `quality.verdict`: `pass`, `warn` (the user may keep the photo; the AI is told to rate that view cautiously) or `retake` (blocked; `quality` is then null and the reason is a blocking issue).
- `quality.sharpness` (probability the photo is sharp enough), `blur_type` (`none`|`defocus`|`motion`), `device_found`, `fill_ratio`, `cut_off`, `covered_ratio`, `tips` (gentle advice that does not change the verdict, e.g. device not found), `checked_with` (which checks ran; no `device detector` on edge and detail views; `edge heuristic` when model files are missing).

## GET /api/standards

The shared 0–4 severity standard: `level_names`, `parts[]` (`id`, `label`, `core`, five `anchors`), `checks[]` (`check_id`, `core`, five `anchors`, `measures`), `measures[]` (`id`, `label`, `unit`, `how_to` (platform → numbered steps), `bands` → level, valid range `min_value`–`max_value`, `integer`) and `grades` (A–D meanings). The AI receives the same anchors.

## POST /api/assessments/physical

`multipart/form-data`: `device_type` (`laptop`|`mobile`), repeated `views` + `files` pairs in the same order. Required views:

- mobile: `front back left right top bottom`
- laptop: `screen keyboard lid underside left right`
- optional extra photos: `detail` (repeatable)

```bash
curl -s -X POST http://localhost:8000/api/assessments/physical \
  -H "X-Assessment-Id: demo-assessment-0001" -H "X-Mock-Scenario: visible_damage" \
  -F device_type=mobile \
  -F views=front -F files=@front.jpg -F views=back -F files=@back.jpg \
  -F views=left -F files=@left.jpg -F views=right -F files=@right.jpg \
  -F views=top -F files=@top.jpg -F views=bottom -F files=@bottom.jpg
```

200 → `PhysicalAssessment`: `source` (`simulated`|`live`), `observations[]` (`id`, `kind` = `cosmetic_wear`|`physical_damage`|`suspected_safety_risk`|`unassessable`, `part`, `description`, `views`, `visible_evidence`, `uncertainty`, `uncertainty_reason`, `risk_type`, `part_category`, `severity` (0–4 or null), `severity_reason`), `unassessable_areas`, `identity` (`evidence_strength`, `candidates`, `visible_specs`, `notes`), `summary`, `view_check: "slot_assignment_only"`.

422 → photos need attention: `slot_problems[]` (missing/duplicate/unknown slots) and `image_issues[]` (`view`, `filename`, `problem`, `blocking`).

## POST /api/assessments/follow-up

`multipart/form-data`: `device_type`, `observation` (JSON of the **current effective** observation, original id kept), `history` (JSON list of earlier `FollowUpResult`s for this observation, oldest first; default `[]`), `response` (`agree`|`disagree`|`unsure`), `note`, and `views`/`files`. Original supporting photos use their slot id; new photos use `followup`. The total number of photos (original + new) is limited by `MAX_IMAGES_PER_REQUEST`, and each file by `MAX_UPLOAD_MB`. Both limits are checked before images are processed or a provider is called; over-limit requests return 422. Returns `FollowUpResult` (`outcome` = `upheld`|`revised`|`not_supported`|`unresolved`, `revised_observation`, `explanation`, `extra_images`).

## POST /api/checks/plan

```json
{"device_type":"mobile","observations":[...],"reviews":[{"observation_id":"obs-2","response":"disagree","note":"","follow_ups":[]}]}
```

Reviews may carry `user_severity` (0–4): the user's level when they disagree with the AI's level.

Returns `safety` (`blocked`, `risks[]` with `confirmed_by_user`|`unresolved`|`cleared_after_follow_up`, `guidance`), `checks[]` (empty when blocked; each with five `anchors` and `measures[]` such as battery health) and `guidance`.

## POST /api/checks/evaluate

The same body plus `responses: [{"check_id":"power_on","answer":"pass|fail|unsure|unable|null","note":"","accessory_check":null}]`. `accessory_check` applies to `charging` only: `known_working` or `unverified`. Each response may also carry `level` (0–4), `level_source` (`user`|`measurement`|`follow_up`), `details` (from the chat) and `measurements` (e.g. `{"battery_health_pct": 76}`). A measurement sets the level; at level 2 or more it counts as a fault even if the answer was Pass. Values outside the valid range (for example battery health above 100% or below 1%, negative counts, fractional counts) are ignored and reported in `clarifications`, so the result stays incomplete until fixed. Returns `outcomes[]` (`status` adds `not_answered`, `unavailable_power_failed`, `blocked_by_safety`; plus `level`, `level_source`, `level_note`, `measurements`), `clarifications`, `conditional_findings`, `complete`, `disclaimer`.

## POST /api/checks/chat

The next step in a short chat about one functional check, so the user can describe details beyond Pass / Fail. **Runs locally: scripted questions plus a local text model, no AI provider and no cost.**

```json
{"device_type":"mobile","check_id":"sound","answer":"fail","measurements":{},
 "messages":[{"role":"assistant","text":"How does the sound from the speaker sound?"},{"role":"user","text":"ไม่มีเสียงออกเลย"}],
 "finish":false,"observations":[...],"reviews":[...]}
```

Returns `reply` (the next scripted question, or a closing sentence), `quick_replies` (tap answers, best to worst), `done`, `summary` (when done: `suggested_level` 0–4 or null, `details` (question: answer), `likely_causes` (possibilities, not a diagnosis), `explanation`, `confidence` — `high` when every answer was tapped, `medium` when the text model read a typed answer, `low` when a typed answer was unclear), `turn`, `source: "local"`.

- Questions per check are in `services/standards.py` (`CHAT_SCRIPTS`). After a Pass only the first question is asked. "Context" questions (for example "after a drop?") add details and causes, never a level. The level is the highest level from the "level" questions.
- A typed answer (Thai or English) is compared with each level's example sentences by `multilingual-e5-small` (ONNX, `backend/models/text`, download with `ml/get_text_model.sh`). If the best two levels are almost tied (`MIN_MARGIN`), the answer is unclear and the user picks the level. Without the model, typed answers are unclear.
- `finish: true` summarises early. Nothing is asked while a safety risk is open. Messages are limited to 500 characters.

The user applies a summary, which sends `level`, `level_source: "follow_up"` and `details` with the check response.

## POST /api/grade

Body: `device_type`, `physical`, `reviews`, `functional`. Returns `grade` (`grade` A–D, `meaning`, `reasons`, `provisional`, `provisional_reasons`) and `issues[]` (`id`, `label`, `level`, `detail`) to send with the price search. Plain rules: the most severe issue decides (A all ≤1; B a level-2 issue but screen and core functions ≤1; C a level-3 issue or level 2 on a core part; D level 4 or no power).

## POST /api/market/prices

```json
{"device_type":"mobile","identity":{"status":"confirmed","brand":"Brand","model":"Model","variant":null,"storage":"128 GB","ram":null,"evidence_verified":false},
 "country":"TH","area":"Bangkok","condition_summary":["physical_damage: Front glass"],"damaged_parts":["Front glass"],"failed_checks":["charging"],"accessory_ruled_out":false,
 "grade":"C","issues":[{"id":"obs-1","label":"Front glass","level":3,"detail":"Cracks across the viewing area…"}],"measurements":{"battery_health_pct":76}}
```

The search looks for offers for that grade and for shops' published **deductions** per issue. `device_state` and `condition_grade` must describe what the source page says, never the user's device.

Returns `PriceResearch`:
- `status`: `complete`, `insufficient_data`, `skipped_unknown_identity` or `failed`.
- `records[]`: each has `price_type`, `item`, `amount_min`/`amount_max`, `currency`, `market`, `device_state`, `part_quality`, `scenario_id`, `source_url`, `source_title`, `retrieved_at`, `match_level`, `matching_conditions`, `limitations`, `simulated`, `condition_grade` (`A`–`D` or `unspecified`, as the page states it) and `applies_to` (for `deduction` records: the issue id).
- `channels[]`, `repair_scenarios[]` (each `id`, `needs[]` (every finding the intervention might address; priced once), `title`, `description`), `issues[]`, `dropped_records` and `notes`.

## POST /api/services/nearby

```json
{"device_type":"laptop","country":"TH","area":"Chiang Mai","latitude":null,"longitude":null,"needs":["repair","buyback","recycling"]}
```

Returns `ServicesResult`:
- `services[]`: each has `name`, `category`, `address`, `phone`, `website`, `maps_url`, `place_id`, `business_status`, `distance_km`, `distance_kind` (`straight_line` or null), `relevance` and `simulated`.
- Also `issues`, `attribution`, `notes` and `retrieved_at`.

## POST /api/recommendations

Body: `AssessmentSnapshot`, which has `device_type`, `physical`, `reviews`, `functional`, `identity`, `location`, `prices` and `services`. Returns:
- `options[]`: each has:
  - `sale_channels[]` — one entry per channel and device condition (`price_type`, `device_state`, `range`, `records`, `used_for_calculation`); channels are never pooled.
  - `sale_basis` — the channel used for `gross_sale`.
  - `gross_sale`, `repair_cost`, `repair_cost_complete`, `net_proceeds`, `avoided_cost`.
  - `financial_status` — `complete`, `conditional` or `insufficient`.
  - `financial_note`, `prerequisites`, `tradeoffs` and `uncertainty`.
- `financial_ranking` and `resource_ranking`: each has `order` (definitive), `conditional` (numbers on incomplete evidence), `unranked`, `explanation` and `complete`.
- `disposal_guidance[]` — general end-of-life guidance, kept separate from the options.
- `grade` — the device grade (as from `/api/grade`). As-is resale prefers prices for that exact grade, then a working-device price minus published deductions (conditional), then the older condition channels.
- `repair_advice[]` — one entry per issue, most important first (`priority` 1 safety, 2 function, 3 appearance): `advice` (`inspect_first`, `unlock_first`, `repair`, `worth_for_resale`, `depends_on_option`, `not_worth_for_resale`, `optional`, `not_needed`, `get_quote`), `reason`, `level`/`level_text`, `repair_cost`, `repair_options`, `grade_now`/`grade_after`, `value_now`/`value_after`/`value_gain`.
- `safety.risks[].status` (from `/api/checks/plan`) can also be `identified_in_follow_up`.
- `safety_constrained`, `conditional_findings`, `rankings_differ` and `disclaimers`.

## POST /api/report

Body `{"snapshot": AssessmentSnapshot, "recommendation": RecommendationResult|null}`. Returns `text/markdown` as an attachment.
