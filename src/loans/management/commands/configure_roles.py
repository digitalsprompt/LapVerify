# Provision the two application groups after Django has applied migrations.

from django.contrib.auth.models import Group, Permission
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from loans.permissions import STAFF_ROLE, STUDENT_ROLE


STAFF_PERMISSIONS = ('view_laptop', 'view_loan', 'view_inspection', 'view_inspectionitem')


# Reapply group permissions while preserving user memberships.
class Command(BaseCommand):
    help = 'Configure LapVerify Student and Staff groups and their Phase 3 permissions.'

    @transaction.atomic
    def handle(self, *args, **options):
        permissions = list(Permission.objects.filter(
            content_type__app_label='loans', codename__in=STAFF_PERMISSIONS,
        ))
        if len(permissions) != len(STAFF_PERMISSIONS):
            raise CommandError('Run manage.py migrate before configuring LapVerify roles.')

        student, _ = Group.objects.get_or_create(name=STUDENT_ROLE)
        staff, _ = Group.objects.get_or_create(name=STAFF_ROLE)
        # Replace the groups' permission sets so repeat startup keeps the same
        # policy. Dashboard access uses membership and its own role checks.
        student.permissions.clear()
        staff.permissions.set(permissions)
        self.stdout.write(self.style.SUCCESS('Configured LapVerify Student and Staff groups.'))
