import os
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

# Ensure the local source directory is imported, not the installed package.
_setup = os.path.dirname(os.path.abspath(__file__))
_src = os.path.join(os.path.dirname(_setup), 'src')
if _src not in sys.path:
    sys.path.insert(0, _src)

from pydocmaker import templating
from pydocmaker.backend import ex_html, ex_tex, ex_typst
from jinja2 import Environment

# Resolve template dir relative to this test file's project, not the installed package.
_TEST_SRC = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'src', 'pydocmaker', 'templates')
_DEFAULT_TEMPLATE_DIR = os.path.abspath(_TEST_SRC)


class TestFindUndeclaredVariables(unittest.TestCase):
    """Tests for TemplateDirSource.find_undeclared_variables."""

    def _make_source(self, template_dir=None):
        source_obj = templating.TemplateDirSource(template_dir)
        return source_obj.find_undeclared_variables

    def test_str_filename_resolved_from_env(self):
        source = self._make_source(_DEFAULT_TEMPLATE_DIR)
        result = source("base.tex")
        self.assertIn("pTitle", result)
        self.assertIn("body", result)
        self.assertIn("pApplicables", result)

    def test_str_filename_with_jinja2_extension(self):
        source = self._make_source(_DEFAULT_TEMPLATE_DIR)
        result = source("base.tex.j2")
        self.assertIn("title", result)
        self.assertIn("body", result)

    def test_str_stripped_plain_filename(self):
        source = self._make_source(_DEFAULT_TEMPLATE_DIR)
        result = source("  base.html  ")
        self.assertIn("pTitle", result)
        self.assertIn("body", result)
        self.assertNotIn("  ", result)

    def test_raw_jinja2_source_string(self):
        source = self._make_source(_DEFAULT_TEMPLATE_DIR)
        tmpl_str = "{{ name }}{% if active %}yes{% endif %}{% for item in items %}{{ item }}{% endfor %}"
        result = source(tmpl_str)
        self.assertEqual(result, {"name", "active", "items"})

    def test_template_object_from_string_raises(self):
        """Templates created via from_string() have no recoverable source."""
        source = self._make_source(_DEFAULT_TEMPLATE_DIR)
        env = Environment()
        tmpl = env.from_string("{% if show %}{{ value }}{% endif %}{{ other }}")
        with self.assertRaises(ValueError):
            source(tmpl)

    def test_template_object_from_file(self):
        source = self._make_source(_DEFAULT_TEMPLATE_DIR)
        tds = templating.TemplateDirSource(_DEFAULT_TEMPLATE_DIR)
        tmpl = tds.get_templates()["base.tex.j2"]
        result = source(tmpl)
        self.assertIn("title", result)
        self.assertIn("body", result)

    def test_path_object(self):
        source = self._make_source(_DEFAULT_TEMPLATE_DIR)
        result = source(Path(_DEFAULT_TEMPLATE_DIR) / "base.html.j2")
        self.assertIn("title", result)
        self.assertIn("body", result)

    def test_unknown_str_treated_as_raw_source(self):
        source = self._make_source(_DEFAULT_TEMPLATE_DIR)
        result = source("{{ foo }}")
        self.assertEqual(result, {"foo"})

    def test_empty_template(self):
        source = self._make_source(_DEFAULT_TEMPLATE_DIR)
        result = source("")
        self.assertEqual(result, set())

    def test_plain_text_no_variables(self):
        source = self._make_source(_DEFAULT_TEMPLATE_DIR)
        result = source("Hello, this is plain text with no variables.")
        self.assertEqual(result, set())

    def test_invalid_type_raises_int(self):
        source = self._make_source(_DEFAULT_TEMPLATE_DIR)
        with self.assertRaises(TypeError):
            source(12345)

    def test_invalid_type_raises_list(self):
        source = self._make_source(_DEFAULT_TEMPLATE_DIR)
        with self.assertRaises(TypeError):
            source(["not", "a", "template"])


MARKED_TEX_SOURCE = """\\documentclass{article}
\\begin{document}
% pydocmaker:parameters:begin
% pydocmaker:param:title
\\providecommand{\\title}{Block Default}
% pydocmaker:parameters:end
% pydocmaker:body:begin
placeholder text
% pydocmaker:body:end
\\end{document}
"""


