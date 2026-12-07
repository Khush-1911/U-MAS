from datetime import date

from django.test import Client, TestCase
from django.urls import reverse

from student_management_app.dashboard_stats import (
    institution_stats, owner_stats, staff_stats, student_stats,
)
from student_management_app.models import (
    Attendance, AttendanceReport, ClassModel, CustomUser, Department, Institution,
    LeaveReportStaff, LeaveReportStudent, SemesterModel, Subjects,
)


class DashboardStatsTest(TestCase):
    def setUp(self):
        self.client = Client()
        self.inst = Institution.objects.create(name="Alpha College", contact_email="a@a.edu", address="x")
        self.other_inst = Institution.objects.create(name="Beta College", contact_email="b@b.edu", address="y")
        self.dept = Department.objects.create(department_name="Computer Science", institution=self.inst)
        self.semester = SemesterModel.objects.create(
            semester_start_date=date(2026, 1, 1), semester_end_date=date(2026, 6, 30)
        )
        self.cls = ClassModel.objects.create(class_name="CS-A", department=self.dept, semester=self.semester)

        self.staff_user = self._user("staff@a.edu", "2", first_name="Ada", last_name="Lovelace")
        self.staff = self.staff_user.staffs
        self.subject = Subjects.objects.create(subject_name="Algorithms", class_id=self.cls, staff_id=self.staff_user)
        self.subject2 = Subjects.objects.create(subject_name="Databases", class_id=self.cls, staff_id=self.staff_user)

        self.s1_user = self._user("s1@a.edu", "3")
        self.s2_user = self._user("s2@a.edu", "3")
        for user in (self.s1_user, self.s2_user):
            st = user.students
            st.class_id = self.cls
            st.semester_id = self.semester
            st.mentor = self.staff
            st.save()
        self.s1, self.s2 = self.s1_user.students, self.s2_user.students
        # A student at another institution must never be counted for Alpha
        self._user("other@b.edu", "3", institution=self.other_inst)

        # Two sessions of Algorithms, one of Databases
        a1 = Attendance.objects.create(subject_id=self.subject, attendance_date=date(2026, 2, 1), semester_id=self.semester, class_id=self.cls)
        a2 = Attendance.objects.create(subject_id=self.subject, attendance_date=date(2026, 2, 2), semester_id=self.semester, class_id=self.cls)
        a3 = Attendance.objects.create(subject_id=self.subject2, attendance_date=date(2026, 2, 1), semester_id=self.semester, class_id=self.cls)
        for att, s1_present, s2_present in ((a1, True, True), (a2, False, True), (a3, True, False)):
            AttendanceReport.objects.create(attendance_id=att, student_id=self.s1, status=s1_present)
            AttendanceReport.objects.create(attendance_id=att, student_id=self.s2, status=s2_present)

        LeaveReportStudent.objects.create(student_id=self.s1, leave_date="2026-02-03", leave_message="ill", leave_status=1)
        LeaveReportStudent.objects.create(student_id=self.s2, leave_date="2026-02-04", leave_message="trip", leave_status=0)
        LeaveReportStaff.objects.create(staff_id=self.staff, leave_date="2026-02-05", leave_message="conf", leave_status=1)
        LeaveReportStaff.objects.create(staff_id=self.staff, leave_date="2026-02-06", leave_message="conf", leave_status=2)

    def _user(self, email, user_type, institution=None, **extra):
        return CustomUser.objects.create_user(
            username=email, email=email, password="pass12345", user_type=user_type,
            institution=institution or self.inst, **extra
        )

    # ---- aggregation accuracy -------------------------------------------
    def test_institution_stats_are_scoped_and_accurate(self):
        stats = institution_stats(self.inst)
        k = stats["kpis"]
        self.assertEqual(k["student_count"], 2)
        self.assertEqual(k["staff_count"], 1)
        self.assertEqual(k["department_count"], 1)
        self.assertEqual(k["subject_count"], 2)
        self.assertEqual(k["attendance_records"], 6)
        self.assertEqual(k["attendance_rate"], 66.7)  # 4 present of 6
        self.assertEqual(k["pending_leaves"], 1)

        c = stats["charts"]
        self.assertEqual(c["staff_vs_students"]["datasets"][0]["data"], [2, 1])
        self.assertEqual(c["subjects_per_department"]["datasets"][0]["data"], [2])
        self.assertEqual(c["students_per_department"]["datasets"][0]["data"], [2])
        self.assertEqual(c["students_per_subject"]["datasets"][0]["data"], [2, 2])
        faculty = c["faculty_sessions_leaves"]
        self.assertEqual(faculty["labels"], ["Ada Lovelace"])
        self.assertEqual(faculty["datasets"][0]["data"], [3])  # sessions taken
        self.assertEqual(faculty["datasets"][1]["data"], [1])  # approved leaves only
        per_class = {d["label"]: d["data"] for d in c["class_attendance_leaves"]["datasets"]}
        self.assertEqual(per_class, {"Present": [4], "Absent": [2], "Approved leaves": [1]})

    def test_owner_stats_per_institution(self):
        stats = owner_stats()
        self.assertEqual(stats["kpis"]["institution_count"], 2)
        self.assertEqual(stats["kpis"]["student_count"], 3)
        chart = stats["charts"]["students_by_institution"]
        self.assertEqual(chart["labels"], ["Alpha College", "Beta College"])
        self.assertEqual(chart["datasets"][0]["data"], [2, 1])

    def test_staff_stats(self):
        stats = staff_stats(self.staff)
        k = stats["kpis"]
        self.assertEqual((k["students_count"], k["subject_count"], k["attendance_count"], k["leave_count"]), (2, 2, 3, 1))
        self.assertEqual(stats["lists"]["subjects"], [
            {"name": "Algorithms", "sessions": 2}, {"name": "Databases", "sessions": 1},
        ])
        self.assertEqual(k["mentee_attendance_rate"], 66.7)

    def test_student_stats(self):
        stats = student_stats(self.s1)
        k = stats["kpis"]
        self.assertEqual((k["total_attendance"], k["attendance_present"], k["attendance_absent"]), (3, 2, 1))
        self.assertEqual(k["attendance_present_percentage"], 66.7)
        self.assertEqual(k["subjects"], 2)
        self.assertEqual(stats["lists"]["subjects"], [
            {"name": "Algorithms", "present": 1, "absent": 1},
            {"name": "Databases", "present": 1, "absent": 0},
        ])

    # ---- views and live endpoint -----------------------------------------
    def test_superuser_dashboard_embeds_chart_data(self):
        self._user("root@a.edu", "4")
        self.client.login(username="root@a.edu", password="pass12345")
        response = self.client.get(reverse("superuser_home"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'id="umas-dashboard-stats"')
        self.assertContains(response, 'data-chart="faculty_sessions_leaves"')
        self.assertNotContains(response, "=;")  # the old empty `var x=;` bug

    def test_endpoint_requires_login(self):
        response = self.client.get(reverse("dashboard_stats_api"))
        self.assertEqual(response.status_code, 401)

    def test_endpoint_returns_role_stats(self):
        self.client.login(username="s1@a.edu", password="pass12345")
        data = self.client.get(reverse("dashboard_stats_api")).json()
        self.assertEqual(data["scope"], "student")
        self.assertEqual(data["kpis"]["attendance_present"], 2)

        # A new mark shows up on the next poll
        att = Attendance.objects.create(subject_id=self.subject2, attendance_date=date(2026, 2, 9), semester_id=self.semester, class_id=self.cls)
        AttendanceReport.objects.create(attendance_id=att, student_id=self.s1, status=True)
        data = self.client.get(reverse("dashboard_stats_api")).json()
        self.assertEqual(data["kpis"]["attendance_present"], 3)

    def test_endpoint_refuses_other_scopes(self):
        self.client.login(username="s1@a.edu", password="pass12345")
        response = self.client.get(reverse("dashboard_stats_api"), {"scope": "institution"})
        self.assertEqual(response.status_code, 403)

    def test_every_dashboard_renders(self):
        hod_user = self._user("hod@a.edu", "7")
        hod_user.hod.department = self.dept
        hod_user.hod.save()
        for email, utype, url in (
            ("owner@a.edu", "1", "owner_home"),
            ("root2@a.edu", "4", "superuser_home"),
            ("pr@a.edu", "5", "principal_home"),
            ("ca@a.edu", "6", "collegeadmin_home"),
        ):
            self._user(email, utype)
        for email, url in (
            ("owner@a.edu", "owner_home"), ("root2@a.edu", "superuser_home"), ("pr@a.edu", "principal_home"),
            ("ca@a.edu", "collegeadmin_home"), ("hod@a.edu", "department_hod_home"),
            ("staff@a.edu", "staff_home"), ("s1@a.edu", "student_home"),
        ):
            self.client.login(username=email, password="pass12345")
            response = self.client.get(reverse(url))
            self.assertEqual(response.status_code, 200, url)
            self.assertContains(response, 'id="umas-dashboard-stats"', msg_prefix=url)
            api = self.client.get(reverse("dashboard_stats_api"), {"scope": response.context["dashboard_stats"]["scope"]})
            self.assertEqual(api.status_code, 200, url)
            self.client.logout()
