import email.utils
import logging
from collections import OrderedDict
from typing import Dict, List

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
            logger.error(msg)
            if not self.fail_silently:
                raise ValueError(msg)
            return 0

        default_sender = get_brevo_sender()

        # Messages that differ only by their single recipient (a notification
        # fanned out one-per-person) are grouped and sent as one Brevo request
        # with per-recipient message versions.  Everything else is sent as-is.
        groups: "OrderedDict[tuple, Dict]" = OrderedDict()
        for index, message in enumerate(email_messages):
            recipients = [r for r in message.to if r and r.strip()]
            if not recipients:
                continue

            sender_name, sender_email = self._sender_for(message, default_sender)
            html_content = self._html_for(message, sender_name)
            text_content = message.body or None
            cc = list(getattr(message, "cc", []) or [])
            bcc = list(getattr(message, "bcc", []) or [])
            reply_to = list(getattr(message, "reply_to", []) or [])

            groupable = len(recipients) == 1 and not cc and not bcc
            if groupable:
                key = ("group", message.subject, html_content, text_content, sender_name, sender_email, tuple(reply_to))
            else:
                key = ("single", index)

            group = groups.setdefault(
                key,
                {
                    "recipients": [],
                    "count": 0,
                    "subject": message.subject,
                    "html": html_content,
                    "text": text_content,
                    "sender_name": sender_name,
                    "sender_email": sender_email,
                    "cc": cc,
                    "bcc": bcc,
                    "reply_to": reply_to,
                    "individual": groupable,
                },
            )
            group["recipients"].extend(recipients)
            group["count"] += 1

        num_sent = 0
        for group in groups.values():
            extra_payload = {}
            if group["cc"]:
                extra_payload["cc"] = [{"email": e} for e in group["cc"]]
            if group["bcc"]:
                extra_payload["bcc"] = [{"email": e} for e in group["bcc"]]
            if group["reply_to"]:
                _, reply_email = email.utils.parseaddr(group["reply_to"][0])
                if reply_email:
                    extra_payload["replyTo"] = {"email": reply_email}

            try:
                success = send_brevo_email(
                    recipients=group["recipients"],
                    subject=group["subject"],
                    html_content=group["html"],
                    text_content=group["text"],
                    sender_name=group["sender_name"],
                    sender_email=group["sender_email"],
                    fail_silently=self.fail_silently,
                    individual=group["individual"],
                    extra_payload=extra_payload or None,
                )
            except Exception:
                if not self.fail_silently:
                    raise
                success = False
            if success:
                num_sent += group["count"]

        return num_sent

    @staticmethod
    def _sender_for(message: EmailMessage, default_sender: Dict[str, str]):
        sender_name = default_sender["name"]
        sender_email = default_sender["email"]
        if message.from_email:
            parsed_name, parsed_email = email.utils.parseaddr(message.from_email)
            if parsed_email:
                sender_email = parsed_email
            if parsed_name:
                sender_name = parsed_name
        return sender_name, sender_email

    @staticmethod
    def _html_for(message: EmailMessage, sender_name: str):
        if isinstance(message, EmailMultiAlternatives):
            for alt_content, alt_mimetype in message.alternatives:
                if alt_mimetype == "text/html":
                    return alt_content
        if getattr(message, "content_subtype", "") == "html":
            return message.body
        if message.body:
            return render_notification_email_html(
                title=message.subject,
                sender_name=sender_name,
                message=message.body,
            )
        return None
