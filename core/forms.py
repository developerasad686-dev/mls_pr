from django import forms
from django.contrib.auth import get_user_model
from django.contrib.auth.forms import UserCreationForm

from .models import LEVEL_CHOICES, Compartment, Subject


class RegisterForm(UserCreationForm):
    full_name = forms.CharField(max_length=80, label="F.I.Sh.")
    rank = forms.CharField(max_length=60, label="Harbiy unvon")

    class Meta(UserCreationForm.Meta):
        model = get_user_model()
        fields = ("username",)

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["username"].label = "Login"
        self.fields["password1"].label = "Parol"
        self.fields["password2"].label = "Parolni takrorlang"
        for n in ("username", "password1", "password2"):
            self.fields[n].help_text = ""
        self.order_fields(["full_name", "rank", "username", "password1", "password2"])


class AdminCreateUserForm(UserCreationForm):
    """Administrator creates an already-approved user with a BLP clearance."""
    full_name = forms.CharField(max_length=80, label="F.I.Sh.")
    rank = forms.CharField(max_length=60, label="Harbiy unvon")
    level = forms.TypedChoiceField(choices=LEVEL_CHOICES, coerce=int, label="Maxfiylik darajasi")
    compartments = forms.ModelMultipleChoiceField(
        queryset=Compartment.objects.all(), required=False,
        widget=forms.CheckboxSelectMultiple, label="Bo‘limlar")
    is_trusted_officer = forms.BooleanField(required=False, label="Ishonchli ofitser")

    class Meta(UserCreationForm.Meta):
        model = get_user_model()
        fields = ("username",)

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["username"].label = "Login"
        self.fields["password1"].label = "Parol"
        self.fields["password2"].label = "Parolni takrorlang"
        for n in ("username", "password1", "password2"):
            self.fields[n].help_text = ""
        self.order_fields(["full_name", "rank", "username", "password1", "password2",
                           "level", "compartments", "is_trusted_officer"])

    def save(self, commit=True):
        user = super().save(commit=commit)
        subject = Subject.objects.create(
            user=user, name=self.cleaned_data["full_name"], rank=self.cleaned_data["rank"],
            level=self.cleaned_data["level"], status="APPROVED",
            is_trusted_officer=self.cleaned_data["is_trusted_officer"])
        subject.compartments.set(self.cleaned_data["compartments"])
        return user
