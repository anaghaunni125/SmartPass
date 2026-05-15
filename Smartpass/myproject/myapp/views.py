from django.db.models import Sum, Count
from django.utils import timezone
from decimal import Decimal
import qrcode
import io
from django.core.files.base import ContentFile
from django.shortcuts import render, redirect
from django.contrib import messages
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.hashers import make_password
from django.contrib.auth.decorators import login_required
from .models import User, ConcessionApplication, Transaction, TravelHistory, BusRoute, GlobalSettings, Notification

def create_notification(user, message, notification_type='Info'):
    Notification.objects.create(user=user, message=message, notification_type=notification_type)


# Create your views here.

def home(request):
    if request.user.is_authenticated:
        return redirect('dashboard')
    return render(request, 'index.html')

def register(request):
    if request.method == 'POST':
        fullname = request.POST.get('fullname')
        email = request.POST.get('email')
        password = request.POST.get('password')
        phone = request.POST.get('phone')
        address = request.POST.get('address')
        role = request.POST.get('role')
        profile_img = request.FILES.get('profile')

        if User.objects.filter(email=email).exists():
            messages.error(request, 'Email already exists')
            return redirect('register')

        user_data = {
            'fullname': fullname,
            'email': email,
            'password': make_password(password),
            'phone': phone,
            'address': address,
            'role': role,
        }

        if role == 'student':
            user_data.update({
                'college_name': request.POST.get('college_name'),
                'student_id_number': request.POST.get('student_id'),
                'course': request.POST.get('course'),
                'year_of_study': request.POST.get('year'),
                'enrollment_proof': request.FILES.get('enrollment_proof'),
            })
        elif role == 'staff':
            user_data.update({
                'college_name': request.POST.get('college_name_staff'),
                'position': request.POST.get('position'),
            })
        elif role == 'rto':
            user_data.update({
                'rto_place': request.POST.get('rto_place'),
                'rto_proof': request.FILES.get('rto_proof'),
            })
        elif role == 'conductor':
            user_data.update({
                'vehicle_name': request.POST.get('vehicle_name'),
                'route': request.POST.get('conductor_route'),
            })

        user = User.objects.create(**user_data)
        if profile_img:
            user.profile = profile_img
        user.save()
        messages.success(request, 'Registration successful. Please login.')
        return redirect('login')
    return render(request, 'register.html')

def user_login(request):
    if request.method == 'POST':
        email = request.POST.get('email')
        password = request.POST.get('password')
        user = authenticate(request, email=email, password=password)
        if user is not None:
            login(request, user)
            messages.success(request, f'Welcome back, {user.fullname}!')
            return redirect('dashboard')
        else:
            messages.error(request, 'Invalid email or password')
    return render(request, 'login.html')

def user_logout(request):
    logout(request)
    messages.info(request, 'You have been logged out.')
    return redirect('home')

@login_required
def profile(request):
    if request.method == 'POST':
        user = request.user
        user.fullname = request.POST.get('fullname')
        user.phone = request.POST.get('phone')
        user.address = request.POST.get('address')
        if request.FILES.get('profile'):
            user.profile = request.FILES.get('profile')
        user.save()
        messages.success(request, 'Profile updated successfully.')
        return redirect('profile')
    return render(request, 'profile.html')

@login_required
def admin_home(request):
    if not request.user.is_superuser and request.user.role != 'admin':
        return redirect('dashboard')
    return render(request, 'admin_home.html')

