from django.db import transaction
from django.http import HttpRequest
from django.shortcuts import get_object_or_404, render
from django.utils import timezone
from django.views.decorators.http import require_GET, require_POST

from attendance.models import Attendance, CheckInToken
from corper.forms import AttendanceCheckInForm
from corper.models import Corper


def _render_ended_session(req: HttpRequest):
	return render(req, "client/timeout.html", status=410)


@require_GET
def verify(req: HttpRequest, token_id):
	if req.session.session_key is None:
		req.session.create()
	req.session["checkin_claim"] = True
	claimant_session_key = req.session.session_key
	if claimant_session_key is None:
		raise RuntimeError("Unable to create a session for the check-in link.")

	with transaction.atomic():
		claimed = CheckInToken.objects.filter(
			pk=token_id,
			claimed_at__isnull=True,
			session__is_active=True,
		).update(
			claimed_at=timezone.now(),
			claimant_session_key=claimant_session_key,
		)
		token = get_object_or_404(
			CheckInToken.objects.select_related("session"),
			pk=token_id,
		)
		if claimed:
			CheckInToken.objects.create(session=token.session)
		elif (
			not token.session.is_active
			or token.claimant_session_key != claimant_session_key
			or token.completed_at is not None
		):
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
	claimant_session_key = req.session.session_key
	if (
		not token.session.is_active
		or token.claimed_at is None
		or token.claimant_session_key != claimant_session_key
		or token.completed_at is not None
	):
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
		now = timezone.now()
		completed = CheckInToken.objects.filter(
			pk=token_id,
			session__is_active=True,
			claimed_at__isnull=False,
			completed_at__isnull=True,
			claimant_session_key=claimant_session_key,
		).update(completed_at=now)
		if not completed:
			return _render_ended_session(req)
		token = get_object_or_404(
			CheckInToken.objects.select_related("session"),
			pk=token_id,
		)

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

	return render(
		req,
		"client/checkin_result.html",
		context={"corper": corper, "already_checked_in": not created},
	)
