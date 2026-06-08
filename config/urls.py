# config/urls.py
from django.contrib import admin
from django.urls import path, include
from django.conf import settings
from django.conf.urls.static import static
from django.shortcuts import redirect
from django.contrib.auth import views as auth_views
from django.contrib.auth.decorators import login_required
from apps.accounts import views as accounts_views

urlpatterns = [
    path('', lambda request: redirect('/accounts/login/'), name='home'),
    path('admin/', admin.site.urls),
    path('logout/', auth_views.LogoutView.as_view(), name='logout'),
    path('accounts/', include('apps.accounts.urls', namespace='accounts')),
    path('dashboard/', login_required(accounts_views.dashboard), name='dashboard'),
    path('inventory/', include('apps.inventory.urls', namespace='inventory')),
    path('sales/', include('apps.sales.urls', namespace='sales')),  # MAKE SURE THIS LINE EXISTS
    path('suppliers/', include('apps.suppliers.urls', namespace='suppliers')),
    path('customers/', include('apps.customers.urls', namespace='customers')),
    path('returns/', include('apps.returns.urls')),
    path('reports/', include('apps.reports.urls')),
] + static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)