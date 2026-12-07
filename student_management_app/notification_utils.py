import logging
from threading import Thread
from typing import Iterable, List, Optional, Sequence, Union

from django.conf import settings
from django.core.mail import EmailMultiAlternatives, get_connection

from student_management_app.brevo_service import (
    get_brevo_sender,
    render_notification_email_html,
)
from student_management_app.models import (
    CustomUser,
    HOD,
    NotificationHOD,
    NotificationStaffs,
    NotificationStudent,
    Staffs,
    Students,
)

logger = logging.getLogger(__name__)


def queue_notification_emails(
    recipients: Sequence[str],
    *,
    sender_name: str,
    title: str,
    message: str,
) -> None:
    """Deliver notification email after the web response has been released.

    In-app notifications are written synchronously; email is a best-effort
    secondary channel and must never delay or fail a broadcast request.  The
    locmem backend stays synchronous so the test suite can assert messages.
    """
    cleaned_recipients = [email.strip() for email in recipients if email and email.strip()]
    if not cleaned_recipients:
        return

    def deliver():
        try:
            _send_notification_emails(
                cleaned_recipients,
                sender_name=sender_name,
                title=title,
                message=message,
                fail_silently=True,
            )
        except Exception:
            # _send_notification_emails is already defensive; this is a final
            # safeguard so a provider outage cannot affect the web request.
            logger.exception("Unexpected notification-email delivery failure")

    if getattr(settings, "EMAIL_BACKEND", "") == "django.core.mail.backends.locmem.EmailBackend":
        deliver()
        return

    Thread(target=deliver, name="u-mas-notification-email", daemon=True).start()


def notification_recipient_emails(recipients) -> List[str]:
    """Return unique notification addresses while preserving recipient order."""
    emails = []
    seen = set()
    for recipient in recipients:
        admin = getattr(recipient, "admin", recipient)
        email = (
            getattr(admin, "notification_email", "")
            or getattr(admin, "email", "")
            or ""
        ).strip()
        normalized = email.lower()
        if normalized and normalized not in seen:
            seen.add(normalized)
            emails.append(email)
    return emails


def _send_notification_emails(
    recipients: Sequence[str],
    *,
    sender_name: str,
    title: str,
    message: str,
    fail_silently: bool = True,
) -> int:
    """
    Send formatted campus notice / notification email to a list of email addresses.
    Routes through BrevoEmailBackend (or active Django EMAIL_BACKEND).
    """
    cleaned_recipients = [r.strip() for r in recipients if r and r.strip()]
    if not cleaned_recipients:
        return 0

    brevo_sender = get_brevo_sender()
    sender_display = brevo_sender.get("name") or "U-MAS University"
    sender_email = brevo_sender.get("email") or getattr(settings, "DEFAULT_FROM_EMAIL", "no-reply@u-mas.local")

    if "<" in sender_email:
        from_email = sender_email
    else:
        from_email = f"{sender_display} <{sender_email}>"

    email_body = "\n\n".join(
        [
            f"Sent by {sender_name}",
            f"Title: {title}",
            message,
            "This notification is also available in the U-MAS app.",
        ]
    )

    html_body = render_notification_email_html(
        title=title,
        sender_name=sender_name,
        message=message,
    )

    # One message per recipient so nobody sees the other recipients'
    # addresses. The Brevo backend batches these into a single API request.
    email_messages = []
    for recipient in dict.fromkeys(cleaned_recipients):
        email_message = EmailMultiAlternatives(
            subject=title,
            body=email_body,
            from_email=from_email,
            to=[recipient],
        )
        email_message.attach_alternative(html_body, "text/html")
        email_messages.append(email_message)

    for problem in getattr(settings, "EMAIL_CONFIG_PROBLEMS", []):
        logger.warning("Email configuration: %s", problem)

    try:
        sent = get_connection(fail_silently=False).send_messages(email_messages) or 0
    except Exception as exc:
        logger.error(
            "Failed to send notification email '%s' to %d recipient(s): %s",
            title,
            len(email_messages),
            exc,
        )
        if not fail_silently:
            raise
        return 0

    if sent < len(email_messages):
        logger.warning(
            "Notification email '%s' delivered to %d of %d recipient(s).",
            title,
            sent,
            len(email_messages),
        )
    else:
        logger.info(
            "Notification email '%s' handed to %s for %d recipient(s).",
            title,
            getattr(settings, "EMAIL_BACKEND", "?"),
            sent,
        )
    return sent


