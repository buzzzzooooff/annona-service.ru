
from django.http import JsonResponse


class FirstLoginPasswordMiddleware:
    ALLOWED_PATHS = {
        '/api/auth/csrf/',
        '/api/auth/login/',
        '/api/auth/employee/login/',
        '/api/auth/employee/password-reset/',
        '/api/auth/employee/password-reset/preview/',
        '/api/auth/employee/password-reset/confirm/',
        '/api/auth/logout/',
        '/api/auth/me/',
        '/api/auth/change-password/',
    }

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if (
            request.path.startswith('/api/')
            and request.user.is_authenticated
            and getattr(request.user, 'is_first_login', False)
            and request.path not in self.ALLOWED_PATHS
        ):
            return JsonResponse(
                {
                    'detail': (
                        'Для продолжения работы необходимо '
                        'сменить временный пароль.'
                    )
                },
                status=403,
            )

        return self.get_response(request)
