from django.db import transaction
from django.http import HttpRequest
from django.shortcuts import get_object_or_404, render
from django.utils import timezone
from django.views.decorators.http import require_GET, require_POST

from attendance.models import Attendance, AttendanceSession, CheckInToken
from corper.forms import AttendanceCheckInForm
from corper.models import Corper


def _render_ended_session(req: HttpRequest):
	return render(req, "client/timeout.html", status=410)


@require_GET
def verify(req: HttpRequest, token_id):
	token = get_object_or_404(
		CheckInToken.objects.select_related("session"),
		pk=token_id,
	)
	if not token.session.is_active or token.used_at is not None:
		return _render_ended_session(req)

	form = AttendanceCheckInForm()
	return render(
		req,
		"client/verify_page.html",
		context={"form": form, "token": token},
	)


@require_POST
def register(req: HttpRequest, token_id):
	token = get_object_or_404(
		CheckInToken.objects.select_related("session"),
		pk=token_id,
	)
	if not token.session.is_active or token.used_at is not None:
		return _render_ended_session(req)

	form = AttendanceCheckInForm(req.POST)
	if not form.is_valid():
		return render(
			req,
			"client/verify_page.html",
			context={"form": form, "token": token},
			status=400,
		)

	with transaction.atomic():
		token = get_object_or_404(
			CheckInToken.objects.select_related("session").select_for_update(),
			pk=token_id,
		)
		if not token.session.is_active or token.used_at is not None:
			return _render_ended_session(req)

		now = timezone.now()
		claimed = CheckInToken.objects.filter(
			pk=token.pk,
			used_at__isnull=True,
		).update(used_at=now)
		if not claimed:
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
			session=token.session,
			corper=corper,
			defaults={"signed_in_at": now},
		)
		CheckInToken.objects.create(session=token.session)

	return render(
		req,
		"client/checkin_result.html",
		context={"corper": corper, "already_checked_in": not created},
	)
