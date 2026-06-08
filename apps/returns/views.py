# apps/returns/views.py
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.utils import timezone
from decimal import Decimal

from .models import ReturnRequest, ReturnItem
from apps.sales.models import SaleInvoice, SaleInvoiceItem


@login_required
def return_list(request):
    returns = ReturnRequest.objects.select_related(
        'invoice', 'requested_by'
    ).order_by('-return_date')

    status = request.GET.get('status', '')
    if status:
        returns = returns.filter(status=status)

    context = {
        'returns': returns,
        'status_filter': status,
        'status_choices': ReturnRequest.Status.choices,
    }
    return render(request, 'returns/return_list.html', context)


@login_required
def return_create(request):
    if request.method == 'POST':
        invoice_id  = request.POST.get('invoice')
        reason      = request.POST.get('reason', '')
        condition   = request.POST.get('condition', '')
        refund_type = request.POST.get('refund_type', 'cash')

        invoice = get_object_or_404(SaleInvoice, pk=invoice_id)

        return_req = ReturnRequest.objects.create(
            invoice=invoice,
            reason=reason,
            condition=condition,
            refund_type=refund_type,
            status='pending',
            requested_by=request.user,
        )

        # Items
        item_ids   = request.POST.getlist('sale_item_id')
        quantities = request.POST.getlist('quantity')
        restock_ids = request.POST.getlist('restock')

        total_refund = Decimal('0')
        for item_id, qty in zip(item_ids, quantities):
            if item_id and qty:
                sale_item = get_object_or_404(SaleInvoiceItem, pk=item_id)
                qty_dec   = Decimal(str(qty))
                restock   = str(item_id) in restock_ids
                ReturnItem.objects.create(
                    return_request=return_req,
                    sale_item=sale_item,
                    quantity=qty_dec,
                    restock=restock,
                )
                total_refund += qty_dec * sale_item.unit_price

        return_req.refund_amount = total_refund
        return_req.save()

        messages.success(request, f'Return request created for Invoice #{invoice.invoice_number}')
        return redirect('returns:return_detail', pk=return_req.pk)

    # GET — show form with invoice search
    invoice_id = request.GET.get('invoice')
    invoice    = None
    items      = []
    if invoice_id:
        invoice = SaleInvoice.objects.filter(pk=invoice_id).first()
        if invoice:
            items = invoice.items.select_related('product').all()

    invoices = SaleInvoice.objects.filter(
        status__in=['confirmed', 'paid', 'partial']
    ).select_related('customer').order_by('-created_at')[:50]

    context = {
        'invoices': invoices,
        'selected_invoice': invoice,
        'items': items,
        'refund_choices': ReturnRequest.RefundType.choices,
    }
    return render(request, 'returns/return_form.html', context)


@login_required
def return_detail(request, pk):
    return_req = get_object_or_404(
        ReturnRequest.objects.select_related(
            'invoice', 'invoice__customer',
            'requested_by', 'reviewed_by'
        ), pk=pk
    )
    items = return_req.items.select_related(
        'sale_item', 'sale_item__product'
    ).all()
    context = {
        'return_req': return_req,
        'items': items,
    }
    return render(request, 'returns/return_detail.html', context)


@login_required
def return_approve(request, pk):
    return_req = get_object_or_404(ReturnRequest, pk=pk)
    if request.method == 'POST':
        return_req.status      = 'approved'
        return_req.reviewed_by = request.user
        return_req.reviewed_at = timezone.now()
        return_req.save()

        # Restock items if flagged
        for item in return_req.items.select_related('sale_item__product').all():
            if item.restock:
                product = item.sale_item.product
                product.quantity += item.quantity
                product.save()

        messages.success(request, f'Return #{return_req.pk} approved and stock updated.')
        return redirect('returns:return_detail', pk=return_req.pk)
    return render(request, 'returns/return_confirm.html', {
        'return_req': return_req, 'action': 'approve'
    })


@login_required
def return_reject(request, pk):
    return_req = get_object_or_404(ReturnRequest, pk=pk)
    if request.method == 'POST':
        return_req.status      = 'rejected'
        return_req.reviewed_by = request.user
        return_req.reviewed_at = timezone.now()
        return_req.save()
        messages.warning(request, f'Return #{return_req.pk} rejected.')
        return redirect('returns:return_detail', pk=return_req.pk)
    return render(request, 'returns/return_confirm.html', {
        'return_req': return_req, 'action': 'reject'
    })