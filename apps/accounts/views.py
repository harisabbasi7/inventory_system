# C:\Users\Administrator\inventory_system\apps\accounts\views.py
from django.contrib.auth import login, logout, update_session_auth_hash
from django.contrib.auth.decorators import login_required
from django.contrib.auth.forms import PasswordChangeForm
from django.contrib import messages
from django.shortcuts import render, redirect, get_object_or_404
from django.views.generic import ListView, CreateView, UpdateView
from django.contrib.auth.mixins import LoginRequiredMixin
from django.urls import reverse_lazy
from django.core.exceptions import PermissionDenied
from .models import User
from .forms import UserCreationForm, UserUpdateForm

# Dashboard View
@login_required
def dashboard(request):
    """Main dashboard view"""
    return render(request, 'accounts/dashboard.html')

# User List View
class UserListView(LoginRequiredMixin, ListView):
    model = User
    template_name = 'accounts/user_list.html'
    context_object_name = 'users'

    def dispatch(self, request, *args, **kwargs):
        if not request.user.is_authenticated:
            return redirect('accounts:login')
        if not (request.user.is_admin or request.user.is_manager):
            messages.error(request, 'You do not have permission to view this page.')
            return redirect('dashboard')
        return super().dispatch(request, *args, **kwargs)

    def get_queryset(self):
        return User.objects.exclude(pk=self.request.user.pk).order_by('role', 'username')

# Create User View
@login_required
def create_user(request):
    if not (request.user.is_admin or request.user.is_manager):
        messages.error(request, 'You do not have permission to create users.')
        return redirect('dashboard')
    
    if request.method == 'POST':
        form = UserCreationForm(request.POST)
        if form.is_valid():
            user = form.save(commit=False)
            user.created_by = request.user
            user.save()
            messages.success(request, f'User {user.username} created successfully.')
            return redirect('accounts:user_list')
        else:
            messages.error(request, 'Please correct the errors below.')
    else:
        form = UserCreationForm()
    
    return render(request, 'accounts/user_form.html', {'form': form, 'title': 'Create User'})

# Edit User View
@login_required
def edit_user(request, pk):
    if not (request.user.is_admin or request.user.is_manager):
        messages.error(request, 'You do not have permission to edit users.')
        return redirect('dashboard')
    
    user = get_object_or_404(User, pk=pk)
    
    if request.method == 'POST':
        form = UserUpdateForm(request.POST, instance=user)
        if form.is_valid():
            form.save()
            messages.success(request, f'User {user.username} updated successfully.')
            return redirect('accounts:user_list')
    else:
        form = UserUpdateForm(instance=user)
    
    return render(request, 'accounts/user_form.html', {'form': form, 'title': 'Edit User'})

# Toggle User Active Status
@login_required
def toggle_user_active(request, pk):
    if not request.user.is_admin:
        messages.error(request, 'Only administrators can change user status.')
        return redirect('accounts:user_list')
    
    user = get_object_or_404(User, pk=pk)
    if user == request.user:
        messages.error(request, 'You cannot change your own status.')
        return redirect('accounts:user_list')
    
    user.is_active = not user.is_active
    user.save()
    status = 'activated' if user.is_active else 'deactivated'
    messages.success(request, f'User {user.username} {status}.')
    return redirect('accounts:user_list')

# Reset User Password
@login_required
def reset_user_password(request, pk):
    if not request.user.is_admin:
        messages.error(request, 'Only administrators can reset passwords.')
        return redirect('accounts:user_list')
    
    user = get_object_or_404(User, pk=pk)
    
    if request.method == 'POST':
        new_password = request.POST.get('new_password')
        confirm_password = request.POST.get('confirm_password')
        
        if not new_password or not confirm_password:
            messages.error(request, 'Please fill in both password fields.')
            return render(request, 'accounts/reset_password.html', {'target_user': user})
        
        if new_password != confirm_password:
            messages.error(request, 'Passwords do not match.')
            return render(request, 'accounts/reset_password.html', {'target_user': user})
        
        if len(new_password) < 8:
            messages.error(request, 'Password must be at least 8 characters long.')
            return render(request, 'accounts/reset_password.html', {'target_user': user})
        
        user.set_password(new_password)
        user.save()
        messages.success(request, f'Password for {user.username} has been reset successfully.')
        return redirect('accounts:user_list')
    
    return render(request, 'accounts/reset_password.html', {'target_user': user})

# DELETE USER FUNCTION - THIS IS WHAT YOU NEED TO ADD
@login_required
def delete_user(request, pk):
    """Delete a user from the system"""
    # Check if user is admin
    if not request.user.is_admin:
        messages.error(request, 'Only administrators can delete users.')
        return redirect('accounts:user_list')
    
    # Get the user to delete
    user_to_delete = get_object_or_404(User, pk=pk)
    
    # Prevent deleting yourself
    if user_to_delete == request.user:
        messages.error(request, 'You cannot delete your own account.')
        return redirect('accounts:user_list')
    
    # Prevent deleting the last admin
    admin_count = User.objects.filter(role='admin', is_active=True).count()
    if user_to_delete.role == 'admin' and admin_count <= 1:
        messages.error(request, 'Cannot delete the last admin user.')
        return redirect('accounts:user_list')
    
    # Store username for success message
    username = user_to_delete.username
    
    # Delete the user
    user_to_delete.delete()
    
    messages.success(request, f'User {username} has been deleted successfully.')
    return redirect('accounts:user_list')