@login_required
def dashboard(request):
    if request.user.role == 'admin' or request.user.is_superuser:
        return redirect('admin_home')
    elif request.user.role == 'staff':
        return redirect('staff_dashboard')
    elif request.user.role == 'rto':
        return redirect('rto_dashboard')
    elif request.user.role == 'conductor':
        return redirect('conductor_home')

    
    # Students stay on the default dashboard
    # Check for zero balance and notify if not already notified
    if request.user.role == 'student' and request.user.wallet_balance <= 0:
        if not Notification.objects.filter(user=request.user, notification_type='Balance', is_read=False).exists():
            create_notification(request.user, "Your wallet balance is zero. Please recharge to continue traveling.", "Balance")


    applications = ConcessionApplication.objects.filter(student=request.user).order_by('-created_at')
    transactions = Transaction.objects.filter(user=request.user).order_by('-timestamp')[:5]
    unread_notifications_count = Notification.objects.filter(user=request.user, is_read=False).count()
    
    return render(request, 'dashboard.html', {
        'applications': applications,
        'transactions': transactions,
        'unread_notifications_count': unread_notifications_count
    })


@login_required
def apply_concession(request):
    if request.method == 'POST':
        source = request.POST.get('source')
        destination = request.POST.get('destination')
        distance = request.POST.get('distance')
        
        source2 = request.POST.get('source2')
        destination2 = request.POST.get('destination2')
        distance2 = request.POST.get('distance2')
        
        id_proof = request.FILES.get('id_proof')

        ConcessionApplication.objects.create(
            student=request.user,
            source=source,
            destination=destination,
            distance=distance,
            source2=source2,
            destination2=destination2,
            distance2=distance2 if distance2 else None,
            id_proof=id_proof
        )
        messages.success(request, 'Application submitted successfully.')
        return redirect('dashboard')
    routes = BusRoute.objects.all()
    return render(request, 'apply_concession.html', {'routes': routes})

@login_required
def recharge_wallet(request):
    if request.method == 'POST':
        amount = request.POST.get('amount')
        custom_amount = request.POST.get('custom_amount')
        
        final_amount = 0
        if custom_amount:
            try:
                final_amount = float(custom_amount)
            except ValueError:
                messages.error(request, 'Invalid custom amount.')
                return redirect('recharge_wallet')
        elif amount:
            final_amount = float(amount)

        if final_amount <= 0:
            messages.error(request, 'Please enter a valid amount.')
            return redirect('recharge_wallet')

        # Store payment amount in session and redirect to payment page
        request.session['pending_recharge'] = final_amount
        return redirect('payment_page')
    return render(request, 'recharge_wallet.html')

@login_required
def payment_page(request):
    recharge_amount = request.session.get('pending_recharge')
    if not recharge_amount:
        messages.error(request, "No pending recharge found.")
        return redirect('recharge_wallet')
    
    return render(request, 'payment_page.html', {'amount': recharge_amount})

@login_required
def process_payment(request):
    if request.method != 'POST':
        return redirect('recharge_wallet')
        
    recharge_amount = request.session.get('pending_recharge')
    if not recharge_amount:
        messages.error(request, "Session expired or invalid. Please try again.")
        return redirect('recharge_wallet')
    
    payment_method = request.POST.get('payment_method')
    
    # Mock processing based on method
    if payment_method == 'upi':
        upi_id = request.POST.get('upi_id')
        upi_pin = request.POST.get('upi_pin')
        if not upi_id or not upi_pin:
            messages.error(request, "Please provide UPI ID and PIN.")
            return redirect('payment_page')
    elif payment_method == 'card':
        card_number = request.POST.get('card_number')
        expiry = request.POST.get('expiry')
        cvv = request.POST.get('cvv')
        if not card_number or not expiry or not cvv:
            messages.error(request, "Please provide all card details.")
            return redirect('payment_page')
    elif payment_method == 'netbanking':
        bank = request.POST.get('bank')
        if not bank:
            messages.error(request, "Please select a bank.")
            return redirect('payment_page')
    else:
        messages.error(request, "Invalid payment method.")
        return redirect('payment_page')

    # Successful mock payment
    user = request.user
    user.wallet_balance += Decimal(str(recharge_amount))
    user.save()

    Transaction.objects.create(
        user=user,
        amount=recharge_amount,
        transaction_type='Recharge'
    )
    
    # Clear session
    del request.session['pending_recharge']
    
    create_notification(user, f"Recharge Successful! Rs.{recharge_amount} has been added to your wallet.", "Recharge")

    
    messages.success(request, f'Payment of ₹{recharge_amount} successful! Wallet updated.')

    return redirect('dashboard')

