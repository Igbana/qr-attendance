import socket
from datetime import datetime
from io import BytesIO
from types import SimpleNamespace
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.db import IntegrityError, transaction
from django.test import Client, TestCase, override_settings
from django.urls import reverse

from openpyxl import load_workbook

from attendance.models import Attendance, AttendanceSession, CheckInToken
from attendance.views import _lan_ip_for_request
from corper.models import Corper


class SharedAttendanceSessionTests(TestCase):
    def setUp(self):
        self.staff = get_user_model().objects.create_user(
            username="staff",
            password="test-password",
            is_staff=True,
        )
        self.client.force_login(self.staff)

    def start_session(self):
        response = self.client.post(reverse("attendance:qr_start"))
        self.assertEqual(response.status_code, 302)
        return AttendanceSession.objects.get(is_active=True)

    def current_token(self, session):
        return CheckInToken.objects.get(session=session, claimed_at__isnull=True)

    @override_settings(ATTENDANCE_LAN_IP="192.168.1.42")
    def test_two_qr_pages_share_the_same_session(self):
        session = self.start_session()
        token = self.current_token(session)
        second_pc = Client()
        second_pc.force_login(self.staff)

        first_response = self.client.get(
            reverse("attendance:qr_page"),
            HTTP_HOST="localhost:8000",
            SERVER_PORT="8000",
        )
        second_response = second_pc.get(
            reverse("attendance:qr_page"),
            HTTP_HOST="localhost:8000",
            SERVER_PORT="8000",
        )

        self.assertEqual(first_response.context["session"].pk, session.pk)
        self.assertEqual(second_response.context["session"].pk, session.pk)
        self.assertEqual(first_response.context["token"].pk, token.pk)
        self.assertEqual(second_response.context["token"].pk, token.pk)
        expected_link = f"http://192.168.1.42:8000/corper/verify/{token.pk}/"
        self.assertEqual(first_response.context["link"], expected_link)
        self.assertEqual(second_response.context["link"], expected_link)

    @override_settings(ATTENDANCE_LAN_IP=None)
    @patch(
        "attendance.views.psutil.net_if_stats",
        return_value={
            "Ethernet": SimpleNamespace(isup=True),
            "WiFi 2": SimpleNamespace(isup=True),
        },
    )
    @patch(
        "attendance.views.psutil.net_if_addrs",
        return_value={
            "Ethernet": [
                SimpleNamespace(
                    family=socket.AF_INET,
                    address="10.0.0.5",
                    netmask="255.255.255.0",
                ),
            ],
            "WiFi 2": [
                SimpleNamespace(
                    family=socket.AF_INET,
                    address="192.168.1.42",
                    netmask="255.255.255.0",
                ),
            ],
        },
    )
    def test_automatic_ip_selection_prefers_wifi(self, net_if_addrs, net_if_stats):
        self.assertEqual(_lan_ip_for_request("127.0.0.1"), "192.168.1.42")

    def test_database_allows_only_one_active_session(self):
        AttendanceSession.objects.create()
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                AttendanceSession.objects.create()

    def test_database_allows_only_one_unused_token_per_session(self):
        session = AttendanceSession.objects.create()
        CheckInToken.objects.create(session=session)

        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                CheckInToken.objects.create(session=session)

    def test_ending_session_updates_both_screens_and_disables_old_link(self):
        session = self.start_session()
        token = self.current_token(session)
        verify_url = reverse("corper:verify", args=[token.pk])

        response = self.client.post(
            reverse("attendance:qr_end", args=[session.pk])
        )

        self.assertEqual(response.status_code, 302)
        status_response = self.client.get(reverse("attendance:qr_status"))
        self.assertJSONEqual(
            status_response.content,
            {"session_id": None, "token_id": None},
        )
        self.assertEqual(self.client.get(verify_url).status_code, 410)

    def test_scanning_claims_link_rotates_qr_and_blocks_second_scanner(self):
        session = self.start_session()
        token = self.current_token(session)
        verify_url = reverse("corper:verify", args=[token.pk])

        response = self.client.get(verify_url)

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "css/checkin.css")
        self.assertContains(response, "Attendance check-in")
        self.assertEqual(Attendance.objects.count(), 0)
        token.refresh_from_db()
        self.assertIsNotNone(token.claimed_at)
        next_token = self.current_token(session)
        self.assertNotEqual(next_token.pk, token.pk)

        second_scanner = Client()
        second_response = second_scanner.get(verify_url)
        self.assertEqual(second_response.status_code, 410)

        status_response = self.client.get(reverse("attendance:qr_status"))
        self.assertJSONEqual(
            status_response.content,
            {"session_id": str(session.pk), "token_id": str(next_token.pk)},
        )

    def test_check_in_completes_the_claimed_link(self):
        session = self.start_session()
        token = self.current_token(session)
        scanner = Client()
        scan_response = scanner.get(
            reverse("corper:verify", args=[token.pk])
        )
        self.assertEqual(scan_response.status_code, 200)
        next_token = self.current_token(session)
        repeat_scan_response = scanner.get(
            reverse("corper:verify", args=[token.pk])
        )
        self.assertEqual(repeat_scan_response.status_code, 200)
        self.assertEqual(self.current_token(session).pk, next_token.pk)
        url = reverse("corper:register", args=[token.pk])
        first_submission = {
            "state_code": "TR/26B/1234",
            "name": "Test Attendee",
            "batch": "26",
            "year": 2026,
        }

        first_response = scanner.post(url, first_submission)
        self.assertEqual(first_response.status_code, 200)
        self.assertContains(first_response, "Attendance recorded")
        token.refresh_from_db()
        self.assertIsNotNone(token.completed_at)
        self.assertEqual(self.current_token(session).pk, next_token.pk)
        status_response = self.client.get(reverse("attendance:qr_status"))
        self.assertJSONEqual(
            status_response.content,
            {"session_id": str(session.pk), "token_id": str(next_token.pk)},
        )

        second_response = scanner.post(url, {"state_code": "TR/26B/1234"})
        self.assertEqual(second_response.status_code, 410)
        self.assertEqual(Corper.objects.count(), 1)
        self.assertEqual(Attendance.objects.filter(session=session).count(), 1)

    def test_duplicate_check_in_still_consumes_the_current_link(self):
        session = self.start_session()
        token = self.current_token(session)
        self.client.get(reverse("corper:verify", args=[token.pk]))
        corper = Corper.objects.create(
            state_code="TR/26B/1234",
            name="Test Attendee",
            batch="26",
            year=2026,
        )
        Attendance.objects.create(
            session=session,
            corper=corper,
            signed_in_at=session.started_at,
        )

        response = self.client.post(
            reverse("corper:register", args=[token.pk]),
            {"state_code": corper.state_code},
        )

        self.assertContains(response, "already checked in")
        token.refresh_from_db()
        self.assertIsNotNone(token.completed_at)
        self.assertNotEqual(self.current_token(session).pk, token.pk)
        self.assertEqual(Attendance.objects.filter(session=session).count(), 1)

    def test_existing_profile_can_check_in_again_in_a_new_session(self):
        first_session = self.start_session()
        first_token = self.current_token(first_session)
        Corper.objects.create(
            state_code="TR/26B/1234",
            name="Test Attendee",
            batch="26",
            year=2026,
        )
        self.client.get(reverse("corper:verify", args=[first_token.pk]))
        self.client.post(
            reverse("corper:register", args=[first_token.pk]),
            {"state_code": "TR/26B/1234"},
        )
        self.client.post(reverse("attendance:qr_end", args=[first_session.pk]))
        second_session = self.start_session()
        second_token = self.current_token(second_session)
        self.client.get(reverse("corper:verify", args=[second_token.pk]))

        response = self.client.post(
            reverse("corper:register", args=[second_token.pk]),
            {"state_code": "TR/26B/1234"},
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(Corper.objects.count(), 1)
        self.assertEqual(Attendance.objects.count(), 2)

    def test_new_profile_requires_all_model_fields(self):
        session = self.start_session()
        token = self.current_token(session)
        self.client.get(reverse("corper:verify", args=[token.pk]))

        response = self.client.post(
            reverse("corper:register", args=[token.pk]),
            {"state_code": "TR/26B/1234", "name": "Test Attendee"},
        )

        self.assertEqual(response.status_code, 400)
        token.refresh_from_db()
        self.assertIsNotNone(token.claimed_at)
        self.assertIsNone(token.completed_at)
        self.assertEqual(Corper.objects.count(), 0)
        self.assertEqual(Attendance.objects.count(), 0)
        retry_response = self.client.post(
            reverse("corper:register", args=[token.pk]),
            {
                "state_code": "TR/26B/1234",
                "name": "Test Attendee",
                "batch": "26",
                "year": 2026,
            },
        )
        self.assertEqual(retry_response.status_code, 200)
        token.refresh_from_db()
        self.assertIsNotNone(token.completed_at)
        self.assertEqual(Attendance.objects.filter(session=session).count(), 1)

    def test_home_page_does_not_delete_pending_legacy_records(self):
        legacy_record = Attendance.objects.create()

        response = self.client.get(reverse("attendance:home"))

        self.assertEqual(response.status_code, 200)
        self.assertTrue(Attendance.objects.filter(pk=legacy_record.pk).exists())


class AttendanceReportTests(TestCase):
    def setUp(self):
        self.staff = get_user_model().objects.create_user(
            username="report-staff",
            password="test-password",
            is_staff=True,
        )
        self.client.force_login(self.staff)
        self.corper = Corper.objects.create(
            state_code="TR/26B/1234",
            name="Test Attendee",
            batch="26",
            year=2026,
        )
        self.session = AttendanceSession.objects.create()
        self.attendance = Attendance.objects.create(
            session=self.session,
            corper=self.corper,
            signed_in_at=self.session.started_at,
        )

    def test_attendance_page_lists_completed_check_ins(self):
        response = self.client.get(reverse("attendance:view_attendance"))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, self.corper.state_code)
        self.assertContains(response, self.corper.name)
        self.assertContains(response, "1 check-in")

    def test_excel_download_contains_attendance_data(self):
        response = self.client.get(reverse("attendance:export_attendance"))

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response["Content-Type"],
            "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        )
        self.assertIn('filename="attendance.xlsx"', response["Content-Disposition"])

        workbook = load_workbook(BytesIO(response.content), read_only=True)
        worksheet = workbook.active
        self.assertIsNotNone(worksheet)
        assert worksheet is not None
        rows = list(worksheet.values)
        self.assertEqual(
            rows[0],
            (
                "State code",
                "Name",
                "Batch",
                "Year",
                "Checked in at",
                "Session started at",
            ),
        )
        self.assertEqual(rows[1][:4], ("TR/26B/1234", "Test Attendee", "26", 2026))
        self.assertIsInstance(rows[1][4], datetime)
        self.assertIsInstance(rows[1][5], datetime)

    def test_attendance_reports_require_staff_access(self):
        client = Client()

        page_response = client.get(reverse("attendance:view_attendance"))
        export_response = client.get(reverse("attendance:export_attendance"))

        self.assertEqual(page_response.status_code, 302)
        self.assertEqual(export_response.status_code, 302)
