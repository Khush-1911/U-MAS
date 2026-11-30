import email.utils
import logging
from typing import List

from django.conf import settings
from django.core.mail.backends.base import BaseEmailBackend
from django.core.mail.message import EmailMessage, EmailMultiAlternatives

from student_management_app.brevo_service import (
    get_brevo_sender,
    is_brevo_configured,
    render_notification_email_html,
    send_brevo_email,
)

logger = logging.getLogger(__name__)


class BrevoEmailBackend(BaseEmailBackend):
    """
    Custom Django EmailBackend that dispatches emails via Brevo (Sendinblue) REST API.
    """

    def __init__(self, fail_silently=False, **kwargs):
        super().__init__(fail_silently=fail_silently, **kwargs)

    def send_messages(self, email_messages: List[EmailMessage]) -> int:
        """
        Send one or more EmailMessage objects via Brevo.
        Returns the number of successfully delivered messages.
        """
        if not email_messages:
            return 0

        if not is_brevo_configured():
            msg = "BrevoEmailBackend cannot send email: BREVO_API_KEY or BREVO_SENDER_EMAIL is missing."
            logger.warning(msg)
            if not self.fail_silently:
                raise ValueError(msg)
            return 0

        num_sent = 0
        default_sender = get_brevo_sender()

        for message in email_messages:
            recipients = list(message.to)
            if not recipients:
                continue

            # Parse sender details from message.from_email if present
            sender_name = default_sender["name"]
            sender_email = default_sender["email"]

            if message.from_email:
                parsed_name, parsed_email = email.utils.parseaddr(message.from_email)
                if parsed_email:
                    sender_email = parsed_email
                if parsed_name:
                    sender_name = parsed_name

            # Extract HTML body if available
            html_content = None
            if isinstance(message, EmailMultiAlternatives):
                for alt_content, alt_mimetype in message.alternatives:
                    if alt_mimetype == "text/html":
                        html_content = alt_content
                        break

            # Fallback to generating nice HTML if only plain text provided
            if not html_content and message.body:
                html_content = render_notification_email_html(
                    title=message.subject,
                    sender_name=sender_name,
                    message=message.body,
                )

            try:
                success = send_brevo_email(
                    recipients=recipients,
                    subject=message.subject,
                    html_content=html_content,
                    text_content=message.body,
                    sender_name=sender_name,
                    sender_email=sender_email,
                    fail_silently=self.fail_silently,
                )
                if success:
                    num_sent += 1
            except Exception as exc:
                if not self.fail_silently:
                    raise
                logger.error("BrevoEmailBackend failed to deliver email: %s", exc)

        return num_sent
