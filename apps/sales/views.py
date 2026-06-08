# apps/sales/views.py
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.http import JsonResponse
from django.db.models import Sum, Q
from django.core.paginator import Paginator
from django.utils import timezone
from datetime import datetime, timedelta
from decimal import Decimal
import json
from datetime import date
from .models import (
    SaleInvoice, SaleInvoiceItem, InstallmentPlan, 
    InstallmentSchedule, InstallmentPayment, EarlySettlement
)
from apps.inventory.models import Product
from apps.customers.models import Customer


# ==================== SALE INVOICE VIEWS ====================

@login_required
def sales_dashboard(request):
    """Sales dashboard with statistics"""
    today = timezone.now().date()
    
    # Statistics
    today_sales = SaleInvoice.objects.filter(
        sale_date__date=today,
        status__in=['confirmed', 'paid', 'partial']
    ).aggregate(total=Sum('grand_total'))['total'] or 0
    
    total_invoices = SaleInvoice.objects.count()
    pending_invoices = SaleInvoice.objects.filter(status='draft').count()
    paid_invoices = SaleInvoice.objects.filter(status='paid').count()
    
    # Installment stats
    active_installments = InstallmentPlan.objects.filter(
        invoice__status__in=['partial', 'confirmed']
    ).count()
    
    overdue_schedules = InstallmentSchedule.objects.filter(
        status='overdue',
        due_date__lt=today
    ).count()
    
    # Recent invoices
    recent_invoices = SaleInvoice.objects.select_related('customer').order_by('-created_at')[:10]
    
    # Overdue installments for alert
    overdue_installments = InstallmentSchedule.objects.filter(
        status='overdue',
        due_date__lt=today
    ).select_related('invoice', 'plan')[:5]
    
    context = {
        'today_sales': today_sales,
        'total_invoices': total_invoices,
        'pending_invoices': pending_invoices,
        'paid_invoices': paid_invoices,
        'active_installments': active_installments,
        'overdue_schedules': overdue_schedules,
        'recent_invoices': recent_invoices,
        'overdue_installments': overdue_installments,
    }
    return render(request, 'sales/dashboard.html', context)


@login_required
def invoice_list(request):
    """List all invoices"""
    invoices = SaleInvoice.objects.select_related('customer').order_by('-created_at')
    
    # Filters
    status = request.GET.get('status')
    payment_type = request.GET.get('payment_type')
    date_from = request.GET.get('date_from')
    date_to = request.GET.get('date_to')
    
    if status:
        invoices = invoices.filter(status=status)
    if payment_type:
        invoices = invoices.filter(payment_type=payment_type)
    if date_from:
        invoices = invoices.filter(sale_date__date__gte=date_from)
    if date_to:
        invoices = invoices.filter(sale_date__date__lte=date_to)
    
    paginator = Paginator(invoices, 20)
    page_number = request.GET.get('page')
    page_obj = paginator.get_page(page_number)
    
    context = {
        'invoices': page_obj,
        'status_choices': SaleInvoice.Status.choices,
        'payment_type_choices': SaleInvoice.PaymentType.choices,
    }
    return render(request, 'sales/invoice_list.html', context)


@login_required
def create_invoice(request):
    """Create new sale invoice"""
    if request.method == 'POST':
        try:
            customer_id = request.POST.get('customer')
            payment_type = request.POST.get('payment_type')
            discount = Decimal(request.POST.get('discount', 0))
            notes = request.POST.get('notes', '')
            
            # Get items from session
            cart = request.session.get('cart', {})
            
            if not cart:
                messages.error(request, 'Cart is empty!')
                return redirect('sales:pos')
            
            # Create invoice
            invoice = SaleInvoice.objects.create(
                customer_id=customer_id,
                payment_type=payment_type,
                discount=discount,
                notes=notes,
                created_by=request.user,
                status='draft'
            )
            
            # Create invoice items
            subtotal = 0
            for product_id, item in cart.items():
                product = Product.objects.get(id=product_id)
                quantity = Decimal(str(item['quantity']))
                unit_price = Decimal(str(item['price']))
                total = quantity * unit_price
                
                SaleInvoiceItem.objects.create(
                    invoice=invoice,
                    product=product,
                    quantity=quantity,
                    unit_price=unit_price,
                    discount=0
                )
                subtotal += total
                
                # Update product stock
                product.quantity -= quantity
                product.save()
            
            # Update invoice totals
            invoice.subtotal = subtotal
            invoice.grand_total = subtotal - discount
            invoice.save()
            
            # Clear cart
            request.session['cart'] = {}
            
            # If installment, redirect to installment setup
            if payment_type == 'installment':
                return redirect('sales:setup_installment', invoice_id=invoice.id)
            
            messages.success(request, f'Invoice #{invoice.invoice_number} created successfully!')
            return redirect('sales:invoice_detail', pk=invoice.id)
            
        except Exception as e:
            messages.error(request, f'Error creating invoice: {str(e)}')
            return redirect('sales:pos')
    
    # FIX 1: Customer model has no is_active — use is_blocked=False instead
    customers = Customer.objects.filter(is_blocked=False)
    # FIX 2: Product model — check your inventory model; removed is_active filter (add back if your Product model has it)
    products = Product.objects.filter(quantity__gt=0)
    cart = request.session.get('cart', {})
    
    context = {
        'customers': customers,
        'products': products,
        'cart': cart,
    }
    return render(request, 'sales/create_invoice.html', context)


