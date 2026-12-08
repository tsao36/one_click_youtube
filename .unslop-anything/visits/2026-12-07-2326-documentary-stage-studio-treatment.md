Dr. Unslopovich's treatment
Verdict: The Studio now labels its own eleven steps consistently, keeps the selected step in view, and loads the scene editor without the undefined-variable error.
Stack: Plain HTML, CSS, and JavaScript web app; desktop browser UI.
Reviewed: Live Documentary Stage Studio, Stage 3 (Scenes), in Chrome at 2424×1296 while project_30 was running.
Score: 20/24 Outpatient — Task path 4 · Truth 4 · Native fit 4 · States 2 · Access ~3 · Specificity 3
Performance: Not profiled.

Changed
- `ui/app.js`: Stage pills now show their position in the active Studio workflow, and the selected pill scrolls into view. Workspace and loading headings state “Studio Stage N/total.” Fixed a `cIdx is not defined` runtime error in the character review header by using the shared section-level ratio control ID and removing the unused per-character argument.
- `ui/index.html`: Replaced the stale nine-stage comment; labeled the stepper as a horizontally scrollable Studio stage group and mark its selected step for assistive technology.
- `ui/styles.css`: Made the horizontal scrollbar easier to see using the existing gold and sunken-surface tokens.

The two project selectors remain because the top selector controls the globally active project while the Studio selector scopes its document-project list. Removing either would change a separate task.

Self-check
- Cover the logo: the navy and gold stage navigation still reads as this video creator, not a generic admin panel.
- Neighbor test: a generic project tracker would not use this production-specific eleven-stage workflow or scene editor.
- Containers: no cards or containers were added; the change is limited to the existing stepper and workspace labels.
- Colors: the scrollbar uses existing brand and surface tokens; its thumb indicates horizontal navigation.
- Dots and pills: the selected step has both text and styling; stage status badges retain their existing labeled status.
- Task: the existing stage controls remain in place; the active stage is brought into view.
- Detector: scanned `ui/index.html` and `ui/styles.css`; `ui/app.js` was skipped because it exceeds the detector's 1,000,000-character limit. Existing broad findings in the scanned files were outside this treatment; no unrelated hits were changed.
- Fresh look: the live view confirmed the selected Scenes stage reads 3/11, the stepper has a visible horizontal scrollbar, and the workspace heading reads “Studio Stage 3/11.” No independent fresh-context reviewer was available.
- Not checked: 375, 768, 1280, and 1920 px layouts; light mode; 200% zoom; keyboard-only traversal; screen-reader announcements; empty/error/offline states; profiling. Tests were not run.

Verification
- `node --check ui/app.js` passed.
- `git diff --check` passed (Git printed line-ending normalization warnings).
- Live Chrome confirmed Stage 3 renders with 64 storyboard scenes and no `cIdx` error. The unrelated project_30 production job remained running; no project data was changed.
