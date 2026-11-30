from django.shortcuts import render, redirect
from django.contrib import messages
from django.urls import reverse
from django.http import HttpResponseRedirect
from student_management_app.models import CustomUser, Institution, Students, Staffs, Subjects, Department, ClassModel, HOD, CollegeAdmin, Principal
from django.shortcuts import get_object_or_404

def superuser_home(request):
    institution = request.user.institution
    if not institution:
        messages.error(request, "No institution assigned")
        return HttpResponseRedirect(reverse("show_login"))

    student_count = Students.objects.filter(admin__institution=institution).count()
    staff_count = Staffs.objects.filter(admin__institution=institution).count()
    subject_count = Subjects.objects.filter(class_id__department__institution=institution).count()
    department_count = Department.objects.filter(institution=institution).count()

    context = {
        "student_count": student_count,
        "staff_count": staff_count,
        "subject_count": subject_count,
        "department_count": department_count,
    }
    return render(request, "hod_template/home_content.html", context)

def superuser_manage_users(request):
    institution = request.user.institution
    users = CustomUser.objects.filter(institution=institution).exclude(id=request.user.id)
    return render(request, "superuser_template/manage_users.html", {"users": users})

def superuser_edit_user(request, user_id):
    institution = request.user.institution
    user_obj = CustomUser.objects.get(id=user_id, institution=institution)
    institutions = Institution.objects.all()
    roles = [
        {"id": "2", "name": "Staff"},
        {"id": "3", "name": "Student"},
        {"id": "5", "name": "Principal"},
        {"id": "6", "name": "College Admin"},
        {"id": "7", "name": "HOD"},
    ]
    return render(request, "superuser_template/edit_user.html", {"user_obj": user_obj, "institutions": institutions, "roles": roles})

from django.db import transaction
from student_management_app.models import HOD, CollegeAdmin, Principal

def superuser_edit_user_save(request):
    if request.method != "POST":
        return HttpResponseRedirect(reverse("superuser_manage_users"))
    
    institution_auth = request.user.institution
    user_id = request.POST.get("user_id")
    first_name = request.POST.get("first_name")
    last_name = request.POST.get("last_name")
    email = request.POST.get("email")
    role_id = request.POST.get("role")
    institution_id = request.POST.get("institution")

    try:
        user = CustomUser.objects.get(id=user_id, institution=institution_auth)
        institution = Institution.objects.get(id=institution_id)
        
        with transaction.atomic():
            user.first_name = first_name
            user.last_name = last_name
            user.email = email
            user.username = email
            user.user_type = role_id
            user.institution = institution
            user.save()

            # Profile creation logic
            if role_id == "2" and not hasattr(user, 'staffs'):
                Staffs.objects.create(admin=user, address="")
            elif role_id == "3" and not hasattr(user, 'students'):
                Students.objects.create(admin=user, address="", gender="", mentor=None)
            elif role_id == "5" and not hasattr(user, 'principal'):
                Principal.objects.create(admin=user)
            elif role_id == "6" and not hasattr(user, 'collegeadmin'):
                CollegeAdmin.objects.create(admin=user)
            elif role_id == "7" and not hasattr(user, 'hod'):
                HOD.objects.create(admin=user)
            
        messages.success(request, "User Updated Successfully")
        return HttpResponseRedirect(reverse("superuser_edit_user", kwargs={"user_id": user_id}))
    except Exception as e:
        messages.error(request, f"Failed to update user: {str(e)}")
        return HttpResponseRedirect(reverse("superuser_manage_users"))
def superuser_profile(request):
    user = CustomUser.objects.get(id=request.user.id)
    return render(request, "hod_template/admin_profile.html", {"user": user}) # Reuse HOD profile template for now as it's identical

def superuser_profile_save(request):
    if request.method != "POST":
        return HttpResponseRedirect(reverse("superuser_profile"))
    
    first_name = request.POST.get("first_name")
    last_name = request.POST.get("last_name")
    password = request.POST.get("password")

    try:
        user = CustomUser.objects.get(id=request.user.id)
        user.first_name = first_name
        user.last_name = last_name
        if password and password.strip():
            user.set_password(password)
        user.save()
        messages.success(request, "Profile Updated Successfully")
    except Exception as e:
        messages.error(request, f"Failed to Update Profile: {str(e)}")
    return HttpResponseRedirect(reverse("superuser_profile"))