@login_required
def travel_history(request):
    history = TravelHistory.objects.filter(user=request.user).order_by('-date')
    return render(request, 'travel_history.html', {
        'history': history,
        'transactions': Transaction.objects.filter(user=request.user).order_by('-timestamp')
    })

def view_routes(request):
    routes = BusRoute.objects.all()
    settings_obj = GlobalSettings.objects.first()
    return render(request, 'view_routes.html', {
        'routes': routes,
        'settings': settings_obj
    })

@login_required
def simulate_travel(request):
    user = request.user
    
    # Check if student has an approved pass (SmartPass)
    active_pass = ConcessionApplication.objects.filter(student=user, status='Approved').first()
    if not active_pass:
        messages.error(request, 'You do not have an active SmartPass. Please apply and wait for RTO approval.')
        return redirect('dashboard')

    # Get global fare settings
    settings_obj = GlobalSettings.objects.first()
    fare = settings_obj.standard_fare if settings_obj else Decimal('20.00')
    if user.wallet_balance < fare:
        messages.error(request, f'Insufficient balance to travel. Fare is ₹{fare}.')
        return redirect('dashboard')
    
    user.wallet_balance -= fare
    user.save()

    Transaction.objects.create(
        user=user,
        amount=fare,
        transaction_type='Travel'
    )
    
    TravelHistory.objects.create(
        user=user,
        route=f"SmartPass Scan ({active_pass.source} to {active_pass.destination})",
        fare=fare
    )
    
    messages.success(request, f'Conductor scanned your SmartPass ({active_pass.pass_id}). ₹{fare} deducted.')
    return redirect('travel_history')

@login_required
def staff_dashboard(request):
    if request.user.role != 'staff' and not request.user.is_superuser and request.user.role != 'admin':
        return redirect('dashboard')
    
    # Applications for the same college
    college = request.user.college_name
    all_apps = ConcessionApplication.objects.filter(student__college_name=college)
    
    context = {
        'total_apps': all_apps.count(),
        'pending_apps': all_apps.filter(status='Pending').count(),
        'verified_apps': all_apps.filter(status='Verified').count(),
        'rejected_apps': all_apps.filter(status='Rejected').count(),
    }
    return render(request, 'staff_dashboard.html', context)

@login_required
def staff_verify_applications(request):
    if request.user.role != 'staff' and not request.user.is_superuser and request.user.role != 'admin':
        return redirect('dashboard')
    
    college = request.user.college_name
    applications = ConcessionApplication.objects.filter(student__college_name=college).order_by('-created_at')
    return render(request, 'staff_verify_applications.html', {'applications': applications})

@login_required
def staff_process_application(request, pk):
    if request.user.role != 'staff' and not request.user.is_superuser and request.user.role != 'admin':
        return redirect('dashboard')
    
    application = ConcessionApplication.objects.get(pk=pk)
    if application.student.college_name != request.user.college_name:
        messages.error(request, "Permission denied.")
        return redirect('staff_verify_applications')

    if request.method == 'POST':
        action = request.POST.get('action')
        if action == 'approve':
            application.status = 'Verified'
            messages.success(request, "Application verified and forwarded to RTO.")
        elif action == 'reject':
            reason = request.POST.get('reason')
            application.status = 'Rejected'
            application.rejection_reason = reason
            messages.error(request, f"Application rejected: {reason}")
        
        application.save()
        return redirect('staff_verify_applications')
    
    return render(request, 'staff_verify_detail.html', {'app': application})

@login_required
def view_smartpass(request):
    if request.user.role != 'student':
        return redirect('dashboard')
    
    active_pass = ConcessionApplication.objects.filter(student=request.user, status='Approved').last()
    if not active_pass:
        messages.warning(request, "You don't have an approved SmartPass yet.")
        return redirect('dashboard')
        
    return render(request, 'smartpass_card.html', {'app': active_pass})

