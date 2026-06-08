# apps/sales/urls.py
from django.urls import path
from . import views
from django.urls import path, include  # add include here
app_name = 'sales'

urlpatterns = [
    # Dashboard
    path('', views.sales_dashboard, name='dashboard'),
    path('dashboard/', views.sales_dashboard, name='dashboard_alt'),
    
    # POS and Cart
    path('pos/', views.pos, name='pos'),
    path('add-to-cart/', views.add_to_cart, name='add_to_cart'),
    path('remove-from-cart/', views.remove_from_cart, name='remove_from_cart'),
    path('update-cart/', views.update_cart, name='update_cart'),
    path('clear-cart/', views.clear_cart, name='clear_cart'),
    
    # Invoices
    path('invoices/', views.invoice_list, name='invoice_list'),
    path('invoices/create/', views.create_invoice, name='create_invoice'),
    path('invoices/<int:pk>/', views.invoice_detail, name='invoice_detail'),
    path('invoices/<int:pk>/confirm/', views.confirm_invoice, name='confirm_invoice'),
    path('invoices/<int:pk>/cancel/', views.cancel_invoice, name='cancel_invoice'),
    
    # Installments
    path('installment/setup/<int:invoice_id>/', views.setup_installment, name='setup_installment'),
    path('installment/<int:plan_id>/', views.installment_detail, name='installment_detail'),
    path('installment/payment/<int:schedule_id>/', views.make_payment, name='make_payment'),
    path('installment/payments/<int:invoice_id>/', views.payment_history, name='payment_history'),
    path('installment/settle/<int:invoice_id>/', views.early_settlement, name='early_settlement'),
    
    # Customers
    
]