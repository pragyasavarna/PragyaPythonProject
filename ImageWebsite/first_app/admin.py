# Register your models here.
from .models import ContactMessage, UserAccount, UploadedImage, Feedback, BlogPost,BlogCategory, BlogPageImage, CodeExecution,Service,HomePage,AITool, AITutorPage, Subject, Teacher, DayOfWeek, ClassGroup, PeriodTime, TimetableEntry, Technology, SocialSharePlatform, CodeExecution_C, UserSavedCCode, PrivacyPolicy, OutgoingEmailLog, InterviewFile
from .models import (
    ERPCompanySettings,
    ERPVendor,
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
)
from django.conf import settings
from django.contrib import admin
from django.contrib.auth.admin import UserAdmin
from django.contrib.auth import get_user_model
from django.db import models
from django.forms import Textarea, TextInput
from import_export.admin import ImportExportModelAdmin
from import_export import resources, fields
from import_export.widgets import DateWidget
from .admin_grouping import apply_custom_admin_structure
from django_otp.plugins.otp_static.models import StaticDevice, StaticToken
from django_otp.plugins.otp_static.admin import StaticDeviceAdmin
from django.core.files.base import ContentFile
from django.utils.html import mark_safe
from django.shortcuts import redirect
from django.http import HttpResponse
from django.template import RequestContext, Template
from django.urls import path
from io import BytesIO
from PIL import Image
import os

User = get_user_model()

admin.site.register(ContactMessage)
admin.site.register(Feedback)
admin.site.register(UploadedImage)

@admin.register(BlogCategory)
class BlogCategoryAdmin(ImportExportModelAdmin):
    list_display = ('name', 'slug', 'css_class')
    prepopulated_fields = {'slug': ('name',)}
    search_fields = ('name',)
    fieldsets = (
        ('Main Information', {
            'fields': ('name', 'slug', 'css_class')
        }),
        ('SEO & Social Meta Tags', {
            'fields': ('meta_title', 'meta_description', 'meta_keywords', 'og_title', 'og_description'),
            'classes': ('collapse',),
        }),
    )

# 1. Register BlogPost
@admin.register(BlogPost)
class BlogPostResource(ImportExportModelAdmin):
    list_display = ('title', 'published_at', 'category')
    list_filter = ('category',)
    # This specifically tells the importer how to parse the date string 
    # for BOTH importing and comparing against existing records.
    published_at = fields.Field(
        column_name='published_at',
        attribute='published_at',
        widget=DateWidget(format='%d-%m-%Y') 
    )

    class Meta:
        model = BlogPost
        # Optional: This tells it to use the 'slug' to check if a post already exists, 
        # rather than needing an ID.
        import_id_fields = ('slug',)
    # Add the tool to readonly fields
    readonly_fields = ('image_inserter',)
    
    # Optional: Define the order of fields so the tool sits right above 'content'
    fields = (
        'title', 
        'slug', 
        'category',
        'image_inserter',
        'content', 
        'published_at', 
        'link'
    )

    # The custom Image Inserter Interface
    def image_inserter(self, obj):
        import os
        from django.utils.html import mark_safe
        from django.template import Template, Context
        from .models import BlogPageImage
        
        # 1. Fetch all saved images from the database
        images = BlogPageImage.objects.exclude(
            image_full_url__isnull=True
        ).exclude(
            image_full_url__exact=''
        )
        
        if not images.exists():
            return mark_safe("<strong style='color: red;'>No images found. Please upload images in the 'Blog Page Image' tab first.</strong>")
        
        # 2. Prepare the data list to pass to the HTML file
        image_data = []
        for img in images:
            file_name = img.blog_image.name.split('/')[-1] if img.blog_image else "Image"
            image_data.append({
                'url': img.image_full_url,
                'name': file_name,
                'id': img.pk
            })
        
        # 3. Dynamically locate your HTML file in 'AIModel/Model/image_inserter.html'
        # This goes from first_app -> up to ImageWebsite -> down to AIModel/Model
        current_dir = os.path.dirname(os.path.abspath(__file__))
        project_root = os.path.dirname(current_dir) 
        html_path = os.path.join(project_root, 'AIModel', 'Model','Html','image_inserter.html')
        
        # 4. Read and render the file
        try:
            with open(html_path, 'r', encoding='utf-8') as file:
                raw_html = file.read()
                
            # Process the {% for %} loops using Django's engine
            template = Template(raw_html)
            context = Context({'images': image_data})
            
            return mark_safe(template.render(context))
            
        except FileNotFoundError:
            return mark_safe(f"<strong style='color: red;'>Error: Could not find HTML file at {html_path}</strong>")
    
    image_inserter.short_description = 'Media Manager' 

