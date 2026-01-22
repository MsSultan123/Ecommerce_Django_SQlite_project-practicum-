from decimal import Decimal, ROUND_HALF_UP
from time import strftime

from django.db import models
from django.utils import timezone
from django.utils.translation import gettext_lazy as _
from django_extensions.db.models import TimeStampedModel

from categories.models import Category, SubCategory
from utils.common_utils import generate_file_name


def product_image_directory_path(instance, filename):
    return "products/{0}/{1}".format(
        strftime("%Y/%m/%d"), generate_file_name() + "." + filename.split(".")[-1]
    )


class Product(TimeStampedModel):
    class StockUnitChoices(models.IntegerChoices):
        KG = 1, "kg"
        GM = 2, "gm"
        LTR = 3, "ltr"
        ML = 4, "ml"
        UNIT = 5, "unit"

    name = models.CharField(max_length=255, verbose_name=_("Product name"))
    description = models.TextField(help_text=_("Main product description"))
    additional_details = models.TextField(
        blank=True, help_text=_("Additional details about the product")
    )

    # Price fields using DecimalField
    original_price = models.DecimalField(max_digits=10, decimal_places=2)
    selling_price = models.DecimalField(max_digits=10, decimal_places=2)

    subcategory = models.ForeignKey(
        SubCategory,
        related_name="products",
        on_delete=models.CASCADE,
    )
    is_active = models.BooleanField(
        default=True, help_text=_("Whether the product is available for sale")
    )
    brand = models.CharField(max_length=200, null=True, blank=True)

    # Inventory fields
    stock = models.IntegerField(
        help_text=_("Available quantity in stock"), verbose_name=_("Stock")
    )
    stock_unit = models.IntegerField(
        choices=StockUnitChoices.choices,
        help_text=_("Unit of measurement for the stock"),
    )
    minimum_stock = models.IntegerField(
        default=0, help_text=_("Minimum stock level before reorder")
    )

    top_featured = models.BooleanField(
        default=False, help_text=_("Whether the product is featured")
    )
    # SKU and Barcodes
    sku = models.CharField(
        max_length=50, unique=True, help_text=_("Stock Keeping Unit")
    )
    barcode = models.CharField(
        max_length=50,
        blank=True,
        null=True,
        help_text=_("Product barcode (ISBN, UPC, etc.)"),
    )
    # SEO and URLs
    slug = models.SlugField(
        unique=True, help_text=_("URL-friendly version of the product name")
    )
    # Meta Information
    meta_keywords = models.CharField(
        max_length=255,
        blank=True,
        null=True,
        verbose_name=_("Meta Keywords"),
        help_text=_("Comma-separated keywords for SEO"),
    )
    meta_description = models.CharField(
        max_length=255,
        blank=True,
        null=True,
        verbose_name=_("Meta Description"),
        help_text=_("Short description for SEO"),
    )

    # Shipping fields
    weight = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        null=True,
        blank=True,
        help_text=_("Product weight for shipping calculations"),
    )
    is_free_shipping = models.BooleanField(
        default=False, help_text=_("Whether the product ships free")
    )
    has_variants = models.BooleanField(
        default=False, help_text=_("Whether this product has different variants")
    )

    class Meta:
        ordering = ["-created"]
        verbose_name = _("Product")
        verbose_name_plural = _("Products")
        indexes = [
            models.Index(fields=["name"]),
            models.Index(fields=["sku"]),
            models.Index(fields=["slug"]),
            models.Index(fields=["subcategory"], name="products_subcategory_idx"),
        ]

    def __str__(self):
        return self.name

    @property
    def discount_percentage(self):
        """Calculate discount percentage based on original vs final price."""
        original = Decimal(self.original_price or 0)
        if original > 0:
            discount = ((original - self.final_price) / original) * 100
            return round(discount, 2) if discount > 0 else 0
        return 0

    @property
    def final_price(self):
        """
        Current selling price after applying the best available offer.
        Falls back to the product's selling price when no offer matches.
        """
        return self.get_discounted_price()

    @property
    def active_offer(self):
        """Return the most beneficial active offer if available."""
        _, best_offer = self._get_best_offer(self.selling_price)
        return best_offer

    def get_discounted_price(self, base_price=None):
        """
        Calculate the lowest price after applying active offers.

        Args:
            base_price (Decimal|float|int|None): Optional base price. Defaults to product's selling_price.
        """
        price = Decimal(base_price if base_price is not None else self.selling_price or 0)
        best_price, _ = self._get_best_offer(price)
        return best_price

    def _get_best_offer(self, price):
        """
        Determine the best (lowest) price and corresponding offer for the given base price.
        """
        active_offers = self._get_active_offers()
        best_price = Decimal(price)
        best_offer = None

        for offer in active_offers:
            discounted_price = self._apply_offer_to_price(price, offer)
            if discounted_price < best_price:
                best_price = discounted_price
                best_offer = offer

        return best_price, best_offer

    def _apply_offer_to_price(self, price, offer):
        """
        Apply a specific offer to a given price.
        Percentage/fixed offers reduce the price; buy_get does not alter unit price here.
        """
        price = Decimal(price)
        discount_value = Decimal(offer.discount_value or 0)

        if offer.offer_type == "percentage":
            discount_amount = (price * discount_value) / Decimal("100")
        elif offer.offer_type == "fixed":
            discount_amount = discount_value
        else:
            discount_amount = Decimal("0")

        final_price = price - discount_amount
        return (final_price if final_price > 0 else Decimal("0.00")).quantize(
            Decimal("0.01"), rounding=ROUND_HALF_UP
        )

    def _get_active_offers(self):
        """Return offers that are currently active for this product."""
        now = timezone.now()

        # Local import to avoid circular dependency
        from offers.models import Offer

        active_candidates = Offer.objects.filter(
            models.Q(products=self) | models.Q(products__isnull=True),
            is_active=True,
            start_date__lte=now,
            end_date__gte=now,
        ).distinct()

        # Guard against any timezone mixups by validating in Python
        return [
            offer
            for offer in active_candidates
            if offer.is_active and offer.start_date <= now <= offer.end_date
        ]

    @property
    def primary_image(self):
        """Returns the primary image or the first image if no primary is set"""
        return self.images.filter(is_primary=True).first() or self.images.first()

    @property
    def category(self):
        """Return the parent category via the assigned subcategory."""
        return self.subcategory.category if self.subcategory_id else None

    @property
    def needs_restock(self):
        """Check if product needs restocking"""
        return self.stock <= self.minimum_stock

    @property
    def total_stock(self):
        """Get total stock across all variants"""
        if self.has_variants:
            return sum(variant.stock for variant in self.variants.all())
        return self.stock


