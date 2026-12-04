# pydocmaker

<p align="center">
  <img src="https://img.shields.io/github/v/release/TobiasGlaubach/pydocmaker">
  <img src="https://img.shields.io/pypi/v/pydocmaker">
  <!-- <img src="https://img.shields.io/pypi/dm/pydocmaker"> -->
  <img src="https://img.shields.io/github/license/TobiasGlaubach/pydocmaker">
  <img src="https://img.shields.io/pypi/pyversions/pydocmaker">
  <img src="https://img.shields.io/codecov/c/github/TobiasGlaubach/pydocmaker">
  <img src="https://github.com/TobiasGlaubach/pydocmaker/actions/workflows/main.yml/badge.svg">

</p>

<div align="center">

  ![Icon](icon.png)

</div>

A minimal easy to use python document maker to create reports in `pdf`, `md`, `typst`, `html`, `docx`, `tex` and more formats. Written purely in python, but optional features use external non python libraries such as `typst` or pandoc (if installed). Nearly no code written by AI (some test cases, and some documentation was written by AI tools)


- **NOTE:** some functions will try to call pandoc and fall back if not found.
- **NOTE:** exporting PDFs by default works using `typst`. All other engines need optional dependencies, such as either a latex compiler or Microsoft Word, or Libreoffice.

Full documentation at https://pydocmaker.readthedocs.io/en/latest/

