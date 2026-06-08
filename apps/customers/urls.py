# apps/customers/urls.py
from django.urls import path
from . import views

app_name = 'customers'  # ← MUST have this

urlpatterns = [
    path('', views.customer_list, name='dashboard'),
    path('list/', views.customer_list, name='customer_list'),
    path('create/', views.customer_create, name='customer_create'),
    path('<int:pk>/', views.customer_detail, name='customer_detail'),
    path('<int:pk>/edit/', views.customer_edit, name='customer_edit'),
    path('<int:pk>/block/', views.customer_block, name='customer_block'),
    path('<int:pk>/unblock/', views.customer_unblock, name='customer_unblock'),
]