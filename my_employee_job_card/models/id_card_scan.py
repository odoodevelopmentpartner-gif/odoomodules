from odoo import fields, models


class IdCardScan(models.Model):
    _name = 'id.card.scan'
    _description = 'ID Card Scan'
    _order = 'scan_time desc, id desc'
    _rec_name = 'employee_id'

    employee_id = fields.Many2one('hr.employee', index=True, ondelete='cascade', readonly=True)
    department_id = fields.Many2one(related='employee_id.department_id', store=True)
    company_id = fields.Many2one('res.company', required=True, readonly=True)
    scan_time = fields.Datetime(required=True, default=fields.Datetime.now, readonly=True, index=True)
    code = fields.Char('Scanned Code', readonly=True)
    result = fields.Selection(
        [('in', 'Checked In'), ('out', 'Checked Out'), ('repeat', 'Repeat Ignored'),
         ('expired', 'Card Expired'), ('unknown', 'Unknown Card'), ('error', 'Refused')],
        required=True, readonly=True)
    attendance_id = fields.Many2one('hr.attendance', readonly=True, ondelete='set null')
