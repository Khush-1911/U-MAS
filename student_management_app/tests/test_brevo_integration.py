import base64
import json
from unittest.mock import MagicMock, patch

from django.core import mail
from django.core.mail import EmailMessage, EmailMultiAlternatives, send_mail
from django.test import TestCase, override_settings

from student_management_app.brevo_backend import BrevoEmailBackend
from student_management_app.brevo_service import (
    get_brevo_api_key,
    get_brevo_sender,
    is_brevo_configured,
    render_notification_email_html,
    send_brevo_email,
)
from student_management_app.models import (
    ClassModel,
    CustomUser,
    Department,
    HOD,
    Institution,
    NotificationHOD,
    NotificationStaffs,
    NotificationStudent,
    Principal,
    SemesterModel,
    Staffs,
    Students,
)
from student_management_app.notification_utils import (
    send_hod_notification_emails,
    send_staff_notification_emails,
    send_student_notification_emails,
    send_user_notification_emails,
)


class BrevoServiceUnitTests(TestCase):
    def test_get_brevo_api_key_plain(self):
        with override_settings(BREVO_API_KEY="xkeysib-plain-key-12345"):
            self.assertEqual(get_brevo_api_key(), "xkeysib-plain-key-12345")

    def test_get_brevo_api_key_base64_json(self):
        payload = json.dumps({"api_key": "xkeysib-base64-secret-999"})
        b64_key = base64.b64encode(payload.encode("utf-8")).decode("utf-8")
        with override_settings(BREVO_API_KEY=b64_key):
            self.assertEqual(get_brevo_api_key(), "xkeysib-base64-secret-999")

    def test_get_brevo_api_key_direct_json(self):
        raw_json = json.dumps({"apiKey": "xkeysib-direct-json-key"})
        with override_settings(BREVO_API_KEY=raw_json):
            self.assertEqual(get_brevo_api_key(), "xkeysib-direct-json-key")

    def test_get_brevo_api_key_empty(self):
        with override_settings(BREVO_API_KEY=""):
            self.assertEqual(get_brevo_api_key(), "")

    def test_get_brevo_sender(self):
        with override_settings(
            BREVO_SENDER_NAME="Custom University",
            BREVO_SENDER_EMAIL="notices@custom.edu",
        ):
            sender = get_brevo_sender()
            self.assertEqual(sender["name"], "Custom University")
            self.assertEqual(sender["email"], "notices@custom.edu")

    def test_is_brevo_configured(self):
        with override_settings(
            BREVO_API_KEY="some-key",
            BREVO_SENDER_EMAIL="test@example.com",
        ):
            self.assertTrue(is_brevo_configured())

        with override_settings(BREVO_API_KEY=""):
            self.assertFalse(is_brevo_configured())

    def test_render_notification_email_html(self):
        rendered = render_notification_email_html(
            title="Urgent: Class Rescheduled <Test>",
            sender_name="Dr. Smith & Team",
            message="Please attend at 10:00 AM in Hall A.\nBring your ID.",
            action_url="https://u-mas.example.com/notifications",
        )
        self.assertIn("&lt;Test&gt;", rendered)
        self.assertIn("Dr. Smith &amp; Team", rendered)
        self.assertIn("Please attend at 10:00 AM", rendered)
        self.assertIn("<br>", rendered)
        self.assertIn("https://u-mas.example.com/notifications", rendered)
        self.assertIn("U-MAS University", rendered)

    @patch("student_management_app.brevo_service.requests.post")
    def test_send_brevo_email_success(self, mock_post):
        mock_response = MagicMock()
        mock_response.status_code = 201
        mock_response.text = '{"messageId":"<1234@brevo.com>"}'
        mock_post.return_value = mock_response

        with override_settings(
            BREVO_API_KEY="xkeysib-test-key",
            BREVO_SENDER_EMAIL="sender@umas.edu",
            BREVO_SENDER_NAME="U-MAS Notices",
        ):
            success = send_brevo_email(
                recipients=["student@umas.edu"],
                subject="Semester Notice",
                text_content="Final exam timetable released.",
            )
            self.assertTrue(success)
            self.assertTrue(mock_post.called)
            args, kwargs = mock_post.call_args
            self.assertEqual(kwargs["headers"]["api-key"], "xkeysib-test-key")
            payload = kwargs["json"]
            self.assertEqual(payload["subject"], "Semester Notice")
            self.assertEqual(payload["to"], [{"email": "student@umas.edu"}])
            self.assertEqual(payload["sender"]["email"], "sender@umas.edu")

    @patch("student_management_app.brevo_service.requests.post")
    def test_send_brevo_email_failure_fail_silently(self, mock_post):
        mock_response = MagicMock()
        mock_response.status_code = 401
        mock_response.text = '{"message":"unauthorised"}'
        mock_post.return_value = mock_response

        with override_settings(
            BREVO_API_KEY="xkeysib-test-key",
            BREVO_SENDER_EMAIL="sender@umas.edu",
            BREVO_SENDER_NAME="U-MAS",
        ):
            # fail_silently=True should return False, not raise
            success = send_brevo_email(
                recipients=["student@umas.edu"],
                subject="Test",
                text_content="Hello",
                fail_silently=True,
            )
            self.assertFalse(success)


