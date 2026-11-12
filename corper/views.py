from django.http import HttpRequest
from django.shortcuts import render

# Create your views here.
def verify(req: HttpRequest):
	return render(req, 'client/verify_page.html')

def register(req: HttpRequest):
	return render(req, 'client/register.html')