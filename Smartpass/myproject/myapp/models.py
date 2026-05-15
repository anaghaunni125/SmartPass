from django.db import models
from django.contrib.auth.models import AbstractUser, BaseUserManager

# Create your models here.

class CustomUserManager(BaseUserManager):
    def create_user(self, email, password=None, **extra_fields):
        if not email:
            raise ValueError("The Email field must be set")
        email = self.normalize_email(email)
        user = self.model(email=email, **extra_fields)
        user.set_password(password)
        user.save(using=self._db)
        return user

    def create_superuser(self, email, password=None, **extra_fields):
        extra_fields.setdefault("is_staff", True)
        extra_fields.setdefault("is_superuser", True)

        if extra_fields.get("is_staff") is not True:
            raise ValueError("Superuser must have is_staff=True.")
        if extra_fields.get("is_superuser") is not True:
            raise ValueError("Superuser must have is_superuser=True.")

        return self.create_user(email, password, **extra_fields)


# Custom user model
class User(AbstractUser):
    email = models.EmailField(unique=True)  
    phone = models.CharField(max_length=15, null=True, blank=True)
    fullname = models.CharField(max_length=100, null=True, blank=True)
    address = models.TextField()
    profile = models.ImageField(upload_to="profile/")
    
    # Student specific fields
    college_name = models.CharField(max_length=255, null=True, blank=True)
    student_id_number = models.CharField(max_length=50, null=True, blank=True)
    course = models.CharField(max_length=100, null=True, blank=True)
    year_of_study = models.CharField(max_length=20, null=True, blank=True)
    enrollment_proof = models.ImageField(upload_to="enrollment_proofs/", null=True, blank=True)
    wallet_balance = models.DecimalField(max_digits=10, decimal_places=2, default=0.00)
    
    # Staff specific fields
    position = models.CharField(max_length=100, null=True, blank=True)
    
    # RTO specific fields
    rto_place = models.CharField(max_length=100, null=True, blank=True)
    rto_proof = models.ImageField(upload_to="rto_proofs/", null=True, blank=True)

    # Conductor specific fields
    vehicle_name = models.CharField(max_length=100, null=True, blank=True)
    route = models.CharField(max_length=255, null=True, blank=True)

    role = models.CharField(max_length=100, default='student') # student, staff, rto, conductor, admin
    status = models.CharField(max_length=100, default='active')
    username = None

    objects = CustomUserManager()

    class Meta:
        db_table = 'user'

    def __str__(self):
        return self.fullname if self.fullname else self.email

    USERNAME_FIELD = "email"
    REQUIRED_FIELDS = []

class ConcessionApplication(models.Model):
    STATUS_CHOICES = (
        ('Pending', 'Pending'),
        ('Verified', 'Verified'),
        ('Approved', 'Approved'),
        ('Rejected', 'Rejected'),
    )
    student = models.ForeignKey(User, on_delete=models.CASCADE, related_name='applications')
    source = models.CharField(max_length=255)
    destination = models.CharField(max_length=255)
    distance = models.FloatField()
    
    # Optional second route
    source2 = models.CharField(max_length=255, null=True, blank=True)
    destination2 = models.CharField(max_length=255, null=True, blank=True)
    distance2 = models.FloatField(null=True, blank=True)
    
    id_proof = models.ImageField(upload_to="id_proofs/")
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='Pending')
    rejection_reason = models.TextField(null=True, blank=True)
    pass_id = models.CharField(max_length=50, null=True, blank=True, unique=True)
    qr_code = models.ImageField(upload_to="qr_codes/", null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.student.fullname} - {self.source} to {self.destination}"

class Transaction(models.Model):
    TYPE_CHOICES = (
        ('Recharge', 'Recharge'),
        ('Travel', 'Travel'),
    )
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='transactions')
    amount = models.DecimalField(max_digits=10, decimal_places=2)
    transaction_type = models.CharField(max_length=20, choices=TYPE_CHOICES)
    timestamp = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.user.email} - {self.transaction_type} - {self.amount}"

class TravelHistory(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='travel_history')
    conductor = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, related_name='recorded_travels')
    route = models.CharField(max_length=255)
    fare = models.DecimalField(max_digits=10, decimal_places=2)
    date = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.user.email} - {self.route} on {self.date}"

class BusRoute(models.Model):
    source = models.CharField(max_length=255)
    destination = models.CharField(max_length=255)
    distance = models.FloatField()
    fare = models.DecimalField(max_digits=8, decimal_places=2, default=0.00)

    def __str__(self):
        return f"{self.source} - {self.destination} ({self.distance} km, ₹{self.fare})"

class GlobalSettings(models.Model):
    standard_fare = models.DecimalField(max_digits=10, decimal_places=2, default=20.00)
    concession_rate = models.DecimalField(max_digits=5, decimal_places=2, default=50.00) # percentage

    class Meta:
        verbose_name_plural = "Global Settings"

    def __str__(self):
        return "Global Settings"

class Notification(models.Model):
    NOTIFICATION_TYPES = (
        ('Recharge', 'Recharge'),
        ('Balance', 'Balance'),
        ('Concession', 'Concession'),
        ('Info', 'Info'),
    )
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='notifications')
    message = models.TextField()
    notification_type = models.CharField(max_length=20, choices=NOTIFICATION_TYPES)
    is_read = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"Notification for {self.user.email}: {self.notification_type}"
