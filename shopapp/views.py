from decimal import Decimal

from django.db.models import Q, Avg, Count

from django.contrib import messages
from django.contrib.auth import login, update_session_auth_hash
from django.contrib.auth.decorators import login_required
from django.contrib.auth.forms import PasswordChangeForm

from django.shortcuts import render, get_object_or_404, redirect
from django.views.decorators.http import require_POST
from django.utils import timezone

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
from .forms import (
    OrderCreateForm,
    UserProfileForm,
    ProfileForm,
    PhoneRegistrationForm,
    ReviewForm,
    PaymentForm,
    ChangePasswordForm,
)


# -------------------------
# Главная и каталог
# -------------------------

def index(request):
    """
    Главная страница магазина:
    - до 3 избранных категорий
    - топ-товары по sort_index
    - товары с ограниченным тиражом
    """
    featured_categories = Category.objects.filter(
        is_featured=True,
        is_deleted=False,
    )[:3]

    top_products = (
        Product.objects
        .filter(is_deleted=False, category__is_deleted=False)
        .annotate(purchases_count=Count("order_items"))
        .order_by("-sort_index", "-purchases_count", "name")[:8]
    )

    limited_products = (
        Product.objects
        .filter(
            is_limited_edition=True,
            is_deleted=False,
            category__is_deleted=False,
        )
        .order_by("-sort_index", "name")[:16]
    )

    return render(
        request,
        "shopapp/index.html",
        {
            "featured_categories": featured_categories,
            "top_products": top_products,
            "limited_products": limited_products,
        },
    )


def product_list(request):
    """Общий каталог товаров с поиском/сортировкой/фильтром."""
    categories = Category.objects.filter(is_deleted=False).order_by("name")

    products = (
        Product.objects
        .select_related("category")
        .filter(is_deleted=False, category__is_deleted=False)
        .annotate(
            purchases_count=Count("order_items", distinct=True),
            reviews_total=Count(
                "reviews",
                filter=Q(reviews__is_active=True),
                distinct=True,
            ),
        )
    )

    # --- фильтрация по строке поиска ---
    query = request.GET.get("q", "").strip()
    if query:
        products = products.filter(name__icontains=query)

    # --- фильтр "только в наличии" ---
    in_stock = request.GET.get("in_stock")
    if in_stock == "1":
        products = products.filter(stock__gt=0)

    # --- сортировка ---
    sort = request.GET.get("sort", "name")
    if sort == "price_asc":
        products = products.order_by("price", "name")
    elif sort == "price_desc":
        products = products.order_by("-price", "name")
    elif sort == "popular":
        products = products.order_by("-purchases_count", "name") # по количеству покупок
    elif sort == "reviews":
        products = products.order_by("-reviews_total", "name") # по количеству отзывов (при желании можно добавить ещё и рейтинг)
    elif sort == "new":
        products = products.order_by("-created_at", "name") # новые сначала
    else:
        sort = "name"
        products = products.order_by("name")

    context = {
        "categories": categories,
        "products": products,
        "current_category": None,
        "query": query,
        "sort": sort,
        "in_stock": in_stock,
    }
    return render(request, "shopapp/product_list.html", context)


def product_list_by_category(request, category_id: int):
    """Каталог товаров внутри одной категории с теми же фильтрами."""
    categories = Category.objects.filter(is_deleted=False).order_by("name")
    current_category = get_object_or_404(
        Category,
        pk=category_id,
        is_deleted=False,
    )

    products = (
        Product.objects
        .select_related("category")
        .filter(
            category=current_category,
            is_deleted=False,
            category__is_deleted=False,
        )
        .annotate(
            purchases_count=Count("order_items", distinct=True),
            reviews_total=Count(
                "reviews",
                filter=Q(reviews__is_active=True),
                distinct=True,
            ),
        )
    )

    # --- поиск в рамках категории ---
    query = request.GET.get("q", "").strip()
    if query:
        products = products.filter(name__icontains=query)

    # --- фильтр "только в наличии" ---
    in_stock = request.GET.get("in_stock")
    if in_stock == "1":
        products = products.filter(stock__gt=0)

    # --- сортировка ---
    sort = request.GET.get("sort", "name")
    if sort == "price_asc":
        products = products.order_by("price", "name")
    elif sort == "price_desc":
        products = products.order_by("-price", "name")
    elif sort == "popular":
        products = products.order_by("-purchases_count", "name")
    elif sort == "reviews":
        products = products.order_by("-reviews_total", "name")
    elif sort == "new":
        products = products.order_by("-created_at", "name")
    else:
        sort = "name"
        products = products.order_by("name")

    context = {
        "categories": categories,
        "products": products,
        "current_category": current_category,
        "query": query,
        "sort": sort,
        "in_stock": in_stock,
    }
    return render(request, "shopapp/product_list.html", context)