For an **example of a created PDF document** please see [README.pdf](https://github.com/TobiasGlaubach/pydocmaker/blob/main/README.pdf) (located within the root folder of this repository) which is this `README.md` file converted to pdf via `pydocmaker` and `typst` with the `report` template.  

## Installation

Install via:

```bash
pip install pydocmaker
```


## TL;DR; Code examples

### Snippet:

```python

import pydocmaker as pyd

doc = pyd.Doc.get_example()
doc.show()
```

### Minimal Usage Example:

```python

import pydocmaker as pyd

doc = pyd.Doc() # basic doc. Workd like a list, We always append new content to the end
doc.add('dummy text') # adds raw text

# this is how to add parts to the document
doc.add_pre('this will be shown as preformatted') # preformatted
doc.add_md('This is some *fancy* `markdown` **text**') # markdown
doc.add_tex(r'\textbf{Hello, LaTeX!}') # latex
doc.add_table([['John Doe', "30"]], header=['Name', 'Age'], caption='example table') # table

# this is how to add an image from link
doc.add_image("https://github.githubassets.com/assets/GitHub-Mark-ea2971cee799.png", caption='Github Logo')

# this is how to add matplotlib figures to your report
import matplotlib.pyplot as plt
fig = plt.figure()
plt.plot([1,2,3], [6,5,7])
doc.add_image(fig, caption='Example figure', width=0.7)

# show will render and show a doc when in an iPython
# environment such as jupyter or colab, on the terminal 
# it will fall back to use rich console instead
doc.show()
```

### "Showing" Documents in iPython/Terminal

the `Doc` class has a method called `show` which will detect if its running in `Ipython`. If it does it will render the document and show it. 
If not it will fallback to a rich consiole and do its best to show the content on the terminal (on a terminal image support is very limited).
The desired rendering format can be set with the `engine` argument. `rich`, `markdown`, `HTML`, or `PDF` is possible. 

Any environment:
**NOTE**: when rendering with "rich" console image support is very limited, since images will be printed on the console as pixels (with the size being scaled down to the console width)

```python
doc.show()
doc.show('rich')
doc.show('rich', embed_images=False)
```

In `Ipython` (such as Jupyter or Colab) any of the following:

```python
doc.show('md')
```

Or: 
```python
doc.show('html')
```

Or:
```python
doc.show('pdf')
```
**NOTE**: some IDEs do not support the PDF option and instead open a "save" dialog, but in a browser with jupyter this works

### Exporting:

export via:

```python
# returns string
text_html = doc.export('html')
# or write a file
doc.export('path/to/my_file.html')
```

Or alternatively:

```python
doc.to_html('path/to/my_file.html') # will write a HTML file
doc.to_pdf('path/to/my_file.pdf') # will write a PDF file via typst
doc.to_pdf('path/to/my_file.zip') # will write the whole latex project dir as a pdf file
doc.to_markdown('path/to/my_file.md') # will write a Markdown file
doc.to_docx('path/to/my_file.docx') # will write a docx file
doc.to_textile('path/to/my_file.textile.zip') # will pack all textile files and write them to a zip archive
doc.to_tex('path/to/my_file.tex.zip') # will pack all tex files and write them to a zip archive
doc.to_ipynb('path/to/my_file.ipynb') # will write a ipynb file

doc.to_json('path/to/doc.json') # saves the document
```

### Saving and Loading (Minimal)

A minimal example showing how to save and load `Doc` objects. `Doc.save` accepts a file path (string or `pathlib.Path`) or a file-like object. When no path is provided it returns the rendered content (HTML by default). `Doc.load` accepts a JSON string/bytes, a path, or a stream.

```python
import pydocmaker as pyd

doc = pyd.get_example()

# save to common formats (case-insensitive suffixes are supported)
doc.save('report.html')      # writes HTML
doc.save('report.json')      # writes JSON
doc.save('report.ipynb')     # writes an ipynb (may depend on environment)

doc2 = pyd.load('report.json') # load back in (should now be same as doc)

json_str = doc.save(format='json') # save as in-memory string in given format
loaded = pyd.load(json_str) # and load back


```

Supported save/load formats for `Doc.save`/`Doc.load`:

- `.html`, `.pyd`, `.pydoc`  — HTML serialization/serialization used by pydocmaker
- `.ipynb`                    — Jupyter notebook (may require additional environment support)
- `.json`                     — Raw document JSON (recommended for round-trip fidelity)

**Note**: Saving and Loading is fundamentally different from exporting a report (e.G. to_html), since save/load allows round trip loading and saving, while exporting makes nice documents to view in other other software and not load again.  


### Command Line Interface (CLI)

`pydocmaker` also ships with a command-line interface that covers the most common workflows
without writing any Python code. It is registered as the ``pydocmaker`` console script and can
also be run as a module::

    pydocmaker <command> [arguments]
    python -m pydocmaker.cli <command> [arguments]

**Commands:**

| Command        | Description                                         |
|----------------|-----------------------------------------------------|
| `example`      | Write the built-in example document                 |
| `show`         | Display a document on the terminal                  |
| `build`/`convert` | Convert document(s) into another format (default: PDF) |
| `check`        | Validate the syntax of a document or template       |
| `extract`      | Print a template's parameters as JSON               |
| `template`     | Copy a registered document template                 |

**Output formats:** `pdf`, `md`/`markdown`, `html`, `typ`/`typst`, `tex`/`latex`, `json`,
`docx`/`word`, `ipynb`, `textile`, `pydoc`/`pyd`.

**Quick examples:**

```bash
# Generate the example document as PDF
pydocmaker example pdf -o example.pdf

# Convert markdown to PDF (output: README.pdf)
pydocmaker build README.md

# Convert markdown to HTML with a custom template
pydocmaker build README.md -f html -t base.tex --pTitle "My Report"

# Show a saved document in the terminal
pydocmaker show rich doc.json
pydocmaker show html doc.json

# Validate a block template and see its parameters
pydocmaker check base.tex
pydocmaker extract base.typ

# Copy a template for editing
pydocmaker template base.tex -o my_custom_template.tex
```

**Template parameters** can be supplied via ``-p/--parameters`` (a JSON string or file path),
or as unknown ``--name value`` arguments that `pydocmaker` collects automatically::

```bash
# Using --name value arguments
pydocmaker example pdf -t base --pAuthor "Jane Doe" --pTitle "My Report"

# Using a JSON file
pydocmaker build doc.md -p params.json

# Using a JSON string
pydocmaker build doc.md -p '{"pTitle": "From JSON"}'
```

**Attachments** for templates (images, logos, bibliography files) can be given explicitly
with ``-a/--assets``::

```bash
pydocmaker build README.md -t report.tex -a ./assets -a logo.png
```

For the full CLI reference see the documentation: [CLI Reference](https://pydocmaker.readthedocs.io/en/latest/cli_reference.html).


### Configuring Options:

All configurable options for this package are in `pydocmaker.options`. They are always callable 
functions with "*_get", "*_set", "*_scan" etc. 

```python

import pydocmaker as pyd

pyd.options.pandoc_allowed_set(False)
print(pyd.options.pandoc_allowed_get())

pyd.options.pdf_engine_set('typst') # default
print(pyd.options.pdf_engine_get())

# select the default template used by the tex/html/typst backends when no
# template is given (None -> the backend built-in default template)
pyd.options.default_template_set('report')
pyd.options.default_template_set({'html': 'base', 'typ': 'report.typ', 'tex': 'report.tex'})
pyd.options.default_template_set(None) # reset

# automatically add missing latex packages to the preamble (default True)
pyd.options.latex_add_missing_packages_set(True)
print(pyd.options.latex_add_missing_packages_get())

```

**Default template** — `pyd.options.default_template_set(...)` accepts a template id (`'base'`, `'report'`), a dict mapping formats to template ids (`{'html': ..., 'typ': ..., 'tex': ...}`) or `None` to reset. When unset or not resolvable, the backends keep using their built-in default template. The precedence is unchanged: an explicit `template` argument always wins over the document metadata template, which wins over this config.

**LaTeX missing packages** — when exporting to LaTeX with a custom template that does not load all the packages the generated body needs (e.g. `listings`, `xltabular`, `graphicx`, `xcolor`), pydocmaker logs a warning and (unless disabled via `pyd.options.latex_add_missing_packages_set(False)`) inserts the missing `\usepackage` lines into the preamble automatically. This works for classic Jinja2 templates as well as for block templates.


### Block Templates (comment-delimited, standalone-compilable)

Besides the classic Jinja2 templates (`.j2` files), pydocmaker supports **block templates**: plain
`.html`, `.tex` and `.typ` files that carry `pydocmaker:` markers inside comments. These files stay
valid and compilable standalone (the native compilers ignore the parameter constructs and show the
body placeholder) while pydocmaker can render, scaffold and update them without ever modifying the
file on disk during render.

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

```typst
// pydocmaker:parameters:begin
// pydocmaker:param:title
#let title = "My Report"
// pydocmaker:param:acronyms
#let acronyms = (SNR: "Signal-to-Noise Ratio")
// pydocmaker:parameters:end

// pydocmaker:body:begin
placeholder text
// pydocmaker:body:end
```

```html
<!-- pydocmaker:parameters:begin -->
<!-- pydocmaker:param:title -->
<meta name="pydocmaker:param:title" content="My Report">
<!-- pydocmaker:parameters:end -->
<body>
<!-- pydocmaker:body:begin -->
placeholder text
<!-- pydocmaker:body:end -->
</body>
```

Engine selection is automatic (markers in the template source select the block engine) and can be
forced with the `template_engine` argument (`'auto'` (default), `'jinja2'` or `'blocks'`) on
`Doc.to_html`, `Doc.to_typst` and `Doc.to_pdf`:

```python
import pydocmaker as pyd

doc = pyd.Doc().add_text('Hello Block Templates')

# auto-detection: marked sources render through the block engine
out = doc.to_typst(template='my_template.typ', template_params={'title': 'Rendered'})

# explicit override
out = doc.to_typst(template='my_template.typ', template_engine='blocks')
out = doc.to_typst(template='my_template.typ', template_engine='jinja2')
```

The `pydocmaker.blocktmpl` subpackage exposes the engine directly:

```python
from pydocmaker import blocktmpl

blocktmpl.detect(source)                    # True if block markers are present
blocktmpl.parse(source, tformat='typ')      # parse into a BlockDocument
blocktmpl.scaffold(source, tformat='typ', params={'title': 'V1'})   # insert missing blocks
blocktmpl.update_params(source, {'title': 'V2'})                    # write values back (idempotent)
blocktmpl.render(source, body='...', params={'title': 'V2'})        # replace body + apply params
```

When resolved from a template directory, an **exact file name** (`'base.tex'`) resolves to the block
file even when a `base.tex.j2` twin exists; **short IDs** (`'base'`) keep preferring the `.j2` file
for backward compatibility. Shipped examples: `base.tex`, `base.html`, `base.typ` in
`src/pydocmaker/templates/`.

NOTE for LaTeX templates: parameter names that collide with LaTeX kernel macros (`title`, `author`,
`date`) produce inert `\providecommand` definitions; use names such as `reporttitle` when the value
shall be displayed in the document body.


### Document Attachments

Attachments are extra files (e.g. images referenced by a template) that travel with the document
inside its metadata element (`meta['data']['attachments']`, a `{name: base64-string}` mapping, so
saved documents stay JSON serializable). On `to_pdf()` / `to_tex()` they are decoded and written
next to the compiled main file, where templates can reference them by (relative) name:

```python
import pydocmaker as pyd

doc = pyd.Doc().add_text('My Report')

# add attachment files (bytes are base64-encoded automatically,
# data-URI prefixes are stripped)
doc.set_attachments({'logo.png': pyd.load_file_b64('logo.png')})   # replace all
doc.update_attachments({'device.png': open('device.png', 'rb').read()})  # merge
doc.get_attachments()   # -> {'logo.png': '...', 'device.png': '...'}

# the template then references them by name, e.g. in Typst:
#   #image("logo.png", width: 2cm)
# or in LaTeX:
#   \includegraphics[width=2cm]{logo.png}

doc.to_pdf('myreport.pdf')  # logo.png / device.png are shipped with the compile folder
```

Notes:

- `add_attachments` is an alias for `update_attachments` (create-or-merge semantics, like
  `add_meta`); `set_attachments` replaces all existing entries.
- Attachment names must be safe relative paths: sub folders such as `images/logo.png` work, while
  absolute paths and `..` segments are rejected with a `ValueError` (they would escape the compile
  folder or the zip archive when exporting an untrusted document).
- Precedence (highest first): explicit `files_to_upload` / `attachments` / `additional_files`
  call arguments, document metadata entries, the template's own asset files
  (see `set_template_to_meta`).
- Attachments are shipped for the `typst` and `tex` PDF engines and `to_tex()`; the metadata
  template flow (`get_template_from_meta`) picks them up for all template-based exporters.
- `Doc.set_meta` replaces the whole metadata dict and thereby drops attachments as well.


### Install Optional Requirements


#### Optional Requirement `pandoc`

In order to get all functionality `pandoc` needs to be available. Please follow the recommended installation steps on the software projects webpage. For convenience the minimal installation is listed here:

On Linux (Debian/Ubuntu) install via: 

```bash
sudo apt update
sudo apt install pandoc
```

On MacOS: 

```bash
brew install pandoc
```

On Windows: 

```bash
winget install JohnMacFarlane.Pandoc
```


### Optional Requirement `Latex`

In order to get all functionality a latex compiler needs to be available. Please follow the recommended installation steps on the webpage. For convenience the minimal installation is listed here:

On Linux (Debian/Ubuntu) install via: 

```bash
sudo apt update
sudo apt install texlive-full
```

On MacOS:

```bash
brew install --cask mactex
```

On Windows:

```bash
winget install MiKTeX.MiKTeX
```

### Optional Requirement for DOCX either `libreoffice` or `win32com`


Some DOCX functionality need either Microsoft Windows and Microsoft Word and the `win32com` library or `libreoffice` available. 


#### Installing `pywin32` (Windows only)

Install via: 
```bash
pip install pywin32
```

#### Installing `libreoffice`

On a Linux (Debian/Ubuntu) system insall via:

```bash
sudo apt update
sudo apt-get install libreoffice
```

On MacOS: 

```bash
brew install --cask libreoffice
```

On Windows:

```bash
winget install TheDocumentFoundation.LibreOffice
```

**NOTE**: You need to add the folder with the libreoffice executeables to PATH in windows. 

### Writing Word docx Documents with templates and fields

Below is an example on how to use pydocmaker to write word docx documents from format templates
and also automatically "replace" fields (MergeFields in Word or plain text) to be filled out in 
the docx document with text from python.

(**NOTE**: some of the code below utilized the ``win32com`` api and only works on windows)

prepare a report, a template and some fields in the template:

```python

import pydocmaker as pyd

metadata = {
    'repno': "1234",
    "summary": "This is a nice workflow for automatically creating docx documents",
    "date": "2025-12-13",
    "comment": f"this works!",
    "author": "Me"
}

# HOWTO: 
#  Adding MergeFields In Word to replace them later: 
#    Go to Insert → Quick Parts → Field → MergeField.
templatepath = 'my/path/template.docx'
outpath = 'my/path/outfile.docx'

# get a pyd example document to show the concept
doc = pyd.get_example()

```

this is the quick and easy way using the common pydocmaker api:

```python
# three different examples below
docx_bts = doc.to_docx("my/path/outfile.docx", template=templatepath, template_params=metadata, use_w32=False)
docx_bts = doc.to_docx("my/path/outfile_w32.docx", template=templatepath, template_params=metadata, use_w32=True)
docx_bts = doc.to_docx("my/path/outfile_w32_comp.pdf", template=templatepath, template_params=metadata, use_w32=True, as_pdf=True, compress_images=True)
```

