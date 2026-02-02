from decimal import Decimal

from django.conf import settings
from django.contrib.auth import get_user_model
from django.db import models
from django.db.models.signals import post_save
from django.dispatch import receiver
from django.urls import reverse

User = get_user_model()


class ActiveManager(models.Manager):
    """Менеджер, возвращающий только не удалённые записи."""
    def get_queryset(self):
        return (
            super()
            .get_queryset()
            .filter(is_deleted=False)
        )


class Category(models.Model):
    name = models.CharField("Название", max_length=100)
    slug = models.SlugField(
        "Slug",
        max_length=255,
        blank=True,
        null=True,
        help_text="Необязательное поле, используется в тестах и может использоваться в URL.",
    )

    description = models.TextField("Описание", blank=True)

    is_featured = models.BooleanField(
        default=False,
        verbose_name="Показывать на главной",
        help_text="Если отмечено, категория попадёт в блок на главной (до 3 шт.)",
    )

    # ---- мягкое удаление ----
    is_deleted = models.BooleanField(
        "Удалена",
        default=False,
        help_text="Используется для мягкого удаления категории через админку",
    )

    objects = ActiveManager()
    all_objects = models.Manager()

    class Meta:
        verbose_name = "Категория"
        verbose_name_plural = "Категории"

    def __str__(self) -> str:
        return self.name


class Product(models.Model):
    name = models.CharField("Название", max_length=200)

    slug = models.SlugField(
        "Slug",
        max_length=100,
        blank=True,
        help_text="URL-часть (можно оставить пустым)",
    )

    category = models.ForeignKey(
        Category,
        verbose_name="Категория",
        related_name="products",
        on_delete=models.CASCADE,
    )
    description = models.TextField("Описание", blank=True)
    price = models.DecimalField("Цена", max_digits=10, decimal_places=2)

    # новый «индекс сортировки» для топ-товаров
    sort_index = models.PositiveIntegerField(
        default=0,
        db_index=True,
        verbose_name="Индекс сортировки",
        help_text="Чем больше число, тем выше товар в топ-списках.",
    )

    # флаг «ограниченный тираж»
    is_limited_edition = models.BooleanField(
        default=False,
        verbose_name="Ограниченный тираж",
    )

    stock = models.PositiveIntegerField(
        "Остаток на складе",
        default=0,
        help_text="Сколько штук доступно для продажи",
    )

    created_at = models.DateTimeField("Создано", auto_now_add=True)
    updated_at = models.DateTimeField("Изменено", auto_now=True)
    image = models.ImageField(
        "Изображение",
        upload_to="products/",
        blank=True,
        null=True,
        help_text="Загрузите фото товара",
    )

    # ---- мягкое удаление ----
    is_deleted = models.BooleanField(
        "Удалён",
        default=False,
        help_text="Мягкое удаление товара, чтобы не показывать его в каталоге",
    )

    objects = ActiveManager()
    all_objects = models.Manager()

    @property
    def reviews_count(self) -> Decimal:
        return self.reviews.filter(is_active=True).count()

    @property
    def rating_avg(self) -> Decimal:
        from django.db.models import Avg
        value = (
            self.reviews.filter(is_active=True)
            .aggregate(Avg("rating"))["rating__avg"]
        )
        return value or Decimal("0")

    class Meta:
        verbose_name = "Товар"
        verbose_name_plural = "Товары"

    def __str__(self) -> str:
        return self.name

    def get_absolute_url(self):
        if self.slug:
            return reverse("shopapp:product_detail", args=[self.slug])
        return reverse("shopapp:product_detail", args=[self.pk])


class UserProfile(models.Model):
    """
    Расширение стандартного пользователя:
    контакты, адреса, безопасные данные карты.
    """

    user = models.OneToOneField(
        User,
        on_delete=models.CASCADE,
        related_name="profile",
        verbose_name="Пользователь",
    )

    avatar = models.ImageField(
        "Аватар",
        upload_to="avatars/",
        blank=True,
        null=True,
        help_text="Изображение до 2 МБ",
    )

    # Контактные данные
    phone = models.CharField("Телефон", max_length=20, blank=True)
    default_address = models.CharField(
        "Основной адрес доставки",
        max_length=255,
        blank=True,
        help_text="Этот адрес будет подставляться при оформлении заказа",
    )

    # Доп. информация для доставки
    city = models.CharField("Город", max_length=100, blank=True)
    postal_code = models.CharField("Почтовый индекс", max_length=20, blank=True)
    delivery_notes = models.TextField(
        "Комментарий для курьера",
        blank=True,
        help_text="Подъезд, домофон, этаж и т.п.",
    )

    # Платёжные данные (только безопасная часть)
    card_holder = models.CharField(
        "Держатель карты",
        max_length=100,
        blank=True,
    )
    card_brand = models.CharField(
        "Банк / платёжная система",
        max_length=50,
        blank=True,
        help_text="Например, VISA, MasterCard, Kaspi и т.п.",
    )
    card_last4 = models.CharField(
        "Последние 4 цифры карты",
        max_length=4,
        blank=True,
        help_text="Полный номер и CVV мы не храним",
    )

    created_at = models.DateTimeField("Создано", auto_now_add=True)
    updated_at = models.DateTimeField("Обновлено", auto_now=True)

    class Meta:
        verbose_name = "Профиль пользователя"
        verbose_name_plural = "Профили пользователей"

    def __str__(self) -> str:
        return f"Профиль {self.user}"


