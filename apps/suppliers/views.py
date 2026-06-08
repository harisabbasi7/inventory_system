# apps/suppliers/views.py
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.db.models import Q, Sum
from django.utils import timezone
from decimal import Decimal

from .models import Supplier, PurchaseOrder, PurchaseOrderItem, SupplierInvoice, SupplierPerformance
from apps.inventory.models import Product


# ── Supplier CRUD ────────────────────────────────────────────

@login_required
def supplier_list(request):
    suppliers = Supplier.objects.all().order_by('name')
    q = request.GET.get('q', '')
    if q:
        suppliers = suppliers.filter(
            Q(name__icontains=q) |
            Q(contact_person__icontains=q) |
            Q(phone__icontains=q) |
            Q(email__icontains=q)
        )
    status = request.GET.get('status', '')
    if status == 'active':
        suppliers = suppliers.filter(is_active=True)
    elif status == 'inactive':
        suppliers = suppliers.filter(is_active=False)
    return render(request, 'suppliers/supplier_list.html', {
        'suppliers': suppliers, 'q': q, 'status': status
    })


@login_required
def supplier_create(request):
    if request.method == 'POST':
        supplier = Supplier.objects.create(
            name=request.POST.get('name'),
            contact_person=request.POST.get('contact_person', ''),
            phone=request.POST.get('phone', ''),
            email=request.POST.get('email', ''),
            address=request.POST.get('address', ''),
            payment_terms=request.POST.get('payment_terms', ''),
            tax_id=request.POST.get('tax_id', ''),
            is_active=True,
        )
        messages.success(request, f'Supplier "{supplier.name}" created successfully!')
        return redirect('suppliers:supplier_detail', pk=supplier.pk)
    return render(request, 'suppliers/supplier_form.html', {'action': 'Create'})


@login_required
def supplier_detail(request, pk):
    supplier = get_object_or_404(Supplier, pk=pk)
    purchase_orders = PurchaseOrder.objects.filter(supplier=supplier).order_by('-created_at')[:10]
    invoices = SupplierInvoice.objects.filter(supplier=supplier).order_by('-invoice_date')[:10]
    performance = SupplierPerformance.objects.filter(supplier=supplier).order_by('-recorded_at')[:5]
    total_orders = PurchaseOrder.objects.filter(supplier=supplier).count()
    total_spent = SupplierInvoice.objects.filter(supplier=supplier).aggregate(
        total=Sum('amount'))['total'] or 0
    outstanding = SupplierInvoice.objects.filter(
        supplier=supplier, payment_status__in=['unpaid', 'partial']
    ).aggregate(total=Sum('amount'))['total'] or 0
    return render(request, 'suppliers/supplier_detail.html', {
        'supplier': supplier,
        'purchase_orders': purchase_orders,
        'invoices': invoices,
        'performance': performance,
        'total_orders': total_orders,
        'total_spent': total_spent,
        'outstanding': outstanding,
    })


@login_required
def supplier_edit(request, pk):
    supplier = get_object_or_404(Supplier, pk=pk)
    if request.method == 'POST':
        supplier.name = request.POST.get('name')
        supplier.contact_person = request.POST.get('contact_person', '')
        supplier.phone = request.POST.get('phone', '')
        supplier.email = request.POST.get('email', '')
        supplier.address = request.POST.get('address', '')
        supplier.payment_terms = request.POST.get('payment_terms', '')
        supplier.tax_id = request.POST.get('tax_id', '')
        supplier.is_active = 'is_active' in request.POST
        supplier.save()
        messages.success(request, f'Supplier "{supplier.name}" updated!')
        return redirect('suppliers:supplier_detail', pk=supplier.pk)
    return render(request, 'suppliers/supplier_form.html', {
        'action': 'Edit', 'supplier': supplier
    })


# ── Purchase Orders ──────────────────────────────────────────