class BrevoBackendUnitTests(TestCase):
    @patch("student_management_app.brevo_service.requests.post")
    def test_backend_send_messages(self, mock_post):
        mock_response = MagicMock()
        mock_response.status_code = 201
        mock_response.text = '{"messageId":"<backend-test@brevo.com>"}'
        mock_post.return_value = mock_response

        with override_settings(
            BREVO_API_KEY="xkeysib-backend-key",
            BREVO_SENDER_EMAIL="admin@umas.edu",
            BREVO_SENDER_NAME="UMAS Admin",
        ):
            backend = BrevoEmailBackend()
            email = EmailMultiAlternatives(
                subject="Campus Alert",
                body="Plain body alert message",
                from_email="UMAS Admin <admin@umas.edu>",
                to=["student1@example.com", "staff1@example.com"],
            )
            email.attach_alternative("<p>HTML body alert message</p>", "text/html")

            sent_count = backend.send_messages([email])
            self.assertEqual(sent_count, 1)
            self.assertTrue(mock_post.called)
            payload = mock_post.call_args[1]["json"]
            self.assertEqual(payload["subject"], "Campus Alert")
            # One message with two To: addresses keeps Django semantics.
            self.assertEqual(
                payload["to"],
                [{"email": "student1@example.com"}, {"email": "staff1@example.com"}],
            )
            self.assertEqual(payload["htmlContent"], "<p>HTML body alert message</p>")
            self.assertEqual(payload["textContent"], "Plain body alert message")


    @patch("student_management_app.brevo_service.requests.post")
    def test_backend_batches_per_recipient_messages_privately(self, mock_post):
        mock_post.return_value = MagicMock(status_code=201, text="{}")
        with override_settings(
            BREVO_API_KEY="xkeysib-backend-key",
            BREVO_SENDER_EMAIL="admin@umas.edu",
            BREVO_SENDER_NAME="UMAS Admin",
        ):
            messages = []
            for address in ["a@example.com", "b@example.com", "c@example.com"]:
                msg = EmailMultiAlternatives("Notice", "Body", "UMAS Admin <admin@umas.edu>", [address])
                msg.attach_alternative("<p>Body</p>", "text/html")
                messages.append(msg)

            self.assertEqual(BrevoEmailBackend().send_messages(messages), 3)
            self.assertEqual(mock_post.call_count, 1)
            payload = mock_post.call_args[1]["json"]
            self.assertNotIn("to", payload)
            self.assertEqual(
                payload["messageVersions"],
                [
                    {"to": [{"email": "a@example.com"}]},
                    {"to": [{"email": "b@example.com"}]},
                    {"to": [{"email": "c@example.com"}]},
                ],
            )

    @patch("student_management_app.brevo_service.requests.post")
    def test_ip_block_error_is_explained(self, mock_post):
        mock_post.return_value = MagicMock(
            status_code=401,
            text='{"message":"We have detected you are using an unrecognised IP address 1.2.3.4","code":"unauthorized"}',
        )
        with override_settings(BREVO_API_KEY="xkeysib-k", BREVO_SENDER_EMAIL="s@umas.edu"):
            with self.assertLogs("student_management_app.brevo_service", level="ERROR") as logs:
                self.assertFalse(
                    send_brevo_email(["x@example.com"], "S", text_content="T", fail_silently=True)
                )
        self.assertIn("Authorised IPs", "\n".join(logs.output))


