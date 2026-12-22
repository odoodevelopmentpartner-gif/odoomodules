import base64
import io
import json
import re

from markupsafe import Markup
from PIL import Image, ImageOps
# Odoo only preloads a few Pillow formats; importing this registers WebP
from PIL import WebPImagePlugin  # noqa: F401

from odoo import api, fields, models
from odoo.tools.image import image_data_uri

# Card size in CSS pixels (CR80, 85.6 x 54 mm at 96 dpi)
LONG, SHORT = 324, 204

STYLES = [
    ('classic', 'Classic Header'),
    ('sidebar', 'Side Bar'),
    ('band', 'Bottom Band'),
    ('split', 'Split Colour'),
    ('minimal', 'Minimal Line'),
    ('bold', 'Full Colour'),
    ('stripes', 'Tri-Colour Stripes'),
    ('gradient', 'Colour Gradient'),
    ('bubbles', 'Colour Bubbles'),
    ('diagonal', 'Diagonal Blocks'),
    ('ribbon', 'Side Ribbon'),
    ('neon', 'Dark Neon'),
    ('arc', 'Curved Header'),
    ('blocks', 'Colour Blocks'),
    ('frame', 'Colour Frame'),
    ('corner', 'Diamond Corners'),
    ('pill', 'Rounded Header'),
    ('rings', 'Colour Rings'),
    ('blank', 'Blank Canvas'),
]


def box(x, y, w, h, extra=''):
    return 'position:absolute;left:%dpx;top:%dpx;width:%dpx;height:%dpx;overflow:hidden;%s' % (x, y, w, h, extra)


