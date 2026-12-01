from django.db import models
import uuid

from corper.models import Corper

# Create your models here.
class Attendance(models.Model):
	id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False
    )
	signed_in_at = models.DateTimeField(blank=True, null=True)
	time_out = models.DateTimeField(blank=True, null=True)
	corper = models.ForeignKey(Corper, on_delete=models.CASCADE, blank=True, null=True)

	def __str__(self) -> str:
		if self.corper != None:
			return f"{self.corper.state_code} - {self.signed_in_at}"
		else:
			return "Pending record"