@receiver(post_save, sender=User)
def create_or_update_user_profile(sender, instance, **kwargs):
    """
    Гарантируем, что у каждого пользователя есть UserProfile.
    Работает и для новых, и для старых пользователей.
    """
    UserProfile.objects.get_or_create(user=instance)


class Order(models.Model):
    STATUS_NEW = "new"
    STATUS_PAID = "paid"
    STATUS_SENT = "sent"
    STATUS_DONE = "done"

    STATUS_CHOICES = [
        (STATUS_NEW, "Новый"),
        (STATUS_PAID, "Оплачен"),
        (STATUS_SENT, "Отправлен"),
        (STATUS_DONE, "Завершён"),
    ]

    # --- доставка ---
    DELIVERY_STANDARD = "standard"
    DELIVERY_EXPRESS = "express"

    DELIVERY_CHOICES = [
        (DELIVERY_STANDARD, "Обычная доставка"),
        (DELIVERY_EXPRESS, "Экспресс-доставка"),
    ]

    # --- способы оплаты ---
    PAYMENT_CARD = "card"
    PAYMENT_RANDOM = "random"

    PAYMENT_CHOICES = [
        (PAYMENT_CARD, "Онлайн картой"),
        (PAYMENT_RANDOM, "Онлайн со случайного чужого счёта"),
    ]

    # --- статус оплаты ---
    PAYMENT_STATUS_PENDING = "pending"
    PAYMENT_STATUS_PAID = "paid"
    PAYMENT_STATUS_ERROR = "error"

    PAYMENT_STATUS_CHOICES = [
        (PAYMENT_STATUS_PENDING, "Ожидает оплаты"),
        (PAYMENT_STATUS_PAID, "Оплачен"),
        (PAYMENT_STATUS_ERROR, "Ошибка оплаты"),
    ]

    user = models.ForeignKey(
        User,
        verbose_name="Пользователь",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
    )
    full_name = models.CharField("ФИО", max_length=200)
    email = models.EmailField("E-mail")
    phone = models.CharField("Телефон", max_length=20, blank=True)
    address = models.CharField("Адрес доставки", max_length=255)

    delivery_type = models.CharField(
        "Способ доставки",
        max_length=20,
        choices=DELIVERY_CHOICES,
        default=DELIVERY_STANDARD,
    )
    delivery_price = models.DecimalField(
        "Стоимость доставки",
        max_digits=10,
        decimal_places=2,
        default=0,
    )

    payment_method = models.CharField(
        "Способ оплаты",
        max_length=20,
        choices=PAYMENT_CHOICES,
        default=PAYMENT_CARD,
    )
    payment_status = models.CharField(
        "Статус оплаты",
        max_length=20,
        choices=PAYMENT_STATUS_CHOICES,
        default=PAYMENT_STATUS_PENDING,
    )
    payment_error = models.TextField(
        "Текст ошибки оплаты",
        blank=True,
    )

    comment = models.TextField(
        "Комментарий к заказу",
        blank=True,
    )

    created_at = models.DateTimeField("Создано", auto_now_add=True)
    updated_at = models.DateTimeField("Изменено", auto_now=True)
    status = models.CharField(
        "Статус", max_length=20, choices=STATUS_CHOICES, default=STATUS_NEW
    )

    total_price = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        default=0,
        verbose_name="Сумма заказа",
    )

    user_order_number = models.PositiveIntegerField(
        "Номер заказа пользователя",
        default=0,
        help_text="1, 2, 3... внутри одного пользователя",
    )

    # ---- мягкое удаление ----
    is_deleted = models.BooleanField(
        "Удалён",
        default=False,
        help_text="Мягкое удаление заказа через админку",
    )

    objects = ActiveManager()
    all_objects = models.Manager()

    class Meta:
        verbose_name = "Заказ"
        verbose_name_plural = "Заказы"
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["user", "user_order_number"],
                name="unique_user_order_number_per_user",
            )
        ]

    def __str__(self) -> str:
        if self.user and self.user_order_number:
            return f"Заказ #{self.user_order_number} ({self.user})"
        return f"Заказ #{self.pk}"

    @property
    def total_amount(self) -> Decimal:
        items_sum = sum((item.total_price for item in self.items.all()), Decimal("0.00"))
        return items_sum + (self.delivery_price or Decimal("0.00"))

    def save(self, *args, **kwargs):
        """
        Автоматическая нумерация заказов внутри пользователя:
        1, 2, 3, ... для каждого user.
        """
        if self.user and self.user_order_number == 0:
            last_number = (
                Order.objects
                .filter(user=self.user)
                .aggregate(models.Max("user_order_number"))
                .get("user_order_number__max") or 0
            )
            self.user_order_number = last_number + 1

        super().save(*args, **kwargs)


