class StripeMixin:
    """Stripe integration removed. This placeholder prevents import errors."""

    def setup_stripe(self):
        raise NotImplementedError("Stripe payments are disabled.")

    def get_stripe_context(self):
        return {}
