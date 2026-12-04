import os
import hashlib
from django.db import models
from django.contrib.auth.models import AbstractBaseUser, BaseUserManager, PermissionsMixin
from django.conf import settings
from django.core.files.storage import FileSystemStorage
from django.db.models.signals import post_save, post_delete
from django.dispatch import receiver
from django.core.cache import cache
from django.core.exceptions import ValidationError
from django.utils.timezone import now
from django.utils.text import slugify

# 1. Create a strict storage class that deletes old files instead of renaming new ones
class OverwriteStorage(FileSystemStorage):
    def get_available_name(self, name, max_length=None):
        if self.exists(name):
            try:
                # Attempt to overwrite the file
                os.remove(os.path.join(self.location, name))
            except PermissionError:
                # If Windows locks the file, do not crash! 
                # Just skip the deletion and let Django rename it safely.
                pass 
                
        # Use Django's built-in safely logic to return the final name
        return super().get_available_name(name, max_length)

# 2. Apply it to your target folder
custom_image_storage = OverwriteStorage(
    location=os.path.join(settings.BASE_DIR, 'HtmlWebsite', 'Image'),
    base_url='/Image/'
)

class HomePage(models.Model):
    title = models.CharField(max_length=100, default="Cognilume", help_text="Main heading")
    subtitle = models.TextField()
    
    # Primary Button (Sign Up)
    primary_btn_text = models.CharField(max_length=50, default="Sign up for Cognilume")
    primary_btn_link = models.CharField(max_length=200, default="/register/")
    
    # Secondary Button (Try AI Tutor)
    secondary_btn_text = models.CharField(max_length=50, default="Try AI Tutor free")
    secondary_btn_link = models.CharField(max_length=200, default="/ai-tutor/")

    # Study Notes Button
    study_notes_btn_text = models.CharField(max_length=50, default="Explore Study Notes")
    study_notes_btn_link = models.CharField(max_length=200, default="/study-notes/")
    
    # Image Configuration
    hero_image = models.ImageField(
        storage=custom_image_storage,
        upload_to='Home/',
        blank=True, 
        null=True, 
        help_text="Upload your brain image here"
    )
    image_alt_text = models.CharField(max_length=100, default="Cognilume Intelligence")
    services_label = models.CharField(max_length=50, blank=True, default="WHAT WE DO")
    services_heading_main = models.CharField(max_length=100, blank=True, default="Intelligent Solutions for a")
    services_heading_highlight = models.CharField(max_length=50, blank=True, default="Smarter Tomorrow")
    class Meta:
        verbose_name_plural = "Home Page Content" 

    def __str__(self):
        return "Home Page Settings"

class Service(models.Model):
    home_page = models.ForeignKey('HomePage', on_delete=models.CASCADE, related_name='services', null=True)
    title = models.CharField(max_length=100)
    description = models.TextField()
    icon = models.CharField(max_length=50, help_text="Emoji or FontAwesome class (e.g., 🧠 or 'fas fa-brain')")
    link = models.CharField(max_length=200, blank=True, null=True, help_text="Link for the 'Learn More' button")
    order = models.IntegerField(default=0, help_text="Order in which it appears on the page")

    class Meta:
        ordering = ['order'] # Ensures they display in the correct order

    def __str__(self):
        return self.title

class Technology(models.Model):
    # Added the ForeignKey to match the Service model structure
    home_page = models.ForeignKey('HomePage', on_delete=models.CASCADE, related_name='technologies', null=True)
    
    name = models.CharField(max_length=50) # e.g., 'Python', 'React'
    logo = models.ImageField(
        storage=custom_image_storage,
        upload_to='Home/Technology',
        blank=True, 
        null=True, 
        help_text="Upload your logo image here"
    )
    order = models.IntegerField(default=0, help_text="Order in which they appear")

    class Meta:
        ordering = ['order']
        verbose_name_plural = "Technologies"

    def __str__(self):
        return self.name

