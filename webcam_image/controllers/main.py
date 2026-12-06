# -*- coding: utf-8 -*-

from odoo import http
from odoo.http import request
import base64


class WebcamImage(http.Controller):

    @http.route(
        ['/webcam/<string:model>/<int:record_id>',
         '/webcam/<string:model>/<int:record_id>/<string:image_field>'],
        type='http', auth="user", website=True, sitemap=False)
    def webcam(self, model, record_id, image_field='', **kw):
        record = request.env[model].sudo().browse(record_id)

        values = {
            'record': record.id,
            'model': model,
            'record_name': record.display_name,
            'image_field': image_field or 'image_1920',
        }

        return request.render("webcam_image.open_webcam", values)

    @http.route(
        ['/webcam/<string:model>/<int:record_id>/updateimage'],
        type="http", auth="user", methods=['POST'],
        website=True, sitemap=False)
    def webcam_image_update(self, model, record_id, **kwargs):
        record = request.env[model].sudo().browse(record_id)

        image_field = kwargs.get('image_field') or 'image_1920'
        image_data = kwargs.get('image_data')

        if image_data:
            # Strip the data URL prefix if present (e.g. "data:image/png;base64,")
            if ',' in image_data:
                image_data = image_data.split(',', 1)[1]

            # Validate it's proper base64
            try:
                base64.b64decode(image_data)
            except Exception:
                return request.render('http_routing.403', {}, status=400)

            record.write({image_field: image_data})

        redirect_url = f'/web#model={record._name}&id={record.id}&view_type=form'
        return request.redirect(redirect_url)

