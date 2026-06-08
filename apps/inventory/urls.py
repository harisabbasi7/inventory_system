# apps/inventory/urls.py
from django.urls import path
from django.conf import settings
from django.conf.urls.static import static
from . import views

app_name = 'inventory'

urlpatterns = [
    # Dashboard
    path('', views.inventory_dashboard, name='dashboard'),
    path('dashboard/', views.inventory_dashboard, name='dashboard_alt'),
    
    # Product URLs
    path('products/', views.ProductListView.as_view(), name='product_list'),
    path('products/create/', views.product_create, name='product_create'),
    path('products/<int:pk>/', views.product_detail, name='product_detail'),
    path('products/<int:pk>/edit/', views.product_edit, name='product_edit'),
    path('products/<int:pk>/delete/', views.product_delete, name='product_delete'),
    path('products/<int:pk>/adjust-stock/', views.adjust_stock, name='adjust_stock'),
    
    # Category URLs
    path('categories/', views.category_list, name='category_list'),
    path('categories/create/', views.category_create, name='category_create'),
    path('categories/<int:pk>/edit/', views.category_edit, name='category_edit'),
    path('categories/<int:pk>/delete/', views.category_delete, name='category_delete'),
    
    # Stock Management
    path('stock-movements/', views.stock_movements, name='stock_movements'),
    path('low-stock/', views.low_stock_products, name='low_stock'),
    path('bulk-import/', views.bulk_import, name='bulk_import'),
    path('export/', views.export_products, name='export_products'),
    
    # API URLs
    path('api/check-sku/', views.check_sku, name='check_sku'),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)