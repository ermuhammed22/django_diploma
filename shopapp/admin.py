from django.contrib import admin
from django.contrib.auth import get_user_model
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin

from .models import (
    Category,
    Product,
    Order,
    OrderItem,
    UserProfile,
    Review,
    DeliverySettings,
    PaymentTask,
)

User = get_user_model()


class SoftDeleteAdminMixin:
    """
    Общая логика мягкого удаления:
    - вместо .delete() помечаем is_deleted=True
    - в списке показываем только не удалённые записи
    - стандартное действие "Удалить выбранные" убираем
    """

    soft_delete_field = "is_deleted"

    def get_queryset(self, request):
        qs = super().get_queryset(request)
        return qs.filter(**{self.soft_delete_field: False})

    def delete_model(self, request, obj):
        setattr(obj, self.soft_delete_field, True)
        obj.save(update_fields=[self.soft_delete_field])

    def delete_queryset(self, request, queryset):
        queryset.update(**{self.soft_delete_field: True})

    @admin.action(description="Удалить выбранные (мягко)")
    def soft_delete_selected(self, request, queryset):
        queryset.update(**{self.soft_delete_field: True})

    def get_actions(self, request):
        actions = super().get_actions(request)
        # убираем стандартное "Удалить выбранные"
        if "delete_selected" in actions:
            del actions["delete_selected"]
        return actions


# =======================
# CATEGORIES (soft delete)
# =======================

@admin.register(Category)
class CategoryAdmin(SoftDeleteAdminMixin, admin.ModelAdmin):
    list_display = ("name", "is_featured")
    list_filter = ("is_featured",)
    search_fields = ("name",)
    actions = ("soft_delete_selected",)


# =======================
# PRODUCTS (soft delete)
# =======================

@admin.register(Product)
class ProductAdmin(SoftDeleteAdminMixin, admin.ModelAdmin):
    list_display = (
        "name",
        "category",
        "price",
        "stock",
        "is_limited_edition",
        "sort_index",
    )
    list_filter = ("category", "is_limited_edition")
    search_fields = ("name", "description")
    actions = ("soft_delete_selected",)


# =======================
# ORDERS (soft delete)
# =======================

class OrderItemInline(admin.TabularInline):
    model = OrderItem
    extra = 0


@admin.register(Order)
class OrderAdmin(SoftDeleteAdminMixin, admin.ModelAdmin):
    list_display = (
        "id",
        "user",
        "user_order_number",
        "status",
        "payment_status",
        "total_price",
        "created_at",
    )
    list_filter = (
        "status",
        "payment_status",
        "delivery_type",
        "payment_method",
    )
    search_fields = ("full_name", "email", "phone")
    inlines = [OrderItemInline]
    actions = ("soft_delete_selected",)


# =======================
# USER PROFILES
# =======================

@admin.register(UserProfile)
class UserProfileAdmin(admin.ModelAdmin):
    list_display = ("user", "phone", "city")
    search_fields = ("user__username", "phone", "city")


# =======================
# REVIEWS
# =======================

@admin.register(Review)
class ReviewAdmin(admin.ModelAdmin):
    list_display = ("product", "user", "rating", "is_active", "created_at")
    list_filter = ("is_active", "rating", "created_at")
    search_fields = ("product__name", "text", "author_name")


# =======================
# DELIVERY SETTINGS
# =======================

@admin.register(DeliverySettings)
class DeliverySettingsAdmin(admin.ModelAdmin):
    list_display = (
        "free_shipping_threshold",
        "standard_shipping_price",
        "express_extra_price",
    )


# =======================
# PAYMENT TASKS
# =======================

@admin.register(PaymentTask)
class PaymentTaskAdmin(admin.ModelAdmin):
    list_display = ("id", "order", "number", "success", "created_at", "processed_at")
    list_filter = ("success", "created_at")
    search_fields = ("order__id", "number")


# =======================
# USERS (soft delete через is_active)
# =======================

class UserSoftDeleteAdmin(BaseUserAdmin):
    """
    Мягкое удаление пользователей:
    - вместо удаления ставим is_active = False
    - убираем стандартное delete_selected
    - отдельные действия: деактивировать / восстановить
    """

    # оставляем все базовые колонки и фильтры + добавляем is_active в фильтры
    list_display = BaseUserAdmin.list_display
    list_filter = BaseUserAdmin.list_filter + ("is_active",)

    @admin.action(description="Деактивировать выбранных (мягкое удаление)")
    def soft_delete_selected(self, request, queryset):
        queryset.update(is_active=False)

    @admin.action(description="Восстановить выбранных пользователей")
    def restore_selected(self, request, queryset):
        queryset.update(is_active=True)

    # явно объявляем список действий
    actions = ("soft_delete_selected", "restore_selected")

    def delete_model(self, request, obj):
        obj.is_active = False
        obj.save(update_fields=["is_active"])

    def delete_queryset(self, request, queryset):
        queryset.update(is_active=False)

    def get_actions(self, request):
        actions = super().get_actions(request)
        # убираем стандартное "Удалить выбранные"
        if "delete_selected" in actions:
            del actions["delete_selected"]
        return actions


try:
    admin.site.unregister(User)
except admin.sites.NotRegistered:
    pass

admin.site.register(User, UserSoftDeleteAdmin)
