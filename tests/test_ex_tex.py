import unittest
import os, inspect, sys
from unittest.mock import patch

current_dir = os.path.dirname(os.path.abspath(inspect.getfile(inspect.currentframe())))
parent_dir = os.path.dirname(current_dir)

from src.pydocmaker.backend import ex_tex

# the PandocBatchMixin class may live in the installed "pydocmaker" package or
# in the local "src.pydocmaker" package depending on the environment; resolve
# the module object that actually owns the mixin's pandoc function globals so
# the patches below hit the functions the formatter really calls
pandoc_batch = sys.modules[ex_tex.PandocBatchMixin.__module__]


class TestLatexElementFormatter(unittest.TestCase):
    """Basic tests for the LatexElementFormatter."""

    def setUp(self) -> None:
        self.formatter = ex_tex.LatexElementFormatter()

    def test_digest_markdown_non_pandoc_fallback(self):
        with patch.object(ex_tex, 'can_run_pandoc', return_value=False):
            result = self.formatter.digest({'typ': 'markdown', 'children': '# Title'})
        self.assertIsInstance(result, str)
        self.assertNotIn('PYDOCMAKER', result)
        self.assertEqual(self.formatter._pending, [])

    def test_digest_latex_passthrough(self):
        result = self.formatter.digest({'typ': 'latex', 'children': '$x^2$'})
        self.assertIsInstance(result, str)
        self.assertNotIn('PYDOCMAKER', result)

    def test_digest_verbatim(self):
        result = self.formatter.digest({'typ': 'verbatim', 'children': 'code snippet'})
        self.assertIn('lstlisting', result)
        self.assertIn('code snippet', result)

    def test_digest_table(self):
        data = {
            'typ': 'table',
            'children': [['a', 'b']],
            'header': ['col1', 'col2'],
            'caption': 'Test Table'
        }
        result = self.formatter.digest(data)
        self.assertIn('tabular', result)
        self.assertIn('Test Table', result)

    def test_format_empty_list(self):
        self.assertEqual(self.formatter.format([]), '')

    def test_format_scalar_inputs_match_base_semantics(self):
        # the mixin format override must preserve the BaseFormatter.format
        # semantics for non list inputs
        self.assertEqual(self.formatter.format(''), '\n\n')
        self.assertEqual(self.formatter.format({}), '\n\n')
        self.assertEqual(self.formatter.format({'typ': 'text', 'children': 'hello'}),
                         self.formatter.digest({'typ': 'text', 'children': 'hello'}))


class _PerBlockReferenceFormatter(ex_tex.LatexElementFormatter):
    """Formatter replicating the previous per-block pandoc conversion behavior."""

    def digest_markdown(self, children='', **kwargs) -> str:
        if ex_tex.can_run_pandoc():
            # the old code called pandoc directly; conversion errors
            # propagated to BaseFormatter.digest which rendered the error
            s = ex_tex.pandoc_convert(ex_tex.replace_bcolors(children), 'markdown', 'latex',
                                      is_binary=False, is_code=True)
        else:
            ex_tex._lazy_import()
            s = str(ex_tex.md.convert(ex_tex.replace_bcolors(children)).lstrip('<root>').rstrip('</root>'))

        return ex_tex.map_colornames(s, kwargs.get('color'))


