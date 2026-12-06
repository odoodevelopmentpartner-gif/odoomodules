# -*- coding: utf-8 -*-

from odoo import api, fields, models


class ImageMixin(models.AbstractModel):
    _name = "image.mixin"
    _description = "image Mixin"

    def website_url(self):
        self.ensure_one()
        return {
            'type': 'ir.actions.act_url',
            'url': '/webcam/' + self._name + '/' + str(self.id),
            'target': 'self',
        }