def _dispatch_notification_emails(recipients, *, sender_name, title, message, fail_silently=True):
    """Send in the background for views (fail_silently), synchronously otherwise."""
    if fail_silently:
        queue_notification_emails(
            recipients, sender_name=sender_name, title=title, message=message
        )
        return len([r for r in recipients if r and r.strip()])
    return _send_notification_emails(
        recipients,
        sender_name=sender_name,
        title=title,
        message=message,
        fail_silently=False,
    )


def create_student_notifications(students, *, sender_name, title, message):
    notifications = [
        NotificationStudent(
            student_id=student,
            sender_name=sender_name,
            title=title,
            message=message,
        )
        for student in students
    ]
    if notifications:
        NotificationStudent.objects.bulk_create(notifications)
    return len(notifications)


def send_student_notification_emails(students, *, sender_name, title, message, fail_silently=True):
    recipients = []
    for student in students:
        email = (
            getattr(student.admin, "notification_email", "")
            or getattr(student.admin, "email", "")
            or ""
        ).strip()
        if email:
            recipients.append(email)

    return _dispatch_notification_emails(
        recipients,
        sender_name=sender_name,
        title=title,
        message=message,
        fail_silently=fail_silently,
    )


def create_staff_notifications(staffs, *, sender_name, title, message):
    notifications = [
        NotificationStaffs(
            staff_id=staff,
            sender_name=sender_name,
            title=title,
            message=message,
        )
        for staff in staffs
    ]
    if notifications:
        NotificationStaffs.objects.bulk_create(notifications)
    return len(notifications)


def send_staff_notification_emails(staffs, *, sender_name, title, message, fail_silently=True):
    recipients = []
    for staff in staffs:
        email = (
            getattr(staff.admin, "notification_email", "")
            or getattr(staff.admin, "email", "")
            or ""
        ).strip()
        if email:
            recipients.append(email)

    return _dispatch_notification_emails(
        recipients,
        sender_name=sender_name,
        title=title,
        message=message,
        fail_silently=fail_silently,
    )


def create_hod_notifications(hods, *, sender_name, title, message):
    notifications = [
        NotificationHOD(
            hod_id=hod,
            sender_name=sender_name,
            title=title,
            message=message,
        )
        for hod in hods
    ]
    if notifications:
        NotificationHOD.objects.bulk_create(notifications)
    return len(notifications)


def send_hod_notification_emails(hods, *, sender_name, title, message, fail_silently=True):
    recipients = []
    for hod in hods:
        email = (
            getattr(hod.admin, "notification_email", "")
            or getattr(hod.admin, "email", "")
            or ""
        ).strip()
        if email:
            recipients.append(email)

    return _dispatch_notification_emails(
        recipients,
        sender_name=sender_name,
        title=title,
        message=message,
        fail_silently=fail_silently,
    )


def send_user_notification_emails(users: Iterable[CustomUser], *, sender_name: str, title: str, message: str, fail_silently: bool = True) -> int:
    """Send notification email directly to CustomUser instances."""
    recipients = []
    for user in users:
        email = (
            getattr(user, "notification_email", "")
            or getattr(user, "email", "")
            or ""
        ).strip()
        if email:
            recipients.append(email)

    return _dispatch_notification_emails(
        recipients,
        sender_name=sender_name,
        title=title,
        message=message,
        fail_silently=fail_silently,
    )
