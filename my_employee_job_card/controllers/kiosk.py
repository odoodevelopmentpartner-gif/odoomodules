from datetime import timedelta

from odoo import fields, http
from odoo.exceptions import UserError, ValidationError
from odoo.http import request
from odoo.tools import format_datetime


class IdCardKiosk(http.Controller):

    def _company(self, token):
        if not token:
            return request.env['res.company']
        return request.env['res.company'].sudo().search([('attendance_kiosk_key', '=', token)], limit=1)

    @http.route('/id_card/kiosk/<string:token>', type='http', auth='public', methods=['GET'])
    def kiosk(self, token):
        company = self._company(token)
        if not company:
            return request.not_found()
        return request.render('my_employee_job_card.kiosk_page', {'company': company, 'token': token})

    @http.route('/id_card/kiosk/scan', type='jsonrpc', auth='public')
    def scan(self, token, code):
        company = self._company(token)
        code = (code or '').strip()[:64]
        if not company or not code:
            return {'result': 'error', 'message': 'Invalid kiosk link or empty code.'}
        env = request.env(context=dict(request.env.context, tz=company.partner_id.tz or 'UTC',
                                       allowed_company_ids=company.ids))
        employee = env['hr.employee'].sudo().search(
            [('barcode', '=', code), ('company_id', '=', company.id)], limit=1)
        uid = env['hr.employee']._normalize_nfc_uid(code)
        if not employee and uid:
            employee = env['hr.employee'].sudo().search(
                [('id_card_nfc_uid', '=', uid), ('company_id', '=', company.id)], limit=1)
        Scan = env['id.card.scan'].sudo()
        now = fields.Datetime.now()
        vals = {'company_id': company.id, 'code': code, 'employee_id': employee.id}
        if not employee:
            Scan.create(dict(vals, result='unknown'))
            # the code is shown so that HR can register a new NFC card from this screen
            return {'result': 'unknown',
                    'message': 'This card is not registered. Please contact HR. Code: %s' % (uid or code)}

        attendance = False
        if company.id_card_block_expired and employee.id_card_state == 'expired':
            result, message = 'expired', 'This card has expired. Please contact HR for a new one.'
        elif Scan.search_count([
                ('employee_id', '=', employee.id), ('result', 'in', ('in', 'out')),
                ('scan_time', '>', now - timedelta(seconds=company.id_card_scan_delay))]):
            result, message = 'repeat', 'Already recorded a moment ago.'
        else:
            try:
                was_in = employee.attendance_state == 'checked_in'
                employee._attendance_action_change({'mode': 'kiosk'})
                attendance = employee.last_attendance_id
                is_in = employee.attendance_state == 'checked_in'
                if was_in and is_in:
                    result, message = 'repeat', 'You are already checked in.'
                    attendance = False
                else:
                    result = 'in' if is_in else 'out'
                    message = 'Checked in. Have a good day.' if is_in else 'Checked out. See you soon.'
            except (UserError, ValidationError) as error:
                result, message = 'error', str(error)
        Scan.create(dict(vals, result=result, attendance_id=attendance and attendance.id))

        design = employee._id_card_design()
        return {
            'result': result,
            'message': message,
            'name': employee.name,
            'job': employee.job_title or '',
            'department': employee.department_id.name or '',
            'number': employee.id_card_number or '',
            'time': format_datetime(env, now, dt_format='dd MMM yyyy, hh:mm a'),
            'hours_today': round(employee.hours_today or 0.0, 2),
            'card': str(design._render_card(employee, 'front')) if design else '',
        }