def product_detail(request, slug: str):
    """Страница одного товара + отзывы."""
    qs = Product.objects

    product = None

    if slug.isdigit():
        try:
            product = qs.get(pk=int(slug))
        except Product.DoesNotExist:
            product = None

    if product is None:
        product = get_object_or_404(qs, slug=slug)

    # активные отзывы (последние 10)
    reviews = (
        product.reviews
        .filter(is_active=True)
        .select_related("user")
        .order_by("-created_at")[:10]
    )

    if request.method == "POST":
        # форма отзыва отправляется только авторизованным
        if not request.user.is_authenticated:
            messages.error(request, "Нужно войти, чтобы оставить отзыв.")
            return redirect(f"{request.build_absolute_uri('/login/')}?next={request.path}")

        form = ReviewForm(request.POST)
        if form.is_valid():
            review: Review = form.save(commit=False)
            review.product = product
            review.user = request.user
            if not review.author_name:
                review.author_name = (
                    request.user.get_full_name()
                    or request.user.username
                    or "Покупатель"
                )
            review.save()
            messages.success(request, "Спасибо! Ваш отзыв отправлен.")
            return redirect(product.get_absolute_url() + "#reviews")
    else:
        form = ReviewForm()

    context = {
        "product": product,
        "reviews": reviews,
        "review_form": form,
    }
    return render(request, "shopapp/product_detail.html", context)

# -------------------------
# Работа с корзиной (session)
# -------------------------

def _get_cart(request) -> dict:
    """
    В сессии корзина хранится как словарь:
    {
        "1": 2,   # продукт 1, количество 2
        "5": 3,
        ...
    }
    """
    return request.session.setdefault("cart", {})


def cart_detail(request):
    """Страница корзины."""
    cart = _get_cart(request)

    cart_items = []
    cart_total = Decimal("0.00")

    products = Product.objects.filter(pk__in=cart.keys())
    products_map = {str(p.pk): p for p in products}

    for product_id, quantity in cart.items():
        product = products_map.get(str(product_id))
        if not product:
            continue

        quantity = int(quantity)
        line_total = product.price * quantity
        cart_total += line_total

        cart_items.append(
            {
                "product": product,
                "quantity": quantity,
                "line_total": line_total,
            }
        )

    context = {
        "cart_items": cart_items,
        "cart_total": cart_total,
    }
    return render(request, "shopapp/cart_detail.html", context)


@require_POST
def cart_add(request, product_id: int):
    """Добавление товара в корзину (POST)."""
    cart = _get_cart(request)
    quantity = int(request.POST.get("quantity", 1) or 1)

    key = str(product_id)
    cart[key] = cart.get(key, 0) + quantity

    request.session.modified = True
    request.session["cart"] = cart
    return redirect("shopapp:cart_detail")


@require_POST
def cart_update(request, product_id: int):
    """Обновление количества товара в корзине."""
    cart = _get_cart(request)
    key = str(product_id)
    quantity = int(request.POST.get("quantity", 1) or 1)

    if quantity <= 0:
        cart.pop(key, None)
    else:
        cart[key] = quantity

    request.session.modified = True
    request.session["cart"] = cart
    return redirect("shopapp:cart_detail")


def cart_remove(request, product_id: int):
    """Удаление товара из корзины."""
    cart = _get_cart(request)
    key = str(product_id)
    if key in cart:
        del cart[key]
        request.session.modified = True
        request.session["cart"] = cart
    return redirect("shopapp:cart_detail")


def fake_payment_service(number: str) -> tuple[bool, str]:
    """
    Фиктивный платёжный сервис.

    По ТЗ:
    - если номер чётный и не заканчивается на 0 — оплата подтверждается;
    - если нечётный или заканчивается на 0 — ошибка.
    """
    n = int(number)
    if n % 2 == 0 and not number.endswith("0"):
        return True, ""
    return False, "Платёж отклонён платёжной системой."


