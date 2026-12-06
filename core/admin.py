from django.contrib import admin

from .models import AuditLog, Compartment, Document, Report, Subject


@admin.register(Compartment)
class CompartmentAdmin(admin.ModelAdmin):
    search_fields = ("name",)


@admin.register(Subject)
class SubjectAdmin(admin.ModelAdmin):
    list_display = ("name", "rank", "level", "status", "is_trusted_officer", "user")
    list_filter = ("status", "level", "is_trusted_officer")
    search_fields = ("name", "rank", "user__username")
    filter_horizontal = ("compartments",)
    raw_id_fields = ("user",)


@admin.register(Document)
class DocumentAdmin(admin.ModelAdmin):
    list_display = ("title", "level", "author", "created_at")
    list_filter = ("level",)
    search_fields = ("title",)
    filter_horizontal = ("compartments",)


@admin.register(Report)
class ReportAdmin(admin.ModelAdmin):
    list_display = ("title", "kind", "level", "author", "created_at")
    list_filter = ("kind", "level")
    filter_horizontal = ("compartments",)


@admin.register(AuditLog)
class AuditLogAdmin(admin.ModelAdmin):
    list_display = ("timestamp", "subject_name", "action", "target", "allowed")
    list_filter = ("allowed", "action")
    search_fields = ("subject_name", "target")
