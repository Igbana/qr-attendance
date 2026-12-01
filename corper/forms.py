from django import forms

from corper.models import Corper


class CorperForm(forms.ModelForm):
	class Meta:
		model = Corper
		fields = ['state_code', 'name', 'year']
