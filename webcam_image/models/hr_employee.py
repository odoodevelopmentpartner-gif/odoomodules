# -*- coding: utf-8 -*-

from odoo import api, fields, models

class HrEmployeePrivate(models.Model):
    _name = "hr.employee"
    _inherit = ['hr.employee', 'image.mixin']

    def action_webcam(self):
        self.ensure_one()
        return self.env.ref('hr.open_view_employee_form').id

    def website_url(self):
        self.ensure_one()
        return {
            'type': 'ir.actions.act_url',
            'url': '/webcam/' + self._name + '/' + str(self.id),
            'target': 'self',
        }