from hashlib import sha256
import json


def office_menu_items(items, organization_id, office_id):
    return [
        item for item in items
        if item.is_available
        and item.organization_product.organization_id == organization_id
        and item.organization_product.office_id in (None, office_id)
    ]


def current_item_price(item):
    if item.organization_product.office_id:
        return item.organization_product.price
    return item.price


def checkout_revision(menu, items):
    contents = [
        (
            item.pk, item.organization_product.product.name,
            str(current_item_price(item)),
            item.organization_product.is_available,
            item.organization_product.product.is_active,
            item.stock_quantity if menu.office_id else None,
        )
        for item in sorted(items, key=lambda row: row.pk)
    ]
    return sha256(json.dumps([menu.pk, menu.is_published, contents]).encode()).hexdigest()
