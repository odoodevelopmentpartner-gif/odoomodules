from odoo import api, fields, models
from odoo.exceptions import ValidationError

RT_FIELDS = [
    'pos_show_stock', 'pos_block_out_of_stock', 'pos_hide_out_of_stock',
    'pos_stock_metric', 'pos_stock_location_mode', 'pos_low_stock_threshold',
    'pos_stock_refresh_interval', 'pos_deduct_cart_qty',
    'pos_recheck_on_validate', 'pos_count_unclosed_orders', 'pos_show_stock_breakdown',
]


class PosConfig(models.Model):
    _inherit = 'pos.config'

    pos_show_stock = fields.Boolean(
        string='Show Real-Time Stock on Product Card', default=True)
    pos_block_out_of_stock = fields.Boolean(
        string='Block Out-of-Stock Products', default=True,
        help='Out-of-stock products cannot be added to the order line.')
    pos_hide_out_of_stock = fields.Boolean(
        string='Hide Out-of-Stock Products',
        help='Remove products with no stock from the POS product grid.')
    pos_stock_metric = fields.Selection([
        ('qty_available', 'On Hand Quantity'),
        ('free_qty', 'Free Quantity (On Hand - Reserved)'),
        ('virtual_available', 'Forecasted Quantity'),
    ], string='Quantity Type', default='qty_available', required=True)
    pos_stock_location_mode = fields.Selection([
        ('picking_type', 'POS Operation Type Source Location'),
        ('warehouses', 'Selected Warehouses'),
        ('locations', 'Selected Locations'),
        ('company', 'All Warehouses & All Locations'),
    ], string='Stock Source', default='picking_type', required=True)
    pos_stock_warehouse_ids = fields.Many2many(
        'stock.warehouse', 'pos_config_rt_stock_warehouse_rel', 'config_id', 'warehouse_id',
        string='Stock Warehouses',
        help='Stock of these warehouses is summed. Leave empty to use all warehouses.')
    pos_stock_location_ids = fields.Many2many(
        'stock.location', 'pos_config_rt_stock_location_rel', 'config_id', 'location_id',
        string='Stock Locations', domain=[('usage', '=', 'internal')],
        help='Stock of these locations (and their child locations) is summed.')
    pos_show_stock_breakdown = fields.Boolean(
        string='Show Stock per Warehouse / Location', default=True,
        help='Hover the stock badge to see the quantity of every warehouse / location.')
    pos_low_stock_threshold = fields.Float(
        string='Low Stock Threshold', default=5.0,
        help='Products with stock at or below this value show a "Low" badge. '
             'Can be overridden on each product.')
    pos_stock_refresh_interval = fields.Integer(
        string='Auto Refresh Interval (sec)', default=30,
        help='0 disables auto refresh. Stock is also refreshed after every order sync.')
    pos_deduct_cart_qty = fields.Boolean(
        string='Deduct Quantity in Current Order', default=True,
        help='Badge shows remaining stock after the quantity already in the current order.')
    pos_recheck_on_validate = fields.Boolean(
        string='Re-check Stock on Order Validation', default=True,
        help='Refresh stock and stop validation if any line exceeds available stock.')
    pos_count_unclosed_orders = fields.Boolean(
        string='Deduct Paid Orders of Open Sessions', default=True,
        help='When stock is updated at session closing, paid orders of open sessions '
             'are subtracted so the stock is real-time.')

    @api.constrains('pos_stock_refresh_interval', 'pos_low_stock_threshold')
    def _check_rt_stock_values(self):
        for rec in self:
            if rec.pos_stock_refresh_interval < 0:
                raise ValidationError(self.env._("Refresh interval cannot be negative."))
            if rec.pos_low_stock_threshold < 0:
                raise ValidationError(self.env._("Low stock threshold cannot be negative."))

    @api.model
    def _load_pos_data_fields(self, *args, **kwargs):
        fields_list = super()._load_pos_data_fields(*args, **kwargs)
        # an empty list means "load all fields"
        if fields_list:
            for name in RT_FIELDS:
                if name not in fields_list:
                    fields_list.append(name)
        return fields_list
