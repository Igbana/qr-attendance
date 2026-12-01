from django.urls import path
from attendance import views

app_name = 'attendance'

urlpatterns = [
	path('', views.home, name="home"),
	path('qr_page/', views.qr_page, name="qr_page"),
	path('view_attendance/', views.view_attendance, name="view_attendance"),
]
