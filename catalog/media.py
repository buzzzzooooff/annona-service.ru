from django.http import FileResponse, Http404
from django.shortcuts import get_object_or_404
from django.views.decorators.http import require_safe

from .models import Product


@require_safe
def product_photo(request, file_path):
    if not request.user.is_authenticated:
        raise Http404
    product = get_object_or_404(Product.objects.filter(photo=f'products/{file_path}')[:1])
    try:
        response = FileResponse(product.photo.open('rb'))
    except OSError as error:
        raise Http404('Фотография блюда не найдена.') from error
    response['X-Content-Type-Options'] = 'nosniff'
    return response
