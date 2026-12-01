from django.db import models

# Create your models here.
class Corper(models.Model):
	state_code = models.CharField(unique=True, max_length=20)
	name = models.CharField(max_length=255)
	batch = models.CharField(max_length=2)
	year = models.IntegerField()
	image = models.ImageField(blank=True, null=True)

	def __str__(self) -> str:
		return f"{self.state_code} - {self.name}"