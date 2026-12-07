"""Dashboard statistics for every role.

Each ``*_stats`` function returns one JSON-serialisable dict:

    {
      "scope": "<scope name>",          # which dashboard the numbers belong to
      "generated_at": "<ISO timestamp>",
      "kpis":   {"key": number, ...},    # bound to [data-stat="key"] elements
      "charts": {"key": {"type", "labels", "datasets": [{"label", "data"}]}},
      "lists":  {...},                   # extra series for custom widgets
    }

The dashboards render this dict server-side (json_script) and
``static/ui/umas-live.js`` refreshes it from ``dashboard_stats_api`` while the
page is open, so the numbers on screen always come from the same queries.

All queries aggregate in the database (no per-row loops).
"""
from django.db.models import Count, Q
from django.utils import timezone

from student_management_app.models import (
    Attendance, AttendanceReport, ClassModel, Department, HOD, Institution,
    LeaveReportStaff, LeaveReportStudent, NotificationHOD, Staffs, Students,
    Subjects,
)

LEAVE_PENDING = 0
LEAVE_APPROVED = 1

MAX_SUBJECT_BARS = 12


def _person_name(first, last, username):
    full = ("%s %s" % (first or "", last or "")).strip()
    return full or username or ""


def _percent(part, whole):
    return round(part * 100.0 / whole, 1) if whole else 0


def _grouped(queryset, field):
    """{field value: row count} using a single GROUP BY query."""
    return dict(
        queryset.order_by().values(field).annotate(n=Count("id")).values_list(field, "n")
    )


def _chart(chart_type, labels, datasets, **extra):
    chart = {"type": chart_type, "labels": list(labels), "datasets": datasets}
    chart.update(extra)
    return chart


def _dataset(label, data):
    return {"label": label, "data": list(data)}


def _payload(scope, kpis, charts=None, lists=None):
    return {
        "scope": scope,
        "generated_at": timezone.now().isoformat(),
        "kpis": kpis,
        "charts": charts or {},
        "lists": lists or {},
    }


def _attendance_split(reports):
    totals = reports.aggregate(
        total=Count("id"),
        present=Count("id", filter=Q(status=True)),
    )
    total = totals["total"] or 0
    present = totals["present"] or 0
    return total, present, total - present


# --------------------------------------------------------------------------
# Owner: whole platform
# --------------------------------------------------------------------------
def owner_stats():
    institutions = list(Institution.objects.order_by("name").values("id", "name"))
    students_by_inst = _grouped(Students.objects.all(), "admin__institution")
    staff_by_inst = _grouped(Staffs.objects.all(), "admin__institution")
    labels = [i["name"] for i in institutions]

    kpis = {
        "institution_count": len(institutions),
        "student_count": Students.objects.count(),
        "staff_count": Staffs.objects.count(),
        "department_count": Department.objects.count(),
    }
    charts = {
        "students_by_institution": _chart(
            "doughnut", labels,
            [_dataset("Students", [students_by_inst.get(i["id"], 0) for i in institutions])],
        ),
        "staff_by_institution": _chart(
            "bar", labels,
            [_dataset("Staff", [staff_by_inst.get(i["id"], 0) for i in institutions])],
        ),
    }
    return _payload("owner", kpis, charts)


