from datetime import datetime, timedelta

from background_task import background
from django.http import HttpRequest
from django.shortcuts import render

from attendance.models import Attendance
from corper.forms import CorperForm

# timeout in seconds
timeout = 300

@background(schedule=timeout)
def start_link_timeout():
	print("Link Deleted")


# Create your views here.
def verify(req: HttpRequest, id):
	start_link_timeout()
	now = datetime.now()
	Attendance.objects.filter(id=id).update(signed_in_at=now, time_out=now+timedelta(seconds=timeout))
	form = CorperForm()
	return render(req, 'client/verify_page.html', context={'form': form, 'schedule_countdown': timeout})

def register(req: HttpRequest, id):
	if req.method == 'POST':
		attendance = Attendance.objects.get(id=id)
		if attendance.time_out is not None and attendance.time_out < datetime.now():
			return render(req, 'client/timeout.html')
		form = CorperForm(req.POST)
		if form.is_valid():
			corper = form.save()
			Attendance.objects.filter(id=id).update(corper=corper)
	return render(req, 'client/register.html')