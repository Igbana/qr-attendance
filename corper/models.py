from django.db import models

# Create your models here.
class Corper(models.Model):
	state_code = models.CharField(unique=True, max_length=20)
	name = models.TextField(max_length=255)
	batch = models.CharField(max_length=2)
	year = models.IntegerField(max_length=4)
	image = models.ImageField(blank=True, null=True)
