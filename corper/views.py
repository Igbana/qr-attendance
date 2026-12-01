from background_task import background
from django.http import HttpRequest
from django.shortcuts import render

from corper.forms import CorperForm

@background(schedule=10)
def start_link_timeout():
	print("Link Deleted")


# Create your views here.
def verify(req: HttpRequest, id):
	print(id)
	form = CorperForm()
	start_link_timeout()
	return render(req, 'client/verify_page.html', context={'form': form})

def register(req: HttpRequest):
	return render(req, 'client/register.html')