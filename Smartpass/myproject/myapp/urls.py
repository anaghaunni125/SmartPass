from django.urls import path
from . import views
from django.conf import settings
from django.conf.urls.static import static 

urlpatterns = [
    path('', views.home, name='home'),
    path('register/', views.register, name='register'),
    path('login/', views.user_login, name='login'),
    path('logout/', views.user_logout, name='logout'),
    path('profile/', views.profile, name='profile'),
    path('dashboard/', views.dashboard, name='dashboard'),
    path('admin-portal/', views.admin_home, name='admin_home'),
    path('apply-concession/', views.apply_concession, name='apply_concession'),
    path('recharge-wallet/', views.recharge_wallet, name='recharge_wallet'),
    path('payment-page/', views.payment_page, name='payment_page'),
    path('process-payment/', views.process_payment, name='process_payment'),
    path('travel-history/', views.travel_history, name='travel_history'),
    path('simulate-travel/', views.simulate_travel, name='simulate_travel'),
    path('staff/dashboard/', views.staff_dashboard, name='staff_dashboard'),
    path('staff/verify/', views.staff_verify_applications, name='staff_verify_applications'),
    path('staff/process/<int:pk>/', views.staff_process_application, name='staff_process_application'),
    path('rto/dashboard/', views.rto_dashboard, name='rto_dashboard'),
    path('rto/verify/', views.rto_verify_list, name='rto_verify_list'),
    path('rto/process/<int:pk>/', views.rto_process_application, name='rto_process_application'),
    path('view-smartpass/', views.view_smartpass, name='view_smartpass'),
    path('routes-fares/', views.view_routes, name='view_routes'),
    path('conductor/dashboard/', views.conductor_dashboard, name='conductor_dashboard'),
    path('conductor/home/', views.conductor_home, name='conductor_home'),
    path('conductor/process/', views.conductor_process_pass, name='conductor_process_pass'),

    path('admin-custom/dashboard/', views.admin_dashboard, name='admin_dashboard'),
    path('admin-custom/users/', views.admin_user_list, name='admin_user_list'),
    path('add-user/', views.admin_user_form, name='add_user'),
    path('admin-custom/users/edit/<int:user_id>/', views.admin_user_form, name='admin_user_edit'),
    path('admin-custom/users/toggle/<int:user_id>/', views.admin_toggle_user_status, name='admin_toggle_user_status'),
    path('admin-custom/users/delete/<int:user_id>/', views.admin_delete_user, name='admin_user_delete'),
    path('admin-custom/routes/', views.admin_route_list, name='admin_route_list'),
    path('admin-custom/settings/', views.admin_settings, name='admin_settings'),
    path('admin-custom/wallets/', views.admin_wallet_management, name='admin_wallet_management'),
    path('admin-custom/reports/', views.admin_reports, name='admin_reports'),
    path('admin-custom/users/recharge/<int:user_id>/', views.admin_recharge_user_wallet, name='admin_recharge_user_wallet'),
    path('notifications/', views.notifications, name='notifications'),
] + static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)