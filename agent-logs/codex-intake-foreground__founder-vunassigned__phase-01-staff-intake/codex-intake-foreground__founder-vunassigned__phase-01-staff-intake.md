# Phase report — 01 Staff intake

## Metadata

- **Agent** codex-intake-foreground (Codex)
- **Founder version** unassigned
- **Phase** 01 staff intake
- **Status** Completed for local review
- **Date (UTC)** 2026-12-03
- **Task** Foreground item suggestions and mobile Date found containment
- **Branch / commit** work, based on ca7d8d987fb236976a9e2fc5a88d8bb7704eb2aa

## Objective and scope

- **Goal** Suggest editable public details for the likely photographed subject and allow manual intake when the subject is unclear. Keep the date field inside the public listing card.
- **Scope** Detection postprocessing, the staff intake form, and local validation.
- **Out of scope** Changing model weights, the category taxonomy, publication, access control, storage or database schemas.

## Work performed

- **Detection** The previous selector kept the highest scoring supported class. The revised selector weighs confidence, the box’s visible area, and its center in the unpadded photo. A small peripheral detection alone cannot supply a draft. Comparable distinct objects, conflicting labels, or a prominent unsupported item can trigger the existing 422 response. Repeated boxes for one subject are compared by overlap. Common furniture and people are treated as context.
- **Fields** Applied suggestions use the selected box’s color and class. An uncertain color leaves the editable color field empty. Automatic intake can fill a title cleared before selecting a new photo. Staff edits during processing take priority. A rejected suggestion clears earlier machine-filled values and retains staff edits. The live form starts with an explicit category choice.
- **Layout** The intake fields have shrinkable grid tracks. The native date input is constrained to the available width. Its type, required state, and date limit remain native.
- **Files** Production changes are in `src/lib/photos/item-draft.ts` and `src/interface/{intake-photo.ts,staff.ts,styles.css}`. The style guide and coordination board record the form behavior and review state. `tests/item-identification.test.ts` covers subject selection. `tools/intake-review/` and the loopback preview provide the original procedural PNG and interactive fixture. Browser scripts cover intake, manual category selection, and private preview boundaries.
- **Decisions** Conservative geometry thresholds favor abstention for small or ambiguous subjects. The existing cup and bottle category mappings still apply. Classification does not infer a lid, brand, material, or ownership clue.

## Validation and results

- `npm test` passed 90 tests. `npm run test:mocks` passed 14. Lint, root and Phase 2 typechecks, interface formatting and `git diff --check` passed.
- `npm run model:download:identification` installed the verified weights. `next build --webpack` (local binary) and `npm run check:identification:bundle` passed. The independent semantic-search asset download failed before its first file after three attempts, so the standard prebuild with both models was not verified.
- The actual local ONNX worker and old/new selectors were compared with synthetic composites. A corner patch of the standard scikit-image 0.26.0 coffee fixture was pasted onto the drawn bottle scene at widths 90, 120, 150 and 180 pixels. All four formerly produced “Orange cup” and now abstain. Four analogous two-cup scenes with a large grayscale foreground cup retained “Gray cup.” The original bottle drawing alone also abstained. These examples are regression checks, not a general accuracy estimate.
- `python tools/phase2-browser-test.py InterfaceTest.test_foreground_intake_on_phones InterfaceTest.test_live_intake_ignores_stale_suggestions_and_reconciles_a_lost_upload_response` passed in Chromium. At 320, 375, 390 and 430 CSS pixels, the native date box stayed inside the card with either an empty or populated date. The fixture yielded Gray bottle, bottle, gray and a matching description with both boxes available. A background-only response cleared automatic values. Manual edits survived retry/removal, and private notes and storage stayed out of the preview.
- `CHROMIUM_PATH=/usr/bin/chromium python tools/phase3-browser-test.py WorkflowChecks.test_http_fixture_intake_public_preview_and_private_rejection_note` passed with its local HTTP fixture.
- **Tests not run** Playwright WebKit downloads returned HTTP 403. Physical iOS Safari and a persisted Supabase workflow were not tested. The original user photograph was not sent to a model or added to source control.
- **Deliverables** A local commit and binary-capable patch, plus an isolated browser preview with synthetic staff data and a generated PNG.

## Thoughts and reflections

- **What worked well** Holding detector outputs fixed tested the form and selector together. The real-model composites also reproduced the reported wrong-background description.
- **What was difficult** A detector may see only the background cup. The browser fixture explicitly supports that case alongside a successful foreground detection.
- **Trade-offs** Small, off-center belongings or several similarly prominent items may require manual entry.
- **Future validation** Compare these thresholds on a representative, consented set of item photos, including items with low contrast and partially cropped subjects.

## Cross-agent and cross-phase comments

- **Independent browser review** Use Node 24 from the checkout root. Run `node tools/phase2-preview.mjs` and open `http://127.0.0.1:4173/intake-review`. Download the synthetic photo and select it in the form. Toggle Detector output to Background glass only, then click Suggest item details. The preview uses production staff-form, HTTP adapter, and selection code with fixed model boxes. It accepts no mutations.
- **Dependencies / assumptions** The review page needs Node 24 only. The production worker still uses the pinned YOLOX Nano model. For the scripted phone test install the repo’s Python Playwright requirement and Chromium, or set `LOSTLINK_TEST_BROWSER=webkit` when Playwright WebKit is installed.
- **Integration concern** Manual live intake now requires an explicit category. The existing browser fixtures select one before previewing.
- **Open question** Founder version was not supplied. No assignment version was inferred.

## Follow-up and handoff

- **Remaining work** Independent browser review and physical iPhone confirmation.
- **Review scope** Check a recognized foreground item, a background-only detection, staff correction, private preview and date-field containment.
- **Reference** The local harness is in `tools/intake-review/`. The original screenshot is excluded from the patch.
