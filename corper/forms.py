from django import forms

from corper.models import Corper
from corper.validators import nysc_validator


class AttendanceCheckInForm(forms.Form):
	state_code = forms.CharField(
		max_length=20,
		validators=[nysc_validator],
	)
	name = forms.CharField(max_length=255, required=False)
	batch = forms.CharField(max_length=2, required=False)
	year = forms.IntegerField(required=False)

	def clean(self):
		cleaned_data = super().clean()
		state_code = cleaned_data.get("state_code")
		if not state_code or Corper.objects.filter(state_code=state_code).exists():
			return cleaned_data

		if not cleaned_data.get("name"):
			self.add_error("name", "Enter your name to create a new profile.")
		if not cleaned_data.get("batch"):
			self.add_error("batch", "Enter your batch to create a new profile.")
		if cleaned_data.get("year") is None:
			self.add_error("year", "Enter your service year to create a new profile.")
		return cleaned_data
