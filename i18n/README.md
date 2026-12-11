# English version

The site is served in two languages:
- `ko/` holds the Korean original.
- `en/` holds the English version, built from `ko/` with the files in this folder.

Translations are written by hand, never by a machine-translation library. They are stored as
units in `tm.en.json`, which maps each Korean unit to its English unit. `i18n.py` finds the units
and puts translations back without touching markup, ids or links.

## What a unit is

A unit is the inner HTML of one text block (`p`, `li`, `td`, `h2`, `summary`, ...), or one plain
string from the reader data (a lifecycle question, for example). Inline tags inside a unit
(`a`, `strong`, `code`, `mark`, ...) stay in the unit and may move to fit English word order. Every
tag and attribute must survive unchanged. The only exception is the text of `alt`, `title`,
`aria-label` and `placeholder` values, which are translated.

## Translation rules

Terminology:
- Use `glossary.tsv`.
- Keep ids, code, commands, file names, URLs, option names and product names as they are. This
  covers CHK-REQ-001, SC-01-02, q-1-1-1-1, vLLM, SGLang, LoRA, KV cache, GPU, TP/PP/DP/EP and
  Kubernetes.
- Write `부록 B` as `Appendix B`, with the same letter. The site renumbers appendix letters while it
  runs, so never renumber them yourself.
- Write `N장` as `Chapter N` and `N.M` sections as `Section N.M`.

Modal verbs:
- `~해야 한다` becomes "must", and `~하지 않아야 한다` becomes "must not".
- `~할 수 있다` becomes "can" or "may". A recommendation becomes "should".

Procedures and statements:
- Procedural sentences ending in `~한다` or `~확인한다` become imperatives ("Verify that ...",
  "Record ..."). Descriptions stay in the present tense.
- Check questions (`~했는가?`) become yes/no questions: "Are the deployment configuration and
  request paths documented?"

Style:
- Use US English and sentence case for headings.
- Keep digits as digits.
- Write `A·B` as "A and B" or "A or B", whichever the sentence means.
- Leave no Korean in the English text. Where a Korean name matters (a law, a certification), put
  the English name first and the Korean in parentheses.

## Progress

Phase 1 is done:
- the UI
- the landing page and Chapters 1 to 6
- Appendices C and E
- the lifecycle checks data

Phase 2 is done:
- the detailed checks (`06_보안점검표와_보완방법.md`) and the reference procedures
  (`참고자료/생명주기별_점검연결.md`)
- the setup and run reference and the guide data (`readerGuideWorkflows`, `readerCommonReferences`,
  `readerGuideFieldRoles`, `readerPractical*`, `readerProfileFindings`)
- the "Applies to" text of every check, and the alt text of the figures
- the seven figures, redrawn in English in `assets/en/` (see `figures/README.md`)

All page titles are also translated, so the sidebar reads in one language.

Phase 3 is done:
- Appendices A, B and D (`부록_B_위협과_시나리오.md`, `부록_C_정책과_점검근거.md`,
  `부록_F_외부기준과_선행연구.md`)
- the scenario titles, cards and tags that check pages take from Appendix A (`SCENARIO_TAGS`,
  `scenario-inline-tags`)
- the threat map page: its markup, data, scenario cards and the text inside its code (see below)

The whole site is now in English. Korean stays only where it is meant to:
- file names and document keys, in links, ids and the record file names shown in tooltips
- the Korean names of laws and guidelines, in parentheses after the English name
- values that tools write in Korean, such as `profile_status: "계획값"`

To add or change content:
1. Add the documents and data keys to `SCOPE_PAGES` and `SCOPE_DATA` in `build_en.py`.
2. Extract their units with `i18n.units()` / `i18n.walk_strings()`.
3. Translate the units by hand and check them with `check_batch.py`.
4. When batches were translated in parallel, run `harmonize.py WORK`. It makes recurring labels
   read the same, such as status badges, "Normal behavior:" and requirement names in links.
5. Merge them with `merge.py`.
6. Build.

Some reader code finds content by its Korean wording; `CODE_PATCHES` in `build_en.py` lists those
places. Examples are the headings and table labels in the detailed checks, and the phrases
highlighted by `readerMarkImportant`. When a document joins the scope, give those comparisons the
English wording as well:
- `pinned.tsv` lists the English wording such code expects. `check_batch.py` enforces it.
- A pinned sentence start takes precedence over the engine-name rule.
- A `<summary>` that starts with an engine name (vLLM, SGLang) must start with it in English too.
  The reader shows those sections only for the selected engine.

To verify, render every route in `ko/` and `en/` and compare the markup (tags, classes, ids, links
and `data-check-id`). Block structure must match in order. Inline tags only have to match as a
multiset, because English word order can move them within a sentence. Ignore
`mark.reader-marker`; the highlighted phrases differ between languages.

At the end of phase 3, all 149 routes matched. Render with the browser tab in front and wait at least
about 700 ms per route. A tab in the background draws some decorations late and gives false differences.

The threat map runs in a sandboxed frame, so the page around it cannot read it. To compare the two
languages, serve a test page from a folder that links `ko/`, `en/` and `assets/`. Frame both maps without
a sandbox and send both the same `{type: 'bbls-explorer:route', hash}` messages. Start both frames fresh,
because the map remembers the last state of each view. At the end of phase 3, 480 map states matched:
- 317 routes: every component, flow, scenario, checklist and view item
- 163 clicks
The two-line names (`tspan`) are the one intended difference.

## The threat map page

`ko/위협지도_탐색.html` is a separate page. `build_map()` in `build_en.py` makes the English page from
it:
- Head text is replaced by fixed strings (`MAP_HEAD`).
- Markup outside scripts and styles is translated by unit. `MAP_MARKUP_TM` overrides a few words for
  the view switch.
- The data JSON (`<script id="data">`) is translated string by string and written back in the same
  format. The build checks that its keys and list lengths did not change.
- The scenario card fronts in the code (`const scenarioCardFront={…}`) are JSON too and are
  translated by unit.
- Other Korean text inside the code is replaced by segment, using `code.map.en.json`. A segment is
  the text of a string or template literal between `${…}` expressions. `jslits.py` finds them, and
  `check_segments.py` checks the translations.
- Figures point to `assets/en/`.
- English component names are about twice as wide as the Korean ones. `MAP_LAYOUT` breaks names longer
  than 16 characters into two lines. It also moves text that sits under a name down by one line.
  `MAP_ZONE_GROW` makes the "Observability and retention" zone taller to keep its name clear. Without these
  changes, names ran past their zone boxes and were cut off at the left edge of the attacker view.

`tags.en.json` holds the English for scenario tags (results, routes, CWE and OWASP names). The tag
data uses it, and `harmonize.py` uses it to make threat-tag spans in documents match.

## Building

`build_en.py` reads `ko/index.html` and `ko/위협지도_탐색.html` and writes the `en/` files. Units
that have no translation yet stay in Korean, and the page then shows a notice that the section is
not translated yet.

The build stops with an error if markup, ids or links differ from the Korean source anywhere,
except in translated text.
