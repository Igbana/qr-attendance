import ipaddress
import socket
from datetime import datetime

import psutil
from openpyxl import Workbook
from openpyxl.styles import Font
from django.conf import settings
from django.core.exceptions import ImproperlyConfigured
from django.db import IntegrityError, transaction
from django.http import HttpRequest, HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_POST
from django.contrib.admin.views.decorators import staff_member_required

from attendance.models import Attendance, AttendanceSession, CheckInToken


def _lan_ip_for_request(remote_addr: str) -> str:
	configured_ip = getattr(settings, "ATTENDANCE_LAN_IP", None)
	if configured_ip:
		try:
			ip = ipaddress.ip_address(configured_ip)
		except ValueError as exc:
			raise ImproperlyConfigured(
				"ATTENDANCE_LAN_IP must be a valid private IPv4 address."
			) from exc
		if ip.version != 4 or not ip.is_private or ip.is_loopback or ip.is_link_local:
			raise ImproperlyConfigured(
				"ATTENDANCE_LAN_IP must be a valid private IPv4 address."
			)
		return str(ip)

	try:
		client_ip = ipaddress.ip_address(remote_addr)
	except ValueError:
		client_ip = None

	stats = psutil.net_if_stats()
	candidates = []
	for interface, addresses in psutil.net_if_addrs().items():
		interface_stats = stats.get(interface)
		if interface_stats is not None and not interface_stats.isup:
			continue

		interface_name = interface.lower()
		if any(marker in interface_name for marker in ("wifi", "wi-fi", "wlan", "wireless")):
			interface_rank = 0
		elif "ethernet" in interface_name:
			interface_rank = 1
		else:
			interface_rank = 2
		if any(marker in interface_name for marker in ("virtual", "vmware", "virtualbox", "vpn", "loopback")):
			interface_rank += 2

		for address in addresses:
			if address.family != socket.AF_INET:
				continue
			ip = ipaddress.ip_address(address.address)
			if not ip.is_private or ip.is_loopback or ip.is_link_local:
				continue

			on_client_network = False
			if client_ip is not None and client_ip.version == 4 and address.netmask:
				network = ipaddress.ip_network(
					f"{ip}/{address.netmask}",
					strict=False,
				)
				on_client_network = client_ip in network
			candidates.append(
				(not on_client_network, interface_rank, interface, str(ip))
			)

	if candidates:
		candidates.sort()
		return candidates[0][3]
	raise ImproperlyConfigured(
		"No active private IPv4 address was found. Set ATTENDANCE_LAN_IP "
		"to the server PC's Wi-Fi IPv4 address."
	)


def home(req: HttpRequest):
	return render(req, 'server/index.html')


def _active_session():
	return AttendanceSession.objects.filter(is_active=True).first()


def _get_or_create_current_token(session: AttendanceSession) -> CheckInToken:
	token = CheckInToken.objects.filter(
		session=session,
		claimed_at__isnull=True,
	).first()
	if token is not None:
		return token

	try:
		with transaction.atomic():
			return CheckInToken.objects.create(session=session)
	except IntegrityError:
		token = CheckInToken.objects.filter(
			session=session,
			claimed_at__isnull=True,
		).first()
		if token is None:
			raise
		return token


def _get_or_start_session():
	session = _active_session()
	if session is not None:
		_get_or_create_current_token(session)
		return session

	try:
		with transaction.atomic():
			session = AttendanceSession.objects.create()
			CheckInToken.objects.create(session=session)
			return session
	except IntegrityError:
		session = _active_session()
		if session is None:
			raise
		_get_or_create_current_token(session)
		return session


def _attendance_records():
	return (
		Attendance.objects
		.filter(corper__isnull=False, signed_in_at__isnull=False)
		.select_related("corper", "session")
		.order_by("-signed_in_at", "corper__state_code")
	)


def _excel_datetime(value: datetime | None) -> datetime | None:
	if value is None:
		return None
	if timezone.is_aware(value):
		value = timezone.localtime(value)
	return value.replace(tzinfo=None)


@staff_member_required
@never_cache
def qr_page(req: HttpRequest):
	session = _active_session()
	token = None
	link = None
	if session is not None:
		token = _get_or_create_current_token(session)
		verify_path = reverse("corper:verify", args=[token.pk])
		ip_address = _lan_ip_for_request(req.META.get("REMOTE_ADDR", ""))
		port = req.get_port()
		port_suffix = "" if (
			(req.scheme == "http" and port == "80")
			or (req.scheme == "https" and port == "443")
		) else f":{port}"
		link = f"{req.scheme}://{ip_address}{port_suffix}{verify_path}"
	return render(
		req,
		'server/qr_page.html',
		context={"link": link, "session": session, "token": token},
	)


@staff_member_required
@never_cache
def qr_status(req: HttpRequest):
	session = _active_session()
	token = (
		_get_or_create_current_token(session)
		if session is not None
		else None
	)
	return JsonResponse({
		"session_id": str(session.pk) if session is not None else None,
		"token_id": str(token.pk) if token is not None else None,
	})


@staff_member_required
@require_POST
def qr_start(req: HttpRequest):
	_get_or_start_session()
	return redirect("attendance:qr_page")


@staff_member_required
@require_POST
def qr_end(req: HttpRequest, session_id):
	session = get_object_or_404(AttendanceSession, pk=session_id)
	AttendanceSession.objects.filter(
		pk=session.pk,
		is_active=True,
	).update(is_active=False, ended_at=timezone.now())
	return redirect("attendance:qr_page")


@staff_member_required
def view_attendance(req: HttpRequest):
	records = list(_attendance_records())
	return render(
		req,
		"server/view_attendance.html",
		context={"records": records, "record_count": len(records)},
	)


@staff_member_required
@staff_member_required
def export_attendance(req: HttpRequest):
	workbook = Workbook()
	sheet = workbook.active
	if sheet is None:
		sheet = workbook.create_sheet()
	sheet.title = "Attendance"
	sheet.append([
		"State code",
		"Name",
		"Batch",
		"Year",
		"Checked in at",
		"Session started at",
	])
	for cell in sheet[1]:
		cell.font = Font(bold=True)

	for record in _attendance_records():
		if record.corper is None:
			continue
		sheet.append([
			record.corper.state_code,
			record.corper.name,
			record.corper.batch,
			record.corper.year,
			_excel_datetime(record.signed_in_at),
			_excel_datetime(record.session.started_at if record.session else None),
		])

	for column, width in {
		"A": 20,
		"B": 30,
		"C": 12,
		"D": 10,
		"E": 22,
		"F": 22,
	}.items():
		sheet.column_dimensions[column].width = width
	for row in sheet.iter_rows(min_row=2, min_col=5, max_col=6):
		for cell in row:
			cell.number_format = "yyyy-mm-dd hh:mm:ss"

	sheet.freeze_panes = "A2"
	sheet.auto_filter.ref = sheet.dimensions

	response = HttpResponse(
		content_type=(
			"application/vnd.openxmlformats-officedocument."
			"spreadsheetml.sheet"
		)
	)
	response["Content-Disposition"] = 'attachment; filename="attendance.xlsx"'
	response["Cache-Control"] = "no-store"
	workbook.save(response)
	return response