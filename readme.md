# QR Attendance System

This is a free project.
A QR Code based Simple Attendance System for typical meeting Usage.
It is built to work offline; actually over wifi, but does not require internet.

Work still in progress...

## Running the QR page on a local Wi-Fi network

Run Django once on the PC hosting the app, bound to the network interfaces:

```powershell
.venv\Scripts\python.exe manage.py runserver 0.0.0.0:8000
```

Open the QR page on both display PCs using the server PC's Wi-Fi IPv4 address
(from `ipconfig`), for example `http://192.168.1.50:8000/qr_page/`. The QR
link is generated from the server's active LAN interface, preferring Wi-Fi.
If the wrong adapter is selected, set `ATTENDANCE_LAN_IP` to the server's
Wi-Fi IPv4 address before starting Django. Allow port 8000 through the Windows
firewall on the private network if the other PCs cannot connect.
Opening the current QR link claims it once and both display PCs automatically
switch to the next link. The person who opened it can finish the check-in form
in that same browser.

## Schema brainstorm
CORPER has:
- state code UNIQUE
- name
- batch
- year
- image

ATTENDANCE has:
- id UNIQUE
- date
- corper

## Diagrams

![alt text](<qr_attendance 01.svg>)