@login_required
def rto_dashboard(request):
    if request.user.role != 'rto' and not request.user.is_superuser and request.user.role != 'admin':
        return redirect('dashboard')
    
    apps = ConcessionApplication.objects.all()
    context = {
        'total_apps': apps.count(),
        'verified_apps': apps.filter(status='Verified').count(),
        'approved_apps': apps.filter(status='Approved').count(),
        'rejected_apps': apps.filter(status='Rejected').count(),
    }
    return render(request, 'rto_dashboard.html', context)

@login_required
def rto_verify_list(request):
    if request.user.role != 'rto' and not request.user.is_superuser and request.user.role != 'admin':
        return redirect('dashboard')
    
    applications = ConcessionApplication.objects.filter(status='Verified').order_by('-created_at')
    return render(request, 'rto_verify_list.html', {'applications': applications})

@login_required
def rto_process_application(request, pk):
    if request.user.role != 'rto' and not request.user.is_superuser and request.user.role != 'admin':
        return redirect('dashboard')
    
    application = ConcessionApplication.objects.get(pk=pk)
    
    if request.method == 'POST':
        action = request.POST.get('action')
        if action == 'approve':
            # Generate Pass ID
            import uuid
            pass_id = f"SP-{uuid.uuid4().hex[:8].upper()}"
            application.pass_id = pass_id
            application.status = 'Approved'
            
            # Generate QR Code
            routes_info = f"{application.source}-{application.destination}"
            if application.source2:
                routes_info += f", {application.source2}-{application.destination2}"
            
            qr_data = f"PassID:{pass_id}|Student:{application.student.fullname}|Routes:{routes_info}"
            qr = qrcode.QRCode(version=1, box_size=10, border=5)
            qr.add_data(qr_data)
            qr.make(fit=True)
            img = qr.make_image(fill_color="black", back_color="white")
            
            # Save QR image to model
            buffer = io.BytesIO()
            img.save(buffer, format='PNG')
            file_name = f"qr_{pass_id}.png"
            application.qr_code.save(file_name, ContentFile(buffer.getvalue()), save=False)
            
            messages.success(request, f"SmartPass {pass_id} generated successfully!")
            create_notification(application.student, f"Your concession card ({pass_id}) has been approved!", "Concession")


        elif action == 'reject':
            reason = request.POST.get('reason')
            application.status = 'Rejected'
            application.rejection_reason = reason
            messages.error(request, f"Application rejected: {reason}")
        
        application.save()
        return redirect('rto_verify_list')
    
    return render(request, 'rto_verify_detail.html', {'app': application})

@login_required
def conductor_dashboard(request):
    if request.user.role != 'conductor' and not request.user.is_superuser and request.user.role != 'admin':
        return redirect('dashboard')
    
    # If a Pass ID is provided in the query params (from scanning or manual entry)
    pass_id = request.GET.get('pass_id')
    student_info = None
    if pass_id:
        active_pass = ConcessionApplication.objects.filter(pass_id=pass_id, status='Approved').first()
        if active_pass:
            student_info = active_pass.student
        else:
            messages.error(request, f"No active SmartPass found for ID: {pass_id}")

    return render(request, 'conductor_dashboard.html', {
        'student_info': student_info,
        'pass_id': pass_id,
        'routes': BusRoute.objects.all()
    })

