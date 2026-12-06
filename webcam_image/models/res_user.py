# -*- coding: utf-8 -*-

from odoo import api, fields, models


class ResUsers(models.Model):
    _name = 'res.users'
    _inherit = ['res.users', 'image.mixin']

    def action_webcam(self):
        self.ensure_one()
        return self.env.ref('base.action_res_users').id

    def website_url(self):
        self.ensure_one()
        return {
            'type': 'ir.actions.act_url',
            'url': '/webcam/' + self._name + '/' + str(self.id),
            'target': 'self',
        }
