from .temporary_passwords import encrypt_temporary_password

from django.contrib.auth import login, logout, update_session_auth_hash
from django.http import Http404
from django.shortcuts import render
from django.views.decorators.cache import never_cache
from django.utils.decorators import method_decorator
from django.views.decorators.csrf import ensure_csrf_cookie

from rest_framework import status
from rest_framework.exceptions import PermissionDenied
from rest_framework.generics import get_object_or_404
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import User
from .passwords import PRIVACY_CONSENT_VERSION, privacy_consent_context, set_permanent_password
from .serializers import (
    LoginSerializer,
    ChangePasswordSerializer,
    CurrentUserSerializer,
    AdminPasswordResetSerializer,
)


@never_cache
def privacy_consent_document(request):
    user = request.user
    if request.GET.get('preview') == '1':
        context = {'full_name': '[ФИО сотрудника]', 'organization_name': '[организация]', 'username': '[логин]'}
    elif user.is_authenticated and user.role == User.Role.EMPLOYEE:
        context = privacy_consent_context(user)
    else:
        raise Http404

    return render(
        request, f'accounts/privacy_consent_{PRIVACY_CONSENT_VERSION}.html', context,
    )


@method_decorator(ensure_csrf_cookie, name='dispatch')
class CsrfCookieView(APIView):
    permission_classes = [AllowAny]

    def get(self, request):
        return Response({'detail': 'CSRF cookie установлена.'})


class LoginView(APIView):
    permission_classes = [AllowAny]

    def post(self, request):
        serializer = LoginSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        user = serializer.validated_data['user']
        login(request, user)

        return Response({
            'user': CurrentUserSerializer(user).data,
            'detail': 'Авторизация успешна.',
        })


class LogoutView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        logout(request)
        return Response({'detail': 'Вы вышли из системы.'})


class CurrentUserView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        return Response(CurrentUserSerializer(request.user).data)


class ChangePasswordView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        serializer = ChangePasswordSerializer(
            data=request.data,
            context={'request': request},
        )
        serializer.is_valid(raise_exception=True)

        user = request.user
        set_permanent_password(user, serializer.validated_data['new_password'])
        update_session_auth_hash(request, user)

        return Response({
            'detail': 'Пароль успешно изменён.',
        }, status=status.HTTP_200_OK)


class AdminPasswordResetView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, user_id):
        if request.user.role != 'superadmin':
            raise PermissionDenied(
                'Сбрасывать пароли может только супер администратор.'
            )

        user = get_object_or_404(User, pk=user_id)

        serializer = AdminPasswordResetSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        user.set_password(serializer.validated_data['new_password'])
        user.is_first_login = user.role not in (User.Role.OPERATOR, User.Role.MANAGER)
        user.temporary_password_ciphertext = (
            encrypt_temporary_password(serializer.validated_data['new_password'])
            if user.role == User.Role.EMPLOYEE else ''
        )
        user.save(update_fields=['password', 'is_first_login', 'temporary_password_ciphertext'])

        return Response({
            'detail': (
                'Пароль сброшен. Пользователь должен сменить его при входе.'
                if user.is_first_login else 'Пароль обновлён.'
            )
        })


