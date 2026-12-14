from django.contrib.auth.views import LogoutView
from django.urls import path

from . import views

urlpatterns = [
    path('', views.home, name='home'),
    path('login/', views.DashboardLoginView.as_view(), name='login'),
    path('logout/', LogoutView.as_view(), name='logout'),
    path('dashboard/', views.dashboard, name='dashboard'),
    path('dashboard/laptops/register/', views.save_laptop, name='laptop_register'),
    path('dashboard/laptops/<int:laptop_id>/', views.dashboard, name='laptop_detail'),
    path('dashboard/laptops/<int:laptop_id>/update/', views.save_laptop, name='laptop_update'),
    path('dashboard/loans/allocate/', views.create_allocation, name='loan_allocate'),
    path('dashboard/loans/<int:loan_id>/', views.dashboard, name='loan_detail'),
    path('dashboard/loans/<int:loan_id>/cancel/', views.cancel_allocation, name='loan_cancel'),
]
