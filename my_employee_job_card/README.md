# Employee ID Card Studio (Odoo 19)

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

## Scanning
- **USB barcode / QR scanner, USB NFC reader (keyboard type):** open the kiosk and scan. No setup.
- **Readers that do not type like a keyboard** (for example PC/SC readers such as ACR122U) do not work in a browser.
- **Phone NFC:** Chrome on Android, over HTTPS only. iPhone and desktop browsers do not support it.
- **Register an NFC card:** open the employee's ID Card tab, click NFC Card UID and tap the card on the USB reader.
  Without a USB reader, tap it on the kiosk and copy the code shown (also saved in the Scan Log).
- Register and scan with the same type of reader: some readers give the number in another format.
- **Barcode on the card:** open the design and set Code to Barcode (Code 128) or QR Code.

## Notes
- The code on the card is the employee's Badge ID, so Odoo's own attendance kiosk reads it too.
- The camera needs HTTPS (or localhost).
- Anyone with the kiosk link can use it. Regenerate the attendance kiosk URL if it leaks.
- Code copies and static QR codes can be shared; supervise the entrance if that matters.
