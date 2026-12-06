# -*- coding: utf-8 -*-

from odoo import api, fields, models


class ResPartner(models.Model):
    _name = 'res.partner'
    _inherit = ['res.partner', 'image.mixin']

    def action_webcam(self):
        self.ensure_one()
        return self.env.ref('base.action_partner_form').id

    def website_url(self):
        self.ensure_one()
        return {
            'type': 'ir.actions.act_url',
            'url': '/webcam/' + self._name + '/' + str(self.id),
            'target': 'self',
        }