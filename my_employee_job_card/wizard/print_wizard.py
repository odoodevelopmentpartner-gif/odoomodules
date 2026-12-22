from datetime import datetime, time, timedelta

import pytz

from odoo import fields, models
from odoo.exceptions import UserError


class IdCardPrint(models.TransientModel):
    _name = 'id.card.print'
    _description = 'Print ID Cards'

    report_type = fields.Selection(
        [('cards', 'ID Cards'), ('register', 'Card Register'), ('scans', 'Scan Report')],
        required=True, default='cards')
    employee_ids = fields.Many2many('hr.employee', string='Employees')
    department_ids = fields.Many2many('hr.department', string='Departments')
    template_id = fields.Many2one('id.card.template', 'Design', help="Empty: each employee's own design.")
    layout = fields.Selection(
        [('sheet', 'Many cards on A4'), ('single', 'One card per page (card printer)')],
        required=True, default='sheet')
    back = fields.Boolean('Print Back Side', default=True)
    date_from = fields.Date(default=fields.Date.context_today)
    date_to = fields.Date(default=fields.Date.context_today)

    def _employees(self):
        domain = [('company_id', 'in', self.env.companies.ids)]
        if self.employee_ids:
            domain.append(('id', 'in', self.employee_ids.ids))
        if self.department_ids:
            domain.append(('department_id', 'child_of', self.department_ids.ids))
        employees = self.env['hr.employee'].search(domain, order='name')
        if not employees:
            raise UserError(self.env._("No employee matches this selection."))
        return employees

    def action_print(self):
        self.ensure_one()
        if self.report_type == 'scans':
            return self._print_scans()
        employees = self._employees()
        if self.report_type == 'register':
            return self.env.ref('my_employee_job_card.action_report_register').report_action(
                employees, data={'employee_ids': employees.ids}, config=False)
        employees.action_issue_id_card()
        designs = self.template_id or self.env['id.card.template'].union(*[e._id_card_design() for e in employees])
        if not designs:
            raise UserError(self.env._("Create an ID card design first."))
        xmlid = 'action_report_sheet'
        if self.layout == 'single':
            orientations = set(designs.mapped('orientation'))
            if len(orientations) > 1:
                raise UserError(self.env._("One card per page needs all cards in the same orientation."))
            xmlid = 'action_report_land' if 'landscape' in orientations else 'action_report_port'
        return self.env.ref('my_employee_job_card.' + xmlid).report_action(employees, data={
            'employee_ids': employees.ids, 'template_id': self.template_id.id,
            'back': self.back, 'single': self.layout == 'single',
        }, config=False)

    def _print_scans(self):
        if not self.date_from or not self.date_to or self.date_from > self.date_to:
            raise UserError(self.env._("Choose a valid date range."))
        tz = pytz.timezone(self.env.user.tz or 'UTC')

        def utc(day):
            return tz.localize(datetime.combine(day, time.min)).astimezone(pytz.utc).replace(tzinfo=None)

        domain = [('company_id', 'in', self.env.companies.ids),
                  ('scan_time', '>=', utc(self.date_from)),
                  ('scan_time', '<', utc(self.date_to + timedelta(days=1)))]
        if self.employee_ids:
            domain.append(('employee_id', 'in', self.employee_ids.ids))
        if self.department_ids:
            domain.append(('department_id', 'child_of', self.department_ids.ids))
        scans = self.env['id.card.scan'].search(domain)
        if not scans:
            raise UserError(self.env._("No scans in this period."))
        return self.env.ref('my_employee_job_card.action_report_scans').report_action(scans, data={
            'scan_ids': scans.ids, 'date_from': str(self.date_from), 'date_to': str(self.date_to),
        }, config=False)
