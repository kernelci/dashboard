"""
URL configuration for kernelCI project.

The `urlpatterns` list routes URLs to views. For more information please see:
    https://docs.djangoproject.com/en/5.0/topics/http/urls/
Examples:
Function views
    1. Add an import:  from my_app import views
    2. Add a URL to urlpatterns:  path('', views.home, name='home')
Class-based views
    1. Add an import:  from other_app.views import Home
    2. Add a URL to urlpatterns:  path('', Home.as_view(), name='home')
Including another URLconf
    1. Import the include() function: from django.urls import include, path
    2. Add a URL to urlpatterns:  path('blog/', include('blog.urls'))
"""

from django.contrib import admin
from django.urls import include, path

from kernelCI_app.views.healthView import health

urlpatterns = [
    path("admin/", admin.site.urls),
    # v2 before the unprefixed include so a future catch-all cannot swallow it.
    path(
        "api/v2/",
        include(("kernelCI_app.urls", "kernelCI_app"), namespace="v2"),
    ),
    path("api/", include("kernelCI_app.urls")),
    path("health/", health, name="health"),
]
