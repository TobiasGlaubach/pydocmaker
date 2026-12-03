import copy
import warnings
from typing import List


try:
    from pydocmaker.backend.baseformatter import BaseFormatter
except Exception as err:
    from .baseformatter import BaseFormatter

try:
    from pydocmaker.templating import handle_template, get_default_template_id
except Exception as err:
    from ..templating import handle_template, get_default_template_id

try:
    from pydocmaker.templating import BlockDocTemplate
except Exception as err:
    from ..templating import BlockDocTemplate

try:
    from pydocmaker import util
except Exception as err:
    from . import util

try:
    from pydocmaker.param_mapping import map_legacy_params
except Exception as err:
    from ..param_mapping import map_legacy_params

try:
    from pydocmaker.backend.pandoc_api import can_run_pandoc, pandoc_convert, config_use_pandoc_for_md_render_get
except Exception as err:
    from .pandoc_api import can_run_pandoc, pandoc_convert, config_use_pandoc_for_md_render_get

try:
    from pydocmaker.backend.pandoc_batch import PandocBatchMixin
except Exception as err:
    from .pandoc_batch import PandocBatchMixin

markdown = None
urllib = None
def _lazy_import():
    global markdown, urllib
    if markdown is None:
        import urllib as _urllib
        import markdown as _markdown
        markdown = _markdown
        _urllib = _urllib


__default_template = """<!DOCTYPE html>
<html>
<head>
    <style>
        
    </style>
    {% if title %}
    <title>{{ title }}</title>
    {% endif %}
</head>
<body>

{% if applicables or references or acronyms %}
<h1>{References}</h1>
{% endif %}
{% if acronyms %}
<h2>List of Acronyms</h2>
<table>
{% for key, value in acronyms.items() %}
<tr><td><b>{{ key }}</b></td><td>{{ value }}</td></tr>
{% endfor %}
</table>
{% endif %}
{% if applicables %}
<h2>Applicable Documents</h2>
<table>
{% for key, value in applicables.items() %}
<tr><td><b>AD[{{ key }}]</b></td><td>{{ value }}</td></tr>
{% endfor %}
</table>
{% endif %}
{% if references %}
<h2>Reference Documents</h2>
<table>
{% for key, value in references.items() %}
<tr><td><b>RD[{{ key }}]</b></td><td>{{ value }}</td></tr>
{% endfor %}
</table>
{% endif %}

    {{ body }}

</body>
</html>

"""




"""

 ██████  ██████  ███    ██ ██    ██ ███████ ██████  ████████ 
██      ██    ██ ████   ██ ██    ██ ██      ██   ██    ██    
██      ██    ██ ██ ██  ██ ██    ██ █████   ██████     ██    
██      ██    ██ ██  ██ ██  ██  ██  ██      ██   ██    ██    
 ██████  ██████  ██   ████   ████   ███████ ██   ██    ██    
                                                             
                                                                                                                                                                                                                                       
"""

# DEFAULT_IMAGE_PATH = os.path.join(parent_dir, 'ReqTracker', 'assets', 'mpifr.png')
# with open(DEFAULT_IMAGE_PATH, 'rb') as fp:
#     DEFAULT_IMAGE_BLOB = '' # base64.b64encode(fp.read()).decode('utf-8')
# DEFAULT_IMAGE_BLOB = ''

def mk_link(id_, label=None, pth='show', p0='uib', v='v1', **kwargs):
    _lazy_import()
    return f'<a href="/{p0}/{v}/{pth}/{urllib.parse.quote_plus(id_)}" target="_self">{label if label else id_}</a>'

def mk_tpl(id_, label=None, pth='show', p0='uib', v='v1', **kwargs):
    _lazy_import()
    return f"/{p0}/{v}/{pth}/{urllib.parse.quote_plus(id_)}", label if label else id_


