from django import forms
from django.utils import timezone

from .models import Laptop
from .services import available_laptops, eligible_students


class LaptopForm(forms.ModelForm):
    class Meta:
        model = Laptop
        fields = ('asset_tag', 'serial_number', 'manufacturer', 'model')
        widgets = dict.fromkeys(fields, forms.TextInput(attrs={'class': 'form-control'}))

    def clean_serial_number(self):
        return self.cleaned_data['serial_number'] or None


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