class TestFromTidEquivalence(unittest.TestCase):
    """DocTemplate.from_tid loads only the resolved template's params/assets.

    These tests compare the optimized from_tid against a reference copy of the
    previous get_all()-based implementation so return semantics stay identical.
    """

    def _reference_from_tid(self, template_id, tformat='', template_dir=None):
        # oracle: the pre-optimization implementation (loads everything via
        # get_all() and indexes into the full dicts)
        t = templating.TemplateDirSource(template_dir)
        err = None
        for cand in templating._candidate_template_ids(template_id, tformat):
            try:
                template_id = t.resolve_template_id(cand)
                break
            except KeyError as e:
                err = e
        else:
            raise err
        templates, params, attachments_all = t.get_all()
        template, params = templates[template_id], params[template_id]
        # oracle for the targeted attachment loading: only the directory the
        # template file lives in contributes -- its global assets/ folder, its
        # <stem>.assets/ folder and (for the loose reference scan) its own
        # files; the other registered template directories never contribute
        own = next((d for d in t.template_dirs
                    if os.path.isfile(os.path.join(d, template_id))), None)
        attch = {}
        if own is not None:
            stem = template_id.rsplit('.', 1)[0]
            for folder in ('assets', stem + '.assets'):
                fpath = os.path.join(own, folder)
                if os.path.isdir(fpath):
                    for fn in os.listdir(fpath):
                        p = os.path.join(fpath, fn)
                        if os.path.isfile(p):
                            with open(p, 'rb') as f:
                                attch[fn] = f.read()
            scanned = templating._scan_template_source(
                os.path.join(own, template_id), tformat)
            for key, value in scanned.items():
                attch.setdefault(key, value)
        else:
            attch = {**attachments_all[''], **attachments_all[template_id]}
        if isinstance(template, templating.BlockDocTemplate):
            return templating.BlockDocTemplate(template.template, params=params,
                                               attachments=attch, tformat=None,
                                               template_id=template_id)
        return templating.DocTemplate(template, params, attch, t.env, template_id)

    def _assert_same_template(self, a, b):
        self.assertEqual(type(a), type(b))
        self.assertEqual(a.template_id, b.template_id)
        self.assertEqual(a.params, b.params)
        self.assertEqual(a.attachments, b.attachments)
        if isinstance(a, templating.BlockDocTemplate):
            self.assertEqual(a.template, b.template)
            self.assertEqual(a.tformat, b.tformat)
        else:
            self.assertEqual(a.template.name, b.template.name)
            self.assertEqual(templating.get_template_source(a.template),
                             templating.get_template_source(b.template))

    def test_block_templates_all_formats_on_default_dir(self):
        for tformat in ('tex', 'typ', 'html', ''):
            with self.subTest(tformat=tformat):
                got = templating.DocTemplate.from_tid('base', tformat=tformat,
                                                      template_dir=_DEFAULT_TEMPLATE_DIR)
                ref = self._reference_from_tid('base', tformat=tformat,
                                               template_dir=_DEFAULT_TEMPLATE_DIR)
                self.assertIsInstance(got, templating.BlockDocTemplate)
                self._assert_same_template(got, ref)

    def test_jinja_templates_on_default_dir(self):
        for tid, tformat in (('base.html.j2', 'html'), ('base.tex.j2', 'tex'),
                             ('report.typ.j2', 'typ'), ('base.tex.j2', '')):
            with self.subTest(tid=tid, tformat=tformat):
                got = templating.DocTemplate.from_tid(tid, tformat=tformat,
                                                      template_dir=_DEFAULT_TEMPLATE_DIR)
                ref = self._reference_from_tid(tid, tformat=tformat,
                                               template_dir=_DEFAULT_TEMPLATE_DIR)
                self.assertNotIsInstance(got, templating.BlockDocTemplate)
                self._assert_same_template(got, ref)

    def test_cross_format_lookup(self):
        got = templating.DocTemplate.from_tid('base.tex', tformat='html',
                                              template_dir=_DEFAULT_TEMPLATE_DIR)
        ref = self._reference_from_tid('base.tex', tformat='html',
                                       template_dir=_DEFAULT_TEMPLATE_DIR)
        self._assert_same_template(got, ref)
        self.assertEqual(got.template_id, 'base.html')

        got = templating.DocTemplate.from_tid('base.typ', tformat='tex',
                                              template_dir=_DEFAULT_TEMPLATE_DIR)
        ref = self._reference_from_tid('base.typ', tformat='tex',
                                       template_dir=_DEFAULT_TEMPLATE_DIR)
        self._assert_same_template(got, ref)
        self.assertEqual(got.template_id, 'base.tex')

    def test_block_template_in_temp_dir_with_assets(self):
        with tempfile.TemporaryDirectory() as td:
            with open(os.path.join(td, 'btpl.tex'), 'w', encoding='utf-8') as f:
                f.write(MARKED_TEX_SOURCE)
            os.makedirs(os.path.join(td, 'assets'))
            with open(os.path.join(td, 'assets', 'global.bin'), 'wb') as f:
                f.write(b'GLOBAL')
            os.makedirs(os.path.join(td, 'btpl.assets'))
            with open(os.path.join(td, 'btpl.assets', 'own.bin'), 'wb') as f:
                f.write(b'OWN')

            got = templating.DocTemplate.from_tid('btpl', tformat='tex', template_dir=td)
            ref = self._reference_from_tid('btpl', tformat='tex', template_dir=td)

            self.assertIsInstance(got, templating.BlockDocTemplate)
            self._assert_same_template(got, ref)
            self.assertEqual(got.template_id, 'btpl.tex')
            self.assertEqual(got.params, {'title': 'Block Default'})
            # merged global + template-specific attachments
            self.assertEqual(got.attachments, {'global.bin': b'GLOBAL', 'own.bin': b'OWN'})

    def test_custom_template_dir_jinja(self):
        with tempfile.TemporaryDirectory() as td:
            with open(os.path.join(td, 'jt.tpl.j2'), 'w', encoding='utf-8') as f:
                f.write('Hello {{ who }}!')
            got = templating.DocTemplate.from_tid('jt.tpl', template_dir=td)
            ref = self._reference_from_tid('jt.tpl', template_dir=td)
            self.assertNotIsInstance(got, templating.BlockDocTemplate)
            self._assert_same_template(got, ref)
            self.assertIn('who', got.params)

    def test_missing_id_raises_keyerror(self):
        with self.assertRaises(KeyError) as ctx:
            templating.DocTemplate.from_tid('no_such_template_xyz',
                                            template_dir=_DEFAULT_TEMPLATE_DIR)
        self.assertIn('my_template_id=', str(ctx.exception))

        with self.assertRaises(KeyError) as ctx:
            templating.DocTemplate.from_tid('no_such_template_xyz', tformat='typ',
                                            template_dir=_DEFAULT_TEMPLATE_DIR)
        self.assertIn('my_template_id=', str(ctx.exception))

    def test_params_json_preferred_over_block_params(self):
        import json
        with tempfile.TemporaryDirectory() as td:
            with open(os.path.join(td, 'btpl.tex'), 'w', encoding='utf-8') as f:
                f.write(MARKED_TEX_SOURCE)
            with open(os.path.join(td, 'btpl.params.json'), 'w', encoding='utf-8') as f:
                json.dump({'title': 'From JSON'}, f)
            got = templating.DocTemplate.from_tid('btpl', tformat='tex', template_dir=td)
            ref = self._reference_from_tid('btpl', tformat='tex', template_dir=td)
            self._assert_same_template(got, ref)
            self.assertEqual(got.params, {'title': 'From JSON'})