def convert(doc:List[dict], template = None, template_params=None, template_engine='auto', **kwargs):

    if not template_params:
        template_params = {}

    unknown_params = kwargs
    if unknown_params:
        warnings.warn(f'Unknown parameters passed: {unknown_params=}')


    tmp = list(doc.values()) if isinstance(doc, dict) else doc
    body = html_renderer().format(tmp)

    if template is None:
        template = get_default_template_id('html')
    template_obj, attachments, template_str = handle_template(template, __default_template, tformat='html', template_engine=template_engine)
    
    kw = copy.deepcopy(template_params)

    assert not ('body' in kw), f'the "body" keyword is an invalid keyword for templates as it is reserved for the document body.'
    kw['body'] = body
    
    if 'applicables' in kw and isinstance(kw['applicables'], str):
        kw['applicables'] = {}
    if 'references' in kw and isinstance(kw['references'], str):
        kw['references'] = {}
    if 'acronyms' in kw and isinstance(kw['acronyms'], str):
        kw['acronyms'] = {}

    # map legacy parameter names (e.g. "title") onto the new names (e.g.
    # "pDocTitle") for plain jinja2 templates; the block engine does its own
    # template-aware mapping while rendering
    if not isinstance(template_obj, BlockDocTemplate):
        kw = map_legacy_params(kw)

    if 'applicables' in kw:
        kw['applicables'] = {i:v for i, v in enumerate(kw['applicables'].values(), 1)} 
    if 'references' in kw:
        kw['references'] = {i:v for i, v in enumerate(kw['references'].values(), 1)} 

    kw = util.remove_undefined(kw)
    doc_html = template_obj.render(**kw)

    return doc_html
 





###########################################################################################
"""

███████  ██████  ██████  ███    ███  █████  ████████ 
██      ██    ██ ██   ██ ████  ████ ██   ██    ██    
█████   ██    ██ ██████  ██ ████ ██ ███████    ██    
██      ██    ██ ██   ██ ██  ██  ██ ██   ██    ██    
██       ██████  ██   ██ ██      ██ ██   ██    ██    
                                                     
"""
###########################################################################################

