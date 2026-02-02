from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from .models import Category, Product

User = get_user_model()


class PublicPagesTests(TestCase):
    """
    Базовые проверки публичных страниц:
    - главная
    - каталог
    - страница товара
    """

    @classmethod
    def setUpTestData(cls):
        cls.category = Category.objects.create(
            name="Инструменты",
            slug="instrumenty",
        )
        cls.product = Product.objects.create(
            category=cls.category,
            name="Молоток",
            slug="molotok",
            price=Decimal("1000.00"),
            stock=10,
        )

    def test_index_page_available(self):
        """
        Главная страница должна открываться.
        """
        url = reverse("shopapp:index")
        resp = self.client.get(url)
        self.assertEqual(resp.status_code, 200)
        # на странице есть название магазина
        self.assertContains(resp, "Интернет-магазин")

    def test_catalog_page_shows_product(self):
        """
        Каталог должен отдавать 200 и содержать наш товар.
        """
        url = reverse("shopapp:product_list")
        resp = self.client.get(url)
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, self.product.name)

    def test_product_detail_page(self):
        """
        Детальная страница товара должна открываться и содержать его название.
        """
        url = reverse("shopapp:product_detail", args=[self.product.slug])
        resp = self.client.get(url)
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, self.product.name)


class AuthFlowTests(TestCase):
    """
    Простые проверки авторизации/регистрации и личного кабинета.
    """

    def test_register_creates_user(self):
        """
        POST на /register/ должен создавать пользователя по телефону
        и перенаправлять дальше (обычно в кабинет).
        """
        url = reverse("shopapp:register")
        data = {
            "phone": "+77001112233",
            "password1": "testpass123",
            "password2": "testpass123",
        }
        resp = self.client.post(url, data)
        # успешная регистрация = редирект
        self.assertEqual(resp.status_code, 302)
        self.assertTrue(User.objects.filter(username=data["phone"]).exists())

    def test_cabinet_requires_login(self):
        """
        Страница кабинета для неавторизованного должна редиректить на логин.
        """
        url = reverse("shopapp:cabinet")
        resp = self.client.get(url)
        login_url = reverse("shopapp:login")
        self.assertRedirects(resp, f"{login_url}?next={url}")

    def test_cabinet_for_logged_in_user(self):
        """
        Для авторизованного пользователя кабинет должен открываться.
        """
        user = User.objects.create_user(
            username="+77005556677",
            password="testpass123",
        )
        self.client.login(username=user.username, password="testpass123")
        url = reverse("shopapp:cabinet")
        resp = self.client.get(url)
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, "Личный кабинет")
