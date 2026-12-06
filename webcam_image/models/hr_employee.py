from odoo import models


class HrEmployee(models.Model):
    _inherit = ['hr.employee', 'webcam.image.mixin']
