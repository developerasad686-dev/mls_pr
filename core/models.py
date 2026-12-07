from django.conf import settings
from django.db import models

from blp_engine.policy import LEVELS, Label

LEVEL_CHOICES = [(k, v[1]) for k, v in LEVELS.items()]


class Compartment(models.Model):
    name = models.CharField(max_length=40, unique=True)

    class Meta:
        ordering = ["id"]

    def __str__(self):
        return self.name


class LabeledMixin:
    """Provides a BLP Label built from level + compartments."""

    @property
    def label(self) -> Label:
        return Label(self.level, frozenset(c.name for c in self.compartments.all()))


class Subject(LabeledMixin, models.Model):
    name = models.CharField(max_length=80)
    rank = models.CharField(max_length=60)
    level = models.IntegerField(choices=LEVEL_CHOICES)
    compartments = models.ManyToManyField(Compartment, related_name="subjects", blank=True)
    is_trusted_officer = models.BooleanField(default=False)
    STATUS = [("PENDING", "Kutilmoqda"), ("APPROVED", "Tasdiqlangan"), ("REJECTED", "Rad etilgan")]
    user = models.OneToOneField(settings.AUTH_USER_MODEL, null=True, blank=True,
                                on_delete=models.CASCADE, related_name="subject")
    status = models.CharField(max_length=10, choices=STATUS, default="PENDING")

    class Meta:
        ordering = ["level", "id"]

    def __str__(self):
        return self.name


class Document(LabeledMixin, models.Model):
    title = models.CharField(max_length=200)
    content = models.TextField(blank=True)
    file = models.FileField(upload_to="documents/%Y/%m/", blank=True)
    original_name = models.CharField(max_length=255, blank=True)
    level = models.IntegerField(choices=LEVEL_CHOICES)
    compartments = models.ManyToManyField(Compartment, related_name="documents", blank=True)
    author = models.ForeignKey(Subject, null=True, blank=True, on_delete=models.SET_NULL)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return self.title


class Report(LabeledMixin, models.Model):
    KINDS = [("RAPORT", "Raport"), ("BUYRUQ", "Buyruq")]
    author = models.ForeignKey(Subject, on_delete=models.CASCADE)
    kind = models.CharField(max_length=10, choices=KINDS)
    title = models.CharField(max_length=200)
    body = models.TextField(blank=True)
    file = models.FileField(upload_to="reports/%Y/%m/", blank=True)
    original_name = models.CharField(max_length=255, blank=True)
    level = models.IntegerField(choices=LEVEL_CHOICES)
    compartments = models.ManyToManyField(Compartment, related_name="reports", blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at", "-id"]


class AuditLog(models.Model):
    timestamp = models.DateTimeField(auto_now_add=True)
    subject = models.ForeignKey(Subject, null=True, on_delete=models.SET_NULL)
    subject_name = models.CharField(max_length=80)
    action = models.CharField(max_length=20)
    target = models.CharField(max_length=200)
    allowed = models.BooleanField()
    rule = models.CharField(max_length=80)
    explanation = models.TextField()

    class Meta:
        ordering = ["-timestamp", "-id"]
