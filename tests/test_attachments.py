import base64
import io
import unittest
from unittest import mock

import pydocmaker.core
from pydocmaker.core import Doc
from pydocmaker.util import sanitize_attachment_name

# a 1x1 pixel PNG as raw base64 (no data URI prefix)
TINY_PNG_B64 = ('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJ'
                'AAAADUlEQVR42mNkYPhfDwAChwGA60e6kgAAAABJRU5ErkJggg==')
TINY_PNG_BYTES = base64.b64decode(TINY_PNG_B64)

# valid base64 placeholder payloads (b'AAA', b'BBB', ...)
B64_AAA, B64_BBB, B64_CCC = 'QUFB', 'QkJC', 'Q0ND'

RAW_TEX_TEMPLATE = ('\\documentclass{article}\n'
                    '\\usepackage{graphicx}\n'
                    '\\begin{document}\n'
                    '\\includegraphics[width=2cm]{tiny.png}\n\n'
                    '{{ body }}\n'
                    '\\end{document}\n')

RAW_TYP_TEMPLATE = ('#set page(width: 10cm, margin: 5mm)\n'
                    '#image("tiny.png", width: 2cm)\n\n'
                    '{{ body }}\n')


class TestAttachmentsApi(unittest.TestCase):
    """Tests for the Doc.set/get/update/add_attachments metadata API."""

    def test_add_attachments_on_fresh_doc(self):
        # regression test: this used to raise KeyError('attachments') because
        # the meta part was created without an 'attachments' key
        doc = Doc()
        res = doc.add_attachments({'logo.png': TINY_PNG_B64})
        self.assertEqual(res, {'logo.png': TINY_PNG_B64})
        self.assertEqual(doc.get_attachments(), {'logo.png': TINY_PNG_B64})

        # stored inside meta['data']['attachments'], not as template params
        meta = doc.get_meta()
        self.assertEqual(meta['typ'], 'meta')
        self.assertEqual(list(meta['data'].keys()), ['attachments'])

    def test_update_attachments_on_fresh_doc(self):
        # regression test: used to delegate to the crashing add_attachments
        doc = Doc()
        res = doc.update_attachments({'logo.png': TINY_PNG_B64})
        self.assertEqual(res, {'logo.png': TINY_PNG_B64})
        self.assertEqual(doc.get_attachments(), {'logo.png': TINY_PNG_B64})

    def test_set_attachments_on_fresh_doc(self):
        # regression test: used to store the dict as template params via add_meta
        doc = Doc()
        doc.set_attachments({'logo.png': TINY_PNG_B64})
        self.assertEqual(doc.get_attachments(), {'logo.png': TINY_PNG_B64})
        self.assertEqual(list(doc.get_meta()['data'].keys()), ['attachments'])

    def test_set_attachments_replaces(self):
        doc = Doc()
        doc.add_attachments({'a.png': B64_AAA, 'b.png': B64_BBB})
        doc.set_attachments({'c.png': B64_CCC})
        self.assertEqual(doc.get_attachments(), {'c.png': B64_CCC})

    def test_update_attachments_merges(self):
        doc = Doc()
        doc.set_attachments({'a.png': B64_AAA, 'b.png': B64_BBB})
        doc.update_attachments({'a.png': B64_CCC, 'd.png': B64_AAA})
        self.assertEqual(doc.get_attachments(), {'a.png': B64_CCC, 'b.png': B64_BBB, 'd.png': B64_AAA})

    def test_add_attachments_is_alias_for_update(self):
        doc = Doc()
        doc.set_attachments({'a.png': B64_AAA})
        doc.add_attachments({'b.png': B64_BBB})
        self.assertEqual(doc.get_attachments(), {'a.png': B64_AAA, 'b.png': B64_BBB})

    def test_kwargs_form(self):
        doc = Doc()
        doc.update_attachments(logo_png=B64_AAA, other_png=B64_BBB)
        self.assertEqual(doc.get_attachments(), {'logo_png': B64_AAA, 'other_png': B64_BBB})

    def test_bytes_are_b64_encoded(self):
        doc = Doc()
        doc.set_attachments({'raw.bin': b'\x00\x01\x02\x03'})
        stored = doc.get_attachments()['raw.bin']
        self.assertIsInstance(stored, str)
        self.assertEqual(base64.b64decode(stored), b'\x00\x01\x02\x03')

    def test_data_uri_prefix_is_stripped(self):
        doc = Doc()
        doc.set_attachments({'x.png': 'data:image/png;base64,' + TINY_PNG_B64})
        self.assertEqual(doc.get_attachments()['x.png'], TINY_PNG_B64)

    def test_get_attachments_default(self):
        self.assertIsNone(Doc().get_attachments())
        self.assertEqual(Doc().get_attachments({}), {})
        doc = Doc().add_text('no meta yet')
        self.assertIsNone(doc.get_attachments())

    def test_get_attachments_returns_live_dict(self):
        doc = Doc()
        doc.add_attachments({'a.png': B64_AAA})
        atts = doc.get_attachments()
        atts['b.png'] = B64_BBB
        self.assertEqual(doc.get_attachments(), {'a.png': B64_AAA, 'b.png': B64_BBB})

    def test_json_roundtrip(self):
        doc = Doc().add_text('hello attachments')
        doc.set_attachments({'logo.png': TINY_PNG_B64})
        s = doc.to_json()
        self.assertIsInstance(s, str)  # stays JSON serializable

        loaded = Doc.load(s)
        self.assertEqual(loaded.get_attachments(), {'logo.png': TINY_PNG_B64})
        self.assertEqual(doc.dumps(), loaded.dumps())

    def test_update_meta_keeps_attachments(self):
        doc = Doc()
        doc.set_attachments({'a.png': B64_AAA})
        doc.update_meta({'title': 'My Doc'})
        self.assertEqual(doc.get_attachments(), {'a.png': B64_AAA})
        self.assertEqual(doc.get_metadata()['title'], 'My Doc')

    def test_set_meta_replaces_attachments(self):
        # documented behavior: set_meta replaces the whole metadata data dict
        doc = Doc()
        doc.set_attachments({'a.png': B64_AAA})
        doc.set_meta({'title': 'new'})
        self.assertIsNone(doc.get_attachments())
        self.assertEqual(doc.get_metadata(), {'title': 'new'})

    def test_attachments_survive_set_template_to_meta(self):
        # no false overwrite conflict: attachments live under their own key
        doc = Doc().add_text('hi')
        doc.set_attachments({'user.png': TINY_PNG_B64})
        doc.set_template_to_meta('base.tex')
        self.assertEqual(doc.get_attachments(), {'user.png': TINY_PNG_B64})
        self.assertEqual(doc.get_meta()['data']['template_id'], 'base.tex')

    def test_malformed_attachments_raise(self):
        doc = Doc()
        doc.update_meta({'attachments': 'not-a-dict'})
        with self.assertRaises(TypeError):
            doc.update_attachments({'a.png': B64_AAA})


