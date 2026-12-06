{
    'name': 'Webcam Image',
    'version': '20.0.1.0.0',
    'summary': 'Capture profile photos with your webcam for Contacts, Users and Employees',
    'description': """
Webcam Image for Contacts, Users & Employees
============================================
Capture profile images instantly using your device camera directly inside Odoo.
Photos are saved to:

* Contacts (res.partner)
* Users (res.users)
* Employees (hr.employee)

Note: browsers only allow camera access on HTTPS (or localhost).
    """,
    'category': 'Tools',
    'author': 'Mayank',
    'support': 'odoodevelopmentpartner@gmail.com',
    'license': 'OPL-1',
    'price': 3.5,
    'currency': 'USD',
    'depends': ['base', 'web', 'hr'],
    'data': [
        'views/res_partner_views.xml',
        'views/res_users_views.xml',
        'views/hr_employee_views.xml',
        'views/webcam_templates.xml',
    ],
    'images': ['static/description/banner.png'],
    'installable': True,
    'application': False,
}
