"""تست‌های دسترسی: مشاهده‌گر فقط خواندن، کارمند بدون دسترسی به بکاپ."""
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group, Permission
from django.test import TestCase
from django.urls import reverse

User = get_user_model()


def make_user(username, role):
    user = User.objects.create_user(username=username, password="pass12345")
    group, _ = Group.objects.get_or_create(name=role)
    user.groups.add(group)
    return user


class PermissionTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        # ساخت نقش‌ها با مجوزهای واقعی (همان seed)
        from django.core.management import call_command
        call_command("seed_initial", verbosity=0)

    def test_viewer_cannot_create_record(self):
        viewer = make_user("viewer1", "مشاهده‌گر")
        self.client.force_login(viewer)
        resp = self.client.get(reverse("insurance_new"))
        self.assertEqual(resp.status_code, 403)

    def test_viewer_can_view_dashboard(self):
        viewer = make_user("viewer2", "مشاهده‌گر")
        self.client.force_login(viewer)
        resp = self.client.get(reverse("dashboard"))
        self.assertEqual(resp.status_code, 200)

    def test_user_without_group_can_view_dashboard(self):
        user = User.objects.create_user(username="ungrouped", password="pass12345")
        self.client.force_login(user)
        resp = self.client.get(reverse("dashboard"))
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, "کارمند")

    def test_employee_cannot_see_or_open_settings(self):
        employee = make_user("emp-menu", "کارمند")
        self.client.force_login(employee)
        resp = self.client.get(reverse("dashboard"))
        self.assertNotContains(resp, 'id="settingsGroup"')
        self.assertNotContains(resp, "تنظیمات دفتر")
        for route in ("settings_office", "settings_types", "settings_companies"):
            self.assertEqual(self.client.get(reverse(route)).status_code, 403)

    def test_manager_sees_settings_and_profile_without_avatar(self):
        manager = make_user("manager-menu", "مدیر دفتر")
        self.client.force_login(manager)
        resp = self.client.get(reverse("dashboard"))
        self.assertContains(resp, '<details class="nav-group" id="settingsGroup">')
        self.assertContains(resp, "تنظیمات دفتر")
        self.assertNotContains(resp, 'class="avatar"')
        self.assertNotContains(resp, 'class="brand-mark"')
        self.assertContains(resp, "manager-menu")

    def test_office_settings_form_has_theme_aware_class(self):
        manager = make_user("office-settings", "مدیر دفتر")
        self.client.force_login(manager)
        resp = self.client.get(reverse("settings_office"))
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, 'class="form-stack office-settings-form"')
        self.assertContains(resp, "app.css?v=4")

    def test_employee_cannot_access_backups(self):
        employee = make_user("emp1", "کارمند")
        self.client.force_login(employee)
        resp = self.client.get(reverse("settings_backups"))
        self.assertEqual(resp.status_code, 403)

    def test_manager_can_access_backups(self):
        manager = make_user("mgr1", "مدیر دفتر")
        self.client.force_login(manager)
        resp = self.client.get(reverse("settings_backups"))
        self.assertEqual(resp.status_code, 200)

    def test_anonymous_redirected_to_login(self):
        resp = self.client.get(reverse("dashboard"))
        self.assertEqual(resp.status_code, 302)
        self.assertIn("/login/", resp.url)


class StaffUserManagementTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        from django.core.management import call_command
        call_command("seed_initial", verbosity=0)
        cls.manager_role = Group.objects.get(name="مدیر دفتر")
        cls.employee_role = Group.objects.get(name="کارمند")

    def setUp(self):
        self.admin_user = User.objects.create_user(username="staff-admin", password="pass12345")
        self.admin_user.groups.add(self.manager_role)
        self.client.force_login(self.admin_user)

    def test_user_list_and_create_form_render_role_choices(self):
        response = self.client.get(reverse("settings_users"))
        self.assertEqual(response.status_code, 200)
        response = self.client.get(reverse("settings_user_new"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "مدیر دفتر")
        self.assertContains(response, "مشاهده‌گر")

    def test_create_user_assigns_only_selected_role(self):
        response = self.client.post(reverse("settings_user_new"), {
            "username": "new-employee", "first_name": "کارمند", "last_name": "آزمایشی",
            "phone": "", "job_title": "کارمند فروش", "role": str(self.employee_role.pk),
            "password1": "K7!mQ2xR8#pL", "password2": "K7!mQ2xR8#pL",
        })
        self.assertRedirects(response, reverse("settings_users"))
        user = User.objects.get(username="new-employee")
        self.assertEqual(list(user.groups.values_list("name", flat=True)), ["کارمند"])
        self.assertTrue(user.check_password("K7!mQ2xR8#pL"))

    def test_user_can_change_role_to_viewer(self):
        user = User.objects.create_user(username="employee-one", password="pass12345")
        user.groups.add(self.employee_role)
        viewer = Group.objects.get(name="مشاهده‌گر")
        response = self.client.post(reverse("settings_user_edit", args=[user.pk]), {
            "username": "employee-one", "first_name": "", "last_name": "", "phone": "",
            "job_title": "", "is_active": "on", "role": str(viewer.pk),
        })
        self.assertRedirects(response, reverse("settings_users"))
        user.refresh_from_db()
        self.assertEqual(list(user.groups.values_list("name", flat=True)), ["مشاهده‌گر"])
