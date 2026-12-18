# Route sign-in, scoped dashboard reads and explicit lifecycle actions.

from django.contrib.auth.views import LogoutView
from django.urls import path

from . import views
from .models import InspectionType

urlpatterns = [
    path('', views.home, name='home'),
    path('login/', views.DashboardLoginView.as_view(), name='login'),
    path('logout/', LogoutView.as_view(), name='logout'),
    path('dashboard/', views.dashboard, name='dashboard'),
    path('dashboard/laptops/register/', views.save_laptop, name='laptop_register'),
    path('dashboard/laptops/<int:laptop_id>/', views.dashboard, name='laptop_detail'),
    path('dashboard/laptops/<int:laptop_id>/update/', views.save_laptop, name='laptop_update'),
    path('dashboard/laptops/<int:laptop_id>/clear-maintenance/', views.release_maintenance, name='laptop_clear_maintenance'),
    path('dashboard/loans/allocate/', views.create_allocation, name='loan_allocate'),
    path('dashboard/loans/<int:loan_id>/', views.dashboard, name='loan_detail'),
    path('dashboard/loans/<int:loan_id>/cancel/', views.cancel_allocation, name='loan_cancel'),
    # The route fixes the inspection type and therefore the required role.
    path('dashboard/loans/<int:loan_id>/collect/', views.record_inspection, {
        'inspection_type': InspectionType.COLLECTION,
    }, name='loan_collect'),
    path('dashboard/loans/<int:loan_id>/return/', views.record_inspection, {
        'inspection_type': InspectionType.RETURN,
    }, name='loan_return'),
    path('dashboard/loans/<int:loan_id>/review/', views.final_review, name='loan_review'),
]