def process_payment_task(task: PaymentTask) -> None:
    """
    Обработка одной задачи из очереди:
    вызываем fake_payment_service и обновляем заказ.
    Сейчас вызывается синхронно из view, но формально
    у нас есть очередь в БД.
    """
    success, error_text = fake_payment_service(task.number)

    task.success = success
    task.error_text = error_text
    task.processed_at = timezone.now()
    task.save(update_fields=["success", "error_text", "processed_at"])

    order = task.order
    if success:
        order.payment_status = Order.PAYMENT_STATUS_PAID
        order.status = Order.STATUS_PAID
        order.payment_error = ""
    else:
        order.payment_status = Order.PAYMENT_STATUS_ERROR
        order.payment_error = error_text

    order.save(update_fields=["payment_status", "status", "payment_error"])


# -------------------------
# Заказы
# -------------------------

@login_required(login_url="shopapp:login")
def order_create(request):
    """
    Оформление заказа из текущей корзины.
    """
    cart = _get_cart(request)
    if not cart:
        return redirect("shopapp:cart_detail")

    # товары из корзины
    products = Product.objects.filter(pk__in=cart.keys())
    products_map = {str(p.pk): p for p in products}

    cart_items = []
    items_total = Decimal("0.00")

    for product_id, quantity in cart.items():
        product = products_map.get(str(product_id))
        if not product:
            continue

        quantity = int(quantity)
        line_total = product.price * quantity
        items_total += line_total

        cart_items.append(
            {
                "product": product,
                "quantity": quantity,
                "line_total": line_total,
            }
        )

    # --- Настройки доставки (одна запись в БД) ---
    ds = DeliverySettings.objects.first()
    if not ds:
        # безопасные дефолты на случай, если админ ещё не заполнил таблицу
        ds = DeliverySettings(
            free_shipping_threshold=Decimal("2000.00"),
            standard_shipping_price=Decimal("200.00"),
            express_extra_price=Decimal("500.00"),
        )

    def calc_delivery(sum_items: Decimal, delivery_type: str):
        """Возвращает:
        (итоговая_доставка, стоимость_обычной_доставки, наценка_экспресс)"""
        standard_part = Decimal("0.00")
        express_extra = Decimal("0.00")

        if delivery_type == Order.DELIVERY_STANDARD:
            if sum_items < ds.free_shipping_threshold:
                standard_part = ds.standard_shipping_price
        elif delivery_type == Order.DELIVERY_EXPRESS:
            if sum_items < ds.free_shipping_threshold:
                standard_part = ds.standard_shipping_price
            express_extra = ds.express_extra_price

        return standard_part + express_extra, standard_part, express_extra

    # по умолчанию тип доставки
    selected_delivery_type = Order.DELIVERY_STANDARD

    if request.method == "POST":
        form = OrderCreateForm(request.POST)
        # для превью сумм в случае невалидной формы
        selected_delivery_type = (
            request.POST.get("delivery_type") or Order.DELIVERY_STANDARD
        )

        if form.is_valid():
            order: Order = form.save(commit=False)
            order.user = request.user

            # временно 0 — пересчитаем после позиций и доставки
            order.total_price = Decimal("0.00")
            order.save()

            items_total_for_order = Decimal("0.00")

            # позиции заказа + уменьшение остатков
            for product_id, quantity in cart.items():
                product = products_map.get(str(product_id))
                if not product:
                    continue

                quantity = int(quantity)

                if product.stock is not None:
                    if product.stock <= 0:
                        continue
                    if quantity > product.stock:
                        quantity = product.stock

                if quantity <= 0:
                    continue

                line_total = product.price * quantity
                items_total_for_order += line_total

                OrderItem.objects.create(
                    order=order,
                    product=product,
                    price=product.price,
                    quantity=quantity,
                )

                if product.stock is not None:
                    product.stock -= quantity
                    product.save(update_fields=["stock"])

            # доставка
            delivery_price, standard_part, express_extra = calc_delivery(
                items_total_for_order,
                order.delivery_type,
            )

            order.delivery_price = delivery_price
            order.total_price = items_total_for_order + delivery_price
            order.payment_status = Order.PAYMENT_STATUS_PENDING
            order.save(
                update_fields=["delivery_price", "total_price", "payment_status"]
            )

            # очищаем корзину
            request.session["cart"] = {}
            request.session.modified = True

            # переходим на оплату
            return redirect("shopapp:order_payment", order_id=order.pk)
    else:
        # подставляем данные из User и UserProfile
        initial = {}
        user = request.user
        full_name = (user.get_full_name() or "").strip()
        if full_name:
            initial["full_name"] = full_name
        if user.email:
            initial["email"] = user.email

        profile = getattr(user, "profile", None)
        if profile:
            if profile.phone:
                initial["phone"] = profile.phone
            if profile.default_address:
                initial["address"] = profile.default_address

        initial.setdefault("delivery_type", Order.DELIVERY_STANDARD)
        form = OrderCreateForm(initial=initial)
        selected_delivery_type = initial["delivery_type"]

    # --- превью доставки и итоговой суммы для шаблона ---
    delivery_price_preview, standard_part_preview, express_extra_preview = calc_delivery(
        items_total, selected_delivery_type
    )
    order_total_estimate = items_total + delivery_price_preview

    return render(
        request,
        "shopapp/order_create.html",
        {
            "form": form,
            "cart_items": cart_items,
            "cart_total": items_total,
            "delivery_settings": ds,
            "selected_delivery_type": selected_delivery_type,
            "delivery_price_estimate": delivery_price_preview,
            "delivery_standard_part": standard_part_preview,
            "delivery_express_extra": express_extra_preview,
            "order_total_estimate": order_total_estimate,
        },
    )