@login_required
def invoice_detail(request, pk):
    """View invoice details"""
    invoice = get_object_or_404(SaleInvoice, pk=pk)
    items = invoice.items.all()
    installment_plan = getattr(invoice, 'installment_plan', None)
    schedules = InstallmentSchedule.objects.filter(invoice=invoice) if installment_plan else []
    
    context = {
        'invoice': invoice,
        'items': items,
        'installment_plan': installment_plan,
        'schedules': schedules,
    }
    return render(request, 'sales/invoice_detail.html', context)


@login_required
def confirm_invoice(request, pk):
    """Confirm invoice (make it active)"""
    invoice = get_object_or_404(SaleInvoice, pk=pk)
    
    if request.method == 'POST':
        invoice.status = 'confirmed'
        invoice.save()
        messages.success(request, f'Invoice #{invoice.invoice_number} confirmed!')
        
        # If installment, ensure schedule is generated
        if invoice.payment_type == 'installment' and hasattr(invoice, 'installment_plan'):
            if not invoice.installment_plan.schedules.exists():
                invoice.installment_plan.generate_schedule()
        
        return redirect('sales:invoice_detail', pk=invoice.id)
    
    return render(request, 'sales/confirm_invoice.html', {'invoice': invoice})


@login_required
def cancel_invoice(request, pk):
    """Cancel invoice and restore stock"""
    invoice = get_object_or_404(SaleInvoice, pk=pk)
    
    if request.method == 'POST':
        # Restore stock
        for item in invoice.items.all():
            product = item.product
            product.quantity += item.quantity
            product.save()
        
        invoice.status = 'cancelled'
        invoice.save()
        messages.success(request, f'Invoice #{invoice.invoice_number} cancelled!')
        return redirect('sales:invoice_list')
    
    return render(request, 'sales/cancel_invoice.html', {'invoice': invoice})


# ==================== INSTALLMENT VIEWS ====================

@login_required
def setup_installment(request, invoice_id):
    invoice = get_object_or_404(SaleInvoice, id=invoice_id)

    if request.method == 'POST':
        down_payment       = Decimal(request.POST.get('down_payment', 0))
        total_installments = int(request.POST.get('total_installments', 0))
        frequency          = request.POST.get('frequency')
        markup_rate        = Decimal(request.POST.get('markup_rate', 0))
        start_date_str     = request.POST.get('start_date')

        from datetime import datetime
        start_date = datetime.strptime(start_date_str, '%Y-%m-%d').date()

        # ✅ Delete any broken plan from previous failed attempts
        InstallmentPlan.objects.filter(invoice=invoice).delete()

        plan = InstallmentPlan(
            invoice=invoice,
            down_payment=down_payment,
            total_installments=total_installments,
            frequency=frequency,
            markup_rate=markup_rate,
            start_date=start_date,
            set_by=request.user
        )

        plan.calculate_installment()
        plan.save()
        plan.generate_schedule()

        if down_payment > 0:
            invoice.status = 'partial'
        invoice.save()

        messages.success(request, 'Installment plan created successfully!')
        return redirect('sales:installment_detail', plan_id=plan.id)

    # ✅ If plan already exists, redirect straight to it
    existing_plan = InstallmentPlan.objects.filter(invoice=invoice).first()
    if existing_plan:
        return redirect('sales:installment_detail', plan_id=existing_plan.id)

    context = {
        'invoice': invoice,
        'frequency_choices': InstallmentPlan.Frequency.choices,
    }
    return render(request, 'sales/setup_installment.html', context)

