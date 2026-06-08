# apps/inventory/views.py
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.views.generic import ListView
from django.contrib.auth.mixins import LoginRequiredMixin
from django.db.models import Q, F
from .models import Category, Product, StockMovement
from .forms import CategoryForm, ProductForm, StockAdjustmentForm, BulkImportForm


@login_required
def inventory_dashboard(request):
    total_products = Product.objects.filter(is_active=True).count()
    low_stock_count = Product.objects.filter(is_active=True, quantity__lte=F('minimum_stock')).count()
    out_of_stock_count = Product.objects.filter(is_active=True, quantity=0).count()
    
    context = {
        'total_products': total_products,
        'low_stock_count': low_stock_count,
        'out_of_stock_count': out_of_stock_count,
    }
    return render(request, 'inventory/dashboard.html', context)


class ProductListView(LoginRequiredMixin, ListView):
    model = Product
    template_name = 'inventory/product_list.html'
    context_object_name = 'products'
    paginate_by = 20
    
    def get_queryset(self):
        queryset = Product.objects.select_related('category').all()
        search = self.request.GET.get('search', '')
        if search:
            queryset = queryset.filter(
                Q(name__icontains=search) | Q(sku__icontains=search)
            )
        return queryset
    
    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['categories'] = Category.objects.filter(is_active=True)
        return context


@login_required
def product_detail(request, pk):
    product = get_object_or_404(Product, pk=pk)
    movements = StockMovement.objects.filter(product=product)[:20]
    return render(request, 'inventory/product_detail.html', {'product': product, 'movements': movements})


@login_required
def product_create(request):
    if request.method == 'POST':
        form = ProductForm(request.POST, request.FILES)
        if form.is_valid():
            product = form.save(commit=False)
            product.created_by = request.user
            product.save()
            messages.success(request, 'Product created successfully!')
            return redirect('inventory:product_detail', pk=product.pk)
    else:
        form = ProductForm()
    return render(request, 'inventory/product_form.html', {'form': form, 'title': 'Add Product'})


@login_required
def product_edit(request, pk):
    product = get_object_or_404(Product, pk=pk)
    if request.method == 'POST':
        form = ProductForm(request.POST, request.FILES, instance=product)
        if form.is_valid():
            form.save()
            messages.success(request, 'Product updated successfully!')
            return redirect('inventory:product_detail', pk=product.pk)
    else:
        form = ProductForm(instance=product)
    return render(request, 'inventory/product_form.html', {'form': form, 'title': 'Edit Product'})


@login_required
def product_delete(request, pk):
    product = get_object_or_404(Product, pk=pk)
    if request.method == 'POST':
        product.delete()
        messages.success(request, 'Product deleted successfully!')
        return redirect('inventory:product_list')
    return render(request, 'inventory/product_confirm_delete.html', {'product': product})


@login_required
def adjust_stock(request, pk):
    product = get_object_or_404(Product, pk=pk)
    if request.method == 'POST':
        form = StockAdjustmentForm(request.POST)
        if form.is_valid():
            movement = form.save(commit=False)
            movement.product = product
            movement.created_by = request.user
            movement.save()
            
            # Update product quantity
            if movement.movement_type == 'purchase':
                product.quantity += movement.quantity
            elif movement.movement_type == 'sale':
                product.quantity -= movement.quantity
            elif movement.movement_type == 'adjustment':
                product.quantity = movement.quantity
            product.save()
            
            messages.success(request, 'Stock adjusted successfully!')
            return redirect('inventory:product_detail', pk=product.pk)
    else:
        form = StockAdjustmentForm()
    return render(request, 'inventory/stock_adjustment.html', {'form': form, 'product': product})


@login_required
def low_stock_products(request):
    products = Product.objects.filter(is_active=True, quantity__lte=F('minimum_stock'))
    return render(request, 'inventory/low_stock.html', {'products': products})


@login_required
def stock_movements(request):
    movements = StockMovement.objects.select_related('product', 'created_by').all()
    return render(request, 'inventory/stock_movements.html', {'movements': movements})


@login_required
def category_list(request):
    categories = Category.objects.all()
    return render(request, 'inventory/category_list.html', {'categories': categories})


@login_required
def category_create(request):
    if request.method == 'POST':
        form = CategoryForm(request.POST)
        if form.is_valid():
            form.save()
            messages.success(request, 'Category created successfully!')
            return redirect('inventory:category_list')
    else:
        form = CategoryForm()
    return render(request, 'inventory/category_form.html', {'form': form, 'title': 'Create Category'})


@login_required
def category_edit(request, pk):
    category = get_object_or_404(Category, pk=pk)
    if request.method == 'POST':
        form = CategoryForm(request.POST, instance=category)
        if form.is_valid():
            form.save()
            messages.success(request, 'Category updated successfully!')
            return redirect('inventory:category_list')
    else:
        form = CategoryForm(instance=category)
    return render(request, 'inventory/category_form.html', {'form': form, 'title': 'Edit Category'})


@login_required
def category_delete(request, pk):
    category = get_object_or_404(Category, pk=pk)
    if request.method == 'POST':
        category.delete()
        messages.success(request, 'Category deleted successfully!')
        return redirect('inventory:category_list')
    return render(request, 'inventory/category_confirm_delete.html', {'category': category})


@login_required
def bulk_import(request):
    if request.method == 'POST':
        form = BulkImportForm(request.POST, request.FILES)
        if form.is_valid():
            messages.success(request, 'Import feature will be available soon!')
            return redirect('inventory:product_list')
    else:
        form = BulkImportForm()
    return render(request, 'inventory/bulk_import.html', {'form': form})


@login_required
def export_products(request):
    from django.http import HttpResponse
    import csv
    
    response = HttpResponse(content_type='text/csv')
    response['Content-Disposition'] = 'attachment; filename="products.csv"'
    
    writer = csv.writer(response)
    writer.writerow(['Name', 'SKU', 'Category', 'Quantity', 'Price'])
    
    products = Product.objects.all()
    for product in products:
        writer.writerow([product.name, product.sku, product.category.name, product.quantity, product.selling_price])
    
    return response


@login_required
def check_sku(request):
    from django.http import JsonResponse
    sku = request.GET.get('sku', '')
    exists = Product.objects.filter(sku=sku).exists()
    return JsonResponse({'exists': exists})