@admin.register(BlogPageImage)
class BlogPageImageAdmin(ImportExportModelAdmin):
    # 1. Change 'image_url_display' to the new database field 'image_full_url'
    list_display = ('__str__', 'image_preview', 'image_full_url')
    
    # 2. Make the new database field read-only in the form
    readonly_fields = ('image_preview', 'image_full_url')

    # Custom field to show a mini preview of the image
    def image_preview(self, obj):
        if obj.blog_image:
            return mark_safe(f'<img src="{obj.blog_image.url}" style="max-height: 100px; border-radius: 5px; box-shadow: 0 2px 5px rgba(0,0,0,0.2);" />')
        return "No Image Uploaded"
    image_preview.short_description = 'Preview'

    # (The old image_url_display function has been completely removed)

    # 3. Intercept the save to convert the image to PNG AND save the full URL
    def save_model(self, request, obj, form, change):
        # Check if a new image was uploaded
        if 'blog_image' in form.changed_data and obj.blog_image:
            uploaded_file = form.cleaned_data.get('blog_image')
            
            if uploaded_file:
                # Open the image in memory and convert to RGBA (supports transparency)
                img = Image.open(uploaded_file).convert("RGBA")
                buffer = BytesIO()
                
                # Save into the buffer strictly as a PNG
                img.save(buffer, format="PNG")
                
                # Strip the old extension and force .png
                original_name = os.path.splitext(uploaded_file.name)[0]
                new_filename = f"{original_name}.png"
                
                # Save the new PNG file to the model field (save=False prevents double DB hits)
                obj.blog_image.save(new_filename, ContentFile(buffer.getvalue()), save=False)
        
        # 🟢 NEW: Generate and save the absolute URL directly to the database
        if obj.blog_image:
            # request.build_absolute_uri dynamically grabs the current domain (local or live)
            obj.image_full_url = request.build_absolute_uri(obj.blog_image.url)
        else:
            obj.image_full_url = ""
                
        # Commit the object to the database
        super().save_model(request, obj, form, change)

# 1. Create the nested "Inline" table for Services
class ServiceInline(admin.TabularInline):
    model = Service
    extra = 1  # Shows one blank row by default for easy adding
    ordering = ('order',)  # Keeps your sorting logic intact inside the grid
    formfield_overrides = {
        models.TextField: {'widget': Textarea(attrs={'rows': 2, 'cols': 30})}, # cols controls width
        models.CharField: {'widget': TextInput(attrs={'size': '20'})},         # size controls width
        models.URLField:  {'widget': TextInput(attrs={'size': '20'})},
    }

class TechnologyInline(admin.TabularInline):
    model = Technology
    extra = 1  # Shows one blank row by default for easy adding
    ordering = ('order',)  # Keeps your sorting logic intact inside the grid
    formfield_overrides = {
        models.CharField: {'widget': TextInput(attrs={'size': '20'})}, # size controls width
    }

# 2. Attach the inline to your existing Home Page Admin
@admin.register(HomePage)
class HomePageAdmin(ImportExportModelAdmin):
    list_display = ('__str__', 'title')
    inlines = [ServiceInline, TechnologyInline]

@admin.register(Service)
class ServiceAdmin(ImportExportModelAdmin):
    list_display = ('title', 'icon', 'order')

@admin.register(Technology)
class TechnologyAdmin(ImportExportModelAdmin):
    list_display = ('name', 'order')

@admin.register(SocialSharePlatform)
class SocialSharePlatformAdmin(ImportExportModelAdmin):
    list_display = ('title', 'css_class', 'order')
    list_editable = ('order',)
    
# This tells Django to display the tools as a list inside the Page view
class AIToolInline(admin.TabularInline):
    model = AITool
    extra = 1 # Shows one blank extra row at the bottom for easy adding

# This registers the Page, and attaches the list of tools to it
@admin.register(AITutorPage)
class AITutorPageAdmin(ImportExportModelAdmin):
    inlines = [AIToolInline]

