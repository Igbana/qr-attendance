from django.http import HttpRequest
from django.shortcuts import render

# Create your views here.
def home(req: HttpRequest):
	return render(req, 'server/index.html')

def qr_page(req: HttpRequest):
	return render(req, 'server/qr_page.html')

def view_attendance(req: HttpRequest):
	return render(req, 'server/view_attendance.html')