class SocialSharePlatform(models.Model):
    title = models.CharField(max_length=50, help_text="e.g., Twitter, Facebook, Truth Social")
    css_class = models.CharField(max_length=50, help_text="e.g., twitter, facebook, truth, bsky")
    share_url_base = models.CharField(max_length=500, help_text="Base URL (e.g., https://twitter.com/intent/tweet?text=Check+this+out!&url=)")
    svg_code = models.TextField(help_text="Paste the entire <svg> tag here")
    order = models.PositiveIntegerField(default=0, help_text="Order in which the icons appear")

    class Meta:
        ordering = ['order']
        verbose_name = "Share Platform"
        verbose_name_plural = "Share Platforms"

    def __str__(self):
        return self.title

# 1. Tripwire for the Home Page text/images
@receiver(post_save, sender=HomePage)
@receiver(post_delete, sender=HomePage)
def clear_homepage_cache(sender, **kwargs):
    cache.clear()  # This instantly deletes the saved HTML snapshot

# 2. Tripwire for the nested Services table
@receiver(post_save, sender=Service)
@receiver(post_delete, sender=Service)
def clear_service_cache(sender, **kwargs):
    cache.clear()

# 3. Tripwire for the Technology stack
@receiver(post_save, sender=Technology)
@receiver(post_delete, sender=Technology)
def clear_technology_cache(sender, **kwargs):
    cache.clear()

@receiver(post_save, sender=SocialSharePlatform)
@receiver(post_delete, sender=SocialSharePlatform)
def clear_share_platforms_cache(sender, **kwargs):
    cache.delete('footer_data')

class AITutorPage(models.Model):
    page_title = models.CharField(max_length=255, default="AI Tutor – Core Learning Tools")

    def __str__(self):
        return self.page_title

class AITool(models.Model):
    page = models.ForeignKey(AITutorPage, related_name='tools', on_delete=models.CASCADE)
    name = models.CharField(max_length=255)
    url = models.CharField(max_length=255)
    is_coming_soon = models.BooleanField(default=False)
    order = models.IntegerField(default=0)

    class Meta:
        ordering = ['order', 'id']

    def __str__(self):
        return self.name

    # NEW: The backend handles the logic here
    @property
    def css_class(self):
        if self.is_coming_soon:
            return "coming-soon"
        return ""

# 1. Tripwire for the AI Tutor Page (Page Title)
@receiver(post_save, sender=AITutorPage)
@receiver(post_delete, sender=AITutorPage)
def clear_ai_tutor_page_cache(sender, instance, **kwargs):
    # This specifically deletes only the title cache
    cache.delete('ai_tutor_page_title')
    print("DEBUG: AI Tutor Page title cache cleared!")

# 2. Tripwire for the individual AI Tools
@receiver(post_save, sender=AITool)
@receiver(post_delete, sender=AITool)
def clear_ai_tool_cache(sender, instance, **kwargs):
    # This surgically deletes ONLY the specific tool you just edited
    # keeping all your other tools safely cached!
    cache.delete(f'ai_tool_{instance.id}')
    print(f"DEBUG: Cache cleared for AI Tool ID: {instance.id}")

class UploadedImage(models.Model):
    image = models.ImageField(upload_to='uploads/')
    uploaded_at = models.DateTimeField(auto_now_add=True)

class ContactMessage(models.Model):
    name = models.CharField(max_length=100)
    email = models.EmailField()
    subject = models.CharField(max_length=150)
    message = models.TextField()
    submitted_on = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.name} — {self.subject}"

class Feedback(models.Model):
    ISSUE_TYPE_CHOICES = [
        ('General Feedback', 'General Feedback'),
        ('Bug', 'Bug'),
        ('Feature Request', 'Feature Request'),
    ]
    name = models.CharField(max_length=100)
    email = models.EmailField()
    issue_type = models.CharField(max_length=50, choices=ISSUE_TYPE_CHOICES)
    subject = models.CharField(max_length=200)
    description = models.TextField()
    submitted_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.name} - {self.issue_type} - {self.subject}"