@admin.register(AITool)
class AIToolAdmin(ImportExportModelAdmin):
    list_display = ('name', 'url', 'is_coming_soon', 'order')
    list_editable = ('is_coming_soon', 'order')

@admin.register(Subject)
class SubjectAdmin(ImportExportModelAdmin):
    list_display = ('name',)
    search_fields = ('name',)

@admin.register(Teacher)
class TeacherAdmin(ImportExportModelAdmin):
    # 'get_subjects' is a custom method to display the ManyToMany relationship in the list view
    list_display = ('name', 'get_subjects')
    search_fields = ('name',)
    filter_horizontal = ('subjects',) 

    def get_subjects(self, obj):
        return ", ".join([s.name for s in obj.subjects.all()])
    get_subjects.short_description = 'Assigned Subjects'

class TimetableEntryInline(admin.TabularInline):
    model = TimetableEntry
    extra = 1
    autocomplete_fields = ['teacher', 'period', 'subject'] # Added subject here

@admin.register(ClassGroup)
class ClassGroupAdmin(ImportExportModelAdmin):
    list_display = ('name',)
    search_fields = ('name',)
    inlines = [TimetableEntryInline]

@admin.register(PeriodTime)
class PeriodTimeAdmin(ImportExportModelAdmin):
    list_display = ('name', 'period_number', 'start_time', 'end_time', 'is_lunch')
    list_editable = ('start_time', 'end_time', 'is_lunch')
    ordering = ('start_time',)
    search_fields = ('name',)

@admin.register(DayOfWeek)
class DayOfWeekAdmin(ImportExportModelAdmin):
    list_display = ('name', 'order')
    list_editable = ('order',)
    ordering = ('order',)

@admin.register(TimetableEntry)
class TimetableEntryAdmin(ImportExportModelAdmin):
    list_display = ('class_group', 'get_days', 'period', 'teacher', 'subject')
    list_editable = ('teacher', 'subject')
    list_filter = ('class_group', 'period', 'teacher', 'subject')
    filter_horizontal = ('days',)

    def get_days(self, obj):
        return ", ".join([d.name for d in obj.days.all()])
    get_days.short_description = 'Days'

class CustomUserAdmin(UserAdmin):
    model = UserAccount
    list_display = ('email', 'name', 'profile', 'dob', 'phone', 'is_staff', 'is_superuser')
    list_filter = ('is_staff', 'is_superuser')
    search_fields = ('email', 'name', 'phone')
    ordering = ('email',)

    fieldsets = (
        (None, {'fields': ('email', 'name', 'profile', 'dob', 'phone', 'password')}),
        ('Permissions', {'fields': ('is_staff', 'is_superuser')}),
    )

    add_fieldsets = (
        (None, {
            'classes': ('wide',),
            'fields': ('email', 'name', 'profile', 'dob', 'phone', 'password1', 'password2', 'is_staff', 'is_superuser')}
        ),
    )


admin.site.register(UserAccount, CustomUserAdmin)

@admin.register(CodeExecution)
class CodeExecutionAdmin(ImportExportModelAdmin):
    list_display = ('id', 'display_user', 'short_code', 'short_output', 'ip_address', 'city', 'state', 'country', 'executed_at')
    ordering = ('-executed_at',)
    search_fields = ('user__email', 'user__name', 'code', 'output', 'ip_address', 'city', 'state', 'country')
    list_filter = ('executed_at',)

    # --- Add Unknown to dropdown ---
    def formfield_for_foreignkey(self, db_field, request, **kwargs):
        if db_field.name == "user":
            qs = User.objects.all()
            kwargs["queryset"] = qs

            # Add "Unknown" option manually
            kwargs["empty_label"] = "Unknown"

        return super().formfield_for_foreignkey(db_field, request, **kwargs)

    # Enable searching "Unknown"
    def get_search_results(self, request, queryset, search_term):
        queryset, use_distinct = super().get_search_results(request, queryset, search_term)

        # If admin typed "unknown", include rows with user=NULL
        if search_term.lower() == "unknown":
            queryset |= self.model.objects.filter(user__isnull=True)
        
        return queryset, use_distinct

    def display_user(self, obj):
        return obj.user.name if obj.user else "Unknown"
    display_user.short_description = "User"

    # Short preview of code
    def short_code(self, obj):
        return (obj.code[:50] + "...") if len(obj.code) > 50 else obj.code

    # Short preview of output
    def short_output(self, obj):
        return (obj.output[:50] + "...") if len(obj.output) > 50 else obj.output

    short_code.short_description = "Code Input"
    short_output.short_description = "Code Output"

