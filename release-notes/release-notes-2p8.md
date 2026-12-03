# pydocmaker 2.8.0 Release Notes

**Release scope:** everything since `v2.7.0` (35 commits) — 77 files changed, ~19,500 insertions.
**Version:** `2.8.0` (see `src/pydocmaker/__init__.py`)

---

## Highlights

- **New `pydocmaker` command-line interface** — build, convert, show, check, extract, template and list templates from the shell, with automatic template parameter handling, attachment scanning and glob input support.
- **Block templating engine (`pydocmaker.blocktmpl`)** — a new, Jinja2-free template scheme based on `pydocmaker:` comment markers. Templates stay valid `.html` / `.tex` / `.typ` documents and compile standalone with native tools.
- **Lossless document persistence** — save/load pydocmaker documents as self-rendering HTML (`.html` / `.pyd` / `.pydoc`), Jupyter notebooks (`.ipynb` with embedded payload) or JSON, with round-trip fidelity; new root-level `pydocmaker.load()` / `pydocmaker.save()` and `Doc.load()` / `Doc.save()` API.
- **Massive conversion speedup** — all markdown/latex→pandoc conversions of a document are now batched into a single pandoc call per input format (`pandoc_convert_batch`), plus lazy imports and cached template lookup for much faster startup and rendering.
- **tectonic support** — the tectonic LaTeX engine is now supported alongside pdflatex / lualatex / xelatex.
- **New report templates** — new plain (non-Jinja) `base` and full-featured `report` block templates for typst, latex and html, with automatic legacy parameter name mapping.

---

## 1. New CLI (`pydocmaker` command)

A complete command-line interface was added (`src/pydocmaker/cli.py`, registered as console script `pydocmaker`). Runnable as `pydocmaker <cmd>` or `python -m pydocmaker.cli <cmd>`. All document data goes to stdout, all status/warning messages to stderr, so output pipes cleanly.

### Commands

| Command | Description |
|---|---|
| `example` | Write `Doc.get_example()` in a given format to `-o` file or stdout (format inferred from the output extension). |
| `show` | Display a document via `Doc.show()` — engines: `auto`, `html`, `md`, `tex`, `typ`, `rich`, `console`, ... Defaults to the built-in example when no input is given. |
| `build` (alias `convert`) | Convert one or more documents into a target format (**default: pdf**). Accepts glob patterns (`pydocmaker build "abc*.tex"`); inputs are never merged — each file builds individually to "input name with extension exchanged". |
| `check` | Validate syntax of a pydocmaker JSON/HTML document or a blocktemplate file; prints `file:/kind:/syntax:` diagnostics and found template parameters as JSON. **Exit 0 = OK, 1 = not OK.** |
| `extract` | Print a template's parameters as JSON (block templates: declared parameters; Jinja2 templates: undeclared variables). |
| `template` | Copy a registered template to a file or stdout (input: bare format, template id, or full file name). |
| `templates` | List all template files in registered template directories. |

### Readable input formats for `build`

JSON pydocmaker (`.json/.pyd/.pydoc`), payload-bearing HTML (`.html`), `.ipynb` (with `--nocode` to drop code cells), `.md`, `.tex`/`.latex`, `.typ`/`.typst`, and any plain-text file (via `Doc.add_text`). Special cases:

- `.typ` files are compiled **directly** by the typst engine (pdf only).
- Plain `.tex` files are built as standalone LaTeX documents (latex engine, no pydocmaker preamble wrapper) unless `-t` is given.

### Output formats

`pdf`, `md`/`markdown`, `html`, `typ`/`typst`, `tex`/`latex`, `json`, `docx`/`word`, `ipynb`, `textile` (→ `.textile.zip`), and the new lossless `pydoc`/`pyd` format (→ `.pyd`). Binary formats (pdf, docx) refuse to dump into an interactive terminal.

### Automatic template parameters (signature feature)

Any *unknown* long option on templating commands becomes a template parameter — values are JSON-parsed when possible and CLI parameters override `-p/--parameters` values:

```bash
pydocmaker build report.pyd -t report.typ --pDocTitle "My Report" --n 5
```

`-p/--parameters` accepts a JSON object string, a JSON file path or `@file.json`. `-a/--assets` (repeatable) attaches single files or whole folders (recursive, relative paths as keys).