class TestHandleTemplateIdAssets(unittest.TestCase):
    """handle_template collects a resolved template id's assets like from_tid.

    A template id given directly (e.g. ``doc.to_pdf(..., template="default")``)
    goes through handle_template, so the template directory's asset folders
    (the global ``assets/`` and the template specific ``<id>.assets/``) must be
    loaded there too, not only in the ``set_template_to_meta`` metadata flow.
    """

    def _make_dir(self, td):
        with open(os.path.join(td, 'btpl.tex'), 'w', encoding='utf-8') as f:
            f.write(MARKED_TEX_SOURCE)
        with open(os.path.join(td, 'jtpl.tex.j2'), 'w', encoding='utf-8') as f:
            f.write('JINJA {{ body }}')
        os.makedirs(os.path.join(td, 'assets'))
        with open(os.path.join(td, 'assets', 'global.bin'), 'wb') as f:
            f.write(b'GLOBAL')
        # sub directories inside an assets folder must be skipped, not break
        os.makedirs(os.path.join(td, 'assets', 'subdir'))
        os.makedirs(os.path.join(td, 'btpl.assets'))
        with open(os.path.join(td, 'btpl.assets', 'own.bin'), 'wb') as f:
            f.write(b'OWN')

    def test_block_template_id_loads_assets(self):
        with tempfile.TemporaryDirectory() as td:
            self._make_dir(td)
            try:
                self.assertTrue(templating.register_new_template_dir(td))
                template_obj, attachments, template_str = templating.handle_template(
                    'btpl', None, tformat='tex')
                self.assertIsInstance(template_obj, templating.BlockDocTemplate)
                self.assertEqual(attachments, {'global.bin': b'GLOBAL', 'own.bin': b'OWN'})
            finally:
                templating.remove_from_template_dir(td)

    def test_jinja_template_id_loads_assets(self):
        with tempfile.TemporaryDirectory() as td:
            self._make_dir(td)
            try:
                self.assertTrue(templating.register_new_template_dir(td))
                template_obj, attachments, template_str = templating.handle_template(
                    'jtpl', None, tformat='tex')
                self.assertNotIsInstance(template_obj, templating.BlockDocTemplate)
                self.assertEqual(attachments, {'global.bin': b'GLOBAL'})
            finally:
                templating.remove_from_template_dir(td)

    def test_raw_sources_keep_empty_attachments(self):
        # raw template sources (no resolvable id) must not collect assets
        for source in (MARKED_TEX_SOURCE, '{{ body }}', 'no_such_template_xyz'):
            with self.subTest(source=source[:30]):
                template_obj, attachments, template_str = templating.handle_template(
                    source, None, tformat='tex')
                self.assertEqual(attachments, {})

    def test_default_dir_templates_keep_empty_attachments(self):
        # the shipped package templates have no asset folders; resolving them
        # must keep working without attachments (no crash, no assets)
        for tid, tformat in (('base', 'typ'), ('base.tex.j2', 'tex'), ('base', 'html')):
            with self.subTest(tid=tid):
                template_obj, attachments, template_str = templating.handle_template(
                    tid, None, tformat=tformat)
                self.assertNotEqual(template_str, tid)  # resolved, not raw
                self.assertEqual(attachments, {})


# templates referencing loose files next to them (no assets/ folders): the
# reference scan of find_template_file_references must pick these up in the
# normal template flows, not only via set_template_to_meta / the CLI
REF_TEX_SOURCE = """\\documentclass{article}
\\begin{document}
% pydocmaker:parameters:begin
% pydocmaker:param:pLogo
\\providecommand{\\pLogo}{logo.png}
% pydocmaker:parameters:end
\\includegraphics{loose.png}
% pydocmaker:body:begin
placeholder text
% pydocmaker:body:end
\\end{document}
"""

REF_TYP_SOURCE = """// pydocmaker:parameters:begin
// pydocmaker:param:pLogo
#let pLogo = "logo.png"
// pydocmaker:parameters:end
#image("loose.png", width: 2cm)
// pydocmaker:body:begin
placeholder
// pydocmaker:body:end
"""

REF_JINJA_TEX_SOURCE = '\\includegraphics{loose.png}\nJINJA {{ body }}\n'


