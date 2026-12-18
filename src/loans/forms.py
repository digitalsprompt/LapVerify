# Validate inventory and lifecycle inputs received from the dashboard.

from django import forms
from django.utils import timezone
from django.utils.datastructures import MultiValueDict

from .inspections import COMPLETED_CONDITIONS
from .models import Inspection, InspectionComponent, InspectionItem, Laptop, Loan, ReviewOutcome
from .services import available_laptops, eligible_students


# Allow inventory edits while services control lifecycle status.
class LaptopForm(forms.ModelForm):
    class Meta:
        model = Laptop
        fields = ('asset_tag', 'serial_number', 'manufacturer', 'model')
        widgets = dict.fromkeys(fields, forms.TextInput(attrs={'class': 'form-control'}))

    def clean_serial_number(self):
        # Store a missing serial as NULL so the unique field can be left blank.
        return self.cleaned_data['serial_number'] or None


# Use the service's eligibility rules for laptop and borrower choices.
class AllocationForm(forms.Form):
    laptop = forms.ModelChoiceField(
        queryset=None, widget=forms.Select(attrs={'class': 'form-select'}),
        error_messages={'invalid_choice': 'Select an available laptop without an unfinished loan.'},
    )
    student = forms.ModelChoiceField(
        queryset=None, widget=forms.Select(attrs={'class': 'form-select'}),
        error_messages={'invalid_choice': 'Select an active user with the Student role only.'},
    )
    expected_return_date = forms.DateField(
        widget=forms.DateInput(attrs={'type': 'date', 'class': 'form-control'}),
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['laptop'].queryset = available_laptops().order_by('asset_tag')
        self.fields['student'].queryset = eligible_students().order_by('username')

    def clean_expected_return_date(self):
        value = self.cleaned_data['expected_return_date']
        if value < timezone.localdate():
            raise forms.ValidationError('Enter an expected return date of today or later.')
        return value


# Reject uploads, unexpected inputs and repeated fields.
class LifecycleForm(forms.Form):
    def clean(self):
        cleaned = super().clean()
        allowed_fields = {self.add_prefix(field) for field in self.fields} | {'csrfmiddlewaretoken'}
        if self.files or self.data.keys() - allowed_fields:
            raise forms.ValidationError('The submission contains unexpected fields.')
        if isinstance(self.data, MultiValueDict) and any(len(self.data.getlist(field)) > 1 for field in self.data):
            raise forms.ValidationError('Submit each field only once.')
        return cleaned


# Collect one tested condition and an optional observation per component.
class InspectionForm(LifecycleForm):
    notes = Inspection._meta.get_field('notes').formfield(
        widget=forms.Textarea(attrs={'class': 'form-control', 'rows': 2}),
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for component, label in InspectionComponent.choices:
            self.fields[f'condition_{component}'] = forms.ChoiceField(
                label='Condition', choices=[('', 'Select condition'), *COMPLETED_CONDITIONS],
                widget=forms.Select(attrs={'class': 'form-select'}),
            )
            self.fields[f'observations_{component}'] = InspectionItem._meta.get_field('observations').formfield(
                label='Observations', widget=forms.Textarea(attrs={'class': 'form-control', 'rows': 2}),
            )

    def component_fields(self):
        return [
            (label, self[f'condition_{component}'], self[f'observations_{component}'])
            for component, label in InspectionComponent.choices
        ]

    def items(self):
        return [
            InspectionItem(
                component=component, condition=self.cleaned_data[f'condition_{component}'],
                observations=self.cleaned_data[f'observations_{component}'],
            )
            for component in InspectionComponent.values
        ]


# Collect the outcome and notes for validation against the return.
class ReturnReviewForm(LifecycleForm):
    outcome = forms.ChoiceField(
        choices=[('', 'Select outcome'), *ReviewOutcome.choices],
        widget=forms.Select(attrs={'class': 'form-select'}),
    )
    notes = Loan._meta.get_field('review_notes').formfield(
        label='Review notes', widget=forms.Textarea(attrs={'class': 'form-control', 'rows': 3}),
    )


# Carry Staff confirmation and the laptop version shown for clearance.
class MaintenanceClearanceForm(LifecycleForm):
    expected_updated_at = forms.DateTimeField(
        widget=forms.HiddenInput(),
        error_messages={
            'required': 'Refresh the laptop details and confirm again.',
            'invalid': 'Refresh the laptop details and confirm again.',
        },
    )
    confirmed = forms.BooleanField(
        label='I confirm this laptop is suitable for reuse.',
        error_messages={'required': 'Confirm that the laptop is suitable for reuse.'},
    )

    def clean_confirmed(self):
        # Check the browser's affirmative value before relying on the widget's
        # Boolean conversion, which also accepts strings such as "no".
        if self.data.get(self.add_prefix('confirmed')) != 'on':
            raise forms.ValidationError(self.fields['confirmed'].error_messages['required'])
        return self.cleaned_data['confirmed']
