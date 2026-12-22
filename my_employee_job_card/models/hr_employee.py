import re

from dateutil.relativedelta import relativedelta

from odoo import api, fields, models

HR = 'hr.group_hr_user'


class HrEmployee(models.Model):
    _inherit = 'hr.employee'

    id_card_number = fields.Char('ID Card Number', copy=False, groups=HR, tracking=True)
    id_card_nfc_uid = fields.Char('NFC Card UID', copy=False, groups=HR, tracking=True,
                                  help="Click here and tap the card on a USB NFC reader.")
    id_card_template_id = fields.Many2one('id.card.template', 'ID Card Design', groups=HR)
    id_card_blood_group = fields.Selection(
        [(g, g) for g in ('A+', 'A-', 'B+', 'B-', 'AB+', 'AB-', 'O+', 'O-')], 'Blood Group', groups=HR)
    id_card_issue_date = fields.Date('Card Issue Date', copy=False, groups=HR)
    id_card_expiry_date = fields.Date('Card Valid Until', copy=False, groups=HR, tracking=True)
    id_card_state = fields.Selection(
        [('none', 'Not Issued'), ('valid', 'Valid'), ('expiring', 'Expiring Soon'), ('expired', 'Expired')],
        'Card Status', compute='_compute_id_card_state', groups=HR)

    _id_card_nfc_uid_unique = models.Constraint(
        'unique(id_card_nfc_uid)', 'This NFC card is already assigned to another employee.')

    @api.model
    def _normalize_nfc_uid(self, value):
        """Readers write the same UID as 04:a3:1f, 04-A3-1F or 04A31F."""
        return re.sub(r'[\s:\-]', '', value or '').upper() or False

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if 'id_card_nfc_uid' in vals:
                vals['id_card_nfc_uid'] = self._normalize_nfc_uid(vals['id_card_nfc_uid'])
        return super().create(vals_list)

    def write(self, vals):
        if 'id_card_nfc_uid' in vals:
            vals = dict(vals, id_card_nfc_uid=self._normalize_nfc_uid(vals['id_card_nfc_uid']))
        return super().write(vals)

    @api.depends('id_card_issue_date', 'id_card_expiry_date')
    def _compute_id_card_state(self):
        today = fields.Date.context_today(self)
        for emp in self:
            expiry = emp.id_card_expiry_date
            if not emp.id_card_issue_date:
                emp.id_card_state = 'none'
            elif expiry and expiry < today:
                emp.id_card_state = 'expired'
            elif expiry and expiry <= today + relativedelta(days=30):
                emp.id_card_state = 'expiring'
            else:
                emp.id_card_state = 'valid'

    def _id_card_design(self):
        self.ensure_one()
        emp = self.sudo()
        company = emp.company_id
        if company.id_card_force_design and company.id_card_template_id:
            return company.id_card_template_id
        design = emp.id_card_template_id or company.id_card_template_id
        return design or self.env['id.card.template'].sudo().search(
            [('company_id', 'in', [False, emp.company_id.id])], limit=1)

    def action_issue_id_card(self):
        """Give a number, a scan code and validity dates to employees who lack them."""
        today = fields.Date.context_today(self)
        for emp in self:
            vals = {}
            if not emp.id_card_number:
                vals['id_card_number'] = 'ID-%06d' % emp.id
            if not emp.id_card_issue_date or emp.id_card_state == 'expired':
                years = emp.company_id.id_card_validity_years
                vals['id_card_issue_date'] = today
                vals['id_card_expiry_date'] = today + relativedelta(years=years) if years else False
            if vals:
                emp.write(vals)
            if not emp.barcode:
                emp.generate_random_barcode()
        return True

    def action_open_id_card_wizard(self):
        action = self.env['ir.actions.act_window']._for_xml_id('my_employee_job_card.action_id_card_print')
        action['context'] = {'default_employee_ids': self.ids}
        return action