class ProductImage(TimeStampedModel):
    product = models.ForeignKey(
        Product, on_delete=models.CASCADE, related_name="images"
    )
    image = models.ImageField(
        upload_to=product_image_directory_path, verbose_name=_("Product Image")
    )
    is_primary = models.BooleanField(default=False)

    class Meta:
        verbose_name = _("Product Image")
        verbose_name_plural = _("Product Images")

    def __str__(self):
        return f"Image for {self.product.name}"


class ProductVariant(TimeStampedModel):
    class SizeChoices(models.TextChoices):
        EXTRA_SMALL = "XS", _("Extra Small")
        SMALL = "S", _("Small")
        MEDIUM = "M", _("Medium")
        LARGE = "L", _("Large")
        EXTRA_LARGE = "XL", _("Extra Large")
        DOUBLE_EXTRA_LARGE = "XXL", _("Double Extra Large")
        TRIPLE_EXTRA_LARGE = "XXXL", _("Triple Extra Large")

    product = models.ForeignKey(
        Product, on_delete=models.CASCADE, related_name="variants"
    )
    size = models.CharField(
        max_length=10, choices=SizeChoices.choices, blank=True, null=True
    )
    color = models.CharField(max_length=50, blank=True, null=True)

    # Each variant has its own stock and price
    stock = models.IntegerField(help_text=_("Available quantity in stock"))
    stock_unit = models.IntegerField(
        choices=Product.StockUnitChoices.choices,
        help_text=_("Unit of measurement for stock"),
    )
    selling_price = models.DecimalField(max_digits=10, decimal_places=2)

    # Variant specific SKU
    sku = models.CharField(
        max_length=50, unique=True, help_text=_("Stock Keeping Unit")
    )

    class Meta:
        verbose_name = _("Product Variant")
        verbose_name_plural = _("Product Variants")

    def __str__(self):
        variant_details = []
        if self.size:
            variant_details.append(f"Size: {self.size}")
        if self.color:
            variant_details.append(f"Color: {self.color}")
        return f"{self.product.name} ({', '.join(variant_details)})"

    @property
    def final_price(self):
        """Variant price after applying any active offers on the parent product."""
        return self.product.get_discounted_price(self.selling_price)
