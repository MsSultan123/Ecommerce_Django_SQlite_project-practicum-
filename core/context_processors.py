from django.db.models import Prefetch

from categories.models import Category, SubCategory
from core.models import SiteSettings


def common_data(request):
    active_subcategories = SubCategory.objects.filter(
        status=SubCategory.StatusChoices.ACTIVE
    )
    categories = (
        Category.objects.filter(status=Category.StatusChoices.ACTIVE)
        .prefetch_related(
            Prefetch("subcategories", queryset=active_subcategories)
        )
    )
    return {"categories": categories, "settings": SiteSettings.load()}
