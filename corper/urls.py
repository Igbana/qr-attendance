from django.urls import path
from corper import views

app_name = 'corper'

urlpatterns = [
	path('verify/<uuid:token_id>/', views.verify, name="verify"),
	path('register/<uuid:token_id>/', views.register, name="register"),
]