# --------------------------------------------------------------------------
# Superuser / institution admin (hod_template home)
# --------------------------------------------------------------------------
def institution_stats(institution):
    students = Students.objects.filter(admin__institution=institution)
    staffs = Staffs.objects.filter(admin__institution=institution)
    subjects = Subjects.objects.filter(class_id__department__institution=institution)
    departments = list(
        Department.objects.filter(institution=institution)
        .order_by("department_name").values("id", "department_name")
    )
    reports = AttendanceReport.objects.filter(student_id__admin__institution=institution)
    total_reports, present_reports, _ = _attendance_split(reports)

    student_count = students.count()
    staff_count = staffs.count()
    pending_leaves = (
        LeaveReportStudent.objects.filter(student_id__admin__institution=institution, leave_status=LEAVE_PENDING).count()
        + LeaveReportStaff.objects.filter(staff_id__admin__institution=institution, leave_status=LEAVE_PENDING).count()
    )
    kpis = {
        "student_count": student_count,
        "staff_count": staff_count,
        "department_count": len(departments),
        "subject_count": subjects.count(),
        "attendance_rate": _percent(present_reports, total_reports),
        "attendance_records": total_reports,
        "pending_leaves": pending_leaves,
    }

    # Subjects and students per department
    subj_by_dept = _grouped(subjects, "class_id__department")
    stud_by_dept = _grouped(
        Students.objects.filter(class_id__department__institution=institution), "class_id__department"
    )
    dept_labels = [d["department_name"] for d in departments]

    # Students enrolled per subject (= students in the subject's class)
    stud_by_class = _grouped(
        Students.objects.filter(class_id__department__institution=institution), "class_id"
    )
    subject_rows = [
        {
            "label": "%s (%s)" % (s["subject_name"], s["class_id__class_name"]) if s["class_id__class_name"] else s["subject_name"],
            "n": stud_by_class.get(s["class_id"], 0),
        }
        for s in subjects.order_by("subject_name").values("subject_name", "class_id", "class_id__class_name")
    ]
    subject_rows.sort(key=lambda r: (-r["n"], r["label"]))
    subject_rows = subject_rows[:MAX_SUBJECT_BARS]

    # Faculty: sessions taken vs approved leaves
    staff_rows = list(
        staffs.order_by("admin__first_name", "admin__last_name", "admin__username")
        .values("id", "admin_id", "admin__first_name", "admin__last_name", "admin__username")
    )
    sessions_by_user = _grouped(
        Attendance.objects.filter(subject_id__staff_id__in=[s["admin_id"] for s in staff_rows]),
        "subject_id__staff_id",
    )
    leaves_by_staff = _grouped(
        LeaveReportStaff.objects.filter(staff_id__in=[s["id"] for s in staff_rows], leave_status=LEAVE_APPROVED),
        "staff_id",
    )

    # Students: present / absent marks and approved leaves per class
    classes = list(
        ClassModel.objects.filter(department__institution=institution)
        .order_by("department__department_name", "class_name")
        .values("id", "class_name", "department__department_name")
    )
    marks_by_class = {
        row["student_id__class_id"]: row
        for row in reports.order_by().values("student_id__class_id").annotate(
            present=Count("id", filter=Q(status=True)),
            absent=Count("id", filter=Q(status=False)),
        )
    }
    leaves_by_class = _grouped(
        LeaveReportStudent.objects.filter(student_id__admin__institution=institution, leave_status=LEAVE_APPROVED),
        "student_id__class_id",
    )

    charts = {
        "staff_vs_students": _chart("doughnut", ["Students", "Faculty"], [_dataset("People", [student_count, staff_count])]),
        "subjects_per_department": _chart(
            "doughnut", dept_labels, [_dataset("Subjects", [subj_by_dept.get(d["id"], 0) for d in departments])]
        ),
        "students_per_department": _chart(
            "doughnut", dept_labels, [_dataset("Students", [stud_by_dept.get(d["id"], 0) for d in departments])]
        ),
        "students_per_subject": _chart(
            "horizontalBar", [r["label"] for r in subject_rows], [_dataset("Students", [r["n"] for r in subject_rows])]
        ),
        "faculty_sessions_leaves": _chart(
            "bar",
            [_person_name(s["admin__first_name"], s["admin__last_name"], s["admin__username"]) for s in staff_rows],
            [
                _dataset("Sessions taken", [sessions_by_user.get(s["admin_id"], 0) for s in staff_rows]),
                _dataset("Approved leaves", [leaves_by_staff.get(s["id"], 0) for s in staff_rows]),
            ],
        ),
        "class_attendance_leaves": _chart(
            "bar",
            ["%s (%s)" % (c["class_name"], c["department__department_name"]) for c in classes],
            [
                _dataset("Present", [marks_by_class.get(c["id"], {}).get("present", 0) for c in classes]),
                _dataset("Absent", [marks_by_class.get(c["id"], {}).get("absent", 0) for c in classes]),
                _dataset("Approved leaves", [leaves_by_class.get(c["id"], 0) for c in classes]),
            ],
        ),
    }
    return _payload("institution", kpis, charts)


# --------------------------------------------------------------------------
# Principal / College admin
# --------------------------------------------------------------------------
def principal_stats(institution):
    return _payload("principal", {
        "student_count": Students.objects.filter(admin__institution=institution).count(),
        "staff_count": Staffs.objects.filter(admin__institution=institution).count(),
        "department_count": Department.objects.filter(institution=institution).count(),
    })


def collegeadmin_stats(institution):
    return _payload("collegeadmin", {
        "student_count": Students.objects.filter(admin__institution=institution).count(),
        "staff_count": Staffs.objects.filter(admin__institution=institution).count(),
    })


# --------------------------------------------------------------------------
# Department HOD
# --------------------------------------------------------------------------
def department_hod_stats(hod_profile, staff_count):
    department = hod_profile.department
    return _payload("department_hod", {
        "student_count": Students.objects.filter(class_id__department=department).count(),
        "staff_count": staff_count,
        # Same population as the Peer HODs directory
        "other_hods_count": HOD.objects.exclude(admin=hod_profile.admin).count(),
        "unread_notifications_count": NotificationHOD.objects.filter(hod_id=hod_profile, is_read=False).count(),
    })