@login_required
def conductor_process_pass(request):
    if (request.user.role != 'conductor' and not request.user.is_superuser and request.user.role != 'admin') or request.method != 'POST':
        return redirect('dashboard')
    
    pass_id = request.POST.get('pass_id')
    route_id = request.POST.get('route_id')
    active_pass = ConcessionApplication.objects.filter(pass_id=pass_id, status='Approved').first()
    
    if not active_pass:
        messages.error(request, "Invalid SmartPass.")
        return redirect('conductor_dashboard')
    
    student = active_pass.student
    
    # Get fare from selected route, fallback to global settings
    route = None
    if route_id:
        route = BusRoute.objects.filter(id=route_id).first()
    
    if route and route.fare > 0:
        fare = Decimal(str(route.fare))
    else:
        settings_obj = GlobalSettings.objects.first()
        standard_fare = settings_obj.standard_fare if settings_obj else Decimal('20.00')
        concession_rate = settings_obj.concession_rate if settings_obj else Decimal('50.00')
        fare = standard_fare * (Decimal('1.00') - (concession_rate / Decimal('100.00')))
    
    if student.wallet_balance < fare:
        messages.error(request, f"Insufficient balance. Student wallet has ₹{student.wallet_balance}.")
        return redirect('conductor_dashboard')
    
    # Process deduction
    student.wallet_balance -= fare
    student.save()
    
    # Record transaction
    Transaction.objects.create(
        user=student,
        amount=fare,
        transaction_type='Travel'
    )
    
    # Record travel history with conductor
    TravelHistory.objects.create(
        user=student,
        conductor=request.user,
        route=f"{active_pass.source} to {active_pass.destination} (Conductor Authenticated)",
        fare=fare
    )
    
    messages.success(request, f"Fare of ₹{fare} deducted from {student.fullname}'s wallet. Balance: ₹{student.wallet_balance}")
    return redirect('conductor_dashboard')

@login_required
def admin_dashboard(request):
    if not request.user.is_superuser and request.user.role != 'admin':
        return redirect('dashboard')
    
    # from .models import User, ConcessionApplication, Transaction, TravelHistory
    context = {
        'total_students': User.objects.filter(role='student').count(),
        'total_staff': User.objects.filter(role='staff').count(),
        'total_conductors': User.objects.filter(role='conductor').count(),
        'total_applications': ConcessionApplication.objects.count(),
        'pending_apps': ConcessionApplication.objects.filter(status='Pending').count(),
        'approved_apps': ConcessionApplication.objects.filter(status='Approved').count(),
        'total_revenue': Transaction.objects.filter(transaction_type='Travel').aggregate(Sum('amount'))['amount__sum'] or 0,
        'recent_transactions': Transaction.objects.all().order_by('-timestamp')[:5],
    }
    return render(request, 'admin_dashboard.html', context)

@login_required
def admin_user_list(request):
    if not request.user.is_superuser and request.user.role != 'admin':
        return redirect('dashboard')
    
    role_filter = request.GET.get('role')
    # Filter only relevant roles as per request: student, staff, rto, conductor
    allowed_roles = ['student', 'staff', 'rto', 'conductor']
    users = User.objects.filter(role__in=allowed_roles).exclude(id=request.user.id).order_by('role')
    
    if role_filter:
        users = users.filter(role=role_filter)
        
    return render(request, 'admin_users.html', {'users_list': users, 'current_role': role_filter})

@login_required
def admin_user_form(request, user_id=None):
    if not request.user.is_superuser and request.user.role != 'admin':
        return redirect('dashboard')
    
    target_user = None
    if user_id:
        target_user = User.objects.get(id=user_id)
    
    if request.method == 'POST':
        email = request.POST.get('email')
        fullname = request.POST.get('fullname')
        phone = request.POST.get('phone')
        role = request.POST.get('role')
        status = request.POST.get('status')
        address = request.POST.get('address')
        password = request.POST.get('password')
        
        user_data = {
            'email': email,
            'fullname': fullname,
            'phone': phone,
            'role': role,
            'status': status,
            'address': address,
        }

        # Role specific data
        if role == 'student':
            user_data.update({
                'college_name': request.POST.get('college_name'),
                'student_id_number': request.POST.get('student_id_number'),
                'course': request.POST.get('course'),
                'year_of_study': request.POST.get('year_of_study'),
            })
        elif role == 'staff':
            user_data.update({
                'college_name': request.POST.get('college_name_staff'),
                'position': request.POST.get('position'),
            })
        elif role == 'rto':
            user_data.update({
                'rto_place': request.POST.get('rto_place'),
            })
        elif role == 'conductor':
            user_data.update({
                'vehicle_name': request.POST.get('vehicle_name'),
                'route': request.POST.get('conductor_route'),
            })

        if not target_user:
            if User.objects.filter(email=email).exists():
                messages.error(request, "A user with this email already exists.")
                return render(request, 'admin_user_form.html', {'target_user': target_user})
            
            user_data['username'] = email
            target_user = User.objects.create(**user_data)
            if password:
                target_user.set_password(password)
            target_user.save()
            messages.success(request, f"User {email} created successfully.")
        else:
            for key, value in user_data.items():
                setattr(target_user, key, value)
            if password:
                target_user.set_password(password)
            target_user.save()
            messages.success(request, f"User {email} updated successfully.")
            
        return redirect('admin_user_list')
        
    return render(request, 'admin_user_form.html', {'target_user': target_user})

