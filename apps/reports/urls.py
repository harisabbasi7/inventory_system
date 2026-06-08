from django.urls import path
from django.shortcuts import render
from django.contrib.auth.decorators import login_required

app_name = 'reports'

@login_required
def analytics(request):
    return render(request, 'reports/dashboard.html')

urlpatterns = [
    path('', analytics, name='dashboard'),
    path('analytics/', analytics, name='analytics'),
]