@admin.register(CodeExecution_C)
class CodeExecution_CAdmin(ImportExportModelAdmin):
    list_display = ('id', 'display_user', 'short_code', 'short_output', 'ip_address', 'city', 'state', 'country', 'executed_at')
    ordering = ('-executed_at',)
    search_fields = ('user__email', 'user__name', 'code', 'output', 'ip_address', 'city', 'state', 'country')
    list_filter = ('executed_at',)

    # --- Add Unknown to dropdown ---
    def formfield_for_foreignkey(self, db_field, request, **kwargs):
        if db_field.name == "user":
            qs = User.objects.all()
            kwargs["queryset"] = qs

            # Add "Unknown" option manually
            kwargs["empty_label"] = "Unknown"

        return super().formfield_for_foreignkey(db_field, request, **kwargs)

    # Enable searching "Unknown"
    def get_search_results(self, request, queryset, search_term):
        queryset, use_distinct = super().get_search_results(request, queryset, search_term)

        # If admin typed "unknown", include rows with user=NULL
        if search_term.lower() == "unknown":
            queryset |= self.model.objects.filter(user__isnull=True)
        
        return queryset, use_distinct

    def display_user(self, obj):
        return obj.user.name if obj.user else "Unknown"
    display_user.short_description = "User"

    # Short preview of code
    def short_code(self, obj):
        return (obj.code[:50] + "...") if len(obj.code) > 50 else obj.code

    # Short preview of output
    def short_output(self, obj):
        return (obj.output[:50] + "...") if len(obj.output) > 50 else obj.output

    short_code.short_description = "Code Input"
    short_output.short_description = "Code Output"

@admin.register(UserSavedCCode)
class UserSavedCCodeAdmin(admin.ModelAdmin):
    list_display = ('user', 'updated_at')
    search_fields = ('user__username', 'user__email')
    readonly_fields = ('updated_at',)

@admin.register(PrivacyPolicy)
class PrivacyPolicyAdmin(ImportExportModelAdmin):
    list_display = ('title', 'updated_at')

# 1. Unregister the default StaticDevice admin
admin.site.unregister(StaticDevice)

# 2. Re-register it with our brand new custom action
@admin.register(StaticDevice)
class CustomStaticDeviceAdmin(StaticDeviceAdmin):
    actions = ['generate_random_tokens']

    def generate_random_tokens(self, request, queryset):
        for device in queryset:
            # Generates 5 completely random, secure tokens per device
            for _ in range(5):
                token = StaticToken.random_token()
                StaticToken.objects.create(device=device, token=token)
                
        self.message_user(request, "Successfully generated 5 random tokens for selected devices.")
        
    generate_random_tokens.short_description = "Generate 5 random static tokens"

@admin.register(OutgoingEmailLog)
class OutgoingEmailLogAdmin(ImportExportModelAdmin):
    list_display = ('recipient', 'sent_at')
    list_filter = ('sent_at',)
    search_fields = ('recipient',)
    
    # Make it read-only for security
    def has_add_permission(self, request):
        return False
        
    def has_change_permission(self, request, obj=None):
        return False

