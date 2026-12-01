"""Template context processors for shared footer metadata and optional social URLs."""

from django.conf import settings


def site_footer_context(request):
    social_links = [
        {"key": k, "label": k.title(), "url": v}
        for k, v in getattr(settings, "SOCIAL_LINKS", {}).items()
        if (v or "").strip()
    ]
    return {
        "FOOTER_CONTACT_EMAIL": getattr(settings, "FOOTER_CONTACT_EMAIL", "krishiseva012@gmail.com"),
        "FOOTER_CONTACT_PHONE": getattr(settings, "FOOTER_CONTACT_PHONE", "1800123465"),
        "FOOTER_SOCIAL_LINKS": social_links,
    }
