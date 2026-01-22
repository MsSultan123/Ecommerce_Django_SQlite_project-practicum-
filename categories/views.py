from django.shortcuts import render
from django.views.generic import ListView

from .models import Category


class CategoriesListView(ListView):
    queryset = Category.objects.filter(
        status=Category.StatusChoices.ACTIVE
    ).prefetch_related("subcategories")
    template_name = 'categories.html'
    context_object_name = 'categories'
