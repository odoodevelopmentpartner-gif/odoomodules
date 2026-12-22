from odoo import api, models


class ReportIdCard(models.AbstractModel):
    _name = 'report.my_employee_job_card.report_id_card'
    _description = 'ID Card PDF'

    @api.model
    def _get_report_values(self, docids, data=None):
        data = data or {}
        employees = self.env['hr.employee'].browse(docids or data.get('employee_ids'))
        employees.check_access('read')
        override = self.env['id.card.template'].browse(data.get('template_id'))
        cards = []
        for employee in employees:
            design = override or employee._id_card_design()
            cards.append(design._render_card(employee, 'front'))
            if data.get('back', True) and design.print_back:
                cards.append(design._render_card(employee, 'back'))
        return {'docs': employees, 'cards': cards, 'single': data.get('single', False)}


class ReportIdCardLandscape(models.AbstractModel):
    _name = 'report.my_employee_job_card.report_id_card_land'
    _inherit = 'report.my_employee_job_card.report_id_card'
    _description = 'ID Card PDF (Landscape)'


class ReportIdCardPortrait(models.AbstractModel):
    _name = 'report.my_employee_job_card.report_id_card_port'
    _inherit = 'report.my_employee_job_card.report_id_card'
    _description = 'ID Card PDF (Portrait)'


class ReportRegister(models.AbstractModel):
    _name = 'report.my_employee_job_card.report_register'
    _description = 'ID Card Register'

    @api.model
    def _get_report_values(self, docids, data=None):
        employees = self.env['hr.employee'].browse(docids or (data or {}).get('employee_ids'))
        employees.check_access('read')
        return {'doc_ids': employees.ids, 'docs': employees, 'employees': employees}


class ReportScans(models.AbstractModel):
    _name = 'report.my_employee_job_card.report_scans'
    _description = 'ID Card Scan Report'

    @api.model
    def _get_report_values(self, docids, data=None):
        data = data or {}
        scans = self.env['id.card.scan'].search([('id', 'in', docids or data.get('scan_ids', []))])
        return {'doc_ids': scans.ids, 'docs': scans, 'scans': scans,
                'date_from': data.get('date_from', ''), 'date_to': data.get('date_to', '')}
