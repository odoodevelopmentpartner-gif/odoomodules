from odoo import models


class WebcamImageMixin(models.AbstractModel):
    _name = 'webcam.image.mixin'
    _description = 'Webcam Image Mixin'

    def action_open_webcam(self):
        self.ensure_one()
        return {
            'type': 'ir.actions.act_url',
            'url': f'/webcam/{self._name}/{self.id}',
            'target': 'self',
        }