class TestGetTemplateFromMeta(unittest.TestCase):
    """get_template_from_meta must load and decode metadata attachments."""

    def _doc_with_template(self, attachments=None, files_to_upload=None):
        doc = Doc().add_text('hi')
        data = {'template': RAW_TEX_TEMPLATE}
        if attachments is not None:
            data['attachments'] = attachments
        if files_to_upload is not None:
            data['files_to_upload'] = files_to_upload
        doc.update_meta(data)
        return doc

    def test_attachments_decoded(self):
        doc = self._doc_with_template(attachments={'a.png': TINY_PNG_B64})
        t = doc.get_template_from_meta()
        self.assertEqual(t.attachments.get('a.png'), TINY_PNG_BYTES)

    def test_files_to_upload_decoded(self):
        doc = self._doc_with_template(files_to_upload={'a.png': TINY_PNG_B64})
        t = doc.get_template_from_meta()
        self.assertEqual(t.attachments.get('a.png'), TINY_PNG_BYTES)

    def test_data_uri_prefix_is_stripped(self):
        doc = self._doc_with_template(attachments={'a.png': 'data:image/png;base64,' + TINY_PNG_B64})
        t = doc.get_template_from_meta()
        self.assertEqual(t.attachments.get('a.png'), TINY_PNG_BYTES)


