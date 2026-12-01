from django.urls import path
from attendance import views

app_name = 'attendance'

urlpatterns = [
	path('', views.home, name="home"),
	path('qr_page/', views.qr_page, name="qr_page"),
	path('qr_page/start/', views.qr_start, name="qr_start"),
	path('qr_page/end/<uuid:session_id>/', views.qr_end, name="qr_end"),
	path('qr_status/', views.qr_status, name="qr_status"),
	path('view_attendance/', views.view_attendance, name="view_attendance"),
	path('view_attendance/export/', views.export_attendance, name="export_attendance"),
]
