from django.db import models
from django.db.models import Q
import uuid

from corper.models import Corper


class AttendanceSession(models.Model):
	id = models.UUIDField(
		primary_key=True,
		default=uuid.uuid4,
		editable=False,
	)
	started_at = models.DateTimeField(auto_now_add=True)
	ended_at = models.DateTimeField(blank=True, null=True)
	is_active = models.BooleanField(default=True)

	class Meta:
		constraints = [
			models.UniqueConstraint(
				fields=["is_active"],
				condition=Q(is_active=True),
				name="one_active_attendance_session",
			),
			models.CheckConstraint(
				condition=(
					Q(is_active=True, ended_at__isnull=True)
					| Q(is_active=False, ended_at__isnull=False)
				),
				name="attendance_session_active_state_consistent",
			),
		]

	def __str__(self) -> str:
		return f"Attendance session started {self.started_at}"


class CheckInToken(models.Model):
	id = models.UUIDField(
		primary_key=True,
		default=uuid.uuid4,
		editable=False,
	)
	session = models.ForeignKey(
		AttendanceSession,
		on_delete=models.PROTECT,
		related_name="check_in_tokens",
	)
	created_at = models.DateTimeField(auto_now_add=True)
	claimed_at = models.DateTimeField(blank=True, null=True)
	claimant_session_key = models.CharField(max_length=40, blank=True, null=True)
	completed_at = models.DateTimeField(blank=True, null=True)

	class Meta:
		constraints = [
			models.UniqueConstraint(
				fields=["session"],
				condition=Q(claimed_at__isnull=True),
				name="one_unused_qr_token_per_session",
			),
		]

	def __str__(self) -> str:
		if self.completed_at is not None:
			status = "completed"
		elif self.claimed_at is not None:
			status = "claimed"
		else:
			status = "current"
		return f"{self.session.id} - {status}"


class Attendance(models.Model):
	id = models.UUIDField(
		primary_key=True,
		default=uuid.uuid4,
		editable=False,
	)
	signed_in_at = models.DateTimeField(blank=True, null=True)
	time_out = models.DateTimeField(blank=True, null=True)
	corper = models.ForeignKey(
		Corper,
		on_delete=models.PROTECT,
		blank=True,
		null=True,
	)
	session = models.ForeignKey(
		AttendanceSession,
		on_delete=models.PROTECT,
		related_name="attendances",
		blank=True,
		null=True,
	)

	class Meta:
		constraints = [
			models.UniqueConstraint(
				fields=["session", "corper"],
				condition=Q(session__isnull=False, corper__isnull=False),
				name="unique_corper_per_attendance_session",
			),
			models.CheckConstraint(
				condition=(
					Q(session__isnull=True)
					| Q(corper__isnull=False, signed_in_at__isnull=False)
				),
				name="session_attendance_requires_corper_and_time",
			),
		]

	def __str__(self) -> str:
		if self.corper is not None:
			return f"{self.corper.state_code} - {self.signed_in_at}"
		return "Legacy attendance record"