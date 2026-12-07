"""Pick the outgoing-email backend from environment variables.

Kept free of Django imports so settings.py can use it before Django is set up.
"""
from typing import List, Mapping, Tuple

BREVO_BACKEND = "student_management_app.brevo_backend.BrevoEmailBackend"
SMTP_BACKEND = "django.core.mail.backends.smtp.EmailBackend"
FILE_BACKEND = "django.core.mail.backends.filebased.EmailBackend"

# Backends that accept a message without delivering it to anybody.
NON_DELIVERING_BACKENDS = {
    FILE_BACKEND,
    "django.core.mail.backends.console.EmailBackend",
    "django.core.mail.backends.locmem.EmailBackend",
    "django.core.mail.backends.dummy.EmailBackend",
}


def resolve_email_backend(env: Mapping[str, str], debug: bool) -> Tuple[str, List[str]]:
    """Return (EMAIL_BACKEND, problems) for the given environment.

    * With BREVO_API_KEY set, mail goes through the Brevo HTTPS API.  A leftover
      EMAIL_BACKEND=smtp (from the old SMTP-relay setup) is ignored, because
      Render blocks outbound SMTP ports and those messages never leave the
      server.  Set EMAIL_FORCE_SMTP=true to really use SMTP.
    * Without BREVO_API_KEY, mail is written to files.  That is fine in
      development but means no email is delivered in production, so it is
      reported as a problem when DEBUG is off.
    """
    problems: List[str] = []
    api_key = (env.get("BREVO_API_KEY") or "").strip()
    explicit = (env.get("EMAIL_BACKEND") or "").strip()
    force_smtp = (env.get("EMAIL_FORCE_SMTP") or "").strip().lower() == "true"

    default = BREVO_BACKEND if api_key else FILE_BACKEND
    backend = explicit or default

    if backend == SMTP_BACKEND and api_key and not force_smtp:
        problems.append(
            "EMAIL_BACKEND is set to the SMTP backend but BREVO_API_KEY is also set; "
            "using the Brevo HTTPS API instead (Render blocks outbound SMTP). "
            "Remove the EMAIL_BACKEND environment variable, or set EMAIL_FORCE_SMTP=true to keep SMTP."
        )
        backend = BREVO_BACKEND

    if not debug and backend in NON_DELIVERING_BACKENDS:
        if not api_key and not explicit:
            problems.append(
                "BREVO_API_KEY is not set, so outgoing email is written to files and never delivered. "
                "Set BREVO_API_KEY (a Brevo v3 API key, starting with 'xkeysib-') in the hosting "
                "environment, e.g. Render dashboard > Environment."
            )
        else:
            problems.append(
                f"EMAIL_BACKEND is {backend}, which does not deliver email. "
                "Remove the EMAIL_BACKEND environment variable to use Brevo."
            )

    return backend, problems