@login_required
def admin_toggle_user_status(request, user_id):
    if not request.user.is_superuser and request.user.role != 'admin':
        return redirect('dashboard')
    
    target_user = User.objects.get(id=user_id)
    if target_user.status == 'active':
        target_user.status = 'inactive'
        messages.warning(request, f"User {target_user.email} has been deactivated.")
    else:
        target_user.status = 'active'
        messages.success(request, f"User {target_user.email} has been activated.")
    
    target_user.save()
    return redirect('admin_user_list')

@login_required
def admin_route_list(request):
    if not request.user.is_superuser and request.user.role != 'admin':
        return redirect('dashboard')
    
    # from .models import BusRoute
    if request.method == 'POST':
        source = request.POST.get('source')
        destination = request.POST.get('destination')
        distance = request.POST.get('distance')
        fare = request.POST.get('fare', 0)
        BusRoute.objects.create(source=source, destination=destination, distance=distance, fare=fare)
        messages.success(request, "New route added successfully.")
        return redirect('admin_route_list')
        
    routes = BusRoute.objects.all()
    return render(request, 'admin_routes.html', {'routes': routes})

@login_required
def admin_settings(request):
    if not request.user.is_superuser and request.user.role != 'admin':
        return redirect('dashboard')
    
    # from .models import GlobalSettings
    settings_obj, created = GlobalSettings.objects.get_or_create(id=1)
    
    if request.method == 'POST':
        settings_obj.standard_fare = request.POST.get('standard_fare')
        settings_obj.concession_rate = request.POST.get('concession_rate')
        settings_obj.save()
        messages.success(request, "Global settings updated successfully.")
        return redirect('admin_settings')
        
    return render(request, 'admin_settings.html', {'settings': settings_obj})