@admin.register(InterviewFile)
class InterviewFileAdmin(admin.ModelAdmin):
    
    def get_urls(self):
        urls = super().get_urls()
        custom_urls = [
            path('', self.admin_site.admin_view(self.file_explorer_view), name='first_app_interviewfile_changelist'),
        ]
        return custom_urls + urls

    def file_explorer_view(self, request, *args, **kwargs):
        doc_root = settings.BASE_DIR
        current_path = request.GET.get('path', '').strip('/')
        
        # 1. Define the allowed root folders
        allowed_bases = ['Interview', 'study-notes']

        # 2. Security: Ensure path starts with one of the allowed bases
        if current_path:
            base_folder = current_path.split('/')[0]
            if base_folder not in allowed_bases:
                current_path = ''
                
        full_path = os.path.abspath(os.path.join(doc_root, current_path))

        # Ensure both folders actually exist on the computer
        for base in allowed_bases:
            os.makedirs(os.path.join(doc_root, base), exist_ok=True)

        # --- HANDLE BUTTON CLICKS ---
        if request.method == 'POST':
            # Prevent uploading/deleting directly in the main project folder
            if not current_path:
                return redirect(request.path)
                
            action = request.POST.get('action')
            if action == 'new_folder':
                os.makedirs(os.path.join(full_path, request.POST.get('folder_name')), exist_ok=True)
            elif action == 'upload' and request.FILES.get('file'):
                uploaded_file = request.FILES['file']
                with open(os.path.join(full_path, uploaded_file.name), 'wb+') as f:
                    for chunk in uploaded_file.chunks():
                        f.write(chunk)
            elif action == 'delete':
                target = os.path.join(full_path, request.POST.get('target'))
                if os.path.exists(target):
                    shutil.rmtree(target) if os.path.isdir(target) else os.remove(target)
            return redirect(request.path + f"?path={current_path}")

        # --- READ DIRECTORY CONTENTS ---
        items = []
        if current_path:
            parent_path = os.path.dirname(current_path).replace('\\', '/')
            items.append({'name': '📁 .. (Go Back)', 'is_dir': True, 'path': parent_path, 'is_back': True})

        # 3. If at the root level, ONLY show the allowed folders (Hide manage.py, etc)
        dir_list = allowed_bases if not current_path else sorted(os.listdir(full_path))

        for item in dir_list:
            if item.startswith('.'): 
                continue
            is_dir = os.path.isdir(os.path.join(full_path, item))
            item_path = f"{current_path}/{item}".strip('/').replace('\\', '/')
            
            items.append({
                'name': f"📁 {item}" if is_dir else f"📄 {item}", 
                'is_dir': is_dir, 
                'path': item_path, 
                'raw_name': item
            })

        items.sort(key=lambda x: (not x.get('is_back', False), not x['is_dir'], x['name']))

        # --- LOAD EXTERNAL HTML FILE ---
        template_path = os.path.join(settings.BASE_DIR, 'AIModel', 'Model', 'Html', 'admin_file_explorer.html')
        with open(template_path, 'r', encoding='utf-8') as f:
            html_content = f.read()

        # 4. Dynamically fix the hardcoded "Interview" title in your HTML on the fly!
        html_content = html_content.replace('Index of /Interview/{{ current_path }}', 'Index of /{{ current_path }}')

        context = RequestContext(request, {'items': items, 'current_path': current_path})
        return HttpResponse(Template(html_content).render(context))

apply_custom_admin_structure()

# ==========================================
# PRAGYASAVARNA ERP ADMIN
# ==========================================

@admin.register(ERPCompanySettings)
class ERPCompanySettingsAdmin(ImportExportModelAdmin):
    list_display = ('company_name', 'erp_title', 'logo_preview')
    readonly_fields = ('logo_preview', 'banner_preview')

    def logo_preview(self, obj):
        if obj.logo:
            return mark_safe(f'<img src="{obj.logo.url}" style="max-height: 50px; border-radius: 5px;" />')
        return "No Logo"
    logo_preview.short_description = 'Logo'

    def banner_preview(self, obj):
        if obj.hero_banner:
            return mark_safe(f'<img src="{obj.hero_banner.url}" style="max-height: 90px; border-radius: 6px;" />')
        return "No Banner"
    banner_preview.short_description = 'Hero Banner'


@admin.register(ERPVendor)
class ERPVendorAdmin(ImportExportModelAdmin):
    list_display = ('name', 'contact_person', 'phone', 'email', 'gst_number', 'created_at')
    search_fields = ('name', 'contact_person', 'phone', 'gst_number')
    ordering = ('name',)


@admin.register(ERPInventoryItem)
class ERPInventoryItemAdmin(ImportExportModelAdmin):
    list_display = ('sku', 'name', 'category', 'quantity', 'unit', 'reorder_level', 'unit_cost', 'low_stock_flag', 'updated_at')
    list_filter = ('category',)
    list_editable = ('quantity', 'reorder_level', 'unit_cost')
    search_fields = ('sku', 'name')
    ordering = ('name',)

    @admin.display(boolean=True, description='Low Stock')
    def low_stock_flag(self, obj):
        return obj.is_low_stock


