from decimal import Decimal

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand
from django.utils import timezone

from shopapp.models import (
    Category,
    Product,
    UserProfile,
    DeliverySettings,
    Order,
    OrderItem,
    Review,
)


class Command(BaseCommand):
    help = "Создаёт демо-данные: покупателей, категории, товары, заказы, отзывы."

    def handle(self, *args, **options):
        User = get_user_model()

        # ---- Настройки доставки ----
        ds, created_ds = DeliverySettings.objects.get_or_create(
            id=1,
            defaults=dict(
                free_shipping_threshold=Decimal("2000.00"),
                standard_shipping_price=Decimal("200.00"),
                express_extra_price=Decimal("500.00"),
            ),
        )
        if created_ds:
            self.stdout.write(self.style.SUCCESS("Созданы настройки доставки"))
        else:
            self.stdout.write("Настройки доставки уже существуют")

        # ---- Покупатели ----
        customers_data = [
            dict(
                username="77001112233",
                email="customer1@example.com",
                first_name="Иван",
                last_name="Покупатель",
            ),
            dict(
                username="77002223344",
                email="customer2@example.com",
                first_name="Мария",
                last_name="Покупатель",
            ),
        ]

        customers = []
        for data in customers_data:
            user, created = User.objects.get_or_create(
                username=data["username"],
                defaults=dict(
                    email=data["email"],
                    first_name=data["first_name"],
                    last_name=data["last_name"],
                    is_staff=False,
                    is_active=True,
                ),
            )
            # всегда выставляем пароль 123456
            user.set_password("123456")
            user.save()
            customers.append(user)

            # профиль
            profile, _ = UserProfile.objects.get_or_create(user=user)
            if not profile.phone:
                profile.phone = data["username"]
            if not profile.default_address:
                profile.default_address = "Алматы, ул. Демо, д.1"
            profile.save()

        self.stdout.write(self.style.SUCCESS("Созданы/обновлены покупатели с паролем 123456"))

        # ---- Категории ----
        tools_cat, _ = Category.objects.get_or_create(
            name="Инструменты",
            defaults={"description": "Разные инструменты"},
        )
        office_cat, _ = Category.objects.get_or_create(
            name="Канцелярия",
            defaults={"description": "Канцелярские товары"},
        )

        # ---- Товары ----
        products_data = [
            dict(
                name="Молоток",
                category=tools_cat,
                description="Надёжный молоток для дома.",
                price=Decimal("3000.00"),
                stock=20,
                sort_index=10,
                is_limited_edition=False,
            ),
            dict(
                name="Отвёртка",
                category=tools_cat,
                description="Крестовая отвёртка.",
                price=Decimal("1550.00"),
                stock=15,
                sort_index=8,
                is_limited_edition=True,
            ),
            dict(
                name="Блокнот",
                category=office_cat,
                description="Блокнот в клетку.",
                price=Decimal("2500.00"),
                stock=30,
                sort_index=9,
                is_limited_edition=True,
            ),
        ]

        products = []
        for pdata in products_data:
            product, _ = Product.objects.get_or_create(
                name=pdata["name"],
                defaults=dict(
                    category=pdata["category"],
                    description=pdata["description"],
                    price=pdata["price"],
                    stock=pdata["stock"],
                    sort_index=pdata["sort_index"],
                    is_limited_edition=pdata["is_limited_edition"],
                ),
            )
            products.append(product)

        self.stdout.write(self.style.SUCCESS("Созданы/обновлены категории и товары"))

        # ---- Заказы + позиции ----
        if not Order.objects.exists():
            now = timezone.now()

            # Заказ для первого покупателя
            order1 = Order.objects.create(
                user=customers[0],
                full_name=customers[0].get_full_name(),
                email=customers[0].email,
                phone=customers[0].username,
                address="Алматы, ул. Демо, д.1",
                delivery_type=Order.DELIVERY_STANDARD,
                payment_method=Order.PAYMENT_CARD,
                status=Order.STATUS_NEW,
                payment_status=Order.PAYMENT_STATUS_PENDING,
                created_at=now,
                updated_at=now,
                total_price=Decimal("0.00"),  # пересчитаем ниже
            )

            OrderItem.objects.create(
                order=order1,
                product=products[0],  # Молоток
                price=products[0].price,
                quantity=1,
            )

            order1.delivery_price = Decimal("200.00")
            order1.total_price = products[0].price + order1.delivery_price
            order1.save()

            # Оплаченный заказ для второго покупателя
            order2 = Order.objects.create(
                user=customers[1],
                full_name=customers[1].get_full_name(),
                email=customers[1].email,
                phone=customers[1].username,
                address="Алматы, ул. Демо, д.2",
                delivery_type=Order.DELIVERY_EXPRESS,
                payment_method=Order.PAYMENT_CARD,
                status=Order.STATUS_PAID,
                payment_status=Order.PAYMENT_STATUS_PAID,
                created_at=now,
                updated_at=now,
                total_price=Decimal("0.00"),
            )

            OrderItem.objects.create(
                order=order2,
                product=products[1],  # Отвёртка
                price=products[1].price,
                quantity=2,
            )

            order2.delivery_price = Decimal("700.00")  # 200 + 500
            order2.total_price = products[1].price * 2 + order2.delivery_price
            order2.save()

            self.stdout.write(self.style.SUCCESS("Созданы примерные заказы и позиции"))
        else:
            self.stdout.write("Заказы уже есть, новые демо-заказы не создавались")

        # ---- Отзывы ----
        if not Review.objects.exists():
            Review.objects.create(
                product=products[2],  # Блокнот
                user=customers[0],
                author_name=customers[0].first_name,
                rating=5,
                text="Отличный блокнот, бумага плотная.",
                is_active=True,
            )
            Review.objects.create(
                product=products[1],  # Отвёртка
                user=customers[1],
                author_name=customers[1].first_name,
                rating=4,
                text="Нормальная отвёртка, своих денег стоит.",
                is_active=True,
            )
            self.stdout.write(self.style.SUCCESS("Созданы примерные отзывы"))
        else:
            self.stdout.write("Отзывы уже есть, новые демо-отзывы не создавались")

        self.stdout.write(self.style.SUCCESS("Демо-данные успешно подготовлены."))