class TestToPdfAttachments(unittest.TestCase):
    """to_pdf must decode metadata attachments and keep argument precedence.

    The tex backend (``make_pdf``) is replaced with a recording stub so the
    merged ``files_to_upload`` / ``template_params`` can be inspected without
    a LaTeX installation.
    """

    def _pdf_with_stub(self, doc, **to_pdf_kwargs):
        recorded = {}

        def fake_make_pdf(dumped, **inner):
            recorded['doc'] = dumped
            recorded['kwargs'] = inner
            return b'%PDF-1.4 stub'

        with mock.patch.object(pydocmaker.core, 'to_pdf_tex', fake_make_pdf):
            res = doc.to_pdf(None, engine='tex', **to_pdf_kwargs)
        self.assertTrue(res.startswith(b'%PDF'))
        return recorded['kwargs']

    def test_meta_attachments_decoded_no_template(self):
        # regression test: the base64 strings used to be merged undecoded and
        # would have been written as text files into the compile folder
        doc = Doc().add_text('hello')
        doc.add_attachments({'logo.png': TINY_PNG_B64})
        kw = self._pdf_with_stub(doc)
        self.assertEqual(kw['files_to_upload'].get('logo.png'), TINY_PNG_BYTES)

    def test_meta_files_to_upload_decoded_no_template(self):
        doc = Doc().add_text('hello')
        doc.update_meta({'files_to_upload': {'asset.png': TINY_PNG_B64}})
        kw = self._pdf_with_stub(doc)
        self.assertEqual(kw['files_to_upload'].get('asset.png'), TINY_PNG_BYTES)

    def test_explicit_args_take_precedence_over_meta(self):
        # regression test: metadata values used to override explicit arguments
        doc = Doc().add_text('hello')
        doc.add_attachments({'logo.png': TINY_PNG_B64})
        kw = self._pdf_with_stub(doc, files_to_upload={'logo.png': b'from-args'})
        self.assertEqual(kw['files_to_upload']['logo.png'], b'from-args')

    def test_attachments_and_additional_files_aliases(self):
        doc = Doc().add_text('hello')
        kw = self._pdf_with_stub(doc, attachments={'x.png': b'att'},
                                  additional_files={'y.png': b'add'})
        self.assertEqual(kw['files_to_upload'], {'x.png': b'att', 'y.png': b'add'})

    def test_attachments_not_passed_as_template_params(self):
        doc = Doc().add_text('hello')
        doc.add_attachments({'logo.png': TINY_PNG_B64})
        doc.update_meta({'title': 'kept'})
        kw = self._pdf_with_stub(doc)
        self.assertNotIn('attachments', kw['template_params'])
        self.assertNotIn('files_to_upload', kw['template_params'])
        self.assertNotIn('template', kw['template_params'])
        self.assertEqual(kw['template_params'].get('title'), 'kept')

    def test_template_from_meta_attachments_decoded(self):
        # raw template string in the metadata: attachments flow through
        # get_template_from_meta and must arrive decoded (not as b64 strings)
        doc = Doc().add_text('hello')
        doc.update_meta({'template': RAW_TEX_TEMPLATE})
        doc.add_attachments({'tiny.png': TINY_PNG_B64})
        kw = self._pdf_with_stub(doc)
        self.assertEqual(kw['files_to_upload'].get('tiny.png'), TINY_PNG_BYTES)

    def test_template_id_flow_attachments_decoded(self):
        # the set_template_to_meta flow (template_id + template assets in the
        # metadata): everything must reach the backend as decoded bytes
        doc = Doc().add_text('hello')
        doc.set_template_to_meta('base.tex')
        doc.update_attachments({'user.png': TINY_PNG_B64})
        kw = self._pdf_with_stub(doc)
        ftu = kw['files_to_upload']
        self.assertEqual(ftu.get('user.png'), TINY_PNG_BYTES)
        for name, value in ftu.items():
            self.assertIsInstance(value, bytes, f'{name!r} was not decoded to bytes')


class TestToTexAttachments(unittest.TestCase):
    """to_tex must include decoded metadata attachments in the project files."""

    def test_to_tex_includes_meta_attachments(self):
        doc = Doc().add_text('hello tex attachments')
        doc.set_attachments({'user.png': TINY_PNG_B64})
        tex, files = doc.to_tex()
        self.assertEqual(files.get('user.png'), TINY_PNG_BYTES)

    def test_to_tex_explicit_args_take_precedence(self):
        doc = Doc().add_text('hello')
        doc.set_attachments({'user.png': TINY_PNG_B64})
        tex, files = doc.to_tex(additional_files={'user.png': b'explicit'})
        self.assertEqual(files.get('user.png'), b'explicit')

    def test_to_tex_zip_contains_attachments(self):
        import zipfile
        doc = Doc().add_text('hello')
        doc.set_attachments({'user.png': TINY_PNG_B64})
        m = doc.to_tex('zip')
        with zipfile.ZipFile(io.BytesIO(m)) as zf:
            self.assertEqual(zf.read('user.png'), TINY_PNG_BYTES)
            self.assertIn('doc.json', zf.namelist())
            self.assertIn('main.tex', zf.namelist())


