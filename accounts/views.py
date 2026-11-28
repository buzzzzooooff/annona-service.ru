
from django.contrib.auth import login, logout, update_session_auth_hash
from django.utils.decorators import method_decorator
from django.views.decorators.csrf import ensure_csrf_cookie

from rest_framework import status
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from .serializers import (
    LoginSerializer,
    ChangePasswordSerializer,
    CurrentUserSerializer,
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
        user.set_password(serializer.validated_data['new_password'])
        user.is_first_login = False
        user.save(update_fields=['password', 'is_first_login'])

        update_session_auth_hash(request, user)

        return Response({
            'detail': 'Пароль успешно изменён.',
        }, status=status.HTTP_200_OK)



from rest_framework.exceptions import PermissionDenied
from rest_framework.generics import get_object_or_404

from .models import User
from .serializers import AdminPasswordResetSerializer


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
        user.is_first_login = True
        user.save(update_fields=['password', 'is_first_login'])

        return Response({
            'detail': 'Пароль сброшен. Пользователь должен сменить его при входе.'
        })


