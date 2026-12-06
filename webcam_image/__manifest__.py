# -*- coding: utf-8 -*-

{
    'name': 'Webcam Image',
    'version': '0.1',
    'summary': 'Webcame Image for Partner/User/Employees',
    'description': """
    
=========================================
Webcam Image for Contacts, Users & Employees
=========================================

Capture profile images instantly using your device camera directly inside Odoo.

This module allows you to take real-time webcam photos and automatically 
save them to:

• Contacts (res.partner)
• Users (res.users)
• Employees (hr.employee)

No need to upload images manually. Improve workflow speed and data accuracy 
with instant camera capture.

    """,
    'category': 'Image',
    'author': 'Mayank',
    'support': 'odoodevelopmentpartner@gmail.com',
    'license': 'OPL-1',
    'depends': ['base', 'contacts', 'hr', 'web'],
    'data': [
        'view/res_partner_view.xml',
        'view/res_user_view.xml',
        'view/hr_employee_view.xml',
        'view/webcame_image_template.xml',
    ],
    'images': [
        'static/description/banner.png',
    ],
    'installable': True,
    'application': True,
}
