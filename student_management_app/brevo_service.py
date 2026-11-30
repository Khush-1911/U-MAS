import base64
import html
import json
import logging
from typing import Any, Dict, List, Optional, Tuple, Union

from django.conf import settings
import requests

logger = logging.getLogger(__name__)

BREVO_API_URL = "https://api.brevo.com/v3/smtp/email"


def get_brevo_api_key() -> str:
    """Extract clean Brevo API key handling raw xkeysib keys, JSON, or base64 JSON."""
    raw_key = getattr(settings, "BREVO_API_KEY", "") or ""
    raw_key = str(raw_key).strip()
    if not raw_key:
        return ""

    # Check if base64 encoded
    try:
        decoded_bytes = base64.b64decode(raw_key)
        decoded_str = decoded_bytes.decode("utf-8")
        parsed = json.loads(decoded_str)
        if isinstance(parsed, dict):
            key = parsed.get("api_key") or parsed.get("apiKey")
            if key:
                return str(key).strip()
    except Exception:
        pass

    # Check if direct JSON string
    try:
        parsed = json.loads(raw_key)
        if isinstance(parsed, dict):
            key = parsed.get("api_key") or parsed.get("apiKey")
            if key:
                return str(key).strip()
    except Exception:
        pass

    return raw_key


def get_brevo_sender() -> Dict[str, str]:
    """Return configured sender name and email for Brevo."""
    sender_email = getattr(settings, "BREVO_SENDER_EMAIL", "") or "umas.notitification@gmail.com"
    sender_name = getattr(settings, "BREVO_SENDER_NAME", "") or "U-MAS University"
    return {
        "email": sender_email.strip(),
        "name": sender_name.strip(),
    }


def is_brevo_configured() -> bool:
    """Return True if Brevo API key and sender email are set."""
    return bool(get_brevo_api_key() and get_brevo_sender()["email"])


def render_notification_email_html(
    *,
    title: str,
    sender_name: str,
    message: str,
    action_url: Optional[str] = None,
) -> str:
    """Render an HTML email for official campus notices and notifications."""
    safe_title = html.escape(title or "Campus Notification")
    safe_sender = html.escape(sender_name or "Administration")
    safe_message = html.escape(message or "").replace("\n", "<br>")

    action_button_html = ""
    if action_url:
        safe_url = html.escape(action_url)
        action_button_html = f"""
        <div style="text-align: center; margin: 32px 0 16px;">
          <a href="{safe_url}" style="background-color: #4f46e5; color: #ffffff; padding: 12px 24px; font-size: 14px; font-weight: 700; text-decoration: none; border-radius: 8px; display: inline-block;">
            Open in U-MAS
          </a>
        </div>
        """

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>{safe_title}</title>
</head>
<body style="font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, Helvetica, Arial, sans-serif; background-color: #f1f5f9; padding: 24px; margin: 0; color: #0f172a;">
  <div style="max-width: 600px; margin: 0 auto; background: #ffffff; border-radius: 16px; overflow: hidden; border: 1px solid #e2e8f0; box-shadow: 0 4px 6px -1px rgba(0, 0, 0, 0.05);">
    
    <!-- Header -->
    <div style="background: linear-gradient(135deg, #4f46e5 0%, #312e81 100%); padding: 32px 28px; text-align: center; color: #ffffff;">
      <h1 style="margin: 0; font-size: 24px; font-weight: 800; letter-spacing: -0.025em; color: #ffffff;">U-MAS University</h1>
      <p style="margin: 6px 0 0; font-size: 13px; font-weight: 500; color: #c7d2fe; text-transform: uppercase; letter-spacing: 0.05em;">Official Campus Communication</p>
    </div>

    <!-- Content -->
    <div style="padding: 32px 28px;">
      <!-- Title Badge -->
      <div style="margin-bottom: 20px; padding-bottom: 16px; border-bottom: 1px solid #f1f5f9;">
        <span style="display: inline-block; font-size: 11px; text-transform: uppercase; font-weight: 700; color: #4f46e5; letter-spacing: 0.05em; margin-bottom: 6px;">Notice / Announcement</span>
        <h2 style="margin: 0; font-size: 20px; font-weight: 700; line-height: 1.3; color: #0f172a;">{safe_title}</h2>
      </div>

      <!-- Sender Badge -->
      <div style="margin-bottom: 24px; padding: 10px 14px; background-color: #f8fafc; border-radius: 8px; border-left: 4px solid #4f46e5; display: flex; align-items: center;">
        <span style="font-size: 12px; color: #64748b; font-weight: 600;">Issued by:</span>
        <span style="font-size: 13px; color: #1e293b; font-weight: 700; margin-left: 6px;">{safe_sender}</span>
      </div>

      <!-- Message Body -->
      <div style="font-size: 15px; line-height: 1.7; color: #334155; margin-bottom: 24px; background: #fafafa; padding: 20px; border-radius: 12px; border: 1px solid #f1f5f9;">
        {safe_message}
      </div>

      {action_button_html}

      <!-- Footer Info -->
      <div style="margin-top: 32px; padding-top: 20px; border-top: 1px solid #f1f5f9; text-align: center;">
        <p style="margin: 0 0 6px; font-size: 12px; color: #64748b; line-height: 1.5;">
          This message was sent to your registered U-MAS institutional notification address.
        </p>
        <p style="margin: 0; font-size: 11px; color: #94a3b8;">
          &copy; U-MAS University Management System. All rights reserved.
        </p>
      </div>
    </div>
  </div>
