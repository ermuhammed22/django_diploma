from django.urls import path
from django.contrib.auth import views as auth_views

from . import views

app_name = "shopapp"

urlpatterns = [
    path("", views.index, name="index"),

    # Каталог / товары
    path("products/", views.product_list, name="product_list"),
    path(
        "products/category/<int:category_id>/",
        views.product_list_by_category,
        name="product_list_by_category",
    ),
    path("product/<slug:slug>/", views.product_detail, name="product_detail"),

    # Корзина
    path("cart/", views.cart_detail, name="cart_detail"),
    path("cart/add/<int:product_id>/", views.cart_add, name="cart_add"),
    path("cart/update/<int:product_id>/", views.cart_update, name="cart_update"),
    path("cart/remove/<int:product_id>/", views.cart_remove, name="cart_remove"),

    # Заказы
    path("order/create/", views.order_create, name="order_create"),
    path("orders/", views.order_list, name="order_list"),
    path("orders/<int:order_id>/", views.order_detail, name="order_detail"),

    path("orders/<int:order_id>/pay/", views.order_payment, name="order_payment"),

    # --- АВТОРИЗАЦИЯ ---
    path(
        "login/",
        auth_views.LoginView.as_view(
            template_name="shopapp/login.html",
            redirect_authenticated_user=True,
        ),
        name="login",
    ),

    path(
        "logout/",
        auth_views.LogoutView.as_view(
            next_page="shopapp:login",
        ),
        name="logout",
    ),

    path("cabinet/", views.cabinet, name="cabinet"),
    path("profile/", views.profile, name="profile"),
    path("register/", views.register, name="register"),
]