class DeliverySettings(models.Model):
    free_shipping_threshold = models.DecimalField(
        "Порог бесплатной доставки",
        max_digits=10,
        decimal_places=2,
        default=Decimal("2000.00"),
    )
    standard_shipping_price = models.DecimalField(
        "Стоимость обычной доставки",
        max_digits=10,
        decimal_places=2,
        default=Decimal("200.00"),
    )
    express_extra_price = models.DecimalField(
        "Наценка за экспресс-доставку",
        max_digits=10,
        decimal_places=2,
        default=Decimal("500.00"),
    )

    class Meta:
        verbose_name = "Настройки доставки"
        verbose_name_plural = "Настройки доставки"

    def __str__(self) -> str:
        return "Настройки доставки"


class PaymentTask(models.Model):
    """
    Простейшая очередь задач на оплату.
    В реальной жизни это ушло бы в Celery/Redis,
    здесь делаем модель + синхронную обработку.
    """
    order = models.ForeignKey(
        Order,
        verbose_name="Заказ",
        related_name="payment_tasks",
        on_delete=models.CASCADE,
    )
    number = models.CharField(
        "Номер карты / счёта",
        max_length=32,
    )
    created_at = models.DateTimeField("Создано", auto_now_add=True)
    processed_at = models.DateTimeField("Обработано", null=True, blank=True)
    success = models.BooleanField("Успех", default=False)
    error_text = models.TextField("Текст ошибки", blank=True)

    class Meta:
        verbose_name = "Задача оплаты"
        verbose_name_plural = "Задачи оплаты"

    def __str__(self) -> str:
        status = "OK" if self.success else "В очереди"
        return f"Оплата заказа #{self.order_id} ({status})"


class OrderItem(models.Model):
    order = models.ForeignKey(
        Order,
        verbose_name="Заказ",
        on_delete=models.CASCADE,
        related_name="items",
    )
    product = models.ForeignKey(
        Product,
        verbose_name="Товар",
        on_delete=models.PROTECT,
        related_name="order_items",
    )
    price = models.DecimalField("Цена", max_digits=10, decimal_places=2)
    quantity = models.PositiveIntegerField("Количество", default=1)

    class Meta:
        verbose_name = "Позиция заказа"
        verbose_name_plural = "Позиции заказа"

    def __str__(self) -> str:
        return f"{self.product} x {self.quantity}"

    @property
    def total_price(self) -> Decimal:
        return self.price * self.quantity


class Review(models.Model):
    product = models.ForeignKey(
        Product,
        verbose_name="Товар",
        related_name="reviews",
        on_delete=models.CASCADE,
    )
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        verbose_name="Пользователь",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
    )
    author_name = models.CharField(
        "Имя автора",
        max_length=150,
        blank=True,
        help_text="Если не заполнено, возьмём из профиля пользователя",
    )
    rating = models.PositiveSmallIntegerField(
        "Оценка",
        choices=[(i, str(i)) for i in range(1, 5 + 1)],
    )
    text = models.TextField("Текст отзыва")
    created_at = models.DateTimeField("Создан", auto_now_add=True)
    is_active = models.BooleanField(
        "Показывать на сайте",
        default=True,
        help_text="Можно отключить проблемные отзывы",
    )

    class Meta:
        verbose_name = "Отзыв"
        verbose_name_plural = "Отзывы"
        ordering = ["-created_at"]

    def __str__(self):
        return f"Отзыв {self.id} к {self.product}"
