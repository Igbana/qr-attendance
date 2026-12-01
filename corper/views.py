from django.db import transaction
from django.http import HttpRequest
from django.shortcuts import get_object_or_404, render
from django.utils import timezone
from django.views.decorators.http import require_GET, require_POST

from attendance.models import Attendance, AttendanceSession
from corper.forms import AttendanceCheckInForm
from corper.models import Corper


def _render_ended_session(req: HttpRequest):
	return render(req, "client/timeout.html", status=410)


@require_GET
def verify(req: HttpRequest, session_id):
	session = get_object_or_404(AttendanceSession, pk=session_id)
	if not session.is_active:
		return _render_ended_session(req)

	form = AttendanceCheckInForm()
	return render(
		req,
		"client/verify_page.html",
		context={"form": form, "session": session},
	)


@require_POST
def register(req: HttpRequest, session_id):
	form = AttendanceCheckInForm(req.POST)
	if not form.is_valid():
		session = get_object_or_404(AttendanceSession, pk=session_id)
		if not session.is_active:
			return _render_ended_session(req)
		return render(
			req,
			"client/verify_page.html",
			context={"form": form, "session": session},
			status=400,
		)

	with transaction.atomic():
		session = get_object_or_404(
			AttendanceSession.objects.select_for_update(),
			pk=session_id,
		)
		if not session.is_active:
			return _render_ended_session(req)

		state_code = form.cleaned_data["state_code"]
		corper, _ = Corper.objects.get_or_create(
			state_code=state_code,
			defaults={
				"name": form.cleaned_data["name"],
				"batch": form.cleaned_data["batch"],
				"year": form.cleaned_data["year"],
			},
		)
		_, created = Attendance.objects.get_or_create(
			session=session,
			corper=corper,
			defaults={"signed_in_at": timezone.now()},
		)

	return render(
		req,
		"client/checkin_result.html",
		context={"corper": corper, "already_checked_in": not created},
	)
