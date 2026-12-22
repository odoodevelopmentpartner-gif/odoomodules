import json
import re

from markupsafe import Markup

from odoo import http
from odoo.http import request

COLORS = ('primary_color', 'accent_color', 'third_color', 'text_color', 'background_color')
HEX = re.compile(r'^#[0-9a-fA-F]{6}$')


class IdCardStudio(http.Controller):

    def _design(self, design_id):
        if not request.env.user.has_group('hr.group_hr_manager'):
            return request.env['id.card.template']
        return request.env['id.card.template'].search([('id', '=', int(design_id))])

    @http.route('/id_card/studio/<int:design_id>', type='http', auth='user', methods=['GET'])
    def studio(self, design_id):
        design = self._design(design_id)
        employee = request.env['hr.employee'].search([('company_id', 'in', request.env.companies.ids)], limit=1)
        if not design or not employee:
            return request.not_found()
        Line = request.env['id.card.template.field']
        return request.render('my_employee_job_card.studio_page', {
            'design': design,
            'card': design._render_card(employee, 'front', studio=True),
            'back': design.print_back and design._render_card(employee, 'back', studio=True),
            'choices': Line._selection_field_name(),
            'colors': [(name, design._fields[name].string, design[name]) for name in COLORS],
        })

    @http.route('/id_card/studio/save', type='jsonrpc', auth='user')
    def save(self, design_id, items=None, colors=None, add_field=None, reset=False,
             add_item=None, new_design=None):
        design = self._design(design_id)
        if not design:
            return False
        if new_design in ('blank', 'copy'):
            extra = {'name': '%s (%s)' % (design.name, 'custom' if new_design == 'blank' else 'copy')}
            if new_design == 'blank':
                extra.update(name='My Card Design', style='blank', studio_layout=False, background_image=False)
            return design.copy(extra).id
        vals = {k: v for k, v in (colors or {}).items() if k in COLORS and HEX.match(str(v))}
        layout = {}
        for key, item in (items or {}).items():
            clean = {n: max(-50, min(400, int(item[n]))) for n in ('x', 'y', 'w', 'h') if n in item}
            own = str(key).startswith(('c_', 'b_c_'))
            if own:
                clean['kind'] = 'shape' if item.get('kind') == 'shape' else 'text'
                clean['value'] = str(item.get('value') or '')[:200]
            low = 0 if clean.get('kind') == 'shape' else 6
            clean['size'] = max(low, min(30, int(item.get('size', 9))))
            clean['hidden'] = bool(item.get('hidden'))
            if HEX.match(str(item.get('color'))):
                clean['color'] = item['color']
            layout[str(key)[:80]] = clean
        if add_item and add_item.get('kind') in ('text', 'shape'):
            prefix = 'b_c_' if add_item.get('side') == 'back' else 'c_'
            number = 1
            while prefix + str(number) in layout:
                number += 1
            text = add_item['kind'] == 'text'
            layout[prefix + str(number)] = {
                'kind': add_item['kind'], 'value': str(add_item.get('value') or 'My text')[:200] if text else '',
                'x': 20, 'y': 40, 'w': 120 if text else 80, 'h': 14 if text else 30, 'hidden': False,
                'size': 10 if text else 6, 'color': design.text_color if text else design.accent_color}
        vals['studio_layout'] = False if reset else layout
        if 'background' in (colors or {}):
            vals['background_image'] = colors['background'] or False
        if add_field and add_field in dict(request.env['id.card.template.field']._selection_field_name()):
            vals['extra_field_ids'] = [(0, 0, {'field_name': add_field})]
        design.write(vals)
        return True
