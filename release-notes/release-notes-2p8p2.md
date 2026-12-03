# pydocmaker 2.8.2 Release Notes

**Release scope:** everything since `v2.8.1` (11 files changed, ~1080 insertions) — a configurable default template, automatic LaTeX package fixing, and template asset fixes.
**Version:** `2.8.2` (see `src/pydocmaker/__init__.py`)

---

## Highlights

- **Configurable default template** — `pyd.options.default_template_set(...)` selects the template the `tex`, `html` and `typst` backends use when no template is given (neither as an argument nor in the document metadata). Accepts a template id, a per-format dict, or `None` to reset.
- **LaTeX missing package auto-add** — when exporting to LaTeX with a custom template that does not load all the packages the generated body needs (e.g. `listings`, `xltabular`, `graphicx`, `xcolor`), pydocmaker warns and automatically inserts the missing `\usepackage` lines into the preamble. Works for classic Jinja2 templates and block templates; disable with `pyd.options.latex_add_missing_packages_set(False)`.
- **Fixes** — template ids passed directly to the convert backends now load their asset files, and user-provided attachments keep precedence over template assets in the `tex` backend.

---

## 1. Default template configuration

New config in `pydocmaker.templating` (exposed through the `pydocmaker.options` namespace):

| Name | Purpose |
|---|---|
| `config_default_template_set(value)` | set the default template: a template id (`'base'`, `'report'`) resolved per requested format, a dict mapping formats to template ids (`{'html': ..., 'typ': ..., 'tex': ...}`; alias keys `'typst'` and `'latex'` accepted), or `None` to reset to the backend built-in default |
| `config_default_template_get()` | return the configured value (`None`, str or dict) |
| `get_default_template_id(tformat)` | internal: resolve the configured id for a format, with candidate resolution mirroring `handle_template` |

All three convert backends (`ex_tex`, `ex_html`, `ex_typst`) consult the config when their `template` argument is `None`. Behavior details:

- Existence is *not* validated at set time (template dirs can be registered later); resolution happens per convert call.
- When the configured template cannot be resolved for a format, pydocmaker logs a warning ("configured default template ... was not found") and falls back to the built-in default template — a broken config never breaks an export.
- Precedence is unchanged: an explicit `template` argument always wins over the document metadata template, which wins over this config.
- Validation errors: `ValueError` for empty strings, invalid dict keys or empty dict values; `TypeError` for non-str/None/dict values or non-str dict values.

## 2. LaTeX missing package auto-add

When exporting to LaTeX (`doc.to_tex()` / `doc.to_pdf()` with the `tex` engine), the rendered document is checked after templating: packages the generated body needs but the template does not load are reported via a warning, and — enabled by default — the missing `\usepackage` lines are inserted into the preamble automatically.

Detection (`src/pydocmaker/backend/ex_tex.py`):

- Body constructs are matched to required packages: `lstlisting`/`\lstinline` → `listings`, `xltabular` → `xltabular`, `\includegraphics` → `graphicx`, `\textcolor`/`\color`/`\definecolor` → `xcolor`, `longtable`, `booktabs` rules, `\href`/`\url` → `hyperref`, `[H]` floats → `float`, `\enquote` → `csquotes`.
- Packages the template already loads count as used, including transitive provisions (e.g. `xltabular` provides `longtable`/`tabularx`/`array`; `xcolor` provides `color`); commented lines and the region after `\begin{document}` are ignored.
- Verbatim/`lstlisting` environments are stripped before scanning so code samples cannot trigger false positives (the environment markers are kept so `listings` stays detectable).
- Insertion happens after the last `\usepackage`/`\RequirePackage` line of the preamble, or right after `\documentclass` when the template loads no packages at all; `hyperref` is conventionally inserted last, and `xcolor` is added with the `[dvipsnames]` option (pydocmaker emits dvipsnames color names).
- Fragment/body-only output without a `\documentclass` is returned unchanged; block templates are supported.
- The auto-add can be disabled with `config_latex_add_missing_packages_set(False)` (leaving only the warning); the config is also exposed as `pyd.options.latex_add_missing_packages_get/set`.

## 3. Fixes

- **Template ids load their assets** — passing a registered template id directly to a convert backend (e.g. `doc.to_pdf(..., template='report')`) now collects the template's asset files (the global `assets/` folder and the template-specific `<id>.assets/` folder of the registered template directories), exactly like the metadata flow (`DocTemplate.from_tid`) always did. Raw template sources (strings, files outside the registered dirs) are unchanged.
- **User attachments keep precedence in `tex`** — template assets are merged into the formatter attachments without overwriting attachments explicitly provided with the document (`files_to_upload` / document images), matching the metadata flow.
- **Asset scanning skips subdirectories** — `TemplateDirSource` asset collection no longer raises `IsADirectoryError` when a registered template directory contains subfolders inside `assets/` folders.

## 4. Tests

- New `TestLatexPackageCheck` suite in `tests/test_ex_tex.py` (12 tests): used/needed package detection, transitive provisions, verbatim-content immunity, insertion after `\usepackage` and after `\documentclass`, disabled-config behavior, body-only fragments, commented lines, and block templates.
- New suites in `tests/test_templating.py`: `TestHandleTemplateIdAssets` (assets for jinja/block template ids), `TestDefaultTemplateConfig` (config roundtrips, alias keys, validation errors, resolution incl. dynamic template dirs and backend usage for all three formats), `TestDefaultTemplateBlockTemplates` (block templates as default for `tex`/`html`/`typst`), plus a PDF build through the direct-template-id asset flow.

## 5. Documentation

- `docs/s06_library_configuration.ipynb`: new sections "Default Template Configuration" and "LaTeX Missing Package Auto-Add" with runnable examples.
- `README.md`: both options documented in the library configuration example.

---

## Compatibility notes

- The default template config only affects exports where neither a `template` argument nor a document metadata template is present — existing code that always passes templates explicitly is unaffected.
- LaTeX output rendered with templates that were missing packages may now compile where it previously failed (the missing `\usepackage` lines are added); set `pyd.options.latex_add_missing_packages_set(False)` to keep old behavior.
