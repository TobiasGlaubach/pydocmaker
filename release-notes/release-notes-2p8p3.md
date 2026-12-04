# pydocmaker 2.8.3 Release Notes

**Release scope:** everything since `v2.8.2` — a document attachments API (files that travel with the document inside its metadata), export fixes for metadata attachments, and template asset precedence.
**Version:** `2.8.3` (see `src/pydocmaker/__init__.py`)

---

## Highlights

- **Document attachments API** — `Doc.set_attachments` / `update_attachments` / `add_attachments` / `get_attachments` store extra files (e.g. images referenced by a template) in the document metadata (`meta['data']['attachments']`, base64 encoded, JSON serializable). On `to_pdf()` / `to_tex()` they are decoded and written next to the compiled main file, so templates reference them by name (`image("logo.png")`, `\includegraphics{logo.png}`).
- **Export fixes for metadata attachments** — `to_pdf` / `to_tex` now base64-decode attachment files stored in the metadata (they used to be shipped undecoded for documents without a template, producing text files where binaries were expected), and explicit call arguments (`files_to_upload` / `attachments` / `additional_files`) take precedence over metadata entries again.
- **Attachment name hardening** — attachment names become file names inside compile folders and zip entries, so names that could escape them (absolute paths, `..` segments) are rejected with a `ValueError` at store and export time (`sanitize_attachment_name`).
- **Template asset precedence** — a template's own directory (loose files, `assets/`, `<stem>.assets/`) always wins; files from other registered template directories and the working directory only fill in *missing* keys (non-shadowing fallback), so shared-asset setups keep working while same-named files can no longer shadow a template's own assets.

---

## 1. Document attachments

Attachments are a `{name: base64-string}` mapping stored under `meta['data']['attachments']`:

```python
import pydocmaker as pyd

doc = pyd.Doc().add_text('My Report')

doc.set_attachments({'logo.png': pyd.load_file_b64('logo.png')})        # replace all
doc.update_attachments({'device.png': open('device.png', 'rb').read()})  # merge (bytes are encoded)
doc.get_attachments()   # -> {'logo.png': '...', 'device.png': '...'}

doc.to_pdf('myreport.pdf')  # logo.png / device.png are shipped with the compile folder
```

Behavior details:

- `bytes` values are base64-encoded on store and `data:...;base64,...` URI prefixes are stripped, so output from `load_file_b64` / `make_png_imageblob` / `image_from_file` can be given as-is; saved documents (`to_json`, `.pyd`, `.ipynb`, `.html`) stay JSON serializable.
- `add_attachments` is an alias for `update_attachments` (create-or-merge semantics like `add_meta`); `set_attachments` replaces all entries. `get_attachments` returns the live dict inside the metadata element.
- `Doc.set_meta` replaces the whole metadata data dict and thereby drops attachments (documented behavior); `update_meta` and `set_template_to_meta` keep them.
- Export precedence (highest first): explicit `files_to_upload` / `attachments` / `additional_files` call arguments, document metadata entries (`attachments`, then `files_to_upload`), the template's own asset files. Attachments are shipped for the `typst` and `tex` PDF engines and `to_tex()` (zipped LaTeX project / returned files dict).

## 2. Export fixes

- **`to_pdf` / `to_tex` decode metadata attachments** — attachment files stored in the document metadata are base64 strings by convention (as stored by `set_template_to_meta`, the CLI `-a/--assets` flow and the new attachments API). They are now decoded to bytes when no template is present in the metadata (the template flow always decoded them via `get_template_from_meta`); previously the raw strings could shadow the decoded values and were written as text files into the compile folder, breaking image references. The shared logic lives in `Doc._meta_files_and_params`, used by both exporters.
- **Explicit arguments keep precedence** — `to_pdf(files_to_upload=..., attachments=..., additional_files=...)` wins over entries stored in the document metadata again (the metadata used to silently override them).
- **`attachments` / `template` no longer leak as template parameters** — the reserved metadata keys are excluded in all exporters via the shared `RESERVED_META_KEYS` constant (`to_pdf`, `to_tex`, `to_html`, `to_typst`, `get_template_from_meta`); previously only the `to_typst` flow excluded them.
- **Data URI robustness** — `get_template_from_meta` (and the new decode paths) strip `data:...;base64,...` URI prefixes before decoding, so hand-written metadata with image-blob style values decodes correctly instead of silently producing wrong bytes.
- **Attachment name hardening** — attachment names become file names inside compile folders (`os.path.join` for the tex engine, pathlib for typst) and zip entry names, so names from untrusted documents could escape the compile folder (path traversal) or the archive (zip-slip). `sanitize_attachment_name` (in `pydocmaker.util`) rejects absolute paths, windows drive letters and `..` segments with a `ValueError`, and is applied when storing attachments, when decoding metadata attachments, when writing compile-folder files (tex and typst backends) and when writing zip entries (`to_tex`); sub paths such as `images/logo.png` remain allowed and are normalized.