class UserAccountManager(BaseUserManager):
    # Added dob, phone, and profile as explicit parameters
    def create_user(self, email, name, password=None, dob=None, phone=None, profile=None):
        if not email:
            raise ValueError("Users must have an email")

        email = self.normalize_email(email)
        # Pass the new parameters into self.model
        user = self.model(email=email, name=name, dob=dob, phone=phone, profile=profile)
        user.set_password(password)
        user.save(using=self._db)
        return user

    def create_superuser(self, email, name, password):
        user = self.create_user(email=email, name=name, password=password)
        user.is_staff = True
        user.is_superuser = True
        user.save(using=self._db)
        return user

def user_profile_path(instance, filename):
    # Convert email to lowercase and generate a unique MD5 hash
    email_string = instance.email.strip().lower().encode('utf-8')
    email_hash = hashlib.md5(email_string).hexdigest()
    return f'Profiles/user_{email_hash}.png'

class UserAccount(AbstractBaseUser, PermissionsMixin):
    name = models.CharField(max_length=100)
    email = models.EmailField(unique=True)
    profile = models.ImageField(
        storage=custom_image_storage,
        upload_to=user_profile_path,
        blank=True, 
        null=True, 
        help_text="Upload your profile image here"
    )
    dob = models.DateField(blank=True, null=True)
    phone = models.CharField(max_length=15, blank=True, null=True)
    created_on = models.DateTimeField(auto_now_add=True)

    is_active = models.BooleanField(default=True)
    is_staff = models.BooleanField(default=False)

    objects = UserAccountManager()

    USERNAME_FIELD = 'email'
    REQUIRED_FIELDS = ['name']

    def __str__(self):
        return self.email
    @property
    def has_profile_image(self):
        if self.profile and self.profile.name:
            return self.profile.storage.exists(self.profile.name)
        return False

class BlogCategory(models.Model):
    name = models.CharField(max_length=100, unique=True, help_text="e.g. Deep Learning, Web Dev")
    slug = models.SlugField(max_length=100, unique=True, blank=True, help_text="URL-friendly name. Auto-fills, but you can change it.")
    css_class = models.CharField(
        max_length=50, 
        blank=True, 
        help_text="Leave empty for Pink. Type 'tech-web' for Cyan."
    )
    # SEO Metadata Fields
    meta_title = models.CharField(max_length=200, blank=True, help_text="Overrides default page title")
    meta_description = models.TextField(blank=True, help_text="Overrides default meta description")
    meta_keywords = models.TextField(blank=True, help_text="Overrides default meta keywords")
    og_title = models.CharField(max_length=200, blank=True, help_text="Overrides default OpenGraph title")
    og_description = models.TextField(blank=True, help_text="Overrides default OpenGraph description")
    class Meta:
        verbose_name_plural = "Blog Categories"
    
    # ADD THIS: This catches the duplicate before the database crashes
    def clean(self):
        # Temporarily generate the slug to check it
        temp_slug = self.slug
        if not temp_slug:
            temp_slug = slugify(self.name)
            
        # Check if this slug already belongs to another category
        if BlogCategory.objects.filter(slug=temp_slug).exclude(pk=self.pk).exists():
            raise ValidationError({
                'slug': f"The URL '{temp_slug}' is already taken by another category. Please type a unique one."
            })

    # Automatically generates a slug if you leave the box empty
    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = slugify(self.name)
        super().save(*args, **kwargs)
        
    def __str__(self):
        return self.name

class BlogPost(models.Model):
    title = models.CharField(max_length=200)
    slug = models.SlugField(unique=True, max_length=200, null=True, blank=True, help_text="URL-friendly name (e.g. my-first-post)")
    category = models.ForeignKey(BlogCategory, on_delete=models.SET_NULL, null=True, blank=True)
    content = models.TextField()
    published_at = models.DateField()
    link = models.URLField(blank=True, null=True, help_text="Link to full article (optional)")

    def __str__(self):
        return self.title

class BlogPageImage(models.Model):    
    # Image Configuration
    blog_image = models.ImageField(
        storage=custom_image_storage,
        upload_to='Blog/',
        blank=True, 
        null=True, 
        help_text="Upload your blog image here"
    )
    # New field to store the full absolute URL
    image_full_url = models.URLField(
        blank=True, 
        null=True, 
        help_text="This will automatically generate the full URL when you save."
    )
    class Meta:
        verbose_name_plural = "Blog Page Image" 

    def __str__(self):
        return "Blog Page Image"

