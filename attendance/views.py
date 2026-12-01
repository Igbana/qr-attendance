import socket
from django.http import HttpRequest
from django.shortcuts import render, redirect
import psutil

from attendance.models import Attendance

# Create your views here.
def home(req: HttpRequest):
	return render(req, 'server/index.html')

def qr_page(req: HttpRequest):
	link = None
	for _, addrs in psutil.net_if_addrs().items():
		for addr in addrs:
			print(addr)
			if addr.netmask == '255.255.255.0':
				a = Attendance.objects.create()
				id = a.id
				link = f"http://{addr.address}:8000/corper/verify/{id}"
	return render(req, 'server/qr_page.html', context={"link": link})

def view_attendance(req: HttpRequest):
	return render(req, 'server/view_attendance.html')