class TestTemplateReferenceScanning(unittest.TestCase):
    """Loose files referenced by a template source are collected everywhere.

    The reference scan (``find_template_file_references``) used to run only in
    the CLI ``-t`` and ``set_template_to_meta`` flows; it now covers every
    template resolution: template ids, template file paths, template
    directories and template objects (the metadata flow).
    """

    def _make_dir(self, td):
        with open(os.path.join(td, 'btpl.tex'), 'w', encoding='utf-8') as f:
            f.write(REF_TEX_SOURCE)
        with open(os.path.join(td, 'btyp.typ'), 'w', encoding='utf-8') as f:
            f.write(REF_TYP_SOURCE)
        with open(os.path.join(td, 'jtpl.tex.j2'), 'w', encoding='utf-8') as f:
            f.write(REF_JINJA_TEX_SOURCE)
        with open(os.path.join(td, 'loose.png'), 'wb') as f:
            f.write(b'LOOSE-PNG')
        with open(os.path.join(td, 'logo.png'), 'wb') as f:
            f.write(b'LOGO-PNG')

    def test_block_template_id_loads_loose_references(self):
        with tempfile.TemporaryDirectory() as td:
            self._make_dir(td)
            try:
                self.assertTrue(templating.register_new_template_dir(td))
                for tid in ('btpl', 'btyp'):
                    with self.subTest(tid=tid):
                        template_obj, attachments, template_str = templating.handle_template(
                            tid, None, tformat='tex' if tid == 'btpl' else 'typ')
                        self.assertEqual(attachments,
                                         {'loose.png': b'LOOSE-PNG', 'logo.png': b'LOGO-PNG'})
            finally:
                templating.remove_from_template_dir(td)

    def test_jinja_template_id_loads_loose_references(self):
        with tempfile.TemporaryDirectory() as td:
            self._make_dir(td)
            try:
                self.assertTrue(templating.register_new_template_dir(td))
                template_obj, attachments, template_str = templating.handle_template(
                    'jtpl', None, tformat='tex')
                self.assertNotIsInstance(template_obj, templating.BlockDocTemplate)
                # note: no logo.png -- block parameter defaults only exist in
                # block templates; the includegraphics reference is found
                self.assertEqual(attachments, {'loose.png': b'LOOSE-PNG'})
            finally:
                templating.remove_from_template_dir(td)

    def test_file_path_templates_load_loose_references(self):
        # template file paths (block and jinja) collect the loose references
        # of the file's directory
        with tempfile.TemporaryDirectory() as td:
            self._make_dir(td)
            for fname, tformat, is_block in (('btpl.tex', 'tex', True),
                                             ('jtpl.tex.j2', 'tex', False)):
                with self.subTest(fname=fname):
                    template_obj, attachments, template_str = templating.handle_template(
                        os.path.join(td, fname), None, tformat=tformat)
                    if is_block:
                        self.assertIsInstance(template_obj, templating.BlockDocTemplate)
                        self.assertEqual(attachments,
                                         {'loose.png': b'LOOSE-PNG', 'logo.png': b'LOGO-PNG'})
                    else:
                        self.assertEqual(attachments, {'loose.png': b'LOOSE-PNG'})

    def test_directory_template_argument_resolves_and_scans(self):
        # a directory with exactly one template file resolves to that file
        # and collects its loose references (same behavior as the CLI -t)
        with tempfile.TemporaryDirectory() as td, tempfile.TemporaryDirectory() as td2:
            with open(os.path.join(td2, 'only.tex'), 'w', encoding='utf-8') as f:
                f.write(REF_TEX_SOURCE)
            with open(os.path.join(td2, 'loose.png'), 'wb') as f:
                f.write(b'LOOSE-PNG')
            with open(os.path.join(td2, 'logo.png'), 'wb') as f:
                f.write(b'LOGO-PNG')
            template_obj, attachments, template_str = templating.handle_template(
                td2, None, tformat='tex')
            self.assertIsInstance(template_obj, templating.BlockDocTemplate)
            self.assertEqual(attachments,
                             {'loose.png': b'LOOSE-PNG', 'logo.png': b'LOGO-PNG'})

    def test_from_tid_block_template_loads_loose_references(self):
        # the metadata flow: from_tid must attach loose references of block
        # templates (only the raw source string reaches the convert backends)
        with tempfile.TemporaryDirectory() as td:
            self._make_dir(td)
            got = templating.DocTemplate.from_tid('btpl', tformat='tex', template_dir=td)
            self.assertIsInstance(got, templating.BlockDocTemplate)
            self.assertEqual(got.attachments,
                             {'loose.png': b'LOOSE-PNG', 'logo.png': b'LOGO-PNG'})

    def test_metadata_flow_object_scans_references(self):
        # the metadata flow for jinja templates: Doc.to_pdf hands the compiled
        # template object (from from_tid) to handle_template; the object
        # carries its on-disk filename so the reference scan runs there
        with tempfile.TemporaryDirectory() as td:
            self._make_dir(td)
            try:
                self.assertTrue(templating.register_new_template_dir(td))
                got = templating.DocTemplate.from_tid('jtpl', tformat='tex')
                self.assertNotIsInstance(got, templating.BlockDocTemplate)
                template_obj, attachments, template_str = templating.handle_template(
                    got.template, None, tformat='tex')
                self.assertEqual(attachments, {'loose.png': b'LOOSE-PNG'})
            finally:
                templating.remove_from_template_dir(td)

    def test_assets_folder_precedence_over_loose_references(self):
        # files from the assets folders are the explicit mechanism: they keep
        # precedence over a scanned reference with the same name
        with tempfile.TemporaryDirectory() as td:
            self._make_dir(td)
            os.makedirs(os.path.join(td, 'btpl.assets'))
            with open(os.path.join(td, 'btpl.assets', 'loose.png'), 'wb') as f:
                f.write(b'ASSETS-FOLDER')
            try:
                self.assertTrue(templating.register_new_template_dir(td))
                template_obj, attachments, template_str = templating.handle_template(
                    'btpl', None, tformat='tex')
                self.assertEqual(attachments['loose.png'], b'ASSETS-FOLDER')
                self.assertEqual(attachments['logo.png'], b'LOGO-PNG')
            finally:
                templating.remove_from_template_dir(td)

    def _collect_pydocmaker_warnings(self):
        import logging
        records = []

        class _Collect(logging.Handler):
            def emit(self, record):
                records.append(record)

        handler = _Collect()
        logger = logging.getLogger('pydocmaker')
        logger.addHandler(handler)
        return records, logger, handler

    def test_reference_scan_resolves_assets_folders(self):
        # references provided by the template's own assets/ and <stem>.assets/
        # folders must resolve during the scan (they are where the attachments
        # are loaded from) -- without spurious "no such file" warnings
        src = MARKED_TEX_SOURCE.replace(
            'placeholder text',
            'placeholder text\n\\includegraphics{global.png}\n\\includegraphics{own.png}')
        with tempfile.TemporaryDirectory() as td:
            with open(os.path.join(td, 'btpl.tex'), 'w', encoding='utf-8') as f:
                f.write(src)
            os.makedirs(os.path.join(td, 'assets'))
            with open(os.path.join(td, 'assets', 'global.png'), 'wb') as f:
                f.write(b'ASSETS-GLOBAL')
            os.makedirs(os.path.join(td, 'btpl.assets'))
            with open(os.path.join(td, 'btpl.assets', 'own.png'), 'wb') as f:
                f.write(b'ASSETS-OWN')
            try:
                self.assertTrue(templating.register_new_template_dir(td))
                records, logger, handler = self._collect_pydocmaker_warnings()
                try:
                    template_obj, attachments, template_str = templating.handle_template(
                        'btpl', None, tformat='tex')
                finally:
                    logger.removeHandler(handler)
                self.assertEqual(attachments['global.png'], b'ASSETS-GLOBAL')
                self.assertEqual(attachments['own.png'], b'ASSETS-OWN')
                not_found = [r.getMessage() for r in records if 'no such file' in r.getMessage()]
                self.assertEqual(not_found, [])
            finally:
                templating.remove_from_template_dir(td)

    def test_object_flow_loads_assets_folder_references(self):
        # a jinja template object handed to handle_template (the Doc.to_pdf
        # pattern for metadata templates) resolves its references against the
        # template's own assets folders as well
        with tempfile.TemporaryDirectory() as td:
            with open(os.path.join(td, 'jtpl.tex.j2'), 'w', encoding='utf-8') as f:
                f.write('\\includegraphics{global.png}\nJINJA {{ body }}\n')
            os.makedirs(os.path.join(td, 'assets'))
            with open(os.path.join(td, 'assets', 'global.png'), 'wb') as f:
                f.write(b'ASSETS-GLOBAL')
            try:
                self.assertTrue(templating.register_new_template_dir(td))
                got = templating.DocTemplate.from_tid('jtpl', tformat='tex')
                template_obj, attachments, template_str = templating.handle_template(
                    got.template, None, tformat='tex')
                self.assertEqual(attachments, {'global.png': b'ASSETS-GLOBAL'})
            finally:
                templating.remove_from_template_dir(td)

    def test_resolve_template_argument_searches_assets_folders(self):
        # raw template file flow (set_template_to_meta / CLI -t): references
        # provided by the assets folders next to the file are attached
        src = MARKED_TEX_SOURCE.replace(
            'placeholder text', 'placeholder text\n\\includegraphics{global.png}')
        with tempfile.TemporaryDirectory() as td:
            with open(os.path.join(td, 'btpl.tex'), 'w', encoding='utf-8') as f:
                f.write(src)
            os.makedirs(os.path.join(td, 'assets'))
            with open(os.path.join(td, 'assets', 'global.png'), 'wb') as f:
                f.write(b'ASSETS-GLOBAL')
            tid, tformat, attachments, params = templating.resolve_template_argument(
                os.path.join(td, 'btpl.tex'))
            try:
                self.assertIn('global.png', attachments)
                self.assertEqual(attachments['global.png'], b'ASSETS-GLOBAL')
            finally:
                # unregister the ad-hoc raw template so it does not leak into
                # other tests scanning the registered template dirs
                tpath = templating._find_template_file_in_dirs(tid)
                if tpath:
                    templating.remove_from_template_dir(os.path.dirname(tpath))

    def test_get_template_source_robustness(self):
        # loader-less templates and DocTemplate wrappers used to crash with
        # an AttributeError inside get_template_source
        from jinja2 import Template
        self.assertEqual(templating.get_template_source(Template('{{ body }}')), '')
        self.assertEqual(templating.get_template_source(
            templating.DocTemplate('RAW {{ body }}')), 'RAW {{ body }}')
        tds = templating.TemplateDirSource(_DEFAULT_TEMPLATE_DIR)
        loader_tpl = tds.get_templates()['base.tex.j2']
        self.assertIn('{{', templating.get_template_source(loader_tpl))