</body>
</html>"""


def send_brevo_email(
    recipients: Union[str, List[str]],
    subject: str,
    html_content: Optional[str] = None,
    text_content: Optional[str] = None,
    sender_name: Optional[str] = None,
    sender_email: Optional[str] = None,
    fail_silently: bool = False,
    timeout: int = 15,
) -> bool:
    """
    Send a transactional email using the Brevo (Sendinblue) v3 REST API.
    
    Args:
        recipients: Single email string or list of recipient email strings.
        subject: Email subject line.
        html_content: HTML body of the email.
        text_content: Plain text fallback body.
        sender_name: Optional custom sender name.
        sender_email: Optional custom sender email.
        fail_silently: Whether to swallow exceptions or re-raise.
        timeout: HTTP request timeout in seconds.
        
    Returns:
        bool: True if Brevo accepted the email, False otherwise.
    """
    api_key = get_brevo_api_key()
    if not api_key:
        msg = "Brevo API key is not configured (BREVO_API_KEY is empty)."
        logger.warning(msg)
        if not fail_silently:
            raise ValueError(msg)
        return False

    default_sender = get_brevo_sender()
    sender_payload = {
        "name": (sender_name or default_sender["name"]).strip(),
        "email": (sender_email or default_sender["email"]).strip(),
    }

    if isinstance(recipients, str):
        recipients_list = [r.strip() for r in recipients.split(",") if r.strip()]
    else:
        recipients_list = [r.strip() for r in recipients if r and r.strip()]

    if not recipients_list:
        logger.warning("No recipient email addresses provided to send_brevo_email.")
        return False

    to_payload = [{"email": email} for email in recipients_list]

    if not html_content and text_content:
        html_content = render_notification_email_html(
            title=subject,
            sender_name=sender_payload["name"],
            message=text_content,
        )

    if not text_content and html_content:
        text_content = subject

    payload = {
        "sender": sender_payload,
        "to": to_payload,
        "subject": subject,
        "htmlContent": html_content,
        "textContent": text_content,
    }

    headers = {
        "accept": "application/json",
        "api-key": api_key,
        "content-type": "application/json",
    }

    try:
        response = requests.post(
            BREVO_API_URL,
            headers=headers,
            json=payload,
            timeout=timeout,
        )

        if response.status_code in (200, 201, 202):
            logger.info(
                "Brevo email sent successfully to %d recipient(s). Subject: '%s'",
                len(recipients_list),
                subject,
            )
            return True

        error_msg = (
            f"Brevo API error (HTTP {response.status_code}): {response.text}"
        )
        logger.error(error_msg)
        if not fail_silently:
            raise requests.exceptions.HTTPError(error_msg, response=response)
        return False

    except Exception as exc:
        logger.error("Failed to send email via Brevo API: %s", exc)
        if not fail_silently:
            raise
        return False