class CodeExecution(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, null=True, blank=True)
    code = models.TextField()
    output = models.TextField()
    executed_at = models.DateTimeField(auto_now_add=True)
    ip_address = models.GenericIPAddressField(null=True, blank=True)
    city = models.CharField(max_length=100, null=True, blank=True)
    state = models.CharField(max_length=100, null=True, blank=True)
    country = models.CharField(max_length=100, null=True, blank=True)
    
    class Meta:
        # Keeps the name exactly the same everywhere
        verbose_name = "Code Execution Python Output" 
        verbose_name_plural = "Code Execution Python Output"
    
    def __str__(self):
        user_display = self.user.name if self.user else "Unknown"
        # show IST on header
        from django.utils.timezone import localtime
        ist_time = localtime(self.executed_at)
        return f"{user_display} - {ist_time.strftime('%b %d, %Y %I:%M %p')}"

class CodeExecution_C(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, null=True, blank=True)
    code = models.TextField()
    output = models.TextField()
    executed_at = models.DateTimeField(auto_now_add=True)
    ip_address = models.GenericIPAddressField(null=True, blank=True)
    city = models.CharField(max_length=100, null=True, blank=True)
    state = models.CharField(max_length=100, null=True, blank=True)
    country = models.CharField(max_length=100, null=True, blank=True)

    class Meta:
        # Keeps the name exactly the same everywhere
        verbose_name = "Code Execution C Output" 
        verbose_name_plural = "Code Execution C Output"

    def __str__(self):
        user_display = self.user.name if self.user else "Unknown"
        # show IST on header
        from django.utils.timezone import localtime
        ist_time = localtime(self.executed_at)
        return f"{user_display} - {ist_time.strftime('%b %d, %Y %I:%M %p')}"

