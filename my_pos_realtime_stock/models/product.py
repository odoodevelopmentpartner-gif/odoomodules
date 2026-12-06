from odoo import api, fields, models

RT_PRODUCT_FIELDS = ['is_storable', 'pos_allow_out_of_stock', 'pos_low_stock_threshold']


class ProductTemplate(models.Model):
    _inherit = 'product.template'

    pos_allow_out_of_stock = fields.Boolean(
        string='Allow Sale When Out of Stock (POS)',
        help='This product can always be added in POS even if stock is zero.')
    pos_low_stock_threshold = fields.Float(
        string='POS Low Stock Threshold',
        help='Overrides the POS configuration threshold. 0 = use the POS default.')

    @api.model
    def _load_pos_data_fields(self, *args, **kwargs):
        fields_list = super()._load_pos_data_fields(*args, **kwargs)
        if fields_list:
            for name in RT_PRODUCT_FIELDS:
                if name in self._fields and name not in fields_list:
                    fields_list.append(name)
        return fields_list


class ProductProduct(models.Model):
    _inherit = 'product.product'

    @api.model
    def _load_pos_data_fields(self, *args, **kwargs):
        fields_list = super()._load_pos_data_fields(*args, **kwargs)
        if fields_list:
            for name in RT_PRODUCT_FIELDS:
                if name in self._fields and name not in fields_list:
                    fields_list.append(name)
        return fields_list

    @api.model
    def _rt_stock_scopes(self, config):
        """Return (context for the total, [(label, context)] for the breakdown)."""
        mode = config.pos_stock_location_mode
        picking_type = config.picking_type_id
        all_wh = self.env['stock.warehouse'].sudo().search(
            [('company_id', '=', config.company_id.id)])
        if mode == 'picking_type':
            location = picking_type.default_location_src_id
            if location:
                return {'location': location.id}, [(location.display_name, {'location': location.id})]
            if picking_type.warehouse_id:
                wh = picking_type.warehouse_id
                return {'warehouse_id': wh.id}, [(wh.name, {'warehouse_id': wh.id})]
            mode = 'company'
        if mode == 'warehouses':
            warehouses = config.pos_stock_warehouse_ids or all_wh
            return ({'warehouse_id': warehouses.ids},
                    [(w.name, {'warehouse_id': w.id}) for w in warehouses])
        if mode == 'locations' and config.pos_stock_location_ids:
            locations = config.pos_stock_location_ids
            return ({'location': locations.ids},
                    [(loc.display_name, {'location': loc.id}) for loc in locations])
        # all warehouses and all locations of the company
        return {}, [(w.name, {'warehouse_id': w.id}) for w in all_wh]

    @api.model
    def get_pos_realtime_stock(self, config_id, product_ids=None):
        """Return {'qty': {product_id: qty}, 'breakdown': {product_id: [[label, qty]]}}."""
        config = self.env['pos.config'].sudo().browse(config_id).exists()
        if not config:
            return {'qty': {}, 'breakdown': {}}
        base = self.sudo().with_company(config.company_id)
        ctx, groups = self._rt_stock_scopes(config)

        domain = [('available_in_pos', '=', True), ('is_storable', '=', True)]
        if product_ids:
            domain.append(('id', 'in', product_ids))
        products = base.search(domain)

        metric = config.pos_stock_metric
        result = {}
        for product in products.with_context(**ctx):
            result[product.id] = product[metric]

        breakdown = {}
        if config.pos_show_stock_breakdown and len(groups) > 0:
            for label, gctx in groups:
                for product in products.with_context(**gctx):
                    breakdown.setdefault(product.id, []).append([label, product[metric]])

        # Stock moves of orders in open sessions are created at closing:
        # subtract them from the total to keep it real-time.
        session_fields = self.env['pos.session']._fields
        if config.pos_count_unclosed_orders and 'update_stock_at_closing' in session_fields and products:
            lines = self.env['pos.order.line'].sudo()._read_group(
                [
                    ('product_id', 'in', products.ids),
                    ('order_id.state', 'in', ('paid', 'invoiced')),
                    ('order_id.session_id.state', 'in', ('opened', 'closing_control')),
                    ('order_id.session_id.update_stock_at_closing', '=', True),
                ],
                ['product_id'], ['qty:sum'])
            for product, qty in lines:
                if product.id in result:
                    result[product.id] -= qty
        return {'qty': result, 'breakdown': breakdown}