@login_required
def po_list(request):
    orders = PurchaseOrder.objects.select_related('supplier').order_by('-created_at')
    status = request.GET.get('status', '')
    supplier_id = request.GET.get('supplier', '')
    if status:
        orders = orders.filter(status=status)
    if supplier_id:
        orders = orders.filter(supplier_id=supplier_id)
    suppliers = Supplier.objects.filter(is_active=True)
    return render(request, 'suppliers/po_list.html', {
        'orders': orders,
        'suppliers': suppliers,
        'status_filter': status,
        'supplier_filter': supplier_id,
        'status_choices': PurchaseOrder.Status.choices,
    })


@login_required
def po_create(request):
    if request.method == 'POST':
        supplier_id = request.POST.get('supplier')
        expected_date = request.POST.get('expected_date') or None
        notes = request.POST.get('notes', '')

        po = PurchaseOrder.objects.create(
            supplier_id=supplier_id,
            expected_date=expected_date,
            notes=notes,
            created_by=request.user,
            status='draft',
        )

        # Items
        product_ids = request.POST.getlist('product_id')
        quantities  = request.POST.getlist('quantity')
        unit_prices = request.POST.getlist('unit_price')

        for pid, qty, price in zip(product_ids, quantities, unit_prices):
            if pid and qty and price:
                PurchaseOrderItem.objects.create(
                    purchase_order=po,
                    product_id=pid,
                    quantity=Decimal(qty),
                    unit_price=Decimal(price),
                )

        messages.success(request, f'Purchase Order {po.po_number} created!')
        return redirect('suppliers:po_detail', pk=po.pk)

    suppliers = Supplier.objects.filter(is_active=True)
    products  = Product.objects.filter(is_active=True)
    return render(request, 'suppliers/po_form.html', {
        'action': 'Create', 'suppliers': suppliers, 'products': products
    })


@login_required
def po_detail(request, pk):
    po = get_object_or_404(PurchaseOrder, pk=pk)
    items = po.items.select_related('product').all()
    return render(request, 'suppliers/po_detail.html', {'po': po, 'items': items})


@login_required
def po_receive(request, pk):
    po = get_object_or_404(PurchaseOrder, pk=pk)
    if request.method == 'POST':
        items = po.items.select_related('product').all()
        for item in items:
            recv_qty = Decimal(request.POST.get(f'received_{item.id}', 0) or 0)
            item.received_quantity = recv_qty
            item.save()
            # Update product stock
            product = item.product
            product.quantity += recv_qty
            product.save()
        po.status = 'received'
        po.received_date = timezone.now().date()
        po.save()
        messages.success(request, f'Purchase Order {po.po_number} marked as received!')
        return redirect('suppliers:po_detail', pk=po.pk)
    items = po.items.select_related('product').all()
    return render(request, 'suppliers/po_receive.html', {'po': po, 'items': items})


# ── Supplier Invoices ────────────────────────────────────────

@login_required
def invoice_list(request):
    invoices = SupplierInvoice.objects.select_related('supplier').order_by('-invoice_date')
    status = request.GET.get('status', '')
    if status:
        invoices = invoices.filter(payment_status=status)
    return render(request, 'suppliers/invoice_list.html', {
        'invoices': invoices,
        'status_filter': status,
        'status_choices': SupplierInvoice.PaymentStatus.choices,
    })


@login_required
def invoice_create(request):
    if request.method == 'POST':
        SupplierInvoice.objects.create(
            supplier_id=request.POST.get('supplier'),
            invoice_number=request.POST.get('invoice_number'),
            invoice_date=request.POST.get('invoice_date'),
            due_date=request.POST.get('due_date'),
            amount=Decimal(request.POST.get('amount', 0)),
            amount_paid=Decimal(request.POST.get('amount_paid', 0)),
            payment_status=request.POST.get('payment_status', 'unpaid'),
            notes=request.POST.get('notes', ''),
        )
        messages.success(request, 'Supplier invoice recorded!')
        return redirect('suppliers:invoice_list')
    suppliers = Supplier.objects.filter(is_active=True)
    pos = PurchaseOrder.objects.filter(status='received')
    return render(request, 'suppliers/invoice_form.html', {
        'suppliers': suppliers, 'pos': pos,
        'status_choices': SupplierInvoice.PaymentStatus.choices,
    })
