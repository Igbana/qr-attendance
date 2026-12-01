from django.urls import path
from corper import views

app_name = 'corper'

urlpatterns = [
	path('verify/<str:id>', views.verify, name="verify"),
	path('register/', views.register, name="register"),
]