class UserSavedCCode(models.Model):
    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='saved_c_code')
    code = models.TextField(blank=True, null=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"{self.user.name}'s C Code"

class Subject(models.Model):
    name = models.CharField(max_length=100, unique=True)
    
    class Meta:
        db_table = 'subject_table'
        ordering = ['name']

    def __str__(self):
        return self.name

class Teacher(models.Model):
    name = models.CharField(max_length=100)
    # A teacher can teach many subjects, and a subject can be taught by many teachers
    subjects = models.ManyToManyField(Subject, related_name='teachers')

    class Meta:
        db_table = 'teacher_table'

    def __str__(self):
        return self.name

class ClassGroup(models.Model):
    name = models.CharField(max_length=50)

    class Meta:
        db_table = 'class_table'

    def __str__(self):
        return self.name

class PeriodTime(models.Model):
    period_number = models.IntegerField(null=True, blank=True)
    name = models.CharField(max_length=50)
    start_time = models.TimeField()
    end_time = models.TimeField()
    is_lunch = models.BooleanField(default=False)

    class Meta:
        ordering = ['start_time']

    def __str__(self):
        return f"{self.name} ({self.start_time.strftime('%H:%M')} - {self.end_time.strftime('%H:%M')})"

class DayOfWeek(models.Model):
    name = models.CharField(max_length=20, unique=True)
    order = models.IntegerField(default=0, help_text="Use this to sort days (e.g., Monday=1, Tuesday=2)")

    class Meta:
        db_table = 'day_of_week_table'
        ordering = ['order']

    def __str__(self):
        return self.name

class TimetableEntry(models.Model):
    class_group = models.ForeignKey(ClassGroup, on_delete=models.CASCADE, related_name='schedule')
    days = models.ManyToManyField(DayOfWeek, related_name='timetable_entries')
    period = models.ForeignKey(PeriodTime, on_delete=models.CASCADE)
    teacher = models.ForeignKey(Teacher, on_delete=models.SET_NULL, null=True, blank=True)
    subject = models.ForeignKey(Subject, on_delete=models.SET_NULL, null=True, blank=True)
    def __str__(self):
        return f"{self.class_group.name} - {self.period.name}"

# ==========================================
# 1. Tripwire for Class Groups (Dropdown Menu)
# ==========================================
@receiver(post_save, sender=ClassGroup)
@receiver(post_delete, sender=ClassGroup)
def clear_class_group_cache(sender, instance, **kwargs):
    # Clears the cached list of classes used in the header dropdown
    cache.delete('all_classes_data')
    print(f"DEBUG: 'all_classes_data' cache cleared due to ClassGroup update!")

# ==========================================
# 2. Tripwire for Periods (The Y-Axis Grid)
# ==========================================
@receiver(post_save, sender=PeriodTime)
@receiver(post_delete, sender=PeriodTime)
def clear_period_time_cache(sender, instance, **kwargs):
    # Clears the structural layout of the timetable grid
    cache.delete('all_periods_data')
    print(f"DEBUG: 'all_periods_data' cache cleared due to PeriodTime update!")

# ==========================================
# 3. Tripwire for Individual Timetable Entries
# ==========================================
@receiver(post_save, sender=TimetableEntry)
@receiver(post_delete, sender=TimetableEntry)
def clear_timetable_entry_cache(sender, instance, **kwargs):
    # Surgically deletes ONLY the specific day/period lecture you just edited
    cache.delete(f'tt_entry_{instance.id}')
    print(f"DEBUG: Cache cleared for TimetableEntry ID: {instance.id}")

# ==========================================
# 4. Tripwire for Teacher Updates (Cascading Cache Clear)
# ==========================================
@receiver(post_save, sender=Teacher)
@receiver(post_delete, sender=Teacher)
def clear_teacher_cascade_cache(sender, instance, **kwargs):
    # If you change a Teacher's name or subject, this finds EVERY lecture 
    # they are assigned to and surgically clears those specific entry caches.
    affected_entries = TimetableEntry.objects.filter(teacher=instance)
    
    # Generate the exact cache keys that need deleting
    keys_to_delete = [f'tt_entry_{entry.id}' for entry in affected_entries]
    
    # Delete them all at once (bulk delete is faster)
    cache.delete_many(keys_to_delete)
    print(f"DEBUG: Cleared {len(keys_to_delete)} TimetableEntry caches due to Teacher ID: {instance.id} update.")

# ==========================================
# 5. Tripwire for Subject Updates
# ==========================================
@receiver(post_save, sender=Subject)
@receiver(post_delete, sender=Subject)
def clear_subject_cascade_cache(sender, instance, **kwargs):
    affected_entries = TimetableEntry.objects.filter(subject=instance)
    keys_to_delete = [f'tt_entry_{entry.id}' for entry in affected_entries]
    if keys_to_delete:
        cache.delete_many(keys_to_delete)
        print(f"DEBUG: Cleared {len(keys_to_delete)} caches due to Subject: {instance.name} update.")
        # ==========================================
# 6. Tripwire for DayOfWeek Updates
# ==========================================
@receiver(post_save, sender=DayOfWeek)
@receiver(post_delete, sender=DayOfWeek)
def clear_days_cache(sender, instance, **kwargs):
    cache.delete('all_days_data')
    print("DEBUG: 'all_days_data' cache cleared due to DayOfWeek update!")

class PrivacyPolicy(models.Model):
    title = models.CharField(max_length=200, default="Privacy Policy")
    content = models.TextField(help_text="Add HTML content for the privacy policy here.")
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Privacy Policy"
        verbose_name_plural = "Privacy Policies"

    def __str__(self):
        return self.title

class OutgoingEmailLog(models.Model):
    recipient = models.EmailField()
    sent_at = models.DateTimeField(default=now)
    
    class Meta:
        verbose_name = "Email Log"
        verbose_name_plural = "Email Logs"
        
    def __str__(self):
        return f"Email to {self.recipient} at {self.sent_at.strftime('%H:%M')}"


# 1. Force the admin to upload directly to your existing OS folder
interview_storage = FileSystemStorage(location=os.path.join(settings.BASE_DIR))

def custom_upload_path(instance, filename):
    # 2. Allows you to type "Java" or "Python/Strings" in the admin panel
    folder = instance.folder_path.strip('/') if instance.folder_path else ''
    return os.path.join(folder, filename)

class InterviewFile(models.Model):
    folder_path = models.CharField(
        max_length=255, 
        blank=True, 
        help_text="Leave blank for root, or type a folder path like 'Java' or 'Python/Strings'"
    )
    file = models.FileField(
        storage=interview_storage, 
        upload_to=custom_upload_path,
        max_length=500 
    )
    
    class Meta:
        verbose_name = "File Manager"
        verbose_name_plural = "File Manager"

    def __str__(self):
        return self.file.name

# 3. Automatically delete the physical file from the OS when deleted in Admin
@receiver(post_delete, sender=InterviewFile)
def delete_physical_file(sender, instance, **kwargs):
    if instance.file and os.path.isfile(instance.file.path):
        os.remove(instance.file.path)

# ==========================================
# PRAGYASAVARNA ERP MODELS
# ==========================================

class ERPCompanySettings(models.Model):
    company_name = models.CharField(max_length=150, default="CHW FORGE PVT. LTD.")
    company_tagline = models.CharField(max_length=200, default="Forging a Stronger Tomorrow")
    erp_title = models.CharField(max_length=150, default="PRAGYASAVARNA ERP")
    erp_subtitle = models.CharField(max_length=255, default="Integrated. Intelligent. Future-Ready.")
    logo = models.ImageField(
        storage=custom_image_storage,
        upload_to='ERP/Branding/',
        blank=True,
        null=True,
        help_text="Upload company logo here"
    )
    hero_banner = models.ImageField(
        storage=custom_image_storage,
        upload_to='ERP/Branding/',
        blank=True,
        null=True,
        help_text="Upload ERP hero banner image here"
    )

    class Meta:
        verbose_name = "ERP Company Settings"
        verbose_name_plural = "ERP Company Settings"

    def __str__(self):
        return f"{self.company_name} - {self.erp_title}"


class ERPVendor(models.Model):
    name = models.CharField(max_length=150)
    contact_person = models.CharField(max_length=100, blank=True)
    phone = models.CharField(max_length=20)
    email = models.EmailField(blank=True)
    gst_number = models.CharField(max_length=20, blank=True)
    address = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "ERP Vendor"
        verbose_name_plural = "ERP Vendors"

    def __str__(self):
        return self.name


class ERPInventoryItem(models.Model):
    CATEGORY_CHOICES = [
        ('RAW', 'Raw Material'),
        ('WIP', 'In Process'),
        ('FINISHED', 'Finished Goods'),
    ]

    sku = models.CharField(max_length=50, unique=True)
    name = models.CharField(max_length=150)
    category = models.CharField(max_length=20, choices=CATEGORY_CHOICES, default='RAW')
    quantity = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    unit = models.CharField(max_length=20, default='kg')
    reorder_level = models.DecimalField(max_digits=12, decimal_places=2, default=10)
    unit_cost = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "ERP Inventory Item"
        verbose_name_plural = "ERP Inventory Items"

    @property
    def total_value(self):
        return self.quantity * self.unit_cost

    @property
    def is_low_stock(self):
        return self.quantity <= self.reorder_level

    def __str__(self):
        return f"{self.name} ({self.quantity} {self.unit})"


class ERPPurchaseOrder(models.Model):
    STATUS_CHOICES = [
        ('DRAFT', 'Draft'),
        ('ORDERED', 'Ordered'),
        ('RECEIVED', 'Received'),
        ('CANCELLED', 'Cancelled'),
    ]

    po_number = models.CharField(max_length=40, unique=True)
    vendor = models.ForeignKey(ERPVendor, on_delete=models.CASCADE, related_name='purchase_orders')
    item = models.ForeignKey(ERPInventoryItem, on_delete=models.CASCADE, related_name='purchase_orders')
    quantity = models.DecimalField(max_digits=12, decimal_places=2)
    total_amount = models.DecimalField(max_digits=14, decimal_places=2)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='ORDERED')
    order_date = models.DateField(default=now)
    expected_date = models.DateField(null=True, blank=True)

    class Meta:
        verbose_name = "ERP Purchase Order"
        verbose_name_plural = "ERP Purchase Orders"

    def __str__(self):
        return f"{self.po_number} - {self.vendor.name}"