class TestOwnDirAttachments(unittest.TestCase):
    """Template attachments load from the template's own directory first.

    Once a template is resolved, its attachments come from the directory the
    template file lives in (loose files, ``assets/`` and
    ``<stem>.assets/``) with precedence. The ``assets/`` and
    ``<stem>.assets/`` folders of the other registered template directories
    and the working directory only fill in *missing* keys (the classic
    all-directories merge as a non-shadowing fallback), so same-named files
    can never shadow the template's own assets while shared-asset setups
    keep working.
    """

    def _make_own_dir(self, td):
        with open(os.path.join(td, 'btpl.tex'), 'w', encoding='utf-8') as f:
            f.write(REF_TEX_SOURCE)
        with open(os.path.join(td, 'loose.png'), 'wb') as f:
            f.write(b'OWN-LOOSE')
        with open(os.path.join(td, 'logo.png'), 'wb') as f:
            f.write(b'OWN-LOGO')
        os.makedirs(os.path.join(td, 'assets'))
        with open(os.path.join(td, 'assets', 'global.bin'), 'wb') as f:
            f.write(b'OWN-GLOBAL')

    def _make_other_dir(self, td):
        # another registered template directory: same-named asset files must
        # NOT shadow the own dir's assets (global assets, the foreign
        # <stem>.assets folder of a template it does not contain, and a
        # global asset shadowing a loose reference of the template), while
        # non-conflicting files fill in as a fallback
        with open(os.path.join(td, 'other.tex'), 'w', encoding='utf-8') as f:
            f.write(MARKED_TEX_SOURCE)
        os.makedirs(os.path.join(td, 'assets'))
        with open(os.path.join(td, 'assets', 'global.bin'), 'wb') as f:
            f.write(b'OTHER-GLOBAL')
        with open(os.path.join(td, 'assets', 'extra.bin'), 'wb') as f:
            f.write(b'OTHER-EXTRA')
        with open(os.path.join(td, 'assets', 'loose.png'), 'wb') as f:
            f.write(b'OTHER-POISON')
        os.makedirs(os.path.join(td, 'btpl.assets'))
        with open(os.path.join(td, 'btpl.assets', 'poison.bin'), 'wb') as f:
            f.write(b'OTHER-POISON')

    _EXPECTED = {
        # own dir wins (never shadowed by the other dirs' same-named files)
        'global.bin': b'OWN-GLOBAL',
        'loose.png': b'OWN-LOOSE',
        'logo.png': b'OWN-LOGO',
        # other dirs only fill in missing keys (classic all-dirs fallback)
        'extra.bin': b'OTHER-EXTRA',
        'poison.bin': b'OTHER-POISON',
    }

    def test_handle_template_id_own_dir_wins_with_fallback(self):
        with tempfile.TemporaryDirectory() as own, tempfile.TemporaryDirectory() as other:
            self._make_own_dir(own)
            self._make_other_dir(other)
            try:
                self.assertTrue(templating.register_new_template_dir(own))
                self.assertTrue(templating.register_new_template_dir(other))
                template_obj, attachments, template_str = templating.handle_template(
                    'btpl', None, tformat='tex')
                self.assertEqual(attachments, self._EXPECTED)
            finally:
                templating.remove_from_template_dir(own)
                templating.remove_from_template_dir(other)

    def test_from_tid_own_dir_wins_with_fallback(self):
        with tempfile.TemporaryDirectory() as own, tempfile.TemporaryDirectory() as other:
            self._make_own_dir(own)
            self._make_other_dir(other)
            try:
                self.assertTrue(templating.register_new_template_dir(own))
                self.assertTrue(templating.register_new_template_dir(other))
                got = templating.DocTemplate.from_tid('btpl', tformat='tex')
                self.assertEqual(got.attachments, self._EXPECTED)
            finally:
                templating.remove_from_template_dir(own)
                templating.remove_from_template_dir(other)

    def test_reference_scan_falls_back_to_cwd_without_shadowing(self):
        # references of a resolved template resolve against its own directory
        # first; the working directory is a fallback that cannot shadow
        src = MARKED_TEX_SOURCE.replace('placeholder text',
                                         'placeholder text\n\\includegraphics{cwdonly.png}\n\\includegraphics{logo.png}')
        with tempfile.TemporaryDirectory() as td, tempfile.TemporaryDirectory() as cwd_dir:
            with open(os.path.join(td, 'btpl.tex'), 'w', encoding='utf-8') as f:
                f.write(src)
            with open(os.path.join(td, 'logo.png'), 'wb') as f:
                f.write(b'OWN-LOGO')
            # cwd files: one only reachable via the working directory
            # (fallback must find it) and one shadowing the template's own
            # file (fallback must NOT win)
            with open(os.path.join(cwd_dir, 'cwdonly.png'), 'wb') as f:
                f.write(b'CWD-ONLY')
            with open(os.path.join(cwd_dir, 'logo.png'), 'wb') as f:
                f.write(b'CWD-POISON')
            try:
                self.assertTrue(templating.register_new_template_dir(td))
                old_cwd = os.getcwd()
                os.chdir(cwd_dir)
                try:
                    template_obj, attachments, template_str = templating.handle_template(
                        'btpl', None, tformat='tex')
                    self.assertEqual(attachments.get('cwdonly.png'), b'CWD-ONLY')
                    self.assertEqual(attachments.get('logo.png'), b'OWN-LOGO')
                finally:
                    os.chdir(old_cwd)
            finally:
                templating.remove_from_template_dir(td)

    def test_template_file_location_is_not_shadowed_by_cwd(self):
        # a same-named template file in the working directory must not
        # hijack the loose-reference scan of a registered template object
        def make_source(img):
            return ('\\documentclass{article}\n\\begin{document}\n'
                    '% pydocmaker:body:begin\n'
                    f'\\includegraphics{{{img}}}\n'
                    '% pydocmaker:body:end\n'
                    '\\end{document}\n')

        with tempfile.TemporaryDirectory() as td, tempfile.TemporaryDirectory() as cwd_dir:
            with open(os.path.join(td, 'sha.tex'), 'w', encoding='utf-8') as f:
                f.write(make_source('own.png'))
            with open(os.path.join(td, 'own.png'), 'wb') as f:
                f.write(b'OWN-REF')
            # the CWD twin references a different file
            with open(os.path.join(cwd_dir, 'sha.tex'), 'w', encoding='utf-8') as f:
                f.write(make_source('poison.png'))
            with open(os.path.join(cwd_dir, 'poison.png'), 'wb') as f:
                f.write(b'CWD-POISON')
            try:
                self.assertTrue(templating.register_new_template_dir(td))
                old_cwd = os.getcwd()
                os.chdir(cwd_dir)
                try:
                    # passing the template object (like to_pdf does after
                    # get_template_from_meta) uses the wrapper's template_id
                    obj = templating.DocTemplate.from_tid('sha.tex', tformat='tex')
                    template_obj, attachments, template_str = templating.handle_template(
                        obj, None, tformat='tex')
                    self.assertEqual(attachments.get('own.png'), b'OWN-REF')
                    self.assertNotIn('poison.png', attachments)
                finally:
                    os.chdir(old_cwd)
            finally:
                templating.remove_from_template_dir(td)

    def test_assets_stem_uses_first_dot_convention(self):
        # the template specific assets folder is <first-part>.assets (the
        # classic get_attachments convention), also for multi-dot ids
        with tempfile.TemporaryDirectory() as td:
            with open(os.path.join(td, 'multi.typ.j2'), 'w', encoding='utf-8') as f:
                f.write('#let x = 1\n{{ body }}\n')
            os.makedirs(os.path.join(td, 'multi.assets'))
            with open(os.path.join(td, 'multi.assets', 'a.bin'), 'wb') as f:
                f.write(b'FIRST-DOT')
            os.makedirs(os.path.join(td, 'multi.typ.assets'))
            with open(os.path.join(td, 'multi.typ.assets', 'b.bin'), 'wb') as f:
                f.write(b'LAST-DOT')
            try:
                self.assertTrue(templating.register_new_template_dir(td))
                tds = templating.TemplateDirSource([td])
                got = tds.get_own_attachments('multi.typ.j2')
                self.assertEqual(got.get('a.bin'), b'FIRST-DOT')
                self.assertNotIn('b.bin', got)
            finally:
                templating.remove_from_template_dir(td)

    def test_get_attachments_still_merges_all_dirs(self):
        # the explicit load-everything API keeps its all-directories merge
        # semantics (used e.g. by get_all / CLI listings)
        with tempfile.TemporaryDirectory() as own, tempfile.TemporaryDirectory() as other:
            self._make_own_dir(own)
            self._make_other_dir(other)
            tds = templating.TemplateDirSource([own, other])
            merged = tds.get_attachments(['btpl.tex'])
            self.assertEqual(merged[''], {'global.bin': b'OTHER-GLOBAL',
                                         'extra.bin': b'OTHER-EXTRA',
                                         'loose.png': b'OTHER-POISON'})
            self.assertEqual(merged['btpl.tex'], {'poison.bin': b'OTHER-POISON'})


