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
	signed_in_at = models.DateTimeField()
	corper = models.ForeignKey(Corper, on_delete=models.CASCADE)