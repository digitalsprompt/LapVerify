from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.contrib.auth.views import LoginView
from django.core.exceptions import PermissionDenied
from django.db import IntegrityError, OperationalError
from django.db.models import Exists, OuterRef
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST, require_safe

from .forms import AllocationForm, LaptopForm
from .models import Laptop, Loan
from .permissions import STAFF_ROLE, can_access_loan, get_application_role, is_lapverify_staff
from .services import LoanOperationError, allocate_loan, cancel_loan, cancellable_loans


class DashboardLoginView(LoginView):
    redirect_authenticated_user = True

    def get_redirect_url(self):
        # Use the dashboard as the signed-in destination.
        return ''


def home(request):
    return render(request, 'home.html')


def render_dashboard(request, role, *, laptop=None, laptop_form=None, loan=None, allocation_form=None):
    loans = Loan.objects.select_related('laptop', 'student').order_by('-created_at', '-pk')
    context = {'application_role': role, 'selected_loan': loan}
    if role == STAFF_ROLE:
        loans = loans.annotate(can_cancel=Exists(cancellable_loans().filter(pk=OuterRef('pk'))))
        context.update(
            laptops=Laptop.objects.order_by('asset_tag'),
            selected_laptop=laptop,
            laptop_form=laptop_form if laptop_form is not None else LaptopForm(instance=laptop),
            allocation_form=allocation_form if allocation_form is not None else AllocationForm(),
        )
    else:
        loans = loans.filter(student=request.user)
    return render(request, 'dashboard.html', {**context, 'loans': loans})


@login_required
@require_safe
def dashboard(request, laptop_id=None, loan_id=None):
    role = get_application_role(request.user)
    if role is None or (laptop_id is not None and role != STAFF_ROLE):
        raise PermissionDenied

    laptop = loan = None
    if laptop_id is not None:
        laptop = get_object_or_404(Laptop, pk=laptop_id)
    if loan_id is not None:
        loans = Loan.objects.select_related('laptop', 'student')
        if role != STAFF_ROLE:
            loans = loans.filter(student=request.user)
        loan = get_object_or_404(loans, pk=loan_id)
        if not can_access_loan(request.user, loan):
            raise PermissionDenied
    return render_dashboard(request, role, laptop=laptop, loan=loan)


@login_required
@require_POST
def save_laptop(request, laptop_id=None):
    if not is_lapverify_staff(request.user):
        raise PermissionDenied

    laptop = get_object_or_404(Laptop, pk=laptop_id) if laptop_id is not None else None
    form = LaptopForm(request.POST, instance=laptop)
    if form.is_valid():
        try:
            if laptop is None:
                form.save()
            else:
                # A stale edit must not overwrite a concurrent status change.
                form.save(commit=False).save(update_fields=(*LaptopForm.Meta.fields, 'updated_at'))
        except IntegrityError:
            form.add_error(None, 'The asset tag or serial number conflicts with an existing laptop.')
        except OperationalError:
            form.add_error(None, 'The database could not save the laptop. Try again.')
        else:
            messages.success(request, 'Laptop details updated.' if laptop is not None else 'Laptop registered.')
            return redirect('dashboard')
    return render_dashboard(request, STAFF_ROLE, laptop=laptop, laptop_form=form)


@login_required
@require_POST
def create_allocation(request):
    if not is_lapverify_staff(request.user):
        raise PermissionDenied

    form = AllocationForm(request.POST)
    if form.is_valid():
        data = form.cleaned_data
        try:
            allocate_loan(
                actor=request.user, laptop_id=data['laptop'].pk,
                student_id=data['student'].pk, expected_return_date=data['expected_return_date'],
            )
        except LoanOperationError as error:
            form.add_error(None, str(error))
        else:
            messages.success(request, 'Loan allocated. The laptop is now reserved.')
            return redirect('dashboard')
    return render_dashboard(request, STAFF_ROLE, allocation_form=form)


@login_required
@require_POST
def cancel_allocation(request, loan_id):
    if not is_lapverify_staff(request.user):
        raise PermissionDenied

    try:
        cancel_loan(actor=request.user, loan_id=loan_id)
    except LoanOperationError as error:
        messages.error(request, str(error))
    else:
        messages.success(request, 'Loan cancelled. The laptop is now available.')
    return redirect('dashboard')