class TestTemplateDirSourceCache(unittest.TestCase):
    """Per-instance memoization of the directory scans (get_block_templates /
    get_templates) plus the clear_cache() invalidation API."""

    def test_getters_return_shallow_copies(self):
        tds = templating.TemplateDirSource(_DEFAULT_TEMPLATE_DIR)
        templates = tds.get_templates()
        templates['injected'] = None
        templates.pop('base.tex.j2', None)
        again = tds.get_templates()
        self.assertNotIn('injected', again)
        self.assertIn('base.tex.j2', again)

        blocks = tds.get_block_templates()
        blocks['injected.tex'] = None
        self.assertNotIn('injected.tex', tds.get_block_templates())

    def test_clear_cache_sees_new_jinja_template(self):
        with tempfile.TemporaryDirectory() as td:
            with open(os.path.join(td, 'first.tex.j2'), 'w', encoding='utf-8') as f:
                f.write('ONE {{ body }}')
            tds = templating.TemplateDirSource(td)
            self.assertIn('first.tex.j2', tds.get_templates())
            self.assertNotIn('first.tex.j2', tds.get_block_templates())

            # a file added after the first load is invisible until clear_cache()
            with open(os.path.join(td, 'second.tex.j2'), 'w', encoding='utf-8') as f:
                f.write('TWO {{ body }}')
            self.assertNotIn('second.tex.j2', tds.get_templates())

            tds.clear_cache()
            self.assertIn('second.tex.j2', tds.get_templates())

    def test_clear_cache_sees_new_block_template(self):
        with tempfile.TemporaryDirectory() as td:
            with open(os.path.join(td, 'plain.tex'), 'w', encoding='utf-8') as f:
                f.write('\\documentclass{article}\nno markers here\n')
            tds = templating.TemplateDirSource(td)
            self.assertEqual(tds.get_block_templates(), {})

            with open(os.path.join(td, 'late.tex'), 'w', encoding='utf-8') as f:
                f.write(MARKED_TEX_SOURCE)
            self.assertEqual(tds.get_block_templates(), {})

            tds.clear_cache()
            self.assertIn('late.tex', tds.get_block_templates())

    def test_long_lived_instance_picks_up_changes_after_clear(self):
        with tempfile.TemporaryDirectory() as td:
            with open(os.path.join(td, 'one.tex.j2'), 'w', encoding='utf-8') as f:
                f.write('ONE {{ body }}')
            tds = templating.TemplateDirSource(td)
            self.assertEqual(tds.resolve_template_id('one'), 'one.tex.j2')
            # populate the scan caches
            self.assertEqual(set(tds.get_templates()), {'one.tex.j2'})
            with open(os.path.join(td, 'two.tex.j2'), 'w', encoding='utf-8') as f:
                f.write('TWO {{ body }}')
            # fresh from_tid calls always see the current state (fresh instance)
            t = templating.DocTemplate.from_tid('two', template_dir=td)
            self.assertEqual(t.template_id, 'two.tex.j2')
            # a long-lived instance needs clear_cache() to see it
            self.assertNotIn('two.tex.j2', tds.get_templates())
            tds.clear_cache()
            self.assertIn('two.tex.j2', tds.get_templates())

    def test_get_all_still_loads_everything(self):
        tds = templating.TemplateDirSource(_DEFAULT_TEMPLATE_DIR)
        templates, params, attachments = tds.get_all()
        self.assertIn('base.typ', templates)
        self.assertIn('base.typ.j2', templates)
        self.assertEqual(set(params.keys()), set(templates.keys()))