class TestPandocBatching(unittest.TestCase):
    """Tests for the batched pandoc conversion in LatexElementFormatter."""

    MD_BLOCKS = [
        {'typ': 'markdown', 'children': '# Heading One'},
        {'typ': 'markdown', 'children': 'Some *italic* and **bold** text with unicode: \u00e4\u00f6\u00fc \u20ac \u03b1\u03b2\u03b3'},
        {'typ': 'markdown', 'children': '```python\nprint("hello")\n```'},
        {'typ': 'markdown', 'children': ''},
        {'typ': 'markdown', 'children': '- item a\n- item b\n- item c'},
        {'typ': 'markdown', 'children': '# Colored heading', 'color': 'red'},
        {'typ': 'markdown', 'children': 'Custom end block', 'end': '\n'},
    ]

    NESTED_DOC = [
        {'typ': 'markdown', 'children': '# Nested Test'},
        {'typ': 'table',
         'children': [[{'typ': 'markdown', 'children': '**cell md 1**'}, {'typ': 'latex', 'children': '$c_1$'}],
                      [{'typ': 'latex', 'children': r'\emph{cell tex}'}, {'typ': 'markdown', 'children': 'cell md 2'}]],
         'header': ['A', 'B'], 'caption': 'nested table'},
        {'typ': 'iter', 'children': [
            {'typ': 'markdown', 'children': 'in iter md'},
            {'typ': 'latex', 'children': r'$in\_iter\_tex$'},
            {'typ': 'verbatim', 'children': [
                {'typ': 'markdown', 'children': 'md inside verbatim'},
                {'typ': 'latex', 'children': '$v$'},
            ]},
        ]},
        {'typ': 'text', 'children': 'plain text'},
        {'typ': 'verbatim', 'children': 'just code', 'lang': 'python'},
    ]

    def _assert_same_as_reference(self, doc):
        old = _PerBlockReferenceFormatter()
        new = ex_tex.LatexElementFormatter()
        o = old.digest(list(doc))
        n = new.digest(list(doc))
        self.assertEqual(o, n)
        self.assertNotIn('PYDOCMAKER', n)
        self.assertEqual(new._pending, [])

    def test_digest_markdown_only_matches_reference(self):
        self._assert_same_as_reference(self.MD_BLOCKS)

    def test_digest_nested_matches_reference(self):
        self._assert_same_as_reference(self.NESTED_DOC)

    def test_digest_per_element_calls_match_reference(self):
        # degenerate batching: one digest call per element must give the same output
        doc = self.MD_BLOCKS
        o = ''.join(_PerBlockReferenceFormatter().digest(e) for e in doc)
        n = ''.join(ex_tex.LatexElementFormatter().digest(e) for e in doc)
        self.assertEqual(o, n)
        self.assertNotIn('PYDOCMAKER', n)

    @unittest.skipUnless(ex_tex.can_run_pandoc(), 'pandoc is not installed')
    def test_convert_spawns_at_most_one_pandoc_process(self):
        doc = [{'typ': 'markdown', 'children': f'# Section {i}\n\ntext {i}'} for i in range(20)]

        real_batch = pandoc_batch.pandoc_convert_batch
        real_conv = ex_tex.pandoc_convert
        counts = {'batch': 0, 'single': 0}

        def counting_batch(blocks, *args, **kwargs):
            counts['batch'] += 1
            return real_batch(blocks, *args, **kwargs)

        def counting_single(*args, **kwargs):
            counts['single'] += 1
            return real_conv(*args, **kwargs)

        with patch.object(pandoc_batch, 'pandoc_convert_batch', counting_batch), \
                patch.object(pandoc_batch, 'pandoc_convert', counting_single):
            out, _ = ex_tex.convert(doc)

        self.assertEqual(counts['batch'], 1)
        self.assertEqual(counts['single'], 0)
        self.assertNotIn('PYDOCMAKER', out)

    @unittest.skipUnless(ex_tex.can_run_pandoc(), 'pandoc is not installed')
    def test_chunked_batching_produces_identical_output(self):
        doc = self.MD_BLOCKS
        unchunked = ex_tex.LatexElementFormatter().digest(list(doc))
        with patch.object(pandoc_batch, 'PANDOC_BATCH_CHUNK_SIZE', 2):
            chunked = ex_tex.LatexElementFormatter().digest(list(doc))
        self.assertEqual(unchunked, chunked)

    @unittest.skipUnless(ex_tex.can_run_pandoc(), 'pandoc is not installed')
    def test_batch_failure_falls_back_per_block(self):
        doc = [{'typ': 'markdown', 'children': f'block number {i}'} for i in range(3)]

        real_conv = ex_tex.pandoc_convert

        def failing_batch(blocks, *args, **kwargs):
            raise RuntimeError('mocked batch failure')

        def conv_failing_for_block1(children, *args, **kwargs):
            if 'block number 1' in children:
                raise RuntimeError('mocked per-block failure')
            return real_conv(children, *args, **kwargs)

        with patch.object(pandoc_batch, 'pandoc_convert_batch', failing_batch), \
                patch.object(pandoc_batch, 'pandoc_convert', conv_failing_for_block1):
            formatter = ex_tex.LatexElementFormatter()
            result = formatter.digest(list(doc))

        self.assertNotIn('PYDOCMAKER', result)
        self.assertEqual(formatter._pending, [])
        # the two healthy blocks still get real pandoc output
        self.assertIn(real_conv('block number 0', 'markdown', 'latex', is_binary=False, is_code=True), result)
        self.assertIn(real_conv('block number 2', 'markdown', 'latex', is_binary=False, is_code=True), result)
        # the failing block falls back to the error lstlisting block
        self.assertIn('ERROR WHILE HANDLING ELEMENT', result)
        self.assertIn('lstlisting', result)
        self.assertIn('block number 1', result)

    @unittest.skipUnless(ex_tex.can_run_pandoc(), 'pandoc is not installed')
    def test_batch_failure_renders_error_block_uncolored_conversion_colors_kept(self):
        # a failing block gets the red lstlisting error block while healthy
        # colored blocks keep their color wrapping
        doc = [{'typ': 'markdown', 'children': f'block number {i}', 'color': 'blue'} for i in range(2)]

        real_conv = ex_tex.pandoc_convert

        def failing_batch(blocks, *args, **kwargs):
            raise RuntimeError('mocked batch failure')

        def conv_failing_for_block1(children, *args, **kwargs):
            if 'block number 1' in children:
                raise RuntimeError('mocked per-block failure')
            return real_conv(children, *args, **kwargs)

        with patch.object(pandoc_batch, 'pandoc_convert_batch', failing_batch), \
                patch.object(pandoc_batch, 'pandoc_convert', conv_failing_for_block1):
            formatter = ex_tex.LatexElementFormatter()
            result = formatter.digest(list(doc))

        self.assertNotIn('PYDOCMAKER', result)
        self.assertEqual(formatter._pending, [])
        # the healthy colored block keeps its color wrapping
        self.assertIn('\\color{NavyBlue}', result)
        # the failing block is rendered as an uncolored error block
        self.assertIn('ERROR WHILE HANDLING ELEMENT', result)
        self.assertIn('block number 1', result)

    def test_non_pandoc_fallback_unchanged(self):
        # without pandoc the python markdown fallback path must stay intact
        with patch.object(ex_tex, 'can_run_pandoc', return_value=False):
            formatter = ex_tex.LatexElementFormatter()
            md = formatter.digest({'typ': 'markdown', 'children': '# Title', 'color': 'red'})
            self.assertNotIn('PYDOCMAKER', md)
            self.assertEqual(formatter._pending, [])
            self.assertIn('Title', md)

    def test_pending_never_leaks_between_calls(self):
        formatter = ex_tex.LatexElementFormatter()
        p1 = formatter.digest({'typ': 'markdown', 'children': 'first call'})
        self.assertEqual(formatter._pending, [])
        p2 = formatter.digest({'typ': 'markdown', 'children': 'second call'})
        self.assertEqual(formatter._pending, [])
        self.assertNotEqual(p1, p2)
        self.assertNotIn('PYDOCMAKER', p1 + p2)

    @unittest.skipUnless(ex_tex.can_run_pandoc(), 'pandoc is not installed')
    def test_digest_markdown_registers_placeholder_without_pandoc_call(self):
        # while digesting, markdown elements must not trigger pandoc calls
        real_batch = pandoc_batch.pandoc_convert_batch
        real_conv = ex_tex.pandoc_convert
        calls = []

        with patch.object(pandoc_batch, 'pandoc_convert_batch',
                          lambda blocks, *a, **kw: calls.append('batch') or real_batch(blocks, *a, **kw)), \
                patch.object(pandoc_batch, 'pandoc_convert',
                             lambda *a, **kw: calls.append('single') or real_conv(*a, **kw)):
            formatter = ex_tex.LatexElementFormatter()
            ret = formatter.digest({'typ': 'markdown', 'children': '# lazy'})

        # during digesting nothing was converted; conversion happened at flush
        self.assertEqual(ret, ex_tex.pandoc_convert('# lazy', 'markdown', 'latex', is_binary=False, is_code=True) + '\n\n')
        self.assertEqual(calls, ['batch'])


