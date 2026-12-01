from django.contrib import admin
from attendance.models import Attendance, AttendanceSession, CheckInToken

# Register your models here.
admin.site.site_header = "DL4ALL Admin"
admin.site.site_title = "DL4ALL Attendance Admin"
admin.site.index_title = "Attendance management"

admin.site.register([Attendance, AttendanceSession, CheckInToken])