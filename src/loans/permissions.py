# Resolve application roles separately from Django admin admission.

STUDENT_ROLE = 'Student'
STAFF_ROLE = 'Staff'
APPLICATION_ROLES = (STUDENT_ROLE, STAFF_ROLE)


# Deny access when an active user has neither role or both roles.
# Other Django groups do not affect the LapVerify role.
def get_application_role(user):
    """Return the user's one active LapVerify role, or None if access is ambiguous."""
    if not user.is_authenticated or not user.is_active:
        return None

    roles = list(
        user.groups.filter(name__in=APPLICATION_ROLES).values_list('name', flat=True)
    )
    if len(roles) == 1:
        return roles[0]
    return None


def is_lapverify_staff(user):
    return get_application_role(user) == STAFF_ROLE


# Allow Staff to view loans and Students to view only their own.
def can_access_loan(user, loan):
    role = get_application_role(user)
    return role == STAFF_ROLE or (role == STUDENT_ROLE and loan.student_id == user.pk)