## 3. Template asset precedence

- A template's attachments load from **its own directory** first (the global `assets/` and the template specific `<stem>.assets/` folders next to the template file, plus loose files referenced by the template source). Files from the **other registered template directories** are then merged in as a non-shadowing fallback that only fills in missing keys (`apply_asset_fallback`), so same-named files of other template directories can never shadow a template's own assets while setups that share assets across directories keep working.
- Loose file references (`\includegraphics{...}`, `#image("...")`, filename-like block template parameter defaults, ...) resolve against the template's own directory (and its assets folders) *first*, with the **working directory as a fallback** — restoring the 2.8.2 resolution behavior while guaranteeing the template's own files always take precedence.
- Template file location: bare template ids are resolved against the registered template directories *before* the working directory (`_locate_template_file`), so a same-named file in the working directory can no longer hijack the loose-reference scan of a registered template (wrong source scanned, arbitrary CWD files attached).
- The template specific assets folder follows the classic **first-dot stem convention** (`report.typ.j2` -> `report.assets/`, unified in `_assets_stem`), matching `TemplateDirSource.get_attachments`; the previously divergent last-dot rule of the new `get_own_attachments`/`_template_search_dirs` paths is aligned.
- Template file arguments that are directories are resolved to their single template file (same behavior as `resolve_template_argument` / the CLI `-t` option).
- Reference scans reuse the already in-memory template sources (`handle_template`, `DocTemplate.from_tid`, `resolve_template_argument` via the shared `_scan_template_source`) instead of re-reading the template files from disk.

## 4. Tests

- New `tests/test_attachments.py` (37 tests): the attachments API (fresh-document creation, replace/merge semantics, bytes/data-URI normalization, live-dict access, JSON round trip, `set_meta`/`set_template_to_meta` interplay, malformed input), `get_template_from_meta` decoding, `to_pdf` merge behavior (decoding, argument precedence, alias kwargs, no template-parameter leak, raw-template and template-id flows; recorded via a stubbed tex backend), `to_tex` attachment shipping (files dict and zip contents), attachment name sanitization (valid sub paths kept, traversal/absolute/drive-letter names rejected at store and export time), and a real typst end-to-end compile of a template-referenced attachment (skipped when typst is not installed).
- `tests/test_templating.py`: `TestOwnDirAttachments` updated/extended — own-directory precedence with non-shadowing cross-directory fallback, working-directory reference fallback without shadowing, template-file location not hijacked by CWD twins, and the first-dot `<stem>.assets` convention.

## 5. Documentation

- `README.md`: new "Document Attachments" section (API, precedence, name rules).
- `docs/datamodel.rst`: the `meta` element now documents the reserved `data` keys (`template_id` / `template`, `files_to_upload`, `attachments`) and the safe-name rule for attachment names.
- `docs/s07_saving_and_loading.ipynb`: new "Document Attachments" section with a runnable example (set/update/get, bytes and data-URI handling, JSON round trip).
- All docs notebooks: the saved output of the `print(pyd.__version__)` cells was refreshed to `2.8.3`.
- Docstrings: `Doc.set_attachments` / `get_attachments` / `update_attachments` / `add_attachments`, `Doc.to_pdf` (attachment precedence notes) and `Doc.to_tex`.

## 6. Other fixes

- `pydocmaker.backend.pdf_maker_tex` no longer emits a `SyntaxWarning` on import with Python >= 3.12 (an invalid `\T` escape sequence in an error message; the intended newline is used now).

---

## Compatibility notes

- Documents that stored attachments at the top level of the metadata element (an intermediate, unreleased behavior of the attachments API) are not read anymore — attachments live in `meta['data']['attachments']` only.
- Metadata attachment values must be base64 strings (or bytes); invalid base64 raises on export instead of silently producing corrupt files.
- Attachment names must be safe relative paths (no absolute paths, no `..` segments) — names that could escape the compile folder or zip archive now raise `ValueError` at store/export time. Sub paths such as `images/logo.png` keep working.
- `to_pdf` / `to_tex` with metadata attachments now actually include the files (previously ignored without a template); code relying on them being absent should pass explicit empty arguments.
- Template asset loading keeps the classic availability (cross-directory assets and working-directory references still resolve) but changes the precedence: a template's own directory always wins. Setups that relied on a *different* directory's same-named file overriding a template's own asset get the own-directory file now.
