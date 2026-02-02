from .models import Category


def categories_menu(request):
    """
    Отдаём список активных категорий для меню в шапке.
    Доступно во всех шаблонах как переменная header_categories.
    """
    categories = Category.objects.filter(is_deleted=False).order_by("name")
    return {
        "header_categories": categories,
    }
