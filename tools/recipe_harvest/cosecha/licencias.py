"""Licence and credit per recipe, resolved from the domain of the ORIGINAL page.

A dataset or an API is only the way a recipe reached us ("via"); the text belongs to the
site it came from. So the licence is looked up by the original URL's domain, and the
source's own licence is kept apart as via_license. Unknown sites are never assumed open.
Credit follows Enrique's rule: "Sistema (web de origen)" for recipes uploaded by the system.
"""
from urllib.parse import urlparse

ALL_RIGHTS = "All rights reserved by the original site"
# Licence class, for filtering later (D-052): "open" (reuse allowed with credit),
# "non_commercial", "api_terms" (the API's own terms), "all_rights_reserved", "unknown".
SITES = {
    "directoalpaladar.com": ("Directo al Paladar", "CC BY-NC 3.0 ES", "non_commercial"),
    "recetasgratis.net": ("RecetasGratis", ALL_RIGHTS, "all_rights_reserved"),
    "elperiodico.com": ("El Periódico (recetas)", ALL_RIGHTS, "all_rights_reserved"),
    "elmueble.com": ("El Mueble", ALL_RIGHTS, "all_rights_reserved"),
    "bbcgoodfood.com": ("BBC Good Food", ALL_RIGHTS, "all_rights_reserved"),
    "wikibooks.org": ("Wikilibros", "CC BY-SA 4.0", "open"),
    "themealdb.com": ("TheMealDB", "TheMealDB free API (key \"1\": development and personal projects)",
                      "api_terms"),
}
UNKNOWN = "Not checked: rights belong to the original site"
LISTING_HINTS = ("/recetas/", "/category/", "/categoria/", "/tag/", "/search", "/buscar")


def site_of(url):
    host = (urlparse(url or "").hostname or "").lower()
    return host[4:] if host.startswith("www.") else host


def lookup(url):
    """(domain, site name, licence, known) for an original URL."""
    domain = site_of(url)
    for known, (name, licence, _cls) in SITES.items():
        if domain == known or domain.endswith("." + known):
            return domain, name, licence, True
    return domain, domain or None, UNKNOWN, False


def license_class(url):
    """Licence class of the original page's site; "unknown" when the site is not listed."""
    domain = site_of(url)
    for known, (_name, _licence, cls) in SITES.items():
        if domain == known or domain.endswith("." + known):
            return cls
    return "unknown"


# Enrique, 2026-12-09 (D-055): a site that publishes no licence keeps all its rights, so a
# filter for reserved texts must also catch "unknown". The data keeps "unknown" (it says the
# site was never checked); this helper is the one place that decides what counts as reserved.
RESERVED_CLASSES = ("all_rights_reserved", "unknown")


def is_reserved(cls):
    """True when a recipe of this licence class must be treated as all rights reserved."""
    return cls in RESERVED_CLASSES or cls is None


def looks_like_listing(url):
    path = urlparse(url or "").path.rstrip("/").lower()
    return not path or any(path.endswith(hint.rstrip("/")) for hint in LISTING_HINTS)


def resolve(raw, source):
    """Source block fields that depend on the original page. Returns (fields, flags)."""
    original = raw.get("original_url") or raw.get("url")
    domain, site, licence, known = lookup(original)
    flags = []
    verified = bool(original) and not raw.get("url_shared") and not looks_like_listing(original)
    if not verified:
        flags.append("url_unverified")
    if not known:
        flags.append("license_unchecked")
    fields = {
        "original_url": original, "original_site": site, "license": licence,
        "license_class": license_class(original),
        "license_basis": "original-domain", "via_license": source.get("license"),
        "credit": f"Sistema ({domain or source['name']})", "url_verified": verified,
    }
    return fields, flags