@login_required
def installment_detail(request, plan_id):
    """View installment plan details"""
    plan = get_object_or_404(InstallmentPlan, id=plan_id)
    schedules = plan.schedules.all()
    
    # Calculate totals
    total_paid = sum(schedule.amount_paid for schedule in schedules)
    total_remaining = plan.total_payable - total_paid
    
    context = {
        'plan': plan,
        'schedules': schedules,
        'total_paid': total_paid,
        'total_remaining': total_remaining,
    }
    return render(request, 'sales/installment_detail.html', context)


@login_required
def make_payment(request, schedule_id):
    """Make payment against an installment schedule"""
    schedule = get_object_or_404(InstallmentSchedule, id=schedule_id)
    
    if request.method == 'POST':
        amount = Decimal(request.POST.get('amount', 0))
        payment_method = request.POST.get('payment_method', 'cash')
        notes = request.POST.get('notes', '')
        
        if amount <= 0:
            messages.error(request, 'Invalid payment amount!')
            return redirect('sales:installment_detail', plan_id=schedule.plan.id)
        
        if amount > schedule.remaining_balance:
            messages.error(request, f'Amount exceeds remaining balance of Rs{schedule.remaining_balance}')
            return redirect('sales:installment_detail', plan_id=schedule.plan.id)
        
        # Create payment
        InstallmentPayment.objects.create(
            schedule=schedule,
            amount_paid=amount,
            received_by=request.user,
            payment_method=payment_method,
            notes=notes
        )
        
        # Update schedule amount paid
        schedule.amount_paid = schedule.payments.aggregate(total=Sum('amount_paid'))['total'] or 0
        schedule.update_status()
        
        # Update invoice status
        invoice = schedule.invoice
        total_paid = sum(s.amount_paid for s in invoice.installment_schedules.all())
        
        if total_paid >= invoice.grand_total:
            invoice.status = 'paid'
        elif total_paid > 0:
            invoice.status = 'partial'
        invoice.save()
        
        messages.success(request, f'Payment of Rs{amount} recorded successfully!')
        return redirect('sales:installment_detail', plan_id=schedule.plan.id)
    
    context = {
        'schedule': schedule,
        'remaining': schedule.remaining_balance,
    }
    return render(request, 'sales/make_payment.html', context)


@login_required
def payment_history(request, invoice_id):
    """View all payments for an invoice"""
    invoice = get_object_or_404(SaleInvoice, id=invoice_id)
    payments = InstallmentPayment.objects.filter(
        schedule__invoice=invoice
    ).select_related('schedule', 'received_by').order_by('-date_paid')
    
    context = {
        'invoice': invoice,
        'payments': payments,
    }
    return render(request, 'sales/payment_history.html', context)


@login_required
def early_settlement(request, invoice_id):
    """Process early settlement of installment"""
    invoice = get_object_or_404(SaleInvoice, id=invoice_id)
    
    if request.method == 'POST':
        settlement_date = request.POST.get('settlement_date')
        discount_given = Decimal(request.POST.get('discount_given', 0))
        amount_paid = Decimal(request.POST.get('amount_paid', 0))
        notes = request.POST.get('notes', '')
        
        # Calculate outstanding
        total_paid = sum(
            s.amount_paid for s in invoice.installment_schedules.all()
        )
        total_outstanding = invoice.grand_total - total_paid
        
        # Create early settlement record
        EarlySettlement.objects.create(
            invoice=invoice,
            settlement_date=settlement_date,
            total_outstanding=total_outstanding,
            discount_given=discount_given,
            amount_paid=amount_paid,
            processed_by=request.user,
            notes=notes
        )
        
        # Mark invoice as paid
        invoice.status = 'paid'
        invoice.save()
        
        # Mark all schedules as paid
        for schedule in invoice.installment_schedules.all():
            if schedule.amount_paid < schedule.amount_due:
                # Add remaining as payment
                InstallmentPayment.objects.create(
                    schedule=schedule,
                    amount_paid=schedule.remaining_balance,
                    received_by=request.user,
                    payment_method='early_settlement',
                    notes=f'Early settlement on {settlement_date}'
                )
                schedule.amount_paid = schedule.amount_due
                schedule.status = 'paid'
                schedule.save()
        
        messages.success(request, 'Invoice settled early successfully!')
        return redirect('sales:invoice_detail', pk=invoice.id)
    
    # Calculate early settlement details
    total_paid = sum(s.amount_paid for s in invoice.installment_schedules.all())
    remaining = invoice.grand_total - total_paid
    future_schedules = invoice.installment_schedules.filter(
        due_date__gt=timezone.now().date(),
        status__in=['pending', 'partial']
    )
    
    context = {
        'invoice': invoice,
        'remaining': remaining,
        'future_schedules': future_schedules,
    }
    return render(request, 'sales/early_settlement.html', context)


