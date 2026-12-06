import base64
import binascii

from werkzeug.exceptions import BadRequest, NotFound

from odoo import http
from odoo.http import request

try:  # Odoo 20 binary fields are assigned through BinaryBytes
    from odoo.tools import BinaryBytes
except ImportError:  # pragma: no cover - older versions
    BinaryBytes = None

# model -> image field that may be written. Nothing else is reachable.
WEBCAM_MODELS = {
    'res.partner': 'image_1920',
    'res.users': 'image_1920',
    'hr.employee': 'image_1920',
}
MAX_IMAGE_SIZE = 10 * 1024 * 1024  # 10 MB
IMAGE_MAGIC = (b'\xff\xd8\xff', b'\x89PNG\r\n\x1a\n')  # JPEG, PNG


class WebcamImage(http.Controller):

    def _get_record(self, model, record_id):
        if model not in WEBCAM_MODELS:
            raise NotFound()
        # No sudo: the current user's own access rights and record rules apply.
        record = request.env[model].browse(record_id).exists()
        if not record:
            raise NotFound()
        record.check_access('write')
        return record

    @http.route('/webcam/<string:model>/<int:record_id>',
                type='http', auth='user', methods=['GET'], sitemap=False)
    def webcam(self, model, record_id, **kw):
        record = self._get_record(model, record_id)
        return request.render('webcam_image.open_webcam', {
            'model': model,
            'record_id': record.id,
            'record_name': record.display_name,
            'back_url': f'/odoo/{model}/{record.id}',
        })

    @http.route('/webcam/<string:model>/<int:record_id>/updateimage',
                type='http', auth='user', methods=['POST'], sitemap=False)
    def webcam_image_update(self, model, record_id, image_data=None, **kw):
        record = self._get_record(model, record_id)
        if image_data:
            # strip "data:image/jpeg;base64," prefix
            if image_data.startswith('data:'):
                image_data = image_data.partition(',')[2]
            try:
                raw = base64.b64decode(image_data, validate=True)
            except (binascii.Error, ValueError):
                raise BadRequest("Invalid image data.")
            if not raw or len(raw) > MAX_IMAGE_SIZE:
                raise BadRequest("Image is empty or too large.")
            if not raw.startswith(IMAGE_MAGIC):
                raise BadRequest("Only JPEG or PNG images are accepted.")
            value = BinaryBytes(raw) if BinaryBytes else base64.b64encode(raw)
            record.write({WEBCAM_MODELS[model]: value})
        return request.redirect(f'/odoo/{model}/{record.id}')
