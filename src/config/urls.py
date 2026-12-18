# Mount the LapVerify application and Django administration routes.

from django.contrib import admin
from django.urls import include, path

urlpatterns = [
    path('', include('loans.urls')),
    path('admin/', admin.site.urls),
]
