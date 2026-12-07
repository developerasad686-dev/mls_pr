from django.urls import path

from . import views

urlpatterns = [
    path("", views.document_list, name="document_list"),
    path("documents/create/", views.document_create, name="document_create"),
    path("documents/<int:pk>/read/", views.document_read, name="document_read"),
    path("messages/<int:pk>/download/", views.report_download, name="report_download"),
    path("documents/<int:pk>/download/", views.document_download, name="document_download"),
    path("documents/<int:pk>/edit/", views.document_edit, name="document_edit"),
    path("documents/<int:pk>/declassify/", views.document_declassify, name="document_declassify"),
    path("messages/", views.report_list, name="report_list"),
    path("audit/", views.audit_log, name="audit_log"),
    path("simulator/", views.simulator, name="simulator"),
    path("switch/", views.switch_subject, name="switch_subject"),
    path("login/", views.login_view, name="login"),
    path("register/", views.register_view, name="register"),
    path("logout/", views.logout_view, name="logout"),
    path("pending/", views.pending_view, name="pending"),
    path("manage/", views.manage_users, name="manage_users"),
    path("manage/<int:pk>/decide/", views.manage_decide, name="manage_decide"),
    path("manage/create/", views.manage_create, name="manage_create"),
    path("manage/<int:pk>/password/", views.manage_password, name="manage_password"),
    path("manage/<int:pk>/delete/", views.manage_delete, name="manage_delete"),
]