# ==================== CART/POS VIEWS ====================

@login_required
def pos(request):
    """Point of Sale interface with cart"""
    # FIX 3: Customer model has no is_active — use is_blocked=False instead
    # FIX 4: Product model — removed is_active filter (add back if your Product model has it)
    products = Product.objects.filter(quantity__gt=0)
    customers = Customer.objects.filter(is_blocked=False)
    cart = request.session.get('cart', {})
    
    # Calculate cart totals
    cart_total = 0
    cart_items = []
    for product_id, item in cart.items():
        product = Product.objects.get(id=product_id)
        item_total = Decimal(str(item['quantity'])) * Decimal(str(item['price']))
        cart_total += item_total
        cart_items.append({
            'id': product_id,
            'name': product.name,
            'quantity': item['quantity'],
            'price': item['price'],
            'total': item_total,
            'sku': product.sku,
        })
    
    context = {
        'products': products,
        'customers': customers,
        'cart_items': cart_items,
        'cart_total': cart_total,
    }
    return render(request, 'sales/pos.html', context)


@login_required
def add_to_cart(request):
    """Add product to cart (AJAX)"""
    if request.method == 'POST':
        product_id = str(request.POST.get('product_id'))
        quantity = int(request.POST.get('quantity', 1))
        
        product = get_object_or_404(Product, id=product_id)
        
        if quantity > product.quantity:
            return JsonResponse({'success': False, 'error': 'Not enough stock!'})
        
        cart = request.session.get('cart', {})
        
        if product_id in cart:
            cart[product_id]['quantity'] += quantity
        else:
            cart[product_id] = {
                'name': product.name,
                'quantity': quantity,
                'price': str(product.selling_price),
                'sku': product.sku
            }
        
        request.session['cart'] = cart
        return JsonResponse({'success': True})
    
    return JsonResponse({'success': False})


@login_required
def remove_from_cart(request):
    """Remove item from cart (AJAX)"""
    if request.method == 'POST':
        product_id = str(request.POST.get('product_id'))
        cart = request.session.get('cart', {})
        
        if product_id in cart:
            del cart[product_id]
            request.session['cart'] = cart
            return JsonResponse({'success': True})
    
    return JsonResponse({'success': False})


@login_required
def update_cart(request):
    """Update cart item quantity (AJAX)"""
    if request.method == 'POST':
        product_id = str(request.POST.get('product_id'))
        quantity = int(request.POST.get('quantity', 1))
        
        product = get_object_or_404(Product, id=product_id)
        
        if quantity > product.quantity:
            return JsonResponse({'success': False, 'error': 'Not enough stock!'})
        
        cart = request.session.get('cart', {})
        
        if product_id in cart:
            if quantity <= 0:
                del cart[product_id]
            else:
                cart[product_id]['quantity'] = quantity
            request.session['cart'] = cart
            return JsonResponse({'success': True})
    
    return JsonResponse({'success': False})


@login_required
def clear_cart(request):
    """Clear entire cart"""
    request.session['cart'] = {}
    return JsonResponse({'success': True})


# ==================== CUSTOMER VIEWS ====================

@login_required
def customer_list(request):
    """List all customers"""
    # FIX 5: Customer model has no is_active — use is_blocked=False instead
    customers = Customer.objects.filter(is_blocked=False)
    return render(request, 'sales/customer_list.html', {'customers': customers})


@login_required
def customer_create(request):
    """Create new customer"""
    if request.method == 'POST':
        name = request.POST.get('name')
        phone = request.POST.get('phone')
        email = request.POST.get('email')
        address = request.POST.get('address')
        
        customer = Customer.objects.create(
            name=name,
            phone=phone,
            email=email,
            address=address
        )
        messages.success(request, f'Customer {name} created successfully!')
        return redirect('sales:customer_list')
    
    return render(request, 'sales/customer_form.html')
