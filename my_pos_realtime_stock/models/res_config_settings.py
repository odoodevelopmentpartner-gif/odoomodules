from odoo import fields, models


class ResConfigSettings(models.TransientModel):
    _inherit = 'res.config.settings'

    pos_show_stock = fields.Boolean(related='pos_config_id.pos_show_stock', readonly=False)
    pos_block_out_of_stock = fields.Boolean(related='pos_config_id.pos_block_out_of_stock', readonly=False)
    pos_hide_out_of_stock = fields.Boolean(related='pos_config_id.pos_hide_out_of_stock', readonly=False)
    pos_stock_metric = fields.Selection(related='pos_config_id.pos_stock_metric', readonly=False)
    pos_stock_location_mode = fields.Selection(related='pos_config_id.pos_stock_location_mode', readonly=False)
    pos_stock_warehouse_ids = fields.Many2many(related='pos_config_id.pos_stock_warehouse_ids', readonly=False)
    pos_stock_location_ids = fields.Many2many(related='pos_config_id.pos_stock_location_ids', readonly=False)
    pos_show_stock_breakdown = fields.Boolean(related='pos_config_id.pos_show_stock_breakdown', readonly=False)
    pos_low_stock_threshold = fields.Float(related='pos_config_id.pos_low_stock_threshold', readonly=False)
    pos_stock_refresh_interval = fields.Integer(related='pos_config_id.pos_stock_refresh_interval', readonly=False)
    pos_deduct_cart_qty = fields.Boolean(related='pos_config_id.pos_deduct_cart_qty', readonly=False)
    pos_recheck_on_validate = fields.Boolean(related='pos_config_id.pos_recheck_on_validate', readonly=False)
    pos_count_unclosed_orders = fields.Boolean(related='pos_config_id.pos_count_unclosed_orders', readonly=False)