@login_required(login_url="shopapp:login")
def order_list(request):
    """
    Список заказов.
    Обычный пользователь видит только свои,
    staff / superuser — все.
    """
    if request.user.is_staff:
        orders = Order.objects.filter(is_deleted=False).order_by("-created_at")
    else:
        orders = Order.objects.filter(
            user=request.user,
            is_deleted=False,
        ).order_by("-created_at")

    return render(request, "shopapp/order_list.html", {"orders": orders})


@login_required(login_url="shopapp:login")
def order_detail(request, order_id):
    """
    Детальная страница одного заказа.
    Доступна только владельцу или staff.
    """
    order = get_object_or_404(Order, pk=order_id, is_deleted=False)

    if not request.user.is_staff and order.user != request.user:
        return redirect("shopapp:order_list")

    items = order.items.select_related("product")

    # сумма только товаров (без доставки)
    items_total = sum((item.total_price for item in items), Decimal("0.00"))

    # текущие настройки доставки
    ds = DeliverySettings.objects.first()
    if not ds:
        ds = DeliverySettings(
            free_shipping_threshold=Decimal("2000.00"),
            standard_shipping_price=Decimal("200.00"),
            express_extra_price=Decimal("500.00"),
        )

    # разложим доставку на компоненты
    shipping_base = Decimal("0.00")          # обычная доставка
    shipping_express_extra = Decimal("0.00") # наценка за экспресс

    if order.delivery_type in (Order.DELIVERY_STANDARD, Order.DELIVERY_EXPRESS):
        if items_total < ds.free_shipping_threshold:
            shipping_base = ds.standard_shipping_price

    if order.delivery_type == Order.DELIVERY_EXPRESS:
        shipping_express_extra = ds.express_extra_price

    context = {
        "order": order,
        "items": items,
        "items_total": items_total,
        "shipping_base": shipping_base,
        "shipping_express_extra": shipping_express_extra,
    }
    return render(request, "shopapp/order_detail.html", context)


