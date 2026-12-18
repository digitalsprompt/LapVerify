# Serve role-specific dashboard pages. Writes require POST and CSRF.
# Lifecycle services recheck the actor and the state before writing.

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.contrib.auth.views import LoginView
from django.core.exceptions import PermissionDenied
from django.db import IntegrityError, OperationalError
from django.db.models import Exists, OuterRef
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_POST, require_safe

from .forms import AllocationForm, InspectionForm, LaptopForm, MaintenanceClearanceForm, ReturnReviewForm
from .inspections import InspectionDataError, compare_conditions, saved_items
from .models import InspectionType, Laptop, Loan
from .permissions import STAFF_ROLE, STUDENT_ROLE, can_access_loan, get_application_role, is_lapverify_staff
from .services import (
    LoanOperationError,
    allocate_loan,
    cancel_loan,
    cancellable_loans,
    clear_maintenance,
    maintenance_laptops,
    returnable_loans,
    review_return,
    reviewable_loans,
    submit_collection,
    submit_return,
)


# Send successful sign-ins to the application dashboard.
class DashboardLoginView(LoginView):
    redirect_authenticated_user = True

    def get_redirect_url(self):
        # Use the configured dashboard for every sign-in destination.
        return ''


def home(request):
    return render(request, 'home.html')


# Scope the query before lookup so a foreign loan returns the same 404
# as a missing loan.
def loan_for_actor(request, role, loan_id):
    loans = Loan.objects.select_related('laptop', 'student')
    if role != STAFF_ROLE:
        loans = loans.filter(student=request.user)
    loan = get_object_or_404(loans, pk=loan_id)
    if not can_access_loan(request.user, loan):
        raise PermissionDenied
    return loan


# Load the snapshots with their items and show forms allowed by the
# loan state. Reuse a bound form to display its validation errors.
def inspection_context(loan, role, *, inspection_form=None, review_form=None):
    inspections = {record.inspection_type: record for record in loan.inspections.prefetch_related('items')}
    collection = inspections.get(InspectionType.COLLECTION)
    returned = inspections.get(InspectionType.RETURN)
    context = {'collection': collection, 'returned': returned}

    if returned:
        try:
            context['comparison'] = compare_conditions(loan, collection, returned)
        except InspectionDataError:
            context['comparison_unavailable'] = True
        else:
            if role == STAFF_ROLE and reviewable_loans().filter(pk=loan.pk).exists():
                context['review_form'] = review_form if review_form is not None else ReturnReviewForm()
    elif collection and role == STAFF_ROLE and returnable_loans().filter(pk=loan.pk).exists():
        try:
            saved_items(loan, collection, InspectionType.COLLECTION)
        except InspectionDataError:
            context['return_unavailable'] = True
        else:
            context['inspection_action'] = 'loan_return'
    elif role == STUDENT_ROLE and cancellable_loans().filter(pk=loan.pk).exists():
        context['inspection_action'] = 'loan_collect'

    if 'inspection_action' in context:
        context['inspection_form'] = inspection_form if inspection_form is not None else InspectionForm()
    return context


# Include validation-error renders in the dashboard's private, no-store policy.
@never_cache
def render_dashboard(
    request, role, *, laptop=None, laptop_form=None, loan=None, allocation_form=None,
    inspection_form=None, review_form=None,
):
    loans = Loan.objects.select_related('laptop', 'student').order_by('-created_at', '-pk')
    context = {'application_role': role, 'selected_loan': loan}
    if loan is not None:
        context.update(inspection_context(loan, role, inspection_form=inspection_form, review_form=review_form))
        if inspection_form is not None and 'inspection_form' not in context:
            messages.error(request, 'This loan is not eligible for the requested inspection.')
        if review_form is not None and 'review_form' not in context:
            messages.error(request, 'This loan is not eligible for final review.')
    if role == STAFF_ROLE:
        loans = loans.annotate(can_cancel=Exists(cancellable_loans().filter(pk=OuterRef('pk'))))
        context.update(
            laptops=Laptop.objects.order_by('asset_tag'),
            selected_laptop=laptop,
            laptop_form=laptop_form if laptop_form is not None else LaptopForm(instance=laptop),
            allocation_form=allocation_form if allocation_form is not None else AllocationForm(),
        )
        if laptop is not None and maintenance_laptops().filter(pk=laptop.pk).exists():
            context['clearance_form'] = MaintenanceClearanceForm(
                initial={'expected_updated_at': laptop.updated_at.isoformat()},
            )
    else:
        loans = loans.filter(student=request.user)
    return render(request, 'dashboard.html', {**context, 'loans': loans})


# Show scoped loan history and reserve inventory detail for Staff.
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
        loan = loan_for_actor(request, role, loan_id)
    return render_dashboard(request, role, laptop=laptop, loan=loan)


# Register a laptop or update its inventory details as Staff.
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
                # Restrict the write to inventory fields and the version stamp
                # so an open edit cannot overwrite a newer lifecycle status.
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


# The route sets the inspection type, which determines the required role.
@login_required
@require_POST
def record_inspection(request, loan_id, inspection_type):
    collection = inspection_type == InspectionType.COLLECTION
    role = STUDENT_ROLE if collection else STAFF_ROLE
    if get_application_role(request.user) != role:
        raise PermissionDenied
    loan = loan_for_actor(request, role, loan_id)
    form = InspectionForm(request.POST, request.FILES)
    if not form.is_valid():
        return render_dashboard(request, role, loan=loan, inspection_form=form)

    operation = submit_collection if collection else submit_return
    try:
        operation(actor=request.user, loan_id=loan.pk, items=form.items(), notes=form.cleaned_data['notes'])
    except LoanOperationError as error:
        messages.error(request, str(error))
    else:
        messages.success(request, f'{inspection_type.label} inspection recorded.')
    return redirect('loan_detail', loan_id=loan.pk)


@login_required
@require_POST
def final_review(request, loan_id):
    if not is_lapverify_staff(request.user):
        raise PermissionDenied
    loan = loan_for_actor(request, STAFF_ROLE, loan_id)
    form = ReturnReviewForm(request.POST, request.FILES)
    if form.is_valid():
        try:
            review_return(actor=request.user, loan_id=loan.pk, **form.cleaned_data)
        except LoanOperationError as error:
            form.add_error(None, str(error))
        else:
            messages.success(request, 'Final review recorded. Loan closed.')
            return redirect('loan_detail', loan_id=loan.pk)
    return render_dashboard(request, STAFF_ROLE, loan=loan, review_form=form)


@login_required
@require_POST
def release_maintenance(request, laptop_id):
    if not is_lapverify_staff(request.user):
        raise PermissionDenied
    laptop = get_object_or_404(Laptop, pk=laptop_id)
    form = MaintenanceClearanceForm(request.POST, request.FILES)
    if form.is_valid():
        try:
            clear_maintenance(actor=request.user, laptop_id=laptop.pk, **form.cleaned_data)
        except LoanOperationError as error:
            messages.error(request, str(error))
        else:
            messages.success(request, 'Maintenance cleared. The laptop is now available.')
    else:
        for errors in form.errors.values():
            for error in errors:
                messages.error(request, error)
    return redirect('laptop_detail', laptop_id=laptop.pk)