class ERPProductionOrder(models.Model):
    STAGE_CHOICES = [
        ('RAW_MATERIAL', 'Raw Material'),
        ('FORGING', 'Forging'),
        ('HEAT_TREATMENT', 'Heat Treatment'),
        ('QUALITY_CHECK', 'Quality Check'),
        ('READY_DISPATCH', 'Ready for Dispatch'),
    ]

    order_number = models.CharField(max_length=40, unique=True)
    product_name = models.CharField(max_length=150)
    product_image = models.ImageField(
        storage=custom_image_storage,
        upload_to='ERP/Production/',
        blank=True,
        null=True,
        help_text="Upload production/forging preview image here"
    )
    target_quantity = models.PositiveIntegerField()
    produced_quantity = models.PositiveIntegerField(default=0)
    current_stage = models.CharField(max_length=25, choices=STAGE_CHOICES, default='RAW_MATERIAL')
    raw_material_pct = models.PositiveIntegerField(default=100)
    forging_pct = models.PositiveIntegerField(default=0)
    heat_treatment_pct = models.PositiveIntegerField(default=0)
    quality_check_pct = models.PositiveIntegerField(default=0)
    is_job_work = models.BooleanField(default=False)
    is_completed = models.BooleanField(default=False)
    start_date = models.DateField(auto_now_add=True)
    due_date = models.DateField(null=True, blank=True)

    class Meta:
        verbose_name = "ERP Production Order"
        verbose_name_plural = "ERP Production Orders"

    @property
    def completion_percentage(self):
        if self.target_quantity == 0:
            return 0
        return min(100, round((self.produced_quantity / self.target_quantity) * 100))

    def __str__(self):
        return f"{self.order_number} - {self.product_name}"