class TestDefaultTemplateConfig(unittest.TestCase):
    """Tests for the default_template config and its per-format resolution."""

    def setUp(self) -> None:
        self.addCleanup(templating.config_default_template_set, None)
        templating.config_default_template_set(None)

    def test_config_roundtrip_none(self):
        self.assertIsNone(templating.config_default_template_get())
        self.assertEqual(templating.config_default_template_set(), None)
        self.assertIsNone(templating.config_default_template_get())

    def test_config_roundtrip_str(self):
        templating.config_default_template_set('report')
        self.assertEqual(templating.config_default_template_get(), 'report')

    def test_config_roundtrip_dict(self):
        templating.config_default_template_set(
            {'html': 'base.html', 'typ': 'report.typ', 'tex': 'report.tex'})
        self.assertEqual(templating.config_default_template_get(),
                         {'html': 'base.html', 'typ': 'report.typ', 'tex': 'report.tex'})

    def test_config_dict_alias_keys_normalized(self):
        templating.config_default_template_set({'typst': 'base', 'latex': 'report'})
        self.assertEqual(templating.config_default_template_get(),
                         {'typ': 'base', 'tex': 'report'})

    def test_config_invalid_input(self):
        with self.assertRaises(ValueError):
            templating.config_default_template_set('')
        with self.assertRaises(ValueError):
            templating.config_default_template_set({'foo': 'base'})
        with self.assertRaises(ValueError):
            templating.config_default_template_set({'tex': ''})
        with self.assertRaises(TypeError):
            templating.config_default_template_set(42)
        with self.assertRaises(TypeError):
            templating.config_default_template_set(['base'])
        with self.assertRaises(TypeError):
            templating.config_default_template_set({'tex': 42})
        # nothing was changed by the failed calls
        self.assertIsNone(templating.config_default_template_get())

    def test_get_default_template_id_base(self):
        templating.config_default_template_set('base')
        self.assertEqual(templating.get_default_template_id('tex'), 'base')
        self.assertEqual(templating.get_default_template_id('typ'), 'base')
        self.assertEqual(templating.get_default_template_id('html'), 'base')

    def test_get_default_template_id_report(self):
        templating.config_default_template_set('report')
        self.assertEqual(templating.get_default_template_id('tex'), 'report')
        self.assertEqual(templating.get_default_template_id('typ'), 'report')
        with self.assertLogs('pydocmaker', level='WARNING') as cm:
            self.assertIsNone(templating.get_default_template_id('html'))
        self.assertTrue(any('was not found' in m for m in cm.output))

    def test_get_default_template_id_dict_entries(self):
        templating.config_default_template_set({'tex': 'report', 'html': 'base'})
        self.assertEqual(templating.get_default_template_id('tex'), 'report')
        self.assertEqual(templating.get_default_template_id('html'), 'base')
        # format not configured in the dict -> silent fallback (None)
        self.assertIsNone(templating.get_default_template_id('typ'))
        # tformat None + dict is ambiguous -> None
        self.assertIsNone(templating.get_default_template_id(None))

    def test_get_default_template_id_unresolvable(self):
        templating.config_default_template_set('no_such_template_xyz')
        with self.assertLogs('pydocmaker', level='WARNING') as cm:
            self.assertIsNone(templating.get_default_template_id('tex'))
        self.assertTrue(any('no_such_template_xyz' in m for m in cm.output))

    def test_get_default_template_id_unset(self):
        self.assertIsNone(templating.get_default_template_id('tex'))
        self.assertIsNone(templating.get_default_template_id(None))

    def test_dynamic_template_dir_resolution(self):
        with tempfile.TemporaryDirectory() as td:
            with open(os.path.join(td, 'mycustom.tex'), 'w', encoding='utf-8') as f:
                f.write(MARKED_TEX_SOURCE)
            templating.config_default_template_set('mycustom')
            with self.assertLogs('pydocmaker', level='WARNING'):
                self.assertIsNone(templating.get_default_template_id('tex'))

            templating.register_new_template_dir(td)
            self.addCleanup(templating.remove_from_template_dir, td)
            self.assertEqual(templating.get_default_template_id('tex'), 'mycustom')

    def test_backend_tex_uses_default_template(self):
        doc = [{'typ': 'text', 'children': 'hello world'}]
        baseline = ex_tex.convert(doc, with_attachments=False)
        self.assertNotIn('fancyhdr', baseline)

        templating.config_default_template_set('report')
        out = ex_tex.convert(doc, with_attachments=False)
        self.assertIn('fancyhdr', out)
        self.assertIn('hello world', out)

        # unsetting the config restores the built-in default byte-identically
        templating.config_default_template_set(None)
        self.assertEqual(ex_tex.convert(doc, with_attachments=False), baseline)

    def test_backend_html_uses_default_template(self):
        doc = [{'typ': 'text', 'children': 'hello world'}]
        baseline = ex_html.convert(doc)
        self.assertNotIn('pydocmaker:param', baseline)

        templating.config_default_template_set({'html': 'base'})
        out = ex_html.convert(doc)
        self.assertIn('pydocmaker:param', out)
        self.assertIn('hello world', out)

        templating.config_default_template_set(None)
        self.assertEqual(ex_html.convert(doc), baseline)

    def test_backend_typst_uses_default_template(self):
        doc = [{'typ': 'text', 'children': 'hello world'}]
        baseline = ex_typst.convert(doc)
        self.assertNotIn('titlepage', baseline)

        templating.config_default_template_set('report')
        out = ex_typst.convert(doc)
        self.assertIn('titlepage', out)
        self.assertIn('hello world', out)

        templating.config_default_template_set(None)
        self.assertEqual(ex_typst.convert(doc), baseline)


