# pydocmaker 2.8.1 Release Notes

**Release scope:** everything since `v2.8.0` (6 files changed, ~790 insertions) — templating library API parity with the CLI plus fixes.
**Version:** `2.8.1` (see `src/pydocmaker/__init__.py`)

---

## Highlights

- **Template file paths for `Doc.set_template_to_meta`** — the library API now accepts the path of an existing template file (`str` or `pathlib.Path`) or a directory containing exactly one template file, in addition to registered template ids. The document format (`tformat`) is inferred from the file when it is not given explicitly.
- **Attachment machinery for the library API** — template sources are scanned for external file references and file-valued template parameters are auto-attached, for *both* file paths and registered template ids. `doc.set_template_to_meta('template.typ', template_params=...)` now attaches the referenced images exactly like `pydocmaker build -t path/to/template.typ`.
- **Reusable templating helpers** — the attachment scanner and raw-template registration moved from the CLI into `pydocmaker.templating` as documented public functions, so library code and the CLI share one implementation.
- **Fixes** — engine detection for registered template ids, resolution of bare `.j2` template names, and unbounded ad-hoc registration growth in batch builds.

---

## 1. `Doc.set_template_to_meta` accepts template files and directories

Previously the `template_id` argument only accepted template ids resolved from the registered template directories. It now accepts:

| Input | Behavior |
|---|---|
| registered template id (`'base'`, `'report.typ'`, ...) | unchanged, but the referenced files of the template source are collected as attachments (see section 2) |
| existing template file path (`str` or `pathlib.Path`) | the file is registered as an ad-hoc template (same mechanism as the CLI `-t` option) and used directly |
| directory with exactly one template file (searched recursively) | resolved to that file |
| directory with none or several template files | `FileNotFoundError` listing the candidates |

The format is inferred from the template file name (`.html`/`.htm`, `.tex`/`.latex`, `.typ`, also behind a `.j2` extension) when `tformat` is not given explicitly. The `on_exist`, `with_params`, `with_assets` and `test_found` semantics are unchanged; collected attachments follow the `with_assets` flag and the `on_exist` overwrite protection.

New error surfaces: `TypeError` for template arguments that are neither `str` nor `Path`, and `ValueError` when the format of a raw template file cannot be determined.

## 2. Attachment machinery parity for template ids

The template source — of a raw file *and* of a registered id, resolved to its on-disk file — is scanned for references to external files, and every found file is embedded into the document metadata (`files_to_upload`):

- LaTeX: `\includegraphics`, `\input`, `\include`, `\lstinputlisting`, `\bibliography`, `\addbibresource`
- Typst: `image()`, `bibliography()`, `read()`, `include`, `json/yaml/csv/toml/xml(...)`
- filename-like block-template parameter defaults (catches macro-indirected references such as `\includegraphics{\pProjectLogo}` whose `\providecommand` default is an image)

String template parameter values that point at existing files (searched next to the template first, then in the working directory, then as absolute paths) are loaded as attachments and rewritten to their bare basename. The caller's `template_params` dict is not modified.

## 3. New public helpers in `pydocmaker.templating`

The implementation moved out of the CLI module; `pydocmaker.cli` keeps thin delegating wrappers so CLI behavior (including warnings on stderr) is unchanged. New public API:

| Name | Purpose |
|---|---|
| `resolve_template_argument(template, tformat=None, template_params=None, warn=None)` | shared resolution behind `set_template_to_meta` and the CLI `-t` option: id / file path / directory → registered template id, format, attachments and (file-value-rewritten) parameters |
| `register_raw_template_file(template, source=None)` | registers a raw template file in a throwaway template directory and returns its ad-hoc template id; memoized by path + content hash so repeated registrations of the same unchanged file (batch builds) do not accumulate registered temp directories |
| `find_template_file_references(source, tformat, base_dir=None, warn=None)` | scans a template source for external file references, returns `(attachments, unresolved)` |
| `load_param_file_values(params, template_dir=None, warn=None)` | loads file-valued string parameters as attachments and rewrites the values to their basename |
| `template_file_tformat(path, source=None)` | format of a template file from its name, with a content-sniffing fallback |
| `TEMPLATE_FILE_EXTS`, `JINJA_TEMPLATE_EXTS`, `FILENAME_LIKE_RE`, `TEX_FILE_REF_RES`, `TYP_FILE_REF_RES` | the extension tables, filename pattern and reference-scan regexes (previously CLI-internal) |

All warning messages go through the given `warn` callable, defaulting to the `pydocmaker` logger instead of hard-coded stderr prints.

## 4. Fixes

- **`determine_engine_from_template` resolves template ids** — registered ids (e.g. `'report'`, `'tdd-template-report.typ'`) now map to their engine (`'html'`/`'tex'`/`'typ'`) instead of returning `None` when the id is not an existing relative path, so the engine inference in `Doc.to_pdf` works for ids. Raw template sources (multi-line strings, markup) skip the directory lookup entirely.
- **Bare `.j2` template names keep resolving** — a jinja2 template without a document-format extension in its name (e.g. `x.j2`) is resolved by its exact id in `set_template_to_meta`; a previously possible content-sniffed format override would have made the id + format lookup unsatisfiable (`FileNotFoundError`).
- **No duplicate ad-hoc registrations** — repeated `set_template_to_meta(<template file path>)` calls with the same unchanged file reuse the registered id instead of registering a new temporary directory each time (previously an O(n²) directory-scan growth in batch loops).
- Removed a `SyntaxWarning` (invalid escape sequence) from the `determine_engine_from_template` docstring.

## 5. Tests

14 new tests in the opt-in extensive templating suite (`tests/test_templating_extensive.py`, new class `TestSetTemplateToMetaFilePaths`): `Path`/`str` file arguments, format inference, LaTeX/Typst reference scanning, file-valued parameters (including caller-dict immutability), registered-id attachment parity, directory resolution (single/ambiguous/empty), the bare `.j2` regression, registration deduplication, error types and a PDF build through the file-path flow.

---

## Compatibility notes

- `set_template_to_meta` gives file paths precedence over template ids (a string that names an existing file in the working directory is used as a file) — the same precedence the CLI `-t` option always had.
- Templates attached by file path are registered under an ad-hoc id (`raw_<digest>_<name>`) stored in the document metadata. As with the CLI flow, such documents render with a warning ("will continue without template") when rebuilt in a later process where the temporary registration no longer exists — pass the file path again or register the containing directory with `register_new_template_dir` to restore the template.