class html_renderer(PandocBatchMixin, BaseFormatter):

    # kind (pandoc input format) -> (output format, is_code)
    _pandoc_batch_specs = {'markdown': ('html', False), 'latex': ('html', False)}

    def __init__(self):
        self.cnt_img = 0
        self.cnt_table = 0

        super().__init__()
        self._pandoc_batch_init()

    def digest_text(self, **kwargs):
        label = kwargs.get('label', '')
        content = kwargs.get('content', kwargs.get('children'))
        color = kwargs.get('color', '')
        if color:
            color = f'color:{color};'

        if label:
            return f'<div style="min-width:100;{color}">{label}</div><div style="{color}">{content}</div>'
        else:
            if color:
                return f'<div style="{color}">{content}</div>'
            else:
                return f'<div>{content}</div>'
    
    
    def digest_latex(self, **kwargs):
        if can_run_pandoc():
            return self._pandoc_register('latex', dict(kwargs), children=kwargs.get('children', ''))
        s = 'native backend can not convert latex to html and no pandoc is available. Falling back to show as verbatim'
        warnings.warn(s)
        return '<br>' + self.digest_text(children='Warning! ' + s, color='purple') + self.digest_verbatim(**kwargs)


    def digest_markdown(self, **kwargs):
        label = kwargs.get('label', '')
        content = kwargs.get('content', kwargs.get('children'))
        color = kwargs.get('color', '')
        use_pandoc = kwargs.get('use_pandoc', config_use_pandoc_for_md_render_get())

        if color:
            color = f'color:{color};'

        parts = []
        if label:
            parts += [
                f'<div style="min-width:100;{color}">{label}</div>',
                '<hr/>'
            ]

        if use_pandoc and can_run_pandoc():
            return self._pandoc_register('markdown', dict(kwargs), children=content)

        _lazy_import()
        s = markdown.markdown(content)

        fun = lambda x:  f'<div style="{color}">{x}</div>' if color else f'<div>{x}</div>'
        parts += [fun(s)]
        return '\n\n'.join(parts)


    def _pandoc_finalize(self, kind, el, converted=None, err=None) -> str:
        if converted is None:
            return self.handle_error(err, el)

        # the batch split token is rendered as a standalone <p>...</p>
        # paragraph in the html output, so every split part carries a leftover
        # '</p>' prefix and/or '<p>' suffix; strip them to match the per-block
        # conversion output (single block batches and direct pandoc_convert
        # calls are unaffected since their output is balanced html)
        converted = converted.strip()
        if converted.startswith('</p>'):
            converted = converted[4:].lstrip()
        if converted.endswith('<p>'):
            converted = converted[:-3].rstrip()

        if kind == 'markdown':
            label = el.get('label', '')
            color = el.get('color', '')
            if color:
                color = f'color:{color};'

            parts = []
            if label:
                parts += [
                    f'<div style="min-width:100;{color}">{label}</div>',
                    '<hr/>'
                ]

            fun = lambda x:  f'<div style="{color}">{x}</div>' if color else f'<div>{x}</div>'
            parts += [fun(converted)]
            return '\n\n'.join(parts)

        return converted
    

    def digest_verbatim(self, **kwargs):
        label = kwargs.get('caption', kwargs.get('label', ''))
        content = kwargs.get('content', kwargs.get('children'))
        color = kwargs.get('color', '')
        if color:
            color = f'color:{color};'

        j = content
        children = [
            f'<div style="min-width:100;{color}">{label}</div>',
            f'<pre style="white-space: pre-wrap; margin: 15px; margin-left: 25px; padding: 10px; border: 1px solid gray; border-radius: 3px;">{j}</pre>'
        ]
        return '\n\n'.join(children)

        
    def digest_image(self, **kwargs):
        imageblob = kwargs.get('imageblob', None)
        imgname = kwargs.get('children', '')
        width = kwargs.get('width', 0.8)
        caption = kwargs.get('caption', "")

        if width is None:
            width = 0.8
            
        if imageblob is None:
            imageblob = ''

        s = imageblob.decode("utf-8") if isinstance(imageblob, bytes) else imageblob
        if not s.startswith('data:image'):
            s = 'data:image/png;base64,' + s
        
        children = [f"<div style=\"width: 100%; text-align: center;\"><img class=\"pyd-image\" data-img-no=\"{self.cnt_img}\" data-img-name=\"{imgname}\" src=\"{s}\" style=\"max-width:{int(width*100)}%;display: inline-block;\"></img></div>"]

        if caption:
            self.cnt_img += 1
            children += [f'<div style="width: 100%; text-align: center;"><span style="min-width:100;display: inline-block;"><b>Figure {self.cnt_img}: </b>{caption}</span></div>']

        return '\n\n'.join(children)

    def digest_table(self, children=None, **kwargs) -> str:
        borders = kwargs.get('borders', None)
        if borders is None:
            borders = True
        caption = kwargs.get('caption', '')
        if not caption:
            caption = ''

        head, mat = self._map_table2mat(children=children, **kwargs)
        lines = []
        st = ' style="border: 1px solid black;"' if borders else ''

        lines.append('<table style="border-collapse: collapse; margin-left: auto; margin-right: auto;">')
        lines.append("  <tr>")
        lines += [f"    <th{st}>{h}</th>" for h in head]
        lines.append("  </tr>")
        for row in mat:
            lines.append("  <tr>")
            lines += [f"    <td{st}>{cell}</td>" for cell in row]
            lines.append("  </tr>")

        lines.append("</table>")

        body = '\n'.join(lines)
        txt = f'<div>{body}</div>'

        if caption:
            self.cnt_table += 1
            txt += f'\n<div style="text-align: center;"><span style="min-width:100;display: inline-block;"><b>Table {self.cnt_table}: </b>{caption}</span></div>'

        return txt
        