class ERPQualityInspection(models.Model):
    RESULT_CHOICES = [
        ('PENDING', 'Pending'),
        ('PASSED', 'Passed'),
        ('REJECTED', 'Rejected'),
        ('REWORK', 'Rework Required'),
    ]

    production_order = models.ForeignKey(ERPProductionOrder, on_delete=models.CASCADE, related_name='qc_checks')
    inspector = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='erp_qc_inspections'
    )
    checked_qty = models.PositiveIntegerField()
    passed_qty = models.PositiveIntegerField()
    rejected_qty = models.PositiveIntegerField(default=0)
    result = models.CharField(max_length=20, choices=RESULT_CHOICES, default='PENDING')
    remarks = models.TextField(blank=True)
    inspected_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "ERP Quality Inspection"
        verbose_name_plural = "ERP Quality Inspections"

    def __str__(self):
        return f"QC {self.production_order.order_number} - {self.result}"


class ERPMachine(models.Model):
    STATUS_CHOICES = [
        ('RUNNING', 'Running'),
        ('IDLE', 'Idle'),
        ('MAINTENANCE', 'Maintenance Required'),
        ('DOWN', 'Breakdown'),
    ]

    machine_code = models.CharField(max_length=30, unique=True)
    name = models.CharField(max_length=120)
    plant_location = models.CharField(max_length=100, default='Plant A')
    running_hours = models.PositiveIntegerField(default=0)
    maintenance_threshold_hours = models.PositiveIntegerField(default=500)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='RUNNING')
    last_serviced = models.DateField(null=True, blank=True)

    class Meta:
        verbose_name = "ERP Machine"
        verbose_name_plural = "ERP Machines"

    @property
    def needs_maintenance(self):
        return self.running_hours >= self.maintenance_threshold_hours or self.status == 'MAINTENANCE'

    def __str__(self):
        return f"{self.machine_code} - {self.name}"


