from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from student_management_app.brevo_service import (
    BrevoAPIError,
    get_brevo_api_key,
    get_brevo_sender,
    send_brevo_email,
)


class Command(BaseCommand):
    help = (
        "Check that Brevo email delivery works from this server. By default the "
        "request runs in Brevo sandbox mode: it is fully validated but no email "
        "is delivered. Pass --send to deliver a real test email."
    )

    def add_arguments(self, parser):
        parser.add_argument("--to", default="sandbox-check@example.com", help="Recipient address.")
        parser.add_argument("--send", action="store_true", help="Actually deliver the email.")

    def handle(self, *args, **options):
        self.stdout.write(f"EMAIL_BACKEND      : {settings.EMAIL_BACKEND}")
        for problem in getattr(settings, "EMAIL_CONFIG_PROBLEMS", []):
            self.stdout.write(self.style.WARNING(f"Config problem     : {problem}"))
        api_key = get_brevo_api_key()
        if not api_key:
            raise CommandError("BREVO_API_KEY is not set in this environment.")
        self.stdout.write(f"BREVO_API_KEY      : set ({len(api_key)} chars)")
        if not api_key.startswith("xkeysib-"):
            self.stdout.write(self.style.WARNING(
                "API key does not start with 'xkeysib-'. Use a v3 API key, not an SMTP key."
            ))
        sender = get_brevo_sender()
        self.stdout.write(f"Sender             : {sender['name']} <{sender['email']}>")
        if settings.EMAIL_BACKEND != "student_management_app.brevo_backend.BrevoEmailBackend":
            self.stdout.write(self.style.WARNING(
                "EMAIL_BACKEND is not the Brevo backend, so the app will not use Brevo."
            ))

        extra = None if options["send"] else {"headers": {"X-Sib-Sandbox": "drop"}}
        try:
            send_brevo_email(
                recipients=[options["to"]],
                subject="U-MAS Brevo delivery check",
                text_content="If you can read this, U-MAS email delivery through Brevo works.",
                extra_payload=extra,
            )
        except BrevoAPIError as exc:
            raise CommandError(str(exc))
        except Exception as exc:
            raise CommandError(f"Could not reach Brevo: {exc}")

        mode = f"sent to {options['to']}" if options["send"] else "accepted in sandbox mode (nothing delivered)"
        self.stdout.write(self.style.SUCCESS(f"OK: Brevo {mode}."))