### Automatic attachment machinery

- Template files given via `-t` are **scanned for file references** (LaTeX: `\includegraphics`, `\input`, `\include`, `\lstinputlisting`, `\bibliography`, `\addbibresource`; Typst: `image()`, `bibliography`, `read()`, `include`, `json/yaml/csv/toml/xml(...)`) plus filename-like block-template parameter defaults — referenced files are attached automatically.
- String parameter values pointing at existing files are auto-attached and rewritten to their basename.
- LaTeX macro-name baking: `--pProjectLogo` overrides are rewritten directly into the template's `\providecommand` so they win over defaults.
- Merge order for same-named attachments (later wins): scanned template refs → parameter-loaded files → `--assets`.
- **Library API parity:** `Doc.set_template_to_meta` now accepts template file paths (`str` or `pathlib.Path`) and directories containing exactly one template file in addition to template ids, infers the format from the file when `tformat` is not given explicitly, and applies the same attachment machinery (source scan + file-valued parameters) for registered template ids — so `doc.set_template_to_meta('template.typ', template_params=...)` attaches the referenced images exactly like `pydocmaker build -t path/to/template.typ`. `determine_engine_from_template` now also resolves registered template ids (not only existing file paths) to their engine.

### Exit codes & safety

- `0` success, `1` check failed, `2` usage/runtime error (errors surface as `error: <message>` without a traceback).
- Overwrite protection (output may never equal input), glob-no-match errors, binary-input detection, and "template has no effect for X output" warnings.
- Global flags: `-t/--template`, `-p/--parameters`, `-a/--assets`, `-v/--verbosity` (0 quiet … 3+ full backend output; passed to the pdf/tex/typst backends), `--version`.

Full reference: `docs/cli_reference.rst` (also new in this release), including 9 example workflows and a quick-start cheat sheet.

---

## 2. Block templating engine (`pydocmaker.blocktmpl`) — beta

Classic Jinja2 `.j2` templates are not valid `.tex`/`.typ`/`.html` documents — they break native compilers, editors and static analysis. The new **block templating engine** uses `pydocmaker:` markers inside *native comments*, so the template is a fully standalone-compilable document: native constructs (`\providecommand`, `#let`, `<meta>`) evaluate normally, and the body placeholder stays visible.

Rendering is **span surgery on the source string** — the body block is replaced and parameter assignments are rewritten in memory; the file on disk is never modified during render, and untouched regions (whitespace, comments, CRLF, BOM) are preserved byte-for-byte.

### Syntax

Markers must stand alone on their line. Scalar parameters are declared with the next line holding the native assignment; dicts/lists use native description/itemize literals (LaTeX), nested dict/array literals (Typst) or JSON `<script>` blocks (HTML).

**LaTeX:**
```latex
% pydocmaker:parameters:begin
% pydocmaker:param:title
\providecommand{\title}{My Report}
% pydocmaker:param:acronyms
\newcommand{\acronyms}{%
\begin{description}
\item{SNR}{Signal-to-Noise Ratio}
\end{description}
}
% pydocmaker:parameters:end

\begin{document}
% pydocmaker:body:begin
placeholder text
% pydocmaker:body:end
\end{document}
```

**Typst:**
```typst
// pydocmaker:parameters:begin
// pydocmaker:param:title
#let title = "My Report"
// pydocmaker:body:begin
placeholder text
// pydocmaker:body:end
```

**HTML:** scalars via `<meta name="pydocmaker:param:title" content="My Report">`, dicts/lists via `<script type="application/json" data-pydocmaker-param="acronyms">…</script>`.

Anything else inside a parameters block (e.g. `\usepackage{...}`, extra CSS) is static content preserved verbatim. `body` is a reserved parameter name. Strict-mode errors include format, marker name, 1-based line number and a remedy hint; lenient mode (`strict=False`) collects warnings instead.

### Public API