@login_required
def admin_reports(request):
    if not request.user.is_superuser and request.user.role != 'admin':
        return redirect('dashboard')
    
    today = timezone.now().date()
    
    # SmartPass Statistics
    total_students = User.objects.filter(role='student').count()
    smartpass_holders = ConcessionApplication.objects.filter(status='Approved').values('student').distinct().count()
    
    # Application stats
    apps_pending = ConcessionApplication.objects.filter(status='Pending').count()
    apps_verified = ConcessionApplication.objects.filter(status='Verified').count()
    apps_approved = ConcessionApplication.objects.filter(status='Approved').count()
    apps_rejected = ConcessionApplication.objects.filter(status='Rejected').count()
    
    # Revenue
    total_revenue = Transaction.objects.filter(transaction_type='Travel').aggregate(Sum('amount'))['amount__sum'] or 0
    today_revenue = Transaction.objects.filter(transaction_type='Travel', timestamp__date=today).aggregate(Sum('amount'))['amount__sum'] or 0
    
    # Daily travel stats (last 7 days)
    daily_travel = []
    for i in range(6, -1, -1):
        day = today - timezone.timedelta(days=i)
        count = Transaction.objects.filter(transaction_type='Travel', timestamp__date=day).count()
        rev = Transaction.objects.filter(transaction_type='Travel', timestamp__date=day).aggregate(Sum('amount'))['amount__sum'] or 0
        daily_travel.append({'day': day.strftime('%b %d'), 'count': count, 'revenue': rev})
    
    # Travel transactions today
    today_transactions = Transaction.objects.filter(transaction_type='Travel', timestamp__date=today).count()
    total_transactions = Transaction.objects.filter(transaction_type='Travel').count()
    
    # Recent travel transactions
    recent_travel = Transaction.objects.filter(transaction_type='Travel').order_by('-timestamp')[:10]
    
    # Concession stats
    total_recharges = Transaction.objects.filter(transaction_type='Recharge').aggregate(Sum('amount'))['amount__sum'] or 0

    return render(request, 'admin_reports.html', {
        'total_students': total_students,
        'smartpass_holders': smartpass_holders,
        'apps_pending': apps_pending,
        'apps_verified': apps_verified,
        'apps_approved': apps_approved,
        'apps_rejected': apps_rejected,
        'total_revenue': total_revenue,
        'today_revenue': today_revenue,
        'today_transactions': today_transactions,
        'total_transactions': total_transactions,
        'daily_travel': daily_travel,
        'recent_travel': recent_travel,
        'total_recharges': total_recharges,
    })

@login_required
def admin_wallet_management(request):
    if not request.user.is_superuser and request.user.role != 'admin':
        return redirect('dashboard')
    
    search_query = request.GET.get('search', '')
    users = User.objects.filter(role='student').order_by('-wallet_balance')
    if search_query:
        users = users.filter(fullname__icontains=search_query) | User.objects.filter(role='student', email__icontains=search_query)
    
    total_wallet_value = User.objects.filter(role='student').aggregate(Sum('wallet_balance'))['wallet_balance__sum'] or 0
    top_users = User.objects.filter(role='student').order_by('-wallet_balance')[:5]
    recent_recharges = Transaction.objects.filter(transaction_type='Recharge').order_by('-timestamp')[:10]
    
    return render(request, 'admin_wallets.html', {
        'users_list': users,
        'total_wallet_value': total_wallet_value,
        'top_users': top_users,
        'recent_recharges': recent_recharges,
        'search_query': search_query
    })

@login_required
def admin_recharge_user_wallet(request, user_id):
    if not request.user.is_superuser and request.user.role != 'admin':
        return redirect('dashboard')
    
    if request.method == 'POST':
        amount_str = request.POST.get('amount', '0')
        amount = Decimal(amount_str)
        target_user = User.objects.get(id=user_id)
        target_user.wallet_balance += amount
        target_user.save()
        
        Transaction.objects.create(
            user=target_user,
            amount=amount,
            transaction_type='Recharge'
        )
        messages.success(request, f"Successfully recharged ₹{amount} to {target_user.fullname}'s wallet.")
        create_notification(target_user, f"Admin has recharged your wallet with Rs.{amount}.", "Recharge")


        
    return redirect('admin_user_list')

@login_required
def admin_delete_user(request, user_id):
    if not request.user.is_superuser and request.user.role != 'admin':
        return redirect('dashboard')
    
    try:
        target_user = User.objects.get(id=user_id)
        email = target_user.email
        target_user.delete()
        messages.success(request, f"User {email} has been permanently deleted.")
    except User.DoesNotExist:
        messages.error(request, "User not found.")
    
    return redirect('admin_user_list')


@login_required
def notifications(request):
    user_notifications = Notification.objects.filter(user=request.user).order_by('-created_at')
    # Mark as read
    user_notifications.filter(is_read=False).update(is_read=True)
    return render(request, 'notifications.html', {'notifications': user_notifications})


@login_required
def conductor_home(request):
    if request.user.role != 'conductor' and not request.user.is_superuser and request.user.role != 'admin':
        return redirect('dashboard')
    return render(request, 'conductor_home.html')