def superuser_manage_students(request):
    institution = request.user.institution

    if not institution:
        messages.error(request, "No institution assigned")
        return HttpResponseRedirect(reverse("show_login"))

    students = Students.objects.filter(
        admin__institution=institution
    ).select_related('admin', 'class_id__department', 'mentor__admin').order_by(
        'admin__first_name', 'admin__last_name', 'admin__email'
    )

    return render(
        request,
        "superuser_template/manage_students.html",
        {"students": students}
    )

def superuser_edit_student(request, student_id):
    institution = request.user.institution

    if not institution:
        messages.error(request, "No institution assigned")
        return HttpResponseRedirect(reverse("show_login"))

    student = get_object_or_404(
        Students,
        id=student_id,
        admin__institution=institution
    )
    departments = Department.objects.filter(institution=institution).order_by("department_name")
    classes = ClassModel.objects.filter(
        department__institution=institution
    ).select_related("department").order_by("department__department_name", "class_name")
    mentors = Staffs.objects.filter(
        admin__institution=institution
    ).select_related("admin").order_by("admin__first_name", "admin__last_name", "id")

    # A staff member is eligible for a department when they teach there or
    # already mentor a student in that department.  Expose this to the form
    # for filtering and enforce the same condition when saving.
    mentor_department_ids = {}
    for subject in Subjects.objects.filter(
        staff_id__in=mentors.values("admin_id"),
        class_id__department__institution=institution,
    ).values("staff_id", "class_id__department_id"):
        mentor_department_ids.setdefault(subject["staff_id"], set()).add(subject["class_id__department_id"])
    for mentee in Students.objects.filter(
        mentor__in=mentors,
        class_id__department__institution=institution,
    ).values("mentor_id", "class_id__department_id"):
        mentor_department_ids.setdefault(mentee["mentor_id"], set()).add(mentee["class_id__department_id"])
    for mentor in mentors:
        mentor.department_ids = ",".join(str(pk) for pk in sorted(mentor_department_ids.get(mentor.id, set())))

    if request.method == "POST":
        first_name = (request.POST.get("first_name") or "").strip()
        last_name = (request.POST.get("last_name") or "").strip()
        email = (request.POST.get("email") or "").strip().lower()
        address = (request.POST.get("address") or "").strip()
        gender = (request.POST.get("gender") or "").strip()
        department_id = (request.POST.get("department_id") or "").strip()
        class_id = (request.POST.get("class_id") or "").strip()
        mentor_id = (request.POST.get("mentor_id") or "").strip()

        if not first_name or not last_name or not email:
            messages.error(request, "First name, last name, and email are required.")
        elif CustomUser.objects.filter(email__iexact=email).exclude(id=student.admin_id).exists():
            messages.error(request, "That email address is already in use.")
        else:
            try:
                class_obj = ClassModel.objects.get(
                    id=class_id,
                    department_id=department_id,
                    department__institution=institution,
                )
                mentor = None
                if mentor_id:
                    mentor = Staffs.objects.get(id=mentor_id, admin__institution=institution)
                    mentor_is_eligible = (
                        Subjects.objects.filter(
                            staff_id=mentor.admin_id,
                            class_id__department_id=department_id,
                        ).exists()
                        or Students.objects.filter(
                            mentor=mentor,
                            class_id__department_id=department_id,
                        ).exists()
                    )
                    if not mentor_is_eligible:
                        raise ValueError("Selected mentor is not assigned to this department.")
                with transaction.atomic():
                    student.admin.first_name = first_name
                    student.admin.last_name = last_name
                    student.admin.email = email
                    student.admin.username = email
                    student.admin.save()

                    student.address = address
                    student.gender = gender
                    student.class_id = class_obj
                    student.mentor = mentor
                    student.save()
                messages.success(request, "Student updated successfully.")
                return redirect("superuser_manage_students")
            except ValueError as exc:
                messages.error(request, str(exc))
            except (ClassModel.DoesNotExist, Staffs.DoesNotExist):
                messages.error(request, "Choose a valid department, class, and mentor.")
            except Exception:
                messages.error(request, "Unable to update this student. Please try again.")

    context = {
        "student": student,
        "departments": departments,
        "classes": classes,
        "mentors": mentors,
    }

    return render(
        request,
        "superuser_template/edit_student.html",
        context
    )