MINIMAL_TMPL = (
    "\\documentclass[a4paper]{article}\n"
    "\\usepackage{geometry}\n"
    "\\begin{document}\n"
    "{{ body }}\n"
    "\\end{document}\n"
)

NO_USEPACKAGE_TMPL = (
    "\\documentclass[a4paper]{article}\n"
    "\\begin{document}\n"
    "{{ body }}\n"
    "\\end{document}\n"
)

COMMENTED_USEPACKAGE_TMPL = (
    "\\documentclass{article}\n"
    "% \\usepackage{listings}\n"
    "\\begin{document}\n"
    "{{ body }}\n"
    "\\end{document}\n"
)

# new style comment-delimited block template (pydocmaker: markers)
BLOCK_TMPL = (
    "\\documentclass[a4paper]{article}\n"
    "\\usepackage{geometry}\n"
    "% my custom block template\n"
    "% pydocmaker:parameters:begin\n"
    "% pydocmaker:param:pTitle\n"
    "\\providecommand{\\pTitle}{My Title}\n"
    "% pydocmaker:parameters:end\n"
    "\\begin{document}\n"
    "% pydocmaker:body:begin\n"
    "Document body placeholder\n"
    "% pydocmaker:body:end\n"
    "\\end{document}\n"
)

BLOCK_TMPL_NO_USEPACKAGE = (
    "\\documentclass[a4paper]{article}\n"
    "% my custom block template\n"
    "% pydocmaker:parameters:begin\n"
    "% pydocmaker:param:pTitle\n"
    "\\providecommand{\\pTitle}{My Title}\n"
    "% pydocmaker:parameters:end\n"
    "\\begin{document}\n"
    "% pydocmaker:body:begin\n"
    "Document body placeholder\n"
    "% pydocmaker:body:end\n"
    "\\end{document}\n"
)


