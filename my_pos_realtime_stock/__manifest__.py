{
    'name': 'POS Real-Time Stock & Out-of-Stock Control',
    'version': '20.0.1.0.0',
    'category': 'Sales/Point of Sale',
    'summary': 'Show live stock on POS product cards and block out-of-stock products from the order line',
    'description': """
POS Real-Time Stock & Out-of-Stock Control
==========================================
* Live stock badge on every POS product card (In stock / Low stock / Out of stock)
* Block adding out-of-stock products (click, barcode scan, quantity change, validation)
* Choose quantity type: On Hand, Free (Available) or Forecasted
* Choose stock source: POS operation-type location, selected warehouses, selected locations or all warehouses & locations
* Per warehouse / location breakdown on badge hover

* Low stock threshold (global and per product), auto refresh interval
* Per-product "Allow selling when out of stock" override
* Optional: hide out-of-stock products from the POS grid
""",
    'author': 'Mayank',
    'support': 'odoodevelopmentpartner@gmail.com',
    'depends': ['point_of_sale', 'stock'],
    'data': [
        'views/product_views.xml',
        'views/res_config_settings_views.xml',
    ],
    'assets': {
        'point_of_sale._assets_pos': [
            'my_pos_realtime_stock/static/src/**/*',
        ],
    },
    'images': [
        'static/description/banner.gif',
    ],
    'installable': True,
    'application': False,
    'license': 'LGPL-3',
}
