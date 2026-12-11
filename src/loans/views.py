from django.contrib.auth.decorators import login_required
from django.contrib.auth.views import LoginView
from django.core.exceptions import PermissionDenied
from django.shortcuts import render

from .permissions import get_application_role


class DashboardLoginView(LoginView):
    redirect_authenticated_user = True

    def get_redirect_url(self):
        # Phase 3 has one signed-in destination. Use LOGIN_REDIRECT_URL.
        return ''


def home(request):
    return render(request, 'home.html')


@login_required
def dashboard(request):
    role = get_application_role(request.user)
    if role is None:
        raise PermissionDenied

    return render(request, 'dashboard.html', {'application_role': role})