@admin.register(ERPPurchaseOrder)
class ERPPurchaseOrderAdmin(ImportExportModelAdmin):
    list_display = ('po_number', 'vendor', 'item', 'quantity', 'total_amount', 'status', 'order_date', 'expected_date')
    list_filter = ('status', 'order_date')
    list_editable = ('status',)
    search_fields = ('po_number', 'vendor__name', 'item__name')
    autocomplete_fields = ['vendor', 'item']
    ordering = ('-order_date',)


class ERPQualityInspectionInline(admin.TabularInline):
    model = ERPQualityInspection
    extra = 1
    autocomplete_fields = ['inspector']


@admin.register(ERPProductionOrder)
class ERPProductionOrderAdmin(ImportExportModelAdmin):
    list_display = ('order_number', 'product_name', 'current_stage', 'produced_quantity', 'target_quantity', 'completion_display', 'is_job_work', 'is_completed', 'due_date')
    list_filter = ('current_stage', 'is_job_work', 'is_completed')
    list_editable = ('current_stage', 'produced_quantity', 'is_completed')
    search_fields = ('order_number', 'product_name')
    inlines = [ERPQualityInspectionInline]
    ordering = ('-start_date',)

    @admin.display(description='Progress')
    def completion_display(self, obj):
        return f"{obj.completion_percentage}%"


@admin.register(ERPQualityInspection)
class ERPQualityInspectionAdmin(ImportExportModelAdmin):
    list_display = ('production_order', 'inspector', 'checked_qty', 'passed_qty', 'rejected_qty', 'result', 'inspected_at')
    list_filter = ('result', 'inspected_at')
    list_editable = ('result',)
    search_fields = ('production_order__order_number', 'production_order__product_name', 'inspector__name')
    autocomplete_fields = ['production_order', 'inspector']
    ordering = ('-inspected_at',)


@admin.register(ERPMachine)
class ERPMachineAdmin(ImportExportModelAdmin):
    list_display = ('machine_code', 'name', 'plant_location', 'running_hours', 'maintenance_threshold_hours', 'status', 'maintenance_flag', 'last_serviced')
    list_filter = ('status', 'plant_location')
    list_editable = ('running_hours', 'status')
    search_fields = ('machine_code', 'name', 'plant_location')
    ordering = ('machine_code',)

    @admin.display(boolean=True, description='Needs Service')
    def maintenance_flag(self, obj):
        return obj.needs_maintenance


@admin.register(ERPSalesOrder)
class ERPSalesOrderAdmin(ImportExportModelAdmin):
    list_display = ('order_number', 'customer_name', 'product_name', 'quantity', 'total_amount', 'status', 'order_date', 'dispatch_date')
    list_filter = ('status', 'order_date')
    list_editable = ('status',)
    search_fields = ('order_number', 'customer_name', 'product_name')
    ordering = ('-order_date',)


@admin.register(ERPFinancialRecord)
class ERPFinancialRecordAdmin(ImportExportModelAdmin):
    list_display = ('record_type', 'category', 'amount', 'reference_no', 'record_date')
    list_filter = ('record_type', 'record_date')
    search_fields = ('category', 'reference_no', 'notes')
    date_hierarchy = 'record_date'
    ordering = ('-record_date',)


class ERPAttendanceInline(admin.TabularInline):
    model = ERPAttendance
    extra = 1


@admin.register(ERPEmployee)
class ERPEmployeeAdmin(ImportExportModelAdmin):
    list_display = ('employee_id', 'full_name', 'designation', 'department', 'base_salary', 'is_active', 'joined_date')
    list_filter = ('department', 'is_active')
    list_editable = ('is_active',)
    search_fields = ('employee_id', 'full_name', 'designation', 'department')
    autocomplete_fields = ['user']
    inlines = [ERPAttendanceInline]
    ordering = ('employee_id',)


@admin.register(ERPAttendance)
class ERPAttendanceAdmin(ImportExportModelAdmin):
    list_display = ('employee', 'date', 'status', 'check_in', 'check_out')
    list_filter = ('status', 'date')
    list_editable = ('status',)
    search_fields = ('employee__full_name', 'employee__employee_id')
    autocomplete_fields = ['employee']
    ordering = ('-date',)


@admin.register(ERPAlert)
class ERPAlertAdmin(ImportExportModelAdmin):
    list_display = ('title', 'severity', 'is_read', 'created_at')
    list_filter = ('severity', 'is_read', 'created_at')
    list_editable = ('is_read',)
    search_fields = ('title', 'message')
    ordering = ('-created_at',)