class TestLatexPackageCheck(unittest.TestCase):
    """Tests for the missing latex package detection and auto-add."""

    def setUp(self) -> None:
        self.addCleanup(ex_tex.config_latex_add_missing_packages_set, True)
        ex_tex.config_latex_add_missing_packages_set(True)

    @staticmethod
    def _package_doc():
        # needs listings (verbatim), xltabular (table with header),
        # xcolor (colored text) and hyperref (\href)
        return [
            {'typ': 'verbatim', 'children': 'print("hi")'},
            {'typ': 'table', 'children': [['a', 'b']], 'header': ['h1', 'h2']},
            {'typ': 'latex', 'children': r'\href{http://example.com}{link}'},
            {'typ': 'text', 'children': 'colored text', 'color': 'red'},
        ]

    def test_find_used_packages(self):
        doc = (
            "\\documentclass{article}\n"
            "\\usepackage[dvipsnames]{xcolor}\n"
            "\\usepackage{amsmath,amssymb}\n"
            "\\RequirePackage{graphicx}\n"
            "% \\usepackage{listings}\n"
            "\\begin{document}\n"
            "\\usepackage{float}\n"
            "\\end{document}\n"
        )
        used = ex_tex._find_used_packages(doc)
        self.assertIn('xcolor', used)
        self.assertIn('amsmath', used)
        self.assertIn('amssymb', used)
        self.assertIn('graphicx', used)
        self.assertNotIn('listings', used)  # commented out
        self.assertNotIn('float', used)  # after \begin{document}
        # transitive provisions
        self.assertIn('color', used)
        self.assertIn('graphics', used)

    def test_find_used_packages_transitive_provision(self):
        doc = "\\documentclass{article}\n\\usepackage{xltabular}\n\\begin{document}\n\\end{document}\n"
        used = ex_tex._find_used_packages(doc)
        self.assertIn('xltabular', used)
        self.assertIn('longtable', used)
        self.assertIn('tabularx', used)
        self.assertIn('array', used)

    def test_find_needed_packages(self):
        self.assertEqual(ex_tex._find_needed_packages(r'\begin{lstlisting}x\end{lstlisting}'), ['listings'])
        self.assertEqual(ex_tex._find_needed_packages(r'\begin{xltabular}{\textwidth}{X}'), ['xltabular'])
        self.assertEqual(ex_tex._find_needed_packages(r'\includegraphics[width=0.8\textwidth]{x.png}'), ['graphicx'])
        self.assertIn('xcolor', ex_tex._find_needed_packages(r'\textcolor{red}{x}'))
        self.assertIn('xcolor', ex_tex._find_needed_packages(r'\color{red}'))
        self.assertIn('float', ex_tex._find_needed_packages(r'\begin{figure}[H]'))
        self.assertIn('hyperref', ex_tex._find_needed_packages(r'\url{http://example.com}'))

    def test_find_needed_packages_ignores_verbatim_content(self):
        self.assertEqual(ex_tex._find_needed_packages(
            r'\begin{verbatim}\includegraphics{x.png}\end{verbatim}'), [])
        self.assertEqual(ex_tex._find_needed_packages(
            r'\begin{lstlisting}\includegraphics{x.png}\end{lstlisting}'), ['listings'])

    def test_convert_inserts_missing_packages(self):
        with self.assertLogs('pydocmaker', level='WARNING') as cm:
            out = ex_tex.convert(self._package_doc(), template=MINIMAL_TMPL, with_attachments=False)
        self.assertTrue(any('does not load the package' in m for m in cm.output))

        lines = out.split('\n')
        i_geo = next(i for i, l in enumerate(lines) if r'\usepackage{geometry}' in l)
        self.assertEqual(lines[i_geo + 1], r'\usepackage{listings}')
        self.assertEqual(lines[i_geo + 2], r'\usepackage{xltabular}')
        self.assertEqual(lines[i_geo + 3], r'\usepackage[dvipsnames]{xcolor}')
        # hyperref conventionally loads last
        self.assertEqual(lines[i_geo + 4], r'\usepackage{hyperref}')
        self.assertEqual(lines[i_geo + 5], r'\begin{document}')
        # the body is still rendered
        self.assertIn(r'\begin{lstlisting}', out)
        self.assertIn(r'\href{http://example.com}{link}', out)

    def test_convert_inserts_after_documentclass_without_usepackage(self):
        doc = [{'typ': 'verbatim', 'children': 'x = 1'}]
        with self.assertLogs('pydocmaker', level='WARNING'):
            out = ex_tex.convert(doc, template=NO_USEPACKAGE_TMPL, with_attachments=False)
        lines = out.split('\n')
        self.assertEqual(lines[0], r'\documentclass[a4paper]{article}')
        self.assertEqual(lines[1], r'\usepackage{listings}')
        self.assertEqual(lines[2], r'\begin{document}')

    def test_convert_config_disabled_leaves_document_unchanged(self):
        ex_tex.config_latex_add_missing_packages_set(False)
        with self.assertLogs('pydocmaker', level='WARNING') as cm:
            out = ex_tex.convert(self._package_doc(), template=MINIMAL_TMPL, with_attachments=False)
        # warning still logged, but nothing inserted
        self.assertTrue(any('does not load the package' in m for m in cm.output))
        self.assertIn(r'\usepackage{geometry}' + '\n' + r'\begin{document}', out)
        self.assertNotIn(r'\usepackage{listings}', out)
        self.assertIn(r'\begin{lstlisting}', out)

    def test_convert_default_template_example_doc_no_warning(self):
        from src.pydocmaker import get_example
        doc = get_example().dump()
        with self.assertNoLogs('pydocmaker', level='WARNING'):
            out = ex_tex.convert(doc, with_attachments=False)
        # the default template provides all needed packages -> no insertion
        self.assertEqual(out.count(r'\usepackage{hyperref}'), 1)
        self.assertIn(r'\begin{lstlisting}', out)

    def test_convert_body_only_template_not_checked(self):
        with self.assertLogs('pydocmaker', level='WARNING') as cm:
            out = ex_tex.convert(self._package_doc(), template='', with_attachments=False)
        # the empty-template warning fires, but no package warning/insertion
        self.assertFalse(any('does not load the package' in m for m in cm.output))
        self.assertNotIn(r'\documentclass', out)
        self.assertNotIn(r'\usepackage', out)
        self.assertIn(r'\begin{lstlisting}', out)

    def test_convert_commented_usepackage_not_anchor_or_present(self):
        doc = [{'typ': 'verbatim', 'children': 'x = 1'}]
        with self.assertLogs('pydocmaker', level='WARNING') as cm:
            out = ex_tex.convert(doc, template=COMMENTED_USEPACKAGE_TMPL, with_attachments=False)
        # the commented usepackage does not count as present -> listings missing
        self.assertTrue(any('listings' in m for m in cm.output))
        lines = out.split('\n')
        # ... and it is not used as the insertion anchor either
        self.assertEqual(lines[0], r'\documentclass{article}')
        self.assertEqual(lines[1], r'\usepackage{listings}')
        self.assertEqual(lines[2], '% ' + r'\usepackage{listings}')

    def test_convert_block_template_inserts_missing_packages(self):
        # new style block template: the package check runs on the rendered
        # block-template output and inserts behind the last usepackage line
        with self.assertLogs('pydocmaker', level='WARNING') as cm:
            out = ex_tex.convert(self._package_doc(), template=BLOCK_TMPL, with_attachments=False)
        self.assertTrue(any('does not load the package' in m for m in cm.output))

        # the template was rendered through the block engine
        self.assertIn('% my custom block template', out)
        self.assertIn('% pydocmaker:body:begin', out)
        self.assertIn('% pydocmaker:body:end', out)
        self.assertIn(r'\providecommand{\pTitle}{My Title}', out)
        self.assertIn('print("hi")', out)

        # the missing packages were inserted after the last usepackage line,
        # before the parameters section of the block template
        lines = out.split('\n')
        i_geo = next(i for i, l in enumerate(lines) if r'\usepackage{geometry}' in l)
        self.assertEqual(lines[i_geo + 1], r'\usepackage{listings}')
        self.assertEqual(lines[i_geo + 2], r'\usepackage{xltabular}')
        self.assertEqual(lines[i_geo + 3], r'\usepackage[dvipsnames]{xcolor}')
        self.assertEqual(lines[i_geo + 4], r'\usepackage{hyperref}')
        self.assertEqual(lines[i_geo + 5], '% my custom block template')
        self.assertEqual(lines[i_geo + 6], '% pydocmaker:parameters:begin')

    def test_convert_block_template_inserts_after_documentclass(self):
        # block template without any usepackage -> insertion right after
        # the documentclass line, before the parameters section
        doc = [{'typ': 'verbatim', 'children': 'x = 1'}]
        with self.assertLogs('pydocmaker', level='WARNING'):
            out = ex_tex.convert(doc, template=BLOCK_TMPL_NO_USEPACKAGE, with_attachments=False)
        lines = out.split('\n')
        self.assertEqual(lines[0], r'\documentclass[a4paper]{article}')
        self.assertEqual(lines[1], r'\usepackage{listings}')
        self.assertEqual(lines[2], '% my custom block template')
        self.assertIn('% pydocmaker:body:begin', out)
        self.assertIn('x = 1', out)


if __name__ == '__main__':
    unittest.main()