class ERPSalesOrder(models.Model):
    STATUS_CHOICES = [
        ('PENDING', 'Pending'),
        ('IN_PRODUCTION', 'In Production'),
        ('DISPATCHED', 'Dispatched'),
        ('DELIVERED', 'Delivered'),
    ]

    order_number = models.CharField(max_length=40, unique=True)
    customer_name = models.CharField(max_length=150)
    product_name = models.CharField(max_length=150)
    quantity = models.PositiveIntegerField()
    total_amount = models.DecimalField(max_digits=14, decimal_places=2)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='PENDING')
    order_date = models.DateField(auto_now_add=True)
    dispatch_date = models.DateField(null=True, blank=True)

    class Meta:
        verbose_name = "ERP Sales Order"
        verbose_name_plural = "ERP Sales Orders"

    def __str__(self):
        return f"{self.order_number} - {self.customer_name}"


class ERPFinancialRecord(models.Model):
    TYPE_CHOICES = [
        ('REVENUE', 'Revenue'),
        ('EXPENSE', 'Expense'),
    ]

    record_type = models.CharField(max_length=10, choices=TYPE_CHOICES)
    category = models.CharField(max_length=100)
    amount = models.DecimalField(max_digits=14, decimal_places=2)
    reference_no = models.CharField(max_length=50, blank=True)
    record_date = models.DateField(default=now)
    notes = models.TextField(blank=True)

    class Meta:
        verbose_name = "ERP Financial Record"
        verbose_name_plural = "ERP Financial Records"

    def __str__(self):
        return f"{self.record_type} - ₹{self.amount}"


class ERPEmployee(models.Model):
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name='erp_employee_profile'
    )
    employee_id = models.CharField(max_length=30, unique=True)
    full_name = models.CharField(max_length=120)
    designation = models.CharField(max_length=100)
    department = models.CharField(max_length=100)
    base_salary = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    is_active = models.BooleanField(default=True)
    joined_date = models.DateField(auto_now_add=True)

    class Meta:
        verbose_name = "ERP Employee"
        verbose_name_plural = "ERP Employees"

    def __str__(self):
        return f"{self.employee_id} - {self.full_name}"


class ERPAttendance(models.Model):
    STATUS_CHOICES = [
        ('PRESENT', 'Present'),
        ('ABSENT', 'Absent'),
        ('LEAVE', 'On Leave'),
    ]

    employee = models.ForeignKey(ERPEmployee, on_delete=models.CASCADE, related_name='attendance_logs')
    date = models.DateField(default=now)
    status = models.CharField(max_length=10, choices=STATUS_CHOICES, default='PRESENT')
    check_in = models.TimeField(null=True, blank=True)
    check_out = models.TimeField(null=True, blank=True)

    class Meta:
        unique_together = ('employee', 'date')
        verbose_name = "ERP Attendance"
        verbose_name_plural = "ERP Attendance Records"

    def __str__(self):
        return f"{self.employee.full_name} - {self.date} ({self.status})"


class ERPAlert(models.Model):
    SEVERITY_CHOICES = [
        ('CRITICAL', 'Critical'),
        ('WARNING', 'Warning'),
        ('INFO', 'Info'),
        ('SUCCESS', 'Success'),
    ]

    title = models.CharField(max_length=200)
    message = models.CharField(max_length=255, blank=True)
    severity = models.CharField(max_length=15, choices=SEVERITY_CHOICES, default='INFO')
    is_read = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']
        verbose_name = "ERP Alert"
        verbose_name_plural = "ERP Alerts"

    def __str__(self):
        return f"[{self.severity}] {self.title}"


# ==========================================
# ERP Cache Invalidation Tripwire
# ==========================================
ERP_CACHED_MODELS = [
    ERPCompanySettings,
    ERPInventoryItem,
    ERPPurchaseOrder,
    ERPProductionOrder,
    ERPQualityInspection,
    ERPMachine,
    ERPSalesOrder,
    ERPFinancialRecord,
    ERPEmployee,
    ERPAttendance,
    ERPAlert,
]

for _erp_model in ERP_CACHED_MODELS:
    @receiver(post_save, sender=_erp_model)
    @receiver(post_delete, sender=_erp_model)
    def clear_erp_dashboard_cache(sender, instance, **kwargs):
        cache.delete('erp_dashboard_data')
        print(f"DEBUG: 'erp_dashboard_data' cache cleared due to {sender.__name__} update!")