class TestAttachmentNameSanitization(unittest.TestCase):
    """Attachment names must not be able to escape the compile folder / zip.

    Attachment names become file names inside the (temporary) compile folder
    and zip archive entries, so names from untrusted documents must be
    rejected when they contain absolute paths or ``..`` path segments.
    """

    def test_valid_names_kept_and_normalized(self):
        self.assertEqual(sanitize_attachment_name('logo.png'), 'logo.png')
        self.assertEqual(sanitize_attachment_name('images/logo.png'), 'images/logo.png')
        # empty segments dropped, backslashes normalized, "./" stripped
        self.assertEqual(sanitize_attachment_name('images//./logo.png'), 'images/logo.png')
        self.assertEqual(sanitize_attachment_name('images\\logo.png'), 'images/logo.png')

    def test_traversal_names_rejected(self):
        for bad in ('../evil.txt', 'images/../../evil.txt', 'images/..', '..',
                    '/etc/passwd', 'C:/Windows/evil', 'C:\\\\Windows\\\\evil', '', '   ', '.'):
            with self.assertRaises(ValueError, msg=f'{bad!r} should be rejected'):
                sanitize_attachment_name(bad)

    def test_set_attachments_rejects_traversal_names(self):
        doc = Doc()
        with self.assertRaises(ValueError):
            doc.set_attachments({'../evil.txt': B64_AAA})
        with self.assertRaises(ValueError):
            doc.update_attachments({'/abs/evil.txt': B64_AAA})

    def test_to_pdf_rejects_traversal_names_from_metadata(self):
        # an untrusted document loaded from JSON with a malicious attachment
        # name must fail loudly instead of writing outside the compile folder
        doc = Doc().add_text('hello')
        doc.update_meta({'attachments': {'../../../home/user/.bashrc': TINY_PNG_B64}})
        with self.assertRaises(ValueError):
            doc.to_pdf(None, engine='tex')

    def test_to_pdf_rejects_traversal_names_from_files_to_upload(self):
        doc = Doc().add_text('hello')
        doc.update_meta({'files_to_upload': {'..\\evil.png': TINY_PNG_B64}})
        with self.assertRaises(ValueError):
            doc.to_pdf(None, engine='tex')

    def test_to_tex_rejects_traversal_names_from_metadata(self):
        doc = Doc().add_text('hello')
        doc.update_meta({'attachments': {'../evil.txt': TINY_PNG_B64}})
        with self.assertRaises(ValueError):
            doc.to_tex()

    def test_valid_subpath_attachments_still_work(self):
        doc = Doc().add_text('hello')
        doc.set_attachments({'images/logo.png': TINY_PNG_B64, 'plain.png': b'data'})
        kw = self._pdf_stub(doc)
        self.assertEqual(kw['files_to_upload']['images/logo.png'], TINY_PNG_BYTES)

    @staticmethod
    def _pdf_stub(doc):
        recorded = {}

        def fake_make_pdf(dumped, **inner):
            recorded['kwargs'] = inner
            return b'%PDF-1.4 stub'

        with mock.patch.object(pydocmaker.core, 'to_pdf_tex', fake_make_pdf):
            doc.to_pdf(None, engine='tex')
        return recorded['kwargs']


@unittest.skipUnless(pydocmaker.core.test_typst_installed(), 'typst is not installed')
class TestToPdfTypstAttachments(unittest.TestCase):
    """End-to-end: a template-referenced attachment must compile into the PDF.

    With the (fixed) bug the base64 string would be shipped as a text file
    and typst could not decode the image, failing the compilation.
    """

    def test_attachment_referenced_by_template_compiles(self):
        doc = Doc().add_text('hello attachment')
        doc.update_meta({'template': RAW_TYP_TEMPLATE})
        doc.set_attachments({'tiny.png': TINY_PNG_B64})
        bts = doc.to_pdf(engine='typst')
        self.assertTrue(bts.startswith(b'%PDF'))


if __name__ == "__main__":
    unittest.main()
