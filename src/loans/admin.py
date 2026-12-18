# Provide read-only domain records in Django administration.

from django.contrib import admin

from .models import Inspection, InspectionItem, Laptop, Loan
from .permissions import is_lapverify_staff


# Allow admitted Staff to inspect history with domain view permission.
#
# Disallow writes even for users with Django model write permissions, so
# ordinary administrative access cannot bypass the lifecycle services.
class LapVerifyReadOnlyAdmin(admin.ModelAdmin):
    def has_module_permission(self, request):
        return is_lapverify_staff(request.user) and super().has_module_permission(request)

    def has_view_permission(self, request, obj=None):
        permission = f'loans.view_{self.opts.model_name}'
        return is_lapverify_staff(request.user) and request.user.has_perm(permission)

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(Laptop)
class LaptopAdmin(LapVerifyReadOnlyAdmin):
    list_display = ('asset_tag', 'manufacturer', 'model', 'status', 'updated_at')
    list_filter = ('status',)
    search_fields = ('asset_tag', 'serial_number', 'manufacturer', 'model')


@admin.register(Loan)
class LoanAdmin(LapVerifyReadOnlyAdmin):
    list_display = ('id', 'laptop', 'student', 'status', 'expected_return_date')
    list_filter = ('status', 'review_outcome')
    list_select_related = ('laptop', 'student')
    search_fields = ('laptop__asset_tag', 'student__username')


@admin.register(Inspection)
class InspectionAdmin(LapVerifyReadOnlyAdmin):
    list_display = ('id', 'loan_id', 'inspection_type', 'inspected_by', 'inspected_at')
    list_filter = ('inspection_type',)
    list_select_related = ('inspected_by',)


@admin.register(InspectionItem)
class InspectionItemAdmin(LapVerifyReadOnlyAdmin):
    list_display = ('id', 'inspection_id', 'component', 'condition')
    list_filter = ('component', 'condition')
