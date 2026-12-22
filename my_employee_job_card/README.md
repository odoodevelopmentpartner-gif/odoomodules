# Employee ID Card Studio (Odoo 20)

## Install
1. Copy `my_employee_job_card` into your addons path.
2. Restart Odoo, update the apps list, install **Employee ID Card Studio**.
3. PDF printing needs wkhtmltopdf.

## Set up
- Employees > Configuration > Settings: default design, one design for all cards, validity, expired card blocking, repeat scan delay.
- Employees > Configuration > ID Card Designs: 24 ready designs (12 row, 12 column). Duplicate one to make your own.
- Set the company logo, and each employee's photo, job and department.

## Use (Employees > Reporting > ID CARD)
- Employees list or form > Print > Print Card: print cards for the selected employees.
- Print Cards and Reports: ID cards, card register, scan report.
- Employee Cards: issue / renew and print in bulk.
- Scan Log: every kiosk scan.
- Scanner Kiosk: check in / out with a USB scanner or camera.

## Notes
- The code on the card is the employee's Badge ID, so Odoo's own attendance kiosk reads it too.
- The camera needs HTTPS (or localhost).
- Anyone with the kiosk link can use it. Regenerate the attendance kiosk URL if it leaks.
- Code copies and static QR codes can be shared; supervise the entrance if that matters.