@login_required(login_url="shopapp:login")
def order_payment(request, order_id):
    """
    Страница фиктивной оплаты заказа.
    """
    order = get_object_or_404(Order, pk=order_id)

    # защита: только владелец или staff
    if not request.user.is_staff and order.user != request.user:
        return redirect("shopapp:order_list")

    # если уже оплачен — назад в список заказов
    if order.payment_status == Order.PAYMENT_STATUS_PAID:
        messages.info(request, "Этот заказ уже оплачен.")
        return redirect("shopapp:order_list")

    if request.method == "POST":
        form = PaymentForm(request.POST)
        if form.is_valid():
            number = form.cleaned_data["number"]
            success, error_text = fake_payment_service(number)

            if success:
                order.payment_status = Order.PAYMENT_STATUS_PAID
                order.status = Order.STATUS_PAID
                order.payment_error = ""
                order.save(update_fields=["payment_status", "status", "payment_error"])
                messages.success(
                    request,
                    "Ждём подтверждения оплаты от платёжной системы (оплата принята).",
                )
            else:
                order.payment_status = Order.PAYMENT_STATUS_ERROR
                order.payment_error = error_text
                order.save(update_fields=["payment_status", "payment_error"])
                messages.error(request, f"Оплата не прошла: {error_text}")

            return redirect("shopapp:order_list")
    else:
        # GET-запрос: просто показываем форму
        form = PaymentForm()

    # ОБЯЗАТЕЛЬНО снаружи if/else, а не внутри!
    return render(
        request,
        "shopapp/order_payment.html",
        {
            "order": order,
            "form": form,
        },
    )


@login_required(login_url="shopapp:login")
def cabinet(request):
    """
    Сводная страница личного кабинета:
    - аватар + ФИО + ссылка на редактирование профиля
    - последний заказ + ссылка на историю заказов
    """
    user = request.user
    profile_obj, _ = UserProfile.objects.get_or_create(user=user)

    last_order = (
        Order.objects
        .filter(user=user)
        .order_by("-created_at")
        .first()
    )

    return render(
        request,
        "shopapp/cabinet.html",
        {
            "profile": profile_obj,
            "last_order": last_order,
        },
    )


# -------------------------
# Профиль пользователя
# -------------------------

@login_required(login_url="shopapp:login")
def profile(request):
    """
    Страница профиля:
    - редактирование username/имени/фамилии/email;
    - данные для доставки и оплаты;
    - отдельная форма смены пароля.
    """
    user = request.user
    profile_obj, _ = UserProfile.objects.get_or_create(user=user)

    if request.method == "POST":
        action = request.POST.get("action")

        # Сохранение профиля (ФИО, e-mail, телефон, адрес и т.п.)
        if action == "save_profile":
            user_form = ProfileForm(request.POST, instance=user)
            profile_form = UserProfileForm(
                request.POST,
                request.FILES,
                instance=profile_obj,
            )
            password_form = ChangePasswordForm()  # пустая форма для блока "Смена пароля"

            if user_form.is_valid() and profile_form.is_valid():
                user_form.save()
                profile_form.save()
                messages.success(request, "Профиль успешно обновлён.")
                return redirect("shopapp:profile")

        # Смена пароля — отдельная форма и отдельная кнопка
        elif action == "change_password":
            password_form = ChangePasswordForm(request.POST)
            user_form = ProfileForm(instance=user)
            profile_form = UserProfileForm(instance=profile_obj)

            if password_form.is_valid():
                new_password = password_form.cleaned_data["password1"]
                user.set_password(new_password)
                user.save()

                # чтобы не разлогинить пользователя после смены пароля
                from django.contrib.auth import update_session_auth_hash
                update_session_auth_hash(request, user)

                messages.success(request, "Пароль успешно изменён.")
                return redirect("shopapp:profile")
        else:
            # неизвестное действие — просто показать формы
            user_form = ProfileForm(instance=user)
            profile_form = UserProfileForm(instance=profile_obj)
            password_form = ChangePasswordForm()
    else:
        user_form = ProfileForm(instance=user)
        profile_form = UserProfileForm(instance=profile_obj)
        password_form = ChangePasswordForm()

    return render(
        request,
        "shopapp/profile.html",
        {
            "user_form": user_form,
            "profile_form": profile_form,
            "password_form": password_form,
        },
    )


# -------------------------
# Регистрация по телефону
# -------------------------

def register(request):
    if request.method == "POST":
        form = PhoneRegistrationForm(request.POST)
        if form.is_valid():
            user = form.save()

            # телефон дублируем в профиль
            profile = getattr(user, "profile", None)
            if profile:
                profile.phone = form.cleaned_data["phone"]
                profile.save()

            login(request, user)
            return redirect("shopapp:index")
    else:
        form = PhoneRegistrationForm()

    return render(request, "shopapp/register.html", {"form": form})
