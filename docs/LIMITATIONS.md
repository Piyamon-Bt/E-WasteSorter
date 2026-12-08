# Limitations and unverified behavior

## Not verified

- **Live providers: partly exercised.** The user's live runs reached OpenAI (physical assessment, price search) and Google Places, and two live calls of the earlier one-shot check follow-up questions returned valid results (30 Nov 2026; since replaced by the local per-check chat, which needs no API). The new severity fields in the physical assessment, grade-based price search and deductions have **not** been run live yet. Citation density, web-search coverage for Thai or other markets, and Places result quality are still unmeasured.
- **No accuracy measurement for the AI.** No claim is made about damage detection, severity levels, false alarms, identity suggestions or price quality. The existing dataset has not been run through the live model.
- **Sharpness model misses blur on the device alone.** It was trained on whole-photo synthetic blur. On 70 real labelled photos (7 Dec 2026) the average-only rule caught 16/40 blurry photos, because many were blurry only on the device while the background was sharp. The current rule also warns when any one of the five crops is blurry: 26/40 caught and 3/30 sharp photos warned on the same photos, which were used to choose the rule, so a new photo set is needed to confirm it. See `ml/README.md`.
- **Device detector is not trained for this task.** COCO Mask R-CNN often misses heavily cracked devices, busy backgrounds and unusual views (for example a laptop underside). Face views (phone front/back, laptop screen/keyboard/lid) accept a score of 0.3 instead of 0.5, and "device not found" is only a tip: it does not change the verdict and is not sent to the AI. Edge views (phone left/right/top/bottom, laptop left/right) skip framing, because COCO labels a phone edge as a knife, remote or scissors; only sharpness is checked there. The covered-area estimate is a rough heuristic (mask fill of the box plus any person mask).
- **Cost estimates** use list prices checked on 27 Oct 2026 and an assumed exchange rate (`USD_TO_THB=35`). They ignore free tiers and may differ from billed amounts. Spend outside the app is unknown unless entered as `PRIOR_SPEND_THB`.

## Product limits (by design for this MVP)

- One laptop or mobile phone per assessment. Photos are uploaded from a computer. English only.
- **View checks are slot-assignment only.** The app does not verify that a photo shows the named view. Photo quality is checked with resolution and brightness rules, the sharpness model and the device detector (see above).
- **Severity levels (0–4) are judgements on a shared scale**, not measurements, except battery health, cycle count, dead pixels and dead keys entered by the user. The grade (A–D) is a plain rule (the most severe issue decides); shops grade differently, so a grade-based price is still an approximation.
- **Prices by grade and deductions exist only where shops publish them.** Otherwise the as-is price falls back to condition channels or stays insufficient. Deductions are applied only when every level-2+ issue has one, and the result is conditional.
- **The chat per check is local** (scripted questions + a small text model; no API cost). Typed answers are read by similarity to example sentences: on 60 developer-written Thai/English sentences it was right 44 times, unsure 14 times (the user is asked to pick) and wrong twice (`ml/out/eval_text_model.json`). That set is not real user data, so real accuracy is unknown; negations and unusual wording can be misread. Collect real answers to measure and fine-tune it.
- No damage bounding boxes and no 3D damage display. The page keeps the original decorative 3D device models from the AIMS_Demo frontend; they show no assessment data.
- Functional results are user-reported. Identity is user-confirmed. “Evidence-verified” only means the photos gave *strong* identity evidence and the user kept that candidate unchanged.
- Re-checking a risk can clear it only when the AI's re-check of **new** photos says the issue is not present. That decision relies on model judgement, so the UI still advises caution.
- Prices: only cited pages in the selected country are accepted. Asking prices are not completed sales, and selling fees are not included. Ranges that mix genuine and aftermarket parts are labelled, not separated into options.
- The financial ranking covers cash outcomes only (resell as-is, repair then resell). A definitive order needs sale or buyback evidence on a common channel plus a complete repair cost. Anything else is listed as conditional. Reuse is shown as an avoided replacement cost (based on asking prices), not income.
- Repair costs depend on scenario mapping (`CHECK_NEEDS` and part keywords in `recommendations.py`). These map findings to possible causes; they are rules of thumb, not diagnoses. A shared repair (for example a screen assembly for cracked glass plus a touch fault) is counted once, but the app cannot know whether it fixes every finding.
- Recycle is never offered as a ranked option. This MVP has no way to establish end-of-life evidence (for example a professional's irreparability assessment), and price evidence alone is not enough. Uneconomic repairs are reported as an economic finding, and general disposal and battery-handling guidance is shown separately.
- Selling fees, shipping and taxes are not included in net proceeds.
- The resource ranking is a fixed qualitative order over the options present (reuse → repair & reuse → repair & resell → resell). No environmental savings are quantified.
- Local services are discovery only: no contact, booking or photo sharing. Distances are straight-line and shown only when you share your location. Listings do not prove certification, opening hours or repair capability.
- No accounts, history, drafts or resume. Reloading clears the assessment. Per-assessment limits are in memory and reset when the backend restarts; the budget ledger does not.
- Provider data handling (for example OpenAI's or Google's retention) depends on your provider account settings. Requests use `store=False` for OpenAI, but the app does not claim zero retention.

## Known technical gaps

- HEIC photos: most browsers other than Safari cannot display them, so the frontend asks the backend (`POST /api/photos/preview`) for a small JPEG preview. The original file is still what gets analyzed. If the backend is unavailable, the upload shows the file name instead of a preview. Multi-image HEIC files use the primary image only.

- The frontend mirrors the backend's risk-history rules (`frontend/src/lib/observations.ts`) only for highlighting. The backend remains the authority for blocking checks.
- Re-checks run one at a time per observation. A response that arrives after a newer request was sent for the same observation is ignored.

- The frontend copy of the required views (`frontend/src/content/devices.ts`) must be kept in sync with `REQUIRED_VIEWS` in `backend/app/schemas/physical.py` by hand.
- The country → currency map in `price_research.py` covers common countries only. Other countries accept any currency stated by a cited source, as long as the market matches.
- The mock follow-up keeps a suspected risk unresolved, so the "cleared after follow-up" path is only covered by backend tests, not the mock UI.
- Multipart uploads above about 1 MB may be spooled by Starlette into a temporary file during the request. It is closed (and deleted) when the request finishes.
- The frontend has no component/browser test suite. UI flows were checked manually in a browser in mock mode.
