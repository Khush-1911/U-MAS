import logging

from django.apps import AppConfig

logger = logging.getLogger("student_management_app.email")


class StudentManagementAppConfig(AppConfig):
    default_auto_field = 'django.db.models.AutoField'
    name = 'student_management_app'

    def ready(self):
        from django.conf import settings

        for problem in getattr(settings, "EMAIL_CONFIG_PROBLEMS", []):
            logger.warning("Email configuration: %s", problem)
