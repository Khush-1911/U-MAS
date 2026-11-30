from django.test import TestCase
from django.urls import reverse

from student_management_app.models import ClassModel, CustomUser, Department, Institution, SemesterModel, Staffs, Subjects


class SuperuserStudentManagementTests(TestCase):
    def setUp(self):
        self.institution = Institution.objects.create(
            name="Institution A", address="Address", contact_email="contact@example.com"
        )
        self.superuser = CustomUser.objects.create_user(
            username="superuser@example.com", email="superuser@example.com", password="pass12345",
            user_type="4", institution=self.institution,
        )
        self.student_user = CustomUser.objects.create_user(
            username="student@example.com", email="student@example.com", password="pass12345",
            user_type="3", first_name="Original", last_name="Student", institution=self.institution,
        )
        self.department = Department.objects.create(department_name="Engineering", institution=self.institution)
        self.semester = SemesterModel.objects.create(semester_start_date="2026-01-01", semester_end_date="2026-06-30")
        self.class_obj = ClassModel.objects.create(class_name="Engineering A", department=self.department, semester=self.semester)
        self.mentor_user = CustomUser.objects.create_user(
            username="mentor@example.com", email="mentor@example.com", password="pass12345", user_type="2", institution=self.institution,
        )
        self.mentor = self.mentor_user.staffs
        Subjects.objects.create(subject_name="Foundations", class_id=self.class_obj, staff_id=self.mentor_user)
        self.client.force_login(self.superuser)

    def test_superuser_can_open_and_update_student(self):
        student = self.student_user.students
        edit_url = reverse("superuser_edit_student", args=[student.id])

        self.assertEqual(self.client.get(reverse("superuser_manage_students")).status_code, 200)
        self.assertEqual(self.client.get(edit_url).status_code, 200)
        response = self.client.post(edit_url, {
            "first_name": "Updated", "last_name": "Student", "email": "updated@example.com",
            "address": "New address", "gender": "Other", "department_id": self.department.id,
            "class_id": self.class_obj.id, "mentor_id": self.mentor.id,
        })

        self.assertRedirects(response, reverse("superuser_manage_students"))
        self.student_user.refresh_from_db()
        student.refresh_from_db()
        self.assertEqual(self.student_user.email, "updated@example.com")
        self.assertEqual(student.address, "New address")
        self.assertEqual(student.class_id, self.class_obj)
        self.assertEqual(student.mentor, self.mentor)

    def test_superuser_cannot_edit_student_from_another_institution(self):
        other_institution = Institution.objects.create(
            name="Institution B", address="Address", contact_email="other@example.com"
        )
        other_student = CustomUser.objects.create_user(
            username="otherstudent@example.com", email="otherstudent@example.com", password="pass12345",
            user_type="3", institution=other_institution,
        ).students

        response = self.client.get(reverse("superuser_edit_student", args=[other_student.id]))
        self.assertEqual(response.status_code, 404)