# new style comment-delimited block templates (pydocmaker: markers), one per
# backend format, used as user-registered default templates
BLOCK_TEX_SOURCE = (
    "\\documentclass{article}\n"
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

BLOCK_HTML_SOURCE = (
    "<!DOCTYPE html>\n"
    "<html>\n"
    "<body>\n"
    "<!-- my custom block template -->\n"
    "<!-- pydocmaker:parameters:begin -->\n"
    "<!-- pydocmaker:param:pTitle -->\n"
    "<p>title placeholder</p>\n"
    "<!-- pydocmaker:parameters:end -->\n"
    "<!-- pydocmaker:body:begin -->\n"
    "placeholder\n"
    "<!-- pydocmaker:body:end -->\n"
    "</body>\n"
    "</html>\n"
)

BLOCK_TYP_SOURCE = (
    "#set page(\"a4\")\n"
    "// my custom block template\n"
    "// pydocmaker:parameters:begin\n"
    "// pydocmaker:param:pTitle\n"
    "#let pTitle = \"\"\n"
    "// pydocmaker:parameters:end\n"
    "// pydocmaker:body:begin\n"
    "placeholder\n"
    "// pydocmaker:body:end\n"
)


class TestDefaultTemplateBlockTemplates(unittest.TestCase):
    """The default_template config also drives the backends through
    user-registered comment-delimited block templates (new style templates)."""

    def setUp(self) -> None:
        self.addCleanup(templating.config_default_template_set, None)
        templating.config_default_template_set(None)

    def _register(self, template_id, source):
        td = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, td, True)
        with open(os.path.join(td, template_id), 'w', encoding='utf-8') as f:
            f.write(source)
        templating.register_new_template_dir(td)
        self.addCleanup(templating.remove_from_template_dir, td)

    def test_backend_tex_uses_default_block_template(self):
        doc = [{'typ': 'text', 'children': 'hello world'}]
        baseline = ex_tex.convert(doc, with_attachments=False)
        self.assertNotIn('my custom block template', baseline)

        self._register('myblock.tex', BLOCK_TEX_SOURCE)
        templating.config_default_template_set('myblock')
        out = ex_tex.convert(doc, with_attachments=False)
        self.assertIn('% my custom block template', out)
        self.assertIn(r'\providecommand{\pTitle}{My Title}', out)
        self.assertIn('hello world', out)

        templating.config_default_template_set(None)
        self.assertEqual(ex_tex.convert(doc, with_attachments=False), baseline)

    def test_backend_html_uses_default_block_template(self):
        doc = [{'typ': 'text', 'children': 'hello world'}]
        baseline = ex_html.convert(doc)
        self.assertNotIn('my custom block template', baseline)

        self._register('myblock.html', BLOCK_HTML_SOURCE)
        templating.config_default_template_set({'html': 'myblock'})
        out = ex_html.convert(doc)
        self.assertIn('my custom block template', out)
        self.assertIn('hello world', out)

        templating.config_default_template_set(None)
        self.assertEqual(ex_html.convert(doc), baseline)

    def test_backend_typst_uses_default_block_template(self):
        doc = [{'typ': 'text', 'children': 'hello world'}]
        baseline = ex_typst.convert(doc)
        self.assertNotIn('my custom block template', baseline)

        self._register('myblock.typ', BLOCK_TYP_SOURCE)
        templating.config_default_template_set('myblock')
        out = ex_typst.convert(doc)
        self.assertIn('// my custom block template', out)
        self.assertIn('hello world', out)

        templating.config_default_template_set(None)
        self.assertEqual(ex_typst.convert(doc), baseline)