# --------------------------------------------------------------------------
# Staff (faculty)
# --------------------------------------------------------------------------
def staff_stats(staff):
    subjects = list(
        Subjects.objects.filter(staff_id=staff.admin_id)
        .order_by("subject_name").values("id", "subject_name", "class_id__class_name")
    )
    sessions_by_subject = _grouped(
        Attendance.objects.filter(subject_id__in=[s["id"] for s in subjects]), "subject_id"
    )
    mentees = list(
        Students.objects.filter(mentor=staff)
        .order_by("admin__first_name", "admin__last_name", "admin__username")
        .values("id", "admin__first_name", "admin__last_name", "admin__username")
    )
    marks = {
        row["student_id"]: row
        for row in AttendanceReport.objects.filter(student_id__in=[m["id"] for m in mentees])
        .order_by().values("student_id").annotate(
            present=Count("id", filter=Q(status=True)),
            absent=Count("id", filter=Q(status=False)),
        )
    }

    subject_labels = [s["subject_name"] for s in subjects]
    subject_sessions = [sessions_by_subject.get(s["id"], 0) for s in subjects]
    mentee_names = [_person_name(m["admin__first_name"], m["admin__last_name"], m["admin__username"]) for m in mentees]
    mentee_present = [marks.get(m["id"], {}).get("present", 0) for m in mentees]
    mentee_absent = [marks.get(m["id"], {}).get("absent", 0) for m in mentees]
    total_present = sum(mentee_present)
    total_marks = total_present + sum(mentee_absent)

    kpis = {
        "students_count": len(mentees),
        "subject_count": len(subjects),
        "attendance_count": sum(subject_sessions),
        "leave_count": LeaveReportStaff.objects.filter(staff_id=staff, leave_status=LEAVE_APPROVED).count(),
        "pending_leave_count": LeaveReportStaff.objects.filter(staff_id=staff, leave_status=LEAVE_PENDING).count(),
        "mentee_attendance_rate": _percent(total_present, total_marks),
    }
    charts = {
        "sessions_by_subject": _chart("bar", subject_labels, [_dataset("Sessions taken", subject_sessions)]),
        "mentee_attendance": _chart(
            "bar", mentee_names,
            [_dataset("Present", mentee_present), _dataset("Absent", mentee_absent)],
            stacked=True,
        ),
    }
    lists = {
        "subjects": [{"name": n, "sessions": c} for n, c in zip(subject_labels, subject_sessions)],
        "mentees": [
            {"name": n, "present": p, "absent": a}
            for n, p, a in zip(mentee_names, mentee_present, mentee_absent)
        ],
    }
    return _payload("staff", kpis, charts, lists)


# --------------------------------------------------------------------------
# Student
# --------------------------------------------------------------------------
def student_stats(student):
    reports = AttendanceReport.objects.filter(student_id=student)
    total, present, absent = _attendance_split(reports)

    subjects = []
    if student.class_id_id:
        subjects = list(
            Subjects.objects.filter(class_id=student.class_id_id)
            .order_by("subject_name").values("id", "subject_name")
        )
    marks = {
        row["attendance_id__subject_id"]: row
        for row in reports.order_by().values("attendance_id__subject_id").annotate(
            present=Count("id", filter=Q(status=True)),
            absent=Count("id", filter=Q(status=False)),
        )
    }
    names = [s["subject_name"] for s in subjects]
    sub_present = [marks.get(s["id"], {}).get("present", 0) for s in subjects]
    sub_absent = [marks.get(s["id"], {}).get("absent", 0) for s in subjects]

    kpis = {
        "total_attendance": total,
        "attendance_present": present,
        "attendance_absent": absent,
        "attendance_present_percentage": _percent(present, total),
        "subjects": len(subjects),
        "approved_leaves": LeaveReportStudent.objects.filter(student_id=student, leave_status=LEAVE_APPROVED).count(),
    }
    charts = {
        "attendance_composition": _chart("doughnut", ["Present", "Absent"], [_dataset("Sessions", [present, absent])]),
        "attendance_by_subject": _chart(
            "bar", names, [_dataset("Present", sub_present), _dataset("Absent", sub_absent)], stacked=True,
        ),
    }
    lists = {
        "subjects": [
            {"name": n, "present": p, "absent": a}
            for n, p, a in zip(names, sub_present, sub_absent)
        ],
    }
    return _payload("student", kpis, charts, lists)


# --------------------------------------------------------------------------
# Resolve the stats for a logged-in user (used by the JSON endpoint)
# --------------------------------------------------------------------------
def stats_for_user(user, scope=None):
    """Return the payload for ``scope`` if this user may see it, else None."""
    user_type = str(getattr(user, "user_type", ""))
    institution = getattr(user, "institution", None)

    if scope == "institution":
        if user_type in ("1", "4", "5") and institution:
            return institution_stats(institution)
        return None
    if user_type == "1" and scope in (None, "owner"):
        return owner_stats()
    if user_type == "4" and scope in (None, "institution") and institution:
        return institution_stats(institution)
    if user_type == "5" and scope in (None, "principal") and institution:
        return principal_stats(institution)
    if user_type == "6" and scope in (None, "collegeadmin") and institution:
        return collegeadmin_stats(institution)
    if user_type == "7" and scope in (None, "department_hod"):
        hod = HOD.objects.select_related("department", "admin").filter(admin=user).first()
        if not hod or not hod.department:
            return None
        from student_management_app.DepartmentHodViews import _staffs_for_department
        return department_hod_stats(hod, _staffs_for_department(hod.department).count())
    if user_type == "2" and scope in (None, "staff"):
        staff = Staffs.objects.filter(admin=user).first()
        return staff_stats(staff) if staff else None
    if user_type == "3" and scope in (None, "student"):
        student = Students.objects.filter(admin=user).first()
        return student_stats(student) if student else None
    return None