@override_settings(EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend")
class NotificationDispatchIntegrationTests(TestCase):
    def setUp(self):
        self.institution = Institution.objects.create(
            name="Main Campus",
            address="123 University Ave",
            contact_email="campus@umas.edu",
        )
        self.department = Department.objects.create(
            department_name="Computer Science",
            institution=self.institution,
        )
        self.semester = SemesterModel.object.create(
            semester_start_date="2026-01-01",
            semester_end_date="2026-12-31",
        )
        self.class_obj = ClassModel.objects.create(
            class_name="CS-A",
            department=self.department,
            semester=self.semester,
        )

        # 1. Owner
        self.owner_user = CustomUser.objects.create_user(
            username="owner_user",
            email="owner@umas.edu",
            password="pass12345",
            user_type=1,
            institution=self.institution,
        )

        # 2. Staff
        self.staff_user = CustomUser.objects.create_user(
            username="staff_user",
            email="staff@umas.edu",
            password="pass12345",
            user_type=2,
            institution=self.institution,
        )

        # 3. Student
        self.student_user = CustomUser.objects.create_user(
            username="student_user",
            email="student@umas.edu",
            notification_email="student.personal@example.com",
            password="pass12345",
            user_type=3,
            institution=self.institution,
        )
        self.student_user.students.class_id = self.class_obj
        self.student_user.students.semester_id = self.semester
        self.student_user.students.mentor = self.staff_user.staffs
        self.student_user.students.save()

        # 4. Principal
        self.principal_user = CustomUser.objects.create_user(
            username="principal_user",
            email="principal@umas.edu",
            password="pass12345",
            user_type=5,
            institution=self.institution,
        )

        # 5. HOD
        self.hod_user = CustomUser.objects.create_user(
            username="hod_user",
            email="hod@umas.edu",
            password="pass12345",
            user_type=7,
            institution=self.institution,
        )
        # HOD signal might have created HOD or we link department
        if hasattr(self.hod_user, "hod"):
            self.hod_obj = self.hod_user.hod
            self.hod_obj.department = self.department
            self.hod_obj.save()
        else:
            self.hod_obj = HOD.objects.create(admin=self.hod_user, department=self.department)

        mail.outbox.clear()

    def test_owner_sends_bulk_notification_to_all_sends_emails(self):
        self.client.force_login(self.owner_user)
        response = self.client.post(
            "/send_bulk_notification",
            data={
                "title": "Owner Campus Circular",
                "message": "Campus will remain open on Saturday.",
                "target_group": "all",
            },
        )
        self.assertEqual(response.status_code, 302)
        # Should have sent notification emails to staff, students, and HODs
        self.assertGreaterEqual(len(mail.outbox), 1)
        all_recipients = [addr for msg in mail.outbox for addr in msg.to]
        self.assertIn("staff@umas.edu", all_recipients)
        self.assertIn("student.personal@example.com", all_recipients)
        self.assertIn("hod@umas.edu", all_recipients)

    def test_principal_can_access_and_send_notification(self):
        self.client.force_login(self.principal_user)
        # Verify Principal can view the send notification page
        response = self.client.get("/admin_send_notification")
        self.assertEqual(response.status_code, 200)

        # Verify Principal can post bulk notification
        post_response = self.client.post(
            "/send_bulk_notification",
            data={
                "title": "Principal Notice",
                "message": "Annual sports meet next week.",
                "target_group": "all",
            },
        )
        self.assertEqual(post_response.status_code, 302)
        all_recipients = [addr for msg in mail.outbox for addr in msg.to]
        self.assertIn("staff@umas.edu", all_recipients)
        self.assertIn("student.personal@example.com", all_recipients)

    def test_hod_sends_single_student_notification_sends_email(self):
        self.client.force_login(self.owner_user)
        response = self.client.post(
            "/send_student_notification",
            data={
                "id": str(self.student_user.id),
                "title": "Advisory Notice",
                "message": "Please visit the HOD office today.",
            },
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(NotificationStudent.objects.filter(title="Advisory Notice").count(), 1)
        self.assertGreaterEqual(len(mail.outbox), 1)
        self.assertEqual(mail.outbox[-1].to, ["student.personal@example.com"])
        self.assertEqual(mail.outbox[-1].subject, "Advisory Notice")

    def test_hod_sends_single_staff_notification_sends_email(self):
        self.client.force_login(self.owner_user)
        response = self.client.post(
            "/send_staff_notification",
            data={
                "id": str(self.staff_user.id),
                "title": "Faculty Meeting Notice",
                "message": "Faculty meeting scheduled at 3 PM in Conference Hall.",
            },
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(NotificationStaffs.objects.filter(title="Faculty Meeting Notice").count(), 1)
        self.assertGreaterEqual(len(mail.outbox), 1)
        self.assertEqual(mail.outbox[-1].to, ["staff@umas.edu"])
        self.assertEqual(mail.outbox[-1].subject, "Faculty Meeting Notice")

    def test_staff_sends_notification_to_student_sends_email(self):
        self.client.force_login(self.staff_user)
        response = self.client.post(
            "/staff_send_student_notification",
            data={
                "title": "Assignment Submission Due",
                "message": "Submit Module 3 assignment by Friday.",
                "student_ids": [str(self.student_user.students.id)],
            },
        )
        self.assertEqual(response.status_code, 302)
        self.assertGreaterEqual(len(mail.outbox), 1)
        self.assertEqual(mail.outbox[-1].to, ["student.personal@example.com"])
        self.assertEqual(mail.outbox[-1].subject, "Assignment Submission Due")

    def test_department_hod_sends_notification_sends_emails(self):
        self.client.force_login(self.hod_user)
        response = self.client.post(
            "/department_hod_send_notification_save",
            data={
                "title": "Department Circular",
                "message": "Mid-term lab exams start on Monday.",
                "target_group": "department_all",
                "class_id": "all",
                "staff_ids": ["all"],
                "student_ids": ["all"],
            },
        )
        self.assertEqual(response.status_code, 302)
        self.assertGreaterEqual(len(mail.outbox), 1)
        all_recipients = [addr for msg in mail.outbox for addr in msg.to]
        self.assertIn("student.personal@example.com", all_recipients)


class EmailBackendResolutionTests(TestCase):
    """settings.EMAIL_BACKEND selection (student_management_app.email_config)."""

    def resolve(self, debug=False, **env):
        from student_management_app.email_config import resolve_email_backend

        return resolve_email_backend(env, debug)

    def test_brevo_key_selects_brevo_api_backend(self):
        backend, problems = self.resolve(BREVO_API_KEY="xkeysib-k")
        self.assertEqual(backend, "student_management_app.brevo_backend.BrevoEmailBackend")
        self.assertEqual(problems, [])

    def test_leftover_smtp_backend_is_replaced_by_brevo_api(self):
        backend, problems = self.resolve(
            BREVO_API_KEY="xkeysib-k",
            EMAIL_BACKEND="django.core.mail.backends.smtp.EmailBackend",
        )
        self.assertEqual(backend, "student_management_app.brevo_backend.BrevoEmailBackend")
        self.assertEqual(len(problems), 1)
        self.assertIn("SMTP", problems[0])

    def test_smtp_can_be_forced(self):
        backend, problems = self.resolve(
            BREVO_API_KEY="xkeysib-k",
            EMAIL_BACKEND="django.core.mail.backends.smtp.EmailBackend",
            EMAIL_FORCE_SMTP="true",
        )
        self.assertEqual(backend, "django.core.mail.backends.smtp.EmailBackend")
        self.assertEqual(problems, [])

    def test_missing_key_in_production_is_reported(self):
        backend, problems = self.resolve(debug=False)
        self.assertEqual(backend, "django.core.mail.backends.filebased.EmailBackend")
        self.assertEqual(len(problems), 1)
        self.assertIn("BREVO_API_KEY is not set", problems[0])

    def test_missing_key_in_development_is_fine(self):
        backend, problems = self.resolve(debug=True)
        self.assertEqual(backend, "django.core.mail.backends.filebased.EmailBackend")
        self.assertEqual(problems, [])

    def test_explicit_non_delivering_backend_in_production_is_reported(self):
        backend, problems = self.resolve(
            BREVO_API_KEY="xkeysib-k",
            EMAIL_BACKEND="django.core.mail.backends.console.EmailBackend",
        )
        self.assertEqual(backend, "django.core.mail.backends.console.EmailBackend")
        self.assertIn("does not deliver email", problems[0])

    @override_settings(
        EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend",
        EMAIL_CONFIG_PROBLEMS=["BREVO_API_KEY is not set, so outgoing email is written to files"],
    )
    def test_config_problem_is_logged_when_notification_email_is_sent(self):
        user = CustomUser.objects.create_user(
            username="cfg-warn", email="cfg-warn@example.com", password="x", user_type=1
        )
        with self.assertLogs("student_management_app.notification_utils", level="WARNING") as logs:
            send_user_notification_emails([user], sender_name="Admin", title="T", message="M")
        self.assertIn("BREVO_API_KEY is not set", "\n".join(logs.output))
