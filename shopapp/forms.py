from django import forms
from django.contrib.auth.forms import UserCreationForm
from django.contrib.auth import get_user_model

from .models import Order, UserProfile, Review

User = get_user_model()


class PhoneRegistrationForm(UserCreationForm):
    """
    Регистрация только по телефону.
    username = phone, email / имя / фамилия пустые.
    """

    phone = forms.CharField(label="Телефон", max_length=20)

    class Meta(UserCreationForm.Meta):
        model = User
        fields = ("phone", "password1", "password2")

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # убираем стандартное поле username из формы
        if "username" in self.fields:
            self.fields.pop("username")

    def clean_phone(self):
        phone = self.cleaned_data["phone"].strip()
        if User.objects.filter(username=phone).exists():
            raise forms.ValidationError(
                "Пользователь с таким телефоном уже зарегистрирован."
            )
        return phone

    def save(self, commit=True):
        """
        username = phone, остальные поля — пустые.
        """
        user = super().save(commit=False)
        phone = self.cleaned_data["phone"]

        user.username = phone
        user.email = ""
        user.first_name = ""
        user.last_name = ""

        if commit:
            user.save()
        return user


class OrderCreateForm(forms.ModelForm):
    class Meta:
        model = Order
        fields = ["full_name",
                  "email",
                  "phone",
                  "address",
                  "delivery_type",
                  "payment_method",
                  "comment",
                  ]
        widgets = {
            "full_name": forms.TextInput(attrs={"class": "form-control"}),
            "email": forms.EmailInput(attrs={"class": "form-control"}),
            "phone": forms.TextInput(attrs={"class": "form-control"}),
            "address": forms.TextInput(attrs={"class": "form-control"}),
        }
        labels = {
            "full_name": "ФИО",
            "email": "E-mail",
            "phone": "Телефон",
            "address": "Адрес доставки",
        }


class PaymentForm(forms.Form):
    number = forms.CharField(
        label="Номер карты / счёта (до 8 цифр)",
        max_length=8,
    )

    def clean_number(self):
        raw = self.cleaned_data["number"]
        # убираем пробелы и любые нецифры
        data = "".join(ch for ch in raw if ch.isdigit())

        if not data:
            raise forms.ValidationError("Введите номер карты.")
        if not data.isdigit():
            raise forms.ValidationError("Номер должен содержать только цифры.")
        if len(data) > 8:
            raise forms.ValidationError("Номер должен быть не длиннее 8 цифр.")
        # общая валидация по логике «банка»
        if int(data) % 2 != 0:
            raise forms.ValidationError("Номер должен быть чётным.")
        if data.endswith("0"):
            raise forms.ValidationError("Номер не должен заканчиваться на 0.")

        # вернём уже «очищенный» номер без пробелов
        return data


class ProfileForm(forms.ModelForm):
    """
    Основные данные аккаунта (User):
    - обязательные email + ФИО
    """

    email = forms.EmailField(
        label="E-mail",
        required=True,
    )
    first_name = forms.CharField(
        label="Имя",
        required=True,
        max_length=150,
    )
    last_name = forms.CharField(
        label="Фамилия",
        required=True,
        max_length=150,
    )

    class Meta:
        model = User
        fields = ["username", "email", "first_name", "last_name"]
        labels = {
            "username": "Логин (телефон)",
            "email": "E-mail",
            "first_name": "Имя",
            "last_name": "Фамилия",
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["first_name"].required = True
        self.fields["last_name"].required = True

    def clean_username(self):
        """
        Логин = телефон. Должен быть уникален на сайте,
        но при этом разрешаем оставлять свой же номер.
        """
        username = (self.cleaned_data.get("username") or "").strip()
        if not username:
            raise forms.ValidationError("Телефон обязателен.")

        qs = User.objects.filter(username=username)
        if self.instance.pk:
            qs = qs.exclude(pk=self.instance.pk)

        if qs.exists():
            raise forms.ValidationError(
                "Пользователь с таким телефоном уже зарегистрирован."
            )
        return username

    def clean_email(self):
        """
        E-mail по ТЗ тоже должен быть уникален на сайте.
        Разрешаем оставлять свой же.
        """
        email = (self.cleaned_data.get("email") or "").strip()
        if not email:
            raise forms.ValidationError("E-mail обязателен.")

        qs = User.objects.filter(email__iexact=email)
        if self.instance.pk:
            qs = qs.exclude(pk=self.instance.pk)

        if qs.exists():
            raise forms.ValidationError(
                "Пользователь с таким e-mail уже зарегистрирован."
            )
        return email


class ChangePasswordForm(forms.Form):
    """
    Отдельная форма смены пароля.
    Используется только на странице профиля.
    """

    password1 = forms.CharField(
        label="Новый пароль",
        widget=forms.PasswordInput,
        required=True,
    )
    password2 = forms.CharField(
        label="Повторите пароль",
        widget=forms.PasswordInput,
        required=True,
    )

    def clean(self):
        cleaned = super().clean()
        p1 = cleaned.get("password1")
        p2 = cleaned.get("password2")

        if not p1 or not p2:
            raise forms.ValidationError("Для смены пароля заполните оба поля.")
        if p1 != p2:
            raise forms.ValidationError("Пароли не совпадают.")
        if len(p1) < 6:
            raise forms.ValidationError("Пароль должен быть не короче 6 символов.")

        return cleaned


class UserProfileForm(forms.ModelForm):
    """Дополнительные данные для доставки и оплаты."""

    class Meta:
        model = UserProfile
        fields = [
            "avatar",
            "phone",
            "default_address",
            "city",
            "postal_code",
            "delivery_notes",
            "card_holder",
            "card_brand",
            "card_last4",
        ]
        labels = {
            "avatar": "Аватар",
            "phone": "Телефон",
            "default_address": "Основной адрес доставки",
            "city": "Город",
            "postal_code": "Почтовый индекс",
            "delivery_notes": "Комментарий для курьера",
            "card_holder": "Держатель карты",
            "card_brand": "Банк / тип карты",
            "card_last4": "Последние 4 цифры карты",
        }
        help_texts = {
            "card_last4": "Полный номер и CVV не хранятся в системе.",
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # Телефон можно сделать обязательным (как сейчас)
        self.fields["phone"].required = True

    def clean_avatar(self):
        avatar = self.cleaned_data.get("avatar")
        if avatar and avatar.size > 2 * 1024 * 1024:
            raise forms.ValidationError("Размер аватарки не должен превышать 2 МБ.")
        return avatar


class ReviewForm(forms.ModelForm):
    class Meta:
        model = Review
        fields = ["rating", "text"]
        labels = {
            "rating": "Оценка",
            "text": "Ваш отзыв",
        }
        widgets = {
            "rating": forms.RadioSelect(choices=[(i, f"{i}") for i in range(1, 6)]),
            "text": forms.Textarea(attrs={"rows": 4}),
        }