```python
import pydocmaker

pydocmaker.parse_block_template(source, tformat=None, strict=True)   # -> BlockDocument
pydocmaker.scaffold_block_template(source, params=None, body=None)   # insert missing blocks (idempotent)
pydocmaker.update_block_params(source, params, tformat=None)         # idempotent write-back; None removes a param
pydocmaker.render_block_template(source, body, params=None)          # body replacement + param overrides
pydocmaker.detect_block_template(source)                             # has markers?
pydocmaker.BlockTemplate(template, params=None, ...)                 # DocTemplate-compatible wrapper
```

Format adapters exist for `html`, `tex` and `typ` (stdlib-only, stateless). `detect_format()` sniffs the format from content (HTML tags, `#let`/`#set`, `\documentclass`) or marker comment syntax.

### Engine selection

`template_engine='auto'` (the new default in `Doc.to_html` / `Doc.to_typst` / `Doc.to_pdf` / `handle_template`) picks the block engine when markers are present; `'jinja2'` and `'blocks'` force an engine. Resolution is backward compatible: exact file names (`'base.tex'`) resolve to the block file even when a `.j2` twin exists; **short IDs (`'base'`) still prefer the `.j2` file**, and `<id>.params.json` remains authoritative for defaults.

### Shipped block templates

New plain (non-Jinja) templates in `src/pydocmaker/templates/`:

- `base.typ`, `base.tex`, `base.html` — minimal templates with `p`-prefixed parameters (`pTitle`, `pAuthor`, `pDate`, `pAcronyms`, `pApplicables`, `pReferences`).
- `report.typ`, `report.tex` — comprehensive report templates (adapted from roland-KA's basic-report Typst template): title page, TOC, list of figures/tables, acronyms/applicables/references sections, configurable headers/footers, roman/arabic page numbers, and ~20 parameters (`pSubtitle`, `pAbstract`, `pDocCategory`, `pTitlepageInfoDict`, `pHideToc`, `pLogoFile`/`pLogoB64`, ...). `report.tex` uses `pLogoFile` (file attachment) instead of base64.

### Jinja2 templates deprecation note

Jinja2 `.j2` templates remain fully supported but are now documented as **outdated** in favor of block templates (`docs/s03_template_examples.ipynb` opens with a warning; see `docs/blocktemplating.rst`). No runtime `DeprecationWarning` is emitted yet. There is currently no `.j2` → block migration tool.

New docs page: `docs/blocktemplating.rst` (added to the docs index).

---

## 3. Saving & loading — lossless document persistence

### New formats and round-tripping

- **Self-rendering HTML** (`.html`, `.pyd`, `.pydoc`): the full document JSON is embedded in a `<script id="pydocmaker-payload">` tag. The file renders itself in the browser with three view modes — *plain view* (default), *render nicely* (lazy-loads marked + DOMPurify from CDN, sanitized) and *show raw JSON*. Load is lossless (`Doc.dumps()` equality after round-trip).
- **Jupyter notebooks** (`.ipynb`): the document is stored in `metadata["pydocmaker-payload"]` (plus a rendered visual representation in cells). Loading prefers the embedded payload and ignores the rendered cells.
- **JSON**: `Doc.dump()` with a `CommonJSONEncoder` (handles datetime, sets, Path, enums, bytes, numpy arrays, pandas DataFrames, exceptions and jinja2 `Undefined` sentinels); `MyJSONDecoder` resurrects `Undefined` objects on load — even template-undefined parameters survive the round-trip.

### New API

```python
import pydocmaker

doc = pydocmaker.load(path_or_url_or_stream)          # HTML, IPYNB or JSON — content-sniffing
pydocmaker.save(doc, "report.html")                    # or .pyd / .pydoc / .ipynb / .json

doc = pydocmaker.Doc.load(...)                         # same as pydocmaker.load
doc.save("out.ipynb")                                  # extension overrides format arg
```

- Sources accepted: file paths (`str` / `Path`), `http(s)` URLs (lazy `requests` import), file-like objects, bytes, and raw content strings — on both load and save.
- `Doc.load` sniffs content, so extension-independent loading works (HTML must contain the pydocmaker payload; IPYNB must contain `"cells"`).
- Case/format tolerant: `.HTML`, `format='IPYNB'`, no-suffix paths with explicit `format`, and file-like destinations are all handled.
- `pydocmaker.load_file_b64()` (now exported) lets `add_image` accept file paths and file pointers directly.

The old `Doc.load_json` remains. Heuristic conversion of plain notebooks (no payload) is unchanged, with improved fidelity: `<pre>`-unwrapping, HTML output conversion via pandoc with graceful fallback, base64 image extraction (width parsed from `max-width: NN%`), and broken output types rendered as red verbatim blocks instead of raising. New tests: `tests/test_io_ipynb.py` (~700 lines), `tests/test_io_html.py`, `tests/test_core.py`.

---

## 4. Performance

- **Batched pandoc conversion** (`pandoc_convert_batch` in `backend/pandoc_api.py`): N markdown/latex blocks are joined with a UUID-based split token and converted in **one pandoc subprocess per input format** instead of N subprocess calls — a massive speed improvement for document export. Wired into the Typst formatter via placeholder registration during (possibly nested) digesting, with fallback chain batch → per-block → `cmarker`/`mitex`. A regression test proves 40 blocks convert in ≤ 2 pandoc calls.
- **Lazy imports** for `ex_docx`, `ex_rich`, `ex_html` (markdown/urllib), `ex_tex` (latex/markdown), the loaders, and other heavy modules — `import pydocmaker` is now much lighter and optional dependencies no longer break the import.
- **Template lookup performance**: `TemplateDirSource` memoizes directory scans; `resolve_template_id()` uses `list_templates()` instead of compiling every template; `DocTemplate.from_tid()` now loads params/assets and compiles only the one template actually requested (previously it walked and compiled the whole directory). `clear_cache()` available for invalidation.
- Default verbosity lowered to `0` (less console noise).

---

## 5. LaTeX / PDF backends

- **tectonic support**: `_allowed_compilers = ['tectonic', 'pdflatex', 'lualatex', 'xelatex']`; `config_latex_compiler_scan/set/get/testset` now find and select tectonic, which runs with automatic rerun handling (`tectonic --reruns <n>`).
- **Table page/row breaks**: tables with a header row now render via `xltabular` (`USE_XLTABULAR = True`) with wrapping `X` columns, repeated headers (`\endfirsthead`/`\endhead`) and "Continued on next page" foots — long tables now break correctly across pages and rows. Headerless tables fall back to `tabular`. Default templates gained `xltabular`, `array`, `calc`, `booktabs`.
- **Too-long columns wrap** at punctuation (zero-width-space insertion in the Typst backend — see below).
- **Cell/header escaping**: table cell content is escaped by default (prefixed `%%latex/%latex/%tex` strings still pass through raw); captions are escaped in both table renderers.
- **File reference resolution**: new `_copy_missing_file_refs()` scans LaTeX sources for `\includegraphics`/`\input`/`\bibliography`/… and Typst sources for `image()`/`read()`/`include`/data-file references and copies referenced local files into the temporary compile folder, so bare-name references resolve. Attachment keys may now contain subpaths (`images/logo.png`).
- Pandoc macro cleanup: stray `\passthrough`, `\tightlist`, `\lstinline`, `\Verb` without a matching `\providecommand` are stripped with a warning.
- Error reporting shows the first **and** last 500 chars of the LaTeX log.
- `Doc.to_tex()` behavior change: a destination ending in `.tex`/`.latex` (or literal `'tex'`) now writes **plain LaTeX source** instead of the ZIP project; literal `'zip'` / `.zip` / streams keep the ZIP behavior. `Path` objects are accepted.

---

## 6. Typst backend

- **Configurable pandoc usage for markdown rendering**: new `pydocmaker.config_use_pandoc_for_md_render_set(True|False)` / `config_use_pandoc_for_md_render_get()` control whether markdown elements are converted via pandoc inside pydocmaker (default, `True`) or rendered natively within the Typst document via the cmarker plugin (mitex is used for latex fallback when pandoc is absent). The setting is read by the backend at render time, so it takes effect immediately.
- **Default template rewritten** as a block template (markers + `p`-prefixed params) with `#set document(title: ...)` and kv-table renderers for acronyms/applicables/references.
- **Tables**: `#show figure.where(kind: table): set block(breakable: true)` so tables break at page ends; a `wrappable()` helper inserts zero-width spaces at punctuation so overly long column text wraps instead of overflowing.
- **Cosmetics**: green text is darkened (35%) in the default/base/report templates for readability; default acronyms removed (empty by default now); libraries list is sorted.
- `convert()` gained `template_engine` and `verb` parameters; logo auto-injection extended (`pLogoB64Pydocmaker`).

---

## 7. Parameter mapping (`pydocmaker.param_mapping` — new module)

Legacy template parameter names are now **automatically mapped** to the new `p`-prefixed names on every render — no user action required:

`project→pProject`, `title→pDocTitle`, `doc_no→pDocNo`, `revision→pDocRevision`, `status→pDocStatus`, `date→pDate`, `author→pAuthorName`, `approved_by→pApprovedBy`, `released_by→pReleasedBy`, `confidential→pIsConfidential`, `acronyms→pAcronyms`, `applicables→pApplicables`, `references→pReferences`.

- Non-destructive and idempotent: legacy keys are kept (old `{{ title }}` templates keep working), the input dict is not mutated, and new-name values win over legacy ones.
- Template-aware: conversion only happens when the target template actually declares the new name; placeholder-mirroring values (e.g. a date that equals the template's own default) do not block conversion.
- Applied in `DocTemplate.render`, `blocktmpl.render` / `update_params`, and `Doc.to_html` / `to_typst` / `to_pdf` / `to_tex` as well as the backend Jinja2 exporters.

~450 lines of dedicated tests in `tests/test_param_mapping.py`.

---

## 8. New helpers & config surface

- `pydocmaker.log` — module logger (`"pydocmaker"`) replacing ad-hoc prints; exported at package root.
- `pydocmaker.remove_undefined(params)` — strips jinja2 `Undefined` objects and sentinel strings from parameter dicts (applied in `DocTemplate.render`).
- `pydocmaker.templating.get_template_params(template_id=None, ...)` — parameters of one or all templates (`.params.json` wins; otherwise jinja2 undeclared-variable inference; block templates return their declared params).
- `pydocmaker.templating.resolve_template_id(template_id, ..., tformat=None)` — robust short-ID/file-name resolution with format priority.
- `pydocmaker.config_use_pandoc_for_md_render_set/get()` — whether pandoc is used for markdown rendering (default `True`; set `False` to render markdown natively via cmarker in Typst).
- `pydocmaker.load_notebook` re-exported from the package root.

---

## 9. Documentation & tests

- **New docs**: `docs/cli_reference.rst` (full CLI reference) and `docs/blocktemplating.rst` (block template engine), both added to the docs index/examples.
- **Notebooks regenerated** for 2.8.0: getting started, template examples, library configuration, saving & loading, detailed examples, plus the README (with new "Block Templates" section) and a regenerated `README.pdf` via the updated `create_readme_pdf.py`.
- **Massively expanded test suite** (~7,000 new lines): `tests/test_cli.py` (~1300 lines, end-to-end subprocess tests for every command), `tests/test_blocktmpl_{parser,values,inference,render,integration}.py` (~1300 lines), `tests/test_io_ipynb.py` (~700), `tests/test_param_mapping.py` (~450), `tests/test_templating_extensive.py` (~475, opt-in via `PYDOCMAKER_TEST_TEMPLATING=1` or `PYDOCMAKER_TESTFULL=1`), `tests/test_backend_pandoc.py`, `tests/test_ex_typst.py`, `tests/test_templating.py`, `tests/test_core.py`.
- Extensive templating tests are switched **off by default** (opt-in via env var).
- Packaging: templates folder is now shipped as package data (`[tool.setuptools.package-data]`), `beautifulsoup4` added as explicit requirement.

---

## 10. Breaking changes & deprecations

- **Jinja2 `.j2` templates are declared outdated** in the docs in favor of block templates (still fully supported; short-ID resolution still prefers `.j2` twins).
- `Doc.to_tex()`: a destination ending in `.tex`/`.latex` now writes plain LaTeX source instead of the ZIP project (`'zip'` / `.zip` / streams unchanged).
- `auto_escape_template_params='auto'` semantics moved into the tex backend: plain Jinja2 templates escape plain-text values; block templates are never pre-escaped (the block engine escapes when serializing, preventing double-escaping).
- Default verbosity lowered to `0`.
- New console script is registered: `pydocmaker`.

