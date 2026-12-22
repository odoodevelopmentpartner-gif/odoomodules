from odoo import fields, models


class ResCompany(models.Model):
    _inherit = 'res.company'

    id_card_template_id = fields.Many2one('id.card.template', 'Default ID Card Design')
    id_card_force_design = fields.Boolean('One ID Card Design for All')
    id_card_validity_years = fields.Integer('ID Card Validity (Years)', default=2)
    id_card_block_expired = fields.Boolean('Block Expired ID Cards', default=True)
    id_card_scan_delay = fields.Integer('Repeat Scan Delay (Seconds)', default=60)


class ResConfigSettings(models.TransientModel):
    _inherit = 'res.config.settings'

    id_card_template_id = fields.Many2one(related='company_id.id_card_template_id', readonly=False)
    id_card_force_design = fields.Boolean(related='company_id.id_card_force_design', readonly=False)
    id_card_validity_years = fields.Integer(related='company_id.id_card_validity_years', readonly=False)
    id_card_block_expired = fields.Boolean(related='company_id.id_card_block_expired', readonly=False)
    id_card_scan_delay = fields.Integer(related='company_id.id_card_scan_delay', readonly=False)
