# apps/customers/views.py
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.db.models import Q
from .models import Customer


@login_required
def customer_list(request):
    customers = Customer.objects.all().order_by('-created_at')
    q = request.GET.get('q')
    if q:
        customers = customers.filter(
            Q(name__icontains=q) |
            Q(nic__icontains=q) |
            Q(phone__icontains=q) |
            Q(email__icontains=q)
        )
    return render(request, 'customers/customer_list.html', {'customers': customers, 'q': q})


@login_required
def customer_create(request):
    if request.method == 'POST':
        name = request.POST.get('name')
        nic = request.POST.get('nic')
        phone = request.POST.get('phone')
        email = request.POST.get('email', '')
        address = request.POST.get('address', '')
        credit_limit = request.POST.get('credit_limit', 0)
        installment_eligible = 'installment_eligible' in request.POST
        if Customer.objects.filter(nic=nic).exists():
            messages.error(request, 'A customer with this NIC already exists.')
            return render(request, 'customers/customer_form.html', {'action': 'Create'})
        customer = Customer.objects.create(
            name=name, nic=nic, phone=phone, email=email,
            address=address, credit_limit=credit_limit,
            installment_eligible=installment_eligible,
            created_by=request.user,
        )
        messages.success(request, f'Customer "{customer.name}" created successfully!')
        return redirect('customers:customer_detail', pk=customer.id)
    return render(request, 'customers/customer_form.html', {'action': 'Create'})


@login_required
def customer_detail(request, pk):
    customer = get_object_or_404(Customer, pk=pk)
    from apps.sales.models import SaleInvoice, InstallmentSchedule
    invoices = SaleInvoice.objects.filter(customer=customer).order_by('-created_at')
    overdue = InstallmentSchedule.objects.filter(
        invoice__customer=customer, status='overdue'
    )
    return render(request, 'customers/customer_detail.html', {
        'customer': customer, 'invoices': invoices, 'overdue': overdue,
    })


@login_required
def customer_edit(request, pk):
    customer = get_object_or_404(Customer, pk=pk)
    if request.method == 'POST':
        customer.name = request.POST.get('name')
        customer.phone = request.POST.get('phone')
        customer.email = request.POST.get('email', '')
        customer.address = request.POST.get('address', '')
        customer.credit_limit = request.POST.get('credit_limit', 0)
        customer.installment_eligible = 'installment_eligible' in request.POST
        customer.save()
        messages.success(request, f'Customer "{customer.name}" updated!')
        return redirect('customers:customer_detail', pk=customer.id)
    return render(request, 'customers/customer_form.html', {'action': 'Edit', 'customer': customer})


@login_required
def customer_block(request, pk):
    customer = get_object_or_404(Customer, pk=pk)
    if request.method == 'POST':
        customer.is_blocked = True
        customer.block_reason = request.POST.get('reason', '')
        customer.save()
        messages.warning(request, f'Customer "{customer.name}" blocked.')
        return redirect('customers:customer_detail', pk=customer.id)
    return render(request, 'customers/customer_block.html', {'customer': customer})


@login_required
def customer_unblock(request, pk):
    customer = get_object_or_404(Customer, pk=pk)
    customer.is_blocked = False
    customer.block_reason = ''
    customer.save()
    messages.success(request, f'Customer "{customer.name}" unblocked.')
    return redirect('customers:customer_detail', pk=customer.id)