class IdCardTemplate(models.Model):
    _name = 'id.card.template'
    _description = 'ID Card Design'
    _order = 'sequence, id'

    name = fields.Char(required=True)
    sequence = fields.Integer(default=10)
    active = fields.Boolean(default=True)
    company_id = fields.Many2one('res.company', help="Leave empty to share with all companies.")
    orientation = fields.Selection(
        [('landscape', 'Row (Landscape)'), ('portrait', 'Column (Portrait)')], required=True, default='landscape')
    style = fields.Selection(STYLES, required=True, default='classic')
    primary_color = fields.Char(default='#14365c', required=True)
    accent_color = fields.Char(default='#e0a100', required=True)
    third_color = fields.Char('Third Colour', default='#e5484d', required=True,
                              help="Used by the multi-colour styles.")
    text_color = fields.Char(default='#1d2430', required=True)
    background_color = fields.Char(default='#ffffff', required=True)
    font_family = fields.Selection(
        [('Arial, Helvetica, sans-serif', 'Arial'), ('Georgia, serif', 'Georgia'),
         ('Verdana, sans-serif', 'Verdana'), ('"Courier New", monospace', 'Courier')],
        default='Arial, Helvetica, sans-serif', required=True)
    photo_shape = fields.Selection(
        [('square', 'Square'), ('rounded', 'Rounded'), ('circle', 'Circle')], default='rounded', required=True)
    code_type = fields.Selection(
        [('QR', 'QR Code'), ('Code128', 'Barcode (Code 128)'), ('none', 'No Code')], default='QR', required=True)
    background_image = fields.Image(max_width=1024, max_height=1024, help="Optional artwork behind the card.")
    signature_image = fields.Image(max_width=400, max_height=200)
    show_job = fields.Boolean('Job Position', default=True)
    show_department = fields.Boolean('Department', default=True)
    show_card_number = fields.Boolean('Card Number', default=True)
    show_phone = fields.Boolean('Work Phone', default=True)
    show_email = fields.Boolean('Work Email')
    show_blood_group = fields.Boolean('Blood Group', default=True)
    show_validity = fields.Boolean('Valid Until', default=True)
    print_back = fields.Boolean('Has Back Side', default=True)
    back_text = fields.Text(
        'Back Side Text', translate=True,
        default="This card is company property. If found, please return it to the address below.")
    extra_field_ids = fields.One2many('id.card.template.field', 'template_id', 'Extra Fields', copy=True)
    studio_layout = fields.Json(copy=True)
    preview_html = fields.Html(compute='_compute_preview_html', sanitize=False)

    @api.depends(lambda self: [f for f in self._fields if f not in ('preview_html', 'display_name', 'id')
                               and not f.startswith(('create_', 'write_'))]
                 + ['extra_field_ids.label', 'extra_field_ids.field_name', 'extra_field_ids.sequence'])
    def _compute_preview_html(self):
        employee = self.env['hr.employee'].search([('company_id', 'in', self.env.companies.ids)], limit=1)
        for design in self:
            if not employee:
                design.preview_html = Markup('<p>Create an employee to see a preview.</p>')
                continue
            sample = design.with_context(id_card_sample=True)
            html = sample._render_card(employee, 'front')
            if design.print_back:
                html += sample._render_card(employee, 'back')
            design.preview_html = Markup('<div style="display:flex;flex-wrap:wrap;gap:12px">%s</div>') % html

    def action_open_studio(self):
        self.ensure_one()
        return {'type': 'ir.actions.act_url', 'url': '/id_card/studio/%s' % self.id, 'target': 'self'}

    def _studio_items(self, employee, layout, studio):
        """Every movable block of the front side: defaults from the style, then the saved positions."""
        def rect(css):
            return [int(re.search(r'(?:^|;)%s:(-?\d+)px' % n, css).group(1)) for n in ('left', 'top', 'width', 'height')]

        land = self.orientation == 'landscape'
        head_color = re.search(r'(?:^|;)color:([^;]+)', layout['head']).group(1)
        x, y, w, _h = rect(layout['info'])
        items = []

        def add(key, kind, box_, value='', label='', size=9, color=self.text_color, bold=True):
            items.append(dict(zip('xywh', box_), key=key, kind=kind, value=value, label=label,
                              size=size, color=color, bold=bold, hidden=False))

        company = employee.company_id
        add('head', 'head', rect(layout['head']), company.name, size=11, color=head_color)
        add('photo', 'photo', rect(layout['photo']))
        add('name', 'text', (x, y, w, 18), employee.name, size=self._name_size(employee.name))
        y += 19
        if self.show_job:
            add('job', 'text', (x, y, w, 13), employee.job_title or '', size=10, color=self.primary_color
                if self.style not in ('bold', 'neon') else self.text_color)
            y += 14
        expiry = employee.id_card_expiry_date
        rows = [('x_' + line.field_name, line.label or line.field_name, line) for line in self.sudo().extra_field_ids]
        extra = dict(self._extra_rows(employee))
        rows = [(key, line.label or employee._fields[line.field_name].get_description(self.env)['string'])
                for key, _label, line in rows if line.field_name in employee._fields]
        values = {key: extra.get(label, '') for key, label in rows}
        for key, label, show, value in (
                ('dept', 'Dept', self.show_department, employee.department_id.name),
                ('card', 'ID No', self.show_card_number, employee.id_card_number),
                ('phone', 'Phone', self.show_phone, employee.work_phone),
                ('email', 'Email', self.show_email, employee.work_email),
                ('blood', 'Blood', self.show_blood_group, employee.id_card_blood_group),
                ('valid', 'Valid', self.show_validity, expiry and expiry.strftime('%d-%m-%Y'))):
            if show:
                rows.append((key, label))
                values[key] = value or ''
        for key, label in rows:
            add(key, 'text', (x, y, w if not land else min(w, 165), 11), values[key], label)
            y += 11
        if self.code_type != 'none':
            add('code', 'code', rect(layout['code']))

        return self._finish_items(items, studio, 'left' if land else 'center')

    def _studio_back_items(self, employee, studio):
        """Movable blocks of the back side; their keys start with b_."""
        land = self.orientation == 'landscape'
        company = employee.company_id
        address = '\n'.join(filter(None, [
            company.street, ' '.join(filter(None, [company.city, company.zip])), company.phone]))
        issued = employee.id_card_issue_date
        if land:
            boxes = [(14, 18, 296, 34), (14, 56, 296, 13), (14, 70, 296, 36), (14, 112, 296, 12),
                     (12, 180, 120, 12), (222, 154, 90, 38)]
        else:
            boxes = [(14, 32, 176, 66), (14, 112, 176, 13), (14, 127, 176, 36), (14, 184, 176, 12),
                     (12, 298, 90, 12), (102, 268, 90, 38)]
        specs = [
            ('b_text', 'block', self.back_text or '', 8, False),
            ('b_company', 'text', company.name, 10, True),
            ('b_address', 'block', address, 9, False),
            ('b_emergency', 'text', employee.emergency_phone and 'Emergency: %s' % employee.emergency_phone, 9, True),
            ('b_issued', 'text', issued and 'Issued: %s' % issued.strftime('%d-%m-%Y'), 8, False),
            ('b_sign', 'sign', 'Authorised signatory', 8, False),
        ]
        items = [dict(zip('xywh', rect_), key=key, kind=kind, value=value or '', label='', size=size,
                      color=self.text_color, bold=bold, hidden=False)
                 for rect_, (key, kind, value, size, bold) in zip(boxes, specs)]
        return self._finish_items(items, studio, 'left' if land else 'center')

    def _finish_items(self, items, studio, align):
        saved = self.studio_layout or {}
        # the user's own texts and shapes; shapes go first so that they stay behind
        back = bool(items and items[0]['key'].startswith('b_'))
        own = [dict(v, key=k, label='', bold=True) for k, v in saved.items()
               if k.startswith('b_c_' if back else 'c_')]
        items = ([v for v in own if v['kind'] == 'shape'] + items
                 + [v for v in own if v['kind'] != 'shape'])
        result = []
        for item in items:
            item.update(saved.get(item['key'], {}))
            if not studio and (item['hidden'] or (item['kind'] == 'text' and not item['value'])):
                continue
            css = box(item['x'], item['y'], item['w'], item['h'])
            if item['kind'] in ('text', 'head'):
                side_align = align
                if item['key'].startswith('b_'):
                    side_align = 'left' if item['key'] == 'b_issued' else 'center'
                css += 'font-size:%dpx;line-height:%dpx;white-space:nowrap;color:%s;font-weight:%s;text-align:%s;' % (
                    item['size'], item['h'], item['color'], 'bold' if item['bold'] else 'normal', side_align)
            elif item['kind'] in ('block', 'sign'):
                css += 'font-size:%dpx;line-height:%dpx;white-space:pre-line;color:%s;text-align:center;' % (
                    item['size'], item['size'] + 3, item['color'])
            elif item['kind'] == 'shape':
                css += 'background:%s;border-radius:%dpx;' % (item['color'], item['size'])
            elif item['kind'] == 'photo':
                radius = {'square': '0', 'rounded': '9px', 'circle': '50%'}[self.photo_shape]
                css += 'box-sizing:border-box;border:2px solid %s;border-radius:%s;' % (self.accent_color, radius)
                item['img'] = 'display:block;width:%dpx;height:%dpx;border-radius:%s;' % (item['w'] - 4, item['h'] - 4, radius)
                item['size_px'] = (max(item['w'] - 4, 1), max(item['h'] - 4, 1))
            else:
                css += 'background:#fff;'
            item['data'] = json.dumps({k: item[k] for k in ('x', 'y', 'w', 'h', 'size', 'color', 'hidden', 'kind', 'value')
                                       if k != 'value' or item['key'].startswith(('c_', 'b_c_'))})
            item['style'] = css
            result.append(item)
        return result

    def _render_card(self, employee, side, studio=False):
        self.ensure_one()
        # the web client reads with bin_size, which would replace pictures by their size
        self = self.with_context(bin_size=False)
        employee = employee.with_context(bin_size=False)
        layout = self._layout()
        items = False
        custom = any(key.startswith('b_') == (side == 'back') for key in self.studio_layout or {})
        if studio or custom:
            items = (self._studio_items(employee.sudo(), layout, studio) if side == 'front'
                     else self._studio_back_items(employee.sudo(), studio))
        return self.env['ir.qweb']._render('my_employee_job_card.card_%s' % side, {
            'items': items,
            'studio': studio,
            'design': self,
            'emp': employee.sudo(),
            'layout': layout,
            'image_data_uri': self._print_image_uri,
            'code_uri': self._code_uri(employee.sudo(), sample=studio or self.env.context.get('id_card_sample')),
        })

    @api.model
    def _print_image_uri(self, value):
        """Data URI of an image in a format wkhtmltopdf can draw (it cannot draw WebP)."""
        uri = image_data_uri(value)
        try:
            image = Image.open(io.BytesIO(base64.b64decode(uri.split(',', 1)[1])))
            output = io.BytesIO()
            image.convert('RGBA').save(output, 'PNG')
        except (OSError, ValueError, IndexError):
            return uri  # SVG, which prints as it is
        return 'data:image/png;base64,' + base64.b64encode(output.getvalue()).decode()

    def _code_uri(self, employee, sample=False):
        # previews show a sample code for employees whose card is not issued yet
        value = employee.barcode or (sample and '041000000000')
        if self.code_type == 'none' or not value:
            return False
        width, height = (240, 240) if self.code_type == 'QR' else (600, 90)
        png = self.env['ir.actions.report'].barcode(self.code_type, value, width=width, height=height)
        return image_data_uri(base64.b64encode(png))

    def _layout(self):
        """CSS of every block for this orientation and style.

        Everything is positioned absolutely: wkhtmltopdf has no flexbox support.
        """
        self.ensure_one()
        land = self.orientation == 'landscape'
        style, primary, accent = self.style, self.primary_color, self.accent_color
        width, height = (LONG, SHORT) if land else (SHORT, LONG)
        has_bar = self.code_type == 'Code128'
        has_qr = self.code_type == 'QR'
        ink = head_color = self.text_color
        sub_color, decor = primary, []

        third = self.third_color
        tones = (primary, accent, third)
        gradient = ('background:%s;background:-webkit-gradient(linear,left top,right top,from(%s),'
                    'color-stop(0.5,%s),to(%s));' % (primary, primary, third, accent))

        def fill(x, y, w, h, color, extra=''):
            decor.append(box(x, y, w, h, 'background:%s;%s' % (color, extra)))

        def blend(x, y, w, h):
            decor.append(box(x, y, w, h, gradient))

        def stripes(y, h):
            part = width // 3
            for index, color in enumerate(tones):
                fill(index * part, y, width - 2 * part if index == 2 else part, h, color)

        def dot(x, y, size, color):
            fill(x, y, size, size, color, 'border-radius:50%;')

        if land:
            head, photo = (12, 7, 300, 32), (10, 55, 74, 100)
            info = [92, 53, 224, 140]
            qr, bar = (263, 137, 48, 48), (96, 164, 214, 26)
        else:
            head, photo = (8, 7, 188, 32), (59, 52, 82, 96)
            info = [10, 154, 184, 100]
            qr, bar = (73, 258, 52, 52), (14, 278, 172, 28)

        row_h = 10 if has_bar else 12
        if land:
            photo = ((10, 52, 74, 92) if style == 'band' else (10, 52, 80, 104)) if has_bar else (12, 56, 86, 110)
            x = photo[0] + photo[2] + 10
            info = [x, 53, 316 - x, 140]

        if style == 'classic':
            fill(0, 0, width, 46, primary)
            fill(0, height - 6, width, 6, accent)
            head_color = '#ffffff'
        elif style == 'sidebar':
            if land:
                fill(0, 0, 92, height, primary)
                fill(92, 0, 4, height, accent)
                photo, head = (9, 50, 70, 98), (104, 7, 212, 32)
                info, bar = [104, 51, 214, 140], (104, 164, 208, 26)
            else:
                fill(0, 0, 14, height, primary)
                fill(14, 0, 4, height, accent)
                head, photo = (24, 7, 174, 32), (70, 52, 82, 96)
                info, bar = [24, 154, 174, 100], (28, 278, 164, 28)
                qr = (84, 258, 52, 52)
        elif style == 'band':
            fill(0, height - 14, width, 14, primary)
            fill(0, height - 18, width, 4, accent)
            fill(12, 43, width - 24, 1, accent)
            if land:
                qr, bar = (263, 123, 48, 48), (96, 150, 214, 26)
            else:
                qr, bar = (74, 248, 50, 50), (14, 268, 172, 28)
        elif style == 'split':
            if land:
                panel = 160 if has_bar else height
                fill(232, 0, 92, panel, primary)
                fill(228, 0, 4, panel, accent)
                head = (12, 7, 210, 32)
                photo = (8, 56, 68, 92)
                info = [82, 53, 144, 140]
                qr = (248, 72, 60, 60)
            else:
                fill(0, 0, width, 102, primary)
                fill(0, 102, width, 4, accent)
                head_color = '#ffffff'
        elif style == 'minimal':
            fill(0, 0, width, 7, primary)
            fill(12 if land else 20, 43, width - (24 if land else 40), 1, accent)
        elif style == 'bold':
            fill(0, 0, width, height, primary)
            fill(0, 44, width, 3, accent)
            ink = head_color = sub_color = '#ffffff'

        elif style == 'stripes':
            fill(0, 0, width, 43, primary)
            stripes(43, 4)
            stripes(height - 8, 8)
            head_color = '#ffffff'
        elif style == 'gradient':
            blend(0, 0, width, 46)
            blend(0, height - 7, width, 7)
            head_color = '#ffffff'
        elif style == 'bubbles':
            dot(width - 26, -30, 58, primary)
            dot(width - 40 if land else width - 20, 24 if land else 48, 16 if land else 12, third)
            dot(-26, height - 24, 50, accent)
            dot(26, height - 12, 26, third)
            fill(12 if land else 20, 43, width - (48 if land else 40), 2, accent)
        elif style == 'diagonal':
            fill(0, 0, width, 46, primary)
            skew = '-webkit-transform:skewX(-28deg);transform:skewX(-28deg);'
            if land:
                head = (12, 7, 232, 32)
                fill(262, 0, 22, 46, accent, skew)
                fill(292, 0, 50, 46, third, skew)
                fill(0, height - 6, width, 6, accent)
            else:
                fill(0, 46, width, 4, accent)
                fill(-20, height - 10, 110, 10, accent, skew)
                fill(96, height - 10, 130, 10, third, skew)
            head_color = '#ffffff'
        elif style == 'ribbon':
            part = height // 3
            for index, color in enumerate(tones):
                fill(0, index * part, 7, height - 2 * part if index == 2 else part, color)
            blend(16, 42, width - 28, 3)
        elif style == 'neon':
            blend(0, 0, width, 5)
            blend(0, height - 5, width, 5)
            fill(12, 43, width - 24, 1, third)
            sub_color = accent

        turn = '-webkit-transform:rotate(45deg);transform:rotate(45deg);'
        if style == 'arc':
            fill(-40, 8, width + 80, 42, accent, 'border-radius:50%;')
            fill(-40, 4, width + 80, 42, primary, 'border-radius:50%;')
            fill(0, 0, width, 34, primary)
            fill(0, height - 6, width, 6, third)
            head_color = '#ffffff'
        elif style == 'blocks':
            if land:
                head = (12, 7, 236, 32)
                for x, y, color in ((258, 0, primary), (280, 0, accent), (302, 0, third), (302, 22, primary)):
                    fill(x, y, 22, 22, color)
            else:
                fill(0, 0, width, 6, primary)
            for index in range(width // 17 + 1):
                fill(index * 17, height - 8, 17, 8, tones[index % 3])
        elif style == 'frame':
            stripes(0, 5)
            stripes(height - 5, 5)
            fill(0, 5, 5, height - 10, primary)
            fill(width - 5, 5, 5, height - 10, third)
            fill(12, 43, width - 24, 1, accent)
        elif style == 'corner':
            size = 52 if land else 32
            if land:
                head = (12, 7, 254, 32)
            fill(width - size // 2, -size // 2, size, size, primary, turn)
            fill(width - size // 2 - 24, -8, 16, 16, accent, turn)
            fill(-size // 2, height - size // 2, size, size, third, turn)
            fill(22, height - 8, 16, 16, accent, turn)
        elif style == 'pill':
            fill(8, 6, width - 16, 34, primary, 'border-radius:17px;')
            fill(width // 2 - 40, height - 6, 80, 12, accent, 'border-radius:6px;')
            head_color = '#ffffff'
            if land:
                head = (20, 7, 284, 32)
        elif style == 'rings':
            size = 120 if land else 40
            if land:
                head = (12, 7, 244, 32)
            for ratio, color in ((1.0, third), (0.72, accent), (0.46, primary)):
                part = int(size * ratio)
                dot(width - part // 2, -part // 2, part, color)

        if has_bar:
            info[3] = bar[1] - 3
        else:
            info[3] = height - 8 if land else qr[1] - 3
        info[3] -= info[1]
        # Width of the detail rows: they must stop before a QR code beside them
        rows_w = info[2]
        if has_qr and land and style != 'split':
            rows_w = qr[0] - info[0] - 6

        indent = 0 if land else 24

        radius = {'square': '0', 'rounded': '9px', 'circle': '50%'}[self.photo_shape]
        if self.photo_shape == 'circle':
            size = min(photo[2], photo[3])
            photo = (photo[0] + (photo[2] - size) // 2, photo[1] + (photo[3] - size) // 2, size, size)
        align = 'left' if land else 'center'
        code = bar if has_bar else qr
        one_line = 'white-space:nowrap;overflow:hidden;text-overflow:ellipsis;'
        return {
            'card': 'position:relative;width:%dpx;height:%dpx;overflow:hidden;background:%s;font-family:%s;'
                    'text-align:left;border:1px solid #c9ced6;border-radius:9px;box-sizing:content-box;'
                    % (width, height, self.background_color, self.font_family),
            'full': box(0, 0, width, height),
            'decor': decor,
            'head': box(*head, 'color:%s;text-align:%s;line-height:32px;%s' % (head_color, align, one_line)),
            'photo': box(*photo, 'box-sizing:border-box;border-radius:%s;border:2px solid %s;background:#fff;' % (radius, accent)),
            'photo_size': (photo[2] - 4, photo[3] - 4),  # inside the 2px frame
            'photo_radius': radius,
            'info': box(*info, 'color:%s;text-align:%s;' % (ink, align)),
            'name': 'font-weight:bold;line-height:18px;' + one_line,
            'job': 'font-size:10px;font-weight:bold;line-height:13px;margin-bottom:2px;color:%s;%s' % (sub_color, one_line),
            # plain blocks, not a <table>: report stylesheets draw borders on tables
            'rows': 'width:%dpx;margin:2px 0 0 %dpx;color:%s;font-size:9px;text-align:left;'
                    % (rows_w - indent, indent, ink),
            'row': 'line-height:%dpx;height:%dpx;%s' % (row_h, row_h, one_line),
            'label': 'display:inline-block;vertical-align:top;width:40px;font-weight:normal;overflow:hidden;',
            'value': 'font-weight:bold;',
            'code': box(code[0] - 3, code[1] - 3, code[2] + 6, code[3] + 6,
                        'background:#fff;border-radius:3px;'),
            'code_img': 'display:block;margin:3px;width:%dpx;height:%dpx;' % (code[2], code[3]),
        }

    def _extra_rows(self, employee):
        """(label, value) of the extra fields chosen on this design."""
        self.ensure_one()
        rows = []
        for line in self.sudo().extra_field_ids:
            field = employee._fields.get(line.field_name)
            if not field:
                continue
            value = employee[line.field_name]
            if field.type == 'many2one':
                value = value.display_name
            elif field.type == 'selection':
                value = dict(field._description_selection(self.env)).get(value)
            elif field.type == 'date':
                value = value and value.strftime('%d-%m-%Y')
            if value:
                rows.append((line.label or field.get_description(self.env)['string'], str(value)))
        return rows

    def _photo_uri(self, uri, layout):
        """Crop the photo from its centre to the shape of the frame.

        A real <img> of this is used: wkhtmltopdf left CSS background photos blank,
        and it does not clip an oversized image to a round frame.
        """
        width, height = layout['photo_size']
        try:
            image = Image.open(io.BytesIO(base64.b64decode(uri.split(',', 1)[1])))
            image = ImageOps.fit(image.convert('RGBA'), (width * 4, height * 4))
        except (OSError, ValueError, IndexError):
            return uri  # SVG initials avatar
        output = io.BytesIO()
        image.save(output, 'PNG')
        return 'data:image/png;base64,' + base64.b64encode(output.getvalue()).decode()

    def _name_size(self, name):
        """Shrink long names so that they stay readable instead of being cut."""
        length = len(name or '')
        width_factor = 1 if self.orientation == 'landscape' and self.style != 'split' else 0.85
        if length <= 20 * width_factor:
            return 15
        return 13 if length <= 26 * width_factor else 11


class IdCardTemplateField(models.Model):
    _name = 'id.card.template.field'
    _description = 'ID Card Extra Field'
    _order = 'sequence, id'

    template_id = fields.Many2one('id.card.template', required=True, ondelete='cascade', index=True)
    sequence = fields.Integer(default=10)
    field_name = fields.Selection(selection='_selection_field_name', string='Employee Field', required=True)
    label = fields.Char(help="Short label printed on the card. Empty: the field's name.")

    @api.model
    def _selection_field_name(self):
        described = self.env['hr.employee'].fields_get(attributes=['string', 'type'])
        return sorted(
            ((name, '%s (%s)' % (info['string'], name)) for name, info in described.items()
             if info['type'] in ('char', 'selection', 'date', 'many2one', 'integer')),
            key=lambda item: item[1])
