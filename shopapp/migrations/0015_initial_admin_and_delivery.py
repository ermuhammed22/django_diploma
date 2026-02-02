from decimal import Decimal

from django.conf import settings
from django.db import migrations
from django.contrib.auth.hashers import make_password


def create_initial_admin_and_delivery(apps, schema_editor):
    app_label, model_name = settings.AUTH_USER_MODEL.split(".")
    User = apps.get_model(app_label, model_name)

    DeliverySettings = apps.get_model("shopapp", "DeliverySettings")

    if not User.objects.filter(username="admin").exists():
        User.objects.create(
            username="admin",
            email="admin@example.com",
            is_staff=True,
            is_superuser=True,
            first_name="Админ",
            last_name="Сайта",
            # пароль сразу в хешированном виде
            password=make_password("admin"),
        )

    if not DeliverySettings.objects.exists():
        DeliverySettings.objects.create(
            free_shipping_threshold=Decimal("2000.00"),
            standard_shipping_price=Decimal("200.00"),
            express_extra_price=Decimal("500.00"),
        )


def remove_initial_admin_and_delivery(apps, schema_editor):
    app_label, model_name = settings.AUTH_USER_MODEL.split(".")
    User = apps.get_model(app_label, model_name)
    DeliverySettings = apps.get_model("shopapp", "DeliverySettings")

    User.objects.filter(username="admin").delete()
    DeliverySettings.objects.all().delete()


class Migration(migrations.Migration):

    dependencies = [
        ("shopapp", "0014_paymenttask"),
    ]

    operations = [
        migrations.RunPython(
            create_initial_admin_and_delivery,
            reverse_code=remove_initial_admin_and_delivery,
        ),
    ]
