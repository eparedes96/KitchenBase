"""Absolute duplicates (D-076, Enrique 2026-12-15): the same recipe from the same site must
never be harvested twice. Relative duplicates (the same dish on another site) are kept.

Two recipes are the same absolute recipe when either holds:
  * url:       same page address. For recetasgratis the recipe number is the identity (the
               site changed its page names, so "receta-de-x-76179" and "receta-de-x-de-la-
               abuela-76179" are one recipe). A listing page that holds many recipes (yanuq,
               elmueble) or a bare home page is never an identity.
  * contenido: same title (ignoring words like "casero"), same ingredient lines and same
               steps, compared without accents, case, punctuation or step numbers.
Anything less than that (same title and almost the same ingredients, say) is only a doubt:
it is listed for Enrique and nothing is removed.

Permanent rule: every recipe that reaches bandeja/ leaves its keys in estado/huellas.json
(modos/<mode>/estado/ for the other modes). Before a new recipe is written, ejecutar.py asks
this index; a match goes to descartes/ with the reason and the original, never to bandeja/.

Commands, from the harvest folder (nothing is deleted; every removed item is written to
duplicados/retirados.jsonl with the item it was a copy of):
    python -m cosecha.duplicados informe       # what would be removed; writes duplicados/informe.json
    python -m cosecha.duplicados limpiar       # remove identical copies from the pending lists
    python -m cosecha.duplicados construir     # rebuild the index from bandeja/ (offline)
"""
import datetime
import difflib
import hashlib
import json
import re
import shutil
import sys
from urllib.parse import urlparse

from . import estado, modos
from .guard import enter_root, safe_open, safe_path
from .normalizar import flat

RECETASGRATIS_HOSTS = {"recetasgratis.net", "recetas.elperiodico.com"}
RECETASGRATIS_NUMBER = re.compile(r"^receta-de-.+-(\d+)$")
# Words that only decorate a title ("filete de res al vino tinto casero").
FILLER = {"receta", "recetas", "de", "del", "la", "el", "los", "las", "al", "a", "con", "y", "en",
          "un", "una", "casero", "casera", "caseros", "caseras", "facil", "rapido", "rapida",
          "sencillo", "sencilla", "tradicional", "original"}
STEP_NUMBER = re.compile(r"^(?:paso\s*)?\d{1,2}\s*[.):-]?\s+")
DOUBT_JACCARD = 0.6   # same title and ingredients this alike, but not identical: a doubt
# Sources whose "url" is the page the recipe was copied from, shared by several recipes
# (TheMealDB credits blogs and tourism pages): the address says nothing about identity.
NO_URL_IDENTITY = {"themealdb"}
SOURCES_CLEANED = ("recetas-de-la-abuela", "recetas-cocina", "recetasgratis-web", "recetas-com")


def _words(text):
    return re.sub(r"[^a-z0-9]+", " ", flat(text)).strip()


def url_keys(*urls):
    """Identity keys of page addresses; [] for a bare home page or an empty address."""
    keys = []
    for url in urls:
        parsed = urlparse((url or "").strip())
        host = (parsed.hostname or "").lower()
        host = host[4:] if host.startswith("www.") else host
        path = parsed.path.strip("/")
        if not host or not path:
            continue
        if path.endswith(".html"):
            path = path[:-len(".html")]
        found = RECETASGRATIS_NUMBER.match(path) if host in RECETASGRATIS_HOSTS else None
        key = f"recetasgratis:{found.group(1)}" if found else f"url:{host}/{path.lower()}"
        if key not in keys:
            keys.append(key)
    return keys


def title_key(title):
    return " ".join(sorted({w for w in _words(title).split() if w not in FILLER}))


def _lines_key(lines, ordered):
    words = [_words(STEP_NUMBER.sub("", flat(line))) for line in lines]
    words = [w for w in words if w]
    return "|".join(words if ordered else sorted(words))


def content_key(raw):
    """Fingerprint of title + ingredients + steps, or None when a part is missing."""
    title = title_key(raw.get("title"))
    if raw.get("ingredients") or raw.get("steps"):
        ingredients = _lines_key(raw.get("ingredients") or [], ordered=False)
        steps = _lines_key(raw.get("steps") or [], ordered=True)
    else:  # glued text still waiting for the sections stage
        ingredients, steps = _words(raw.get("ingredients_text")), _words(raw.get("steps_text"))
    if not (title and ingredients and steps):
        return None
    return "contenido:" + hashlib.sha1("\x1f".join((title, ingredients, steps)).encode("utf-8")).hexdigest()[:20]


def keys_of(raw, source=None):
    """All identity keys of a raw recipe (see cosecha.formato.build for its shape)."""
    keys = [] if raw.get("url_shared") or source in NO_URL_IDENTITY else url_keys(raw.get("url"), raw.get("original_url"))
    content = content_key(raw)
    return keys + ([content] if content else [])


class Index:
    """estado/huellas.json: key -> "source/item" of the recipe that owns it, per mode."""

    def __init__(self, pre=""):
        self.path = f"{pre}estado/huellas.json"
        self.keys = {}
        if safe_path(self.path).exists():
            with safe_open(self.path) as f:
                self.keys = json.load(f)

    def match(self, keys, me):
        """(key, owner) of the first key already held by another recipe, else None."""
        for key in keys:
            owner = self.keys.get(key)
            if owner and owner != me:
                return key, owner
        return None

    def add(self, keys, me):
        for key in keys:
            self.keys.setdefault(key, me)

    def save(self):
        with safe_open(self.path + ".tmp", "w") as f:
            json.dump(self.keys, f, ensure_ascii=False, indent=0, sort_keys=True)
        safe_path(self.path + ".tmp").replace(safe_path(self.path))


def reason_for(key, owner):
    kind = "same page" if key.startswith(("url:", "recetasgratis:")) else "same title, ingredients and steps"
    return f"absolute duplicate ({kind}) of {owner}"


# ---------------------------------------------------------------- cleaning the pending lists

def _adapters():
    from .adaptadores import ADAPTERS
    from .ejecutar import load_sources
    configs = load_sources()
    adapters = {s: ADAPTERS[s](configs.get(s)) for s in SOURCES_CLEANED}
    for adapter in adapters.values():
        if hasattr(adapter, "_load"):
            adapter._load(None)  # needs the CSV on disk; never downloads here
    return adapters


def _raw_of(adapter, source, item, harvested):
    """Raw recipe of an item from disk, or just its page address for a web item not yet read."""
    from .adaptadores.base import safe_item_name
    if harvested:
        try:
            with safe_open(f"entrada/{source}/{safe_item_name(item)}.json") as f:
                return adapter.to_raw(json.load(f), item)
        except OSError:
            return None
    if hasattr(adapter, "_load"):
        row = adapter._load(None).get(str(item))
        return adapter.to_raw({k: v for k, v in row.items() if k}, item) if row else None
    page = getattr(adapter, "page_url", None)
    return {"url": page(item), "title": None} if page else None


def survey(pre=""):
    """Every item of every cleaned source with its keys: {(source, item): info}."""
    adapters = _adapters()
    items = {}
    for source, adapter in adapters.items():
        state = estado.load(modos.state_id(modos.DEFAULT_MODE, source))
        for status, listed in (("done", state["done"]), ("pending", state["pending"])):
            for item in listed:
                raw = _raw_of(adapter, source, item, status == "done")
                if raw is None:
                    continue
                items[(source, item)] = {"status": status, "keys": keys_of(raw, source),
                                         "title": raw.get("title"), "url": raw.get("url"),
                                         "raw": raw if raw.get("ingredients") else None}
    return items


def _preference(entry, source):
    """Which copy stays: the one already harvested, then the one whose text is on disk."""
    return (entry["status"] != "done", source in ("recetasgratis-web", "recetas-com"), source)


def find_duplicates(items):
    """(removals, doubts): removals = [(removed_key, kept_key, shared_key)] among pending items."""
    owners = {}
    for ident, info in items.items():
        for key in info["keys"]:
            owners.setdefault(key, []).append(ident)
    removals, taken = [], set()
    for key, group in sorted(owners.items()):
        group = sorted(dict.fromkeys(group), key=lambda g: _preference(items[g], g[0]) + (str(g[1]),))
        if len(group) < 2:
            continue
        keeper = group[0]
        for other in group[1:]:
            if items[other]["status"] == "pending" and other not in taken and other != keeper:
                taken.add(other)
                removals.append((other, keeper, key))
    return removals, find_doubts(items, taken)


def _jaccard(a, b):
    a, b = set(a), set(b)
    return len(a & b) / len(a | b) if a | b else 0.0


def find_doubts(items, removed):
    """Same title, same site, ingredients alike but not identical: only listed for Enrique."""
    by_title = {}
    for ident, info in items.items():
        raw = info["raw"]
        if raw and ident not in removed and title_key(raw.get("title")).count(" ") >= 1:
            by_title.setdefault((title_key(raw["title"]), urlparse(raw.get("url") or "").hostname), []).append(ident)
    doubts = []
    for group in by_title.values():
        for i, a in enumerate(group):
            for b in group[i + 1:]:
                ra, rb = items[a]["raw"], items[b]["raw"]
                if content_key(ra) == content_key(rb):
                    continue
                words = lambda r: {w for line in r["ingredients"] for w in _words(line).split()}
                jac = _jaccard(words(ra), words(rb))
                if jac >= DOUBT_JACCARD:
                    steps = difflib.SequenceMatcher(None, " ".join(ra["steps"]), " ".join(rb["steps"])).ratio()
                    doubts.append({"a": f"{a[0]}/{a[1]}", "b": f"{b[0]}/{b[1]}", "title_a": ra["title"],
                                   "title_b": rb["title"], "url_a": ra["url"], "url_b": rb["url"],
                                   "ingredient_similarity": round(jac, 2), "step_similarity": round(steps, 2)})
    return sorted(doubts, key=lambda d: -d["step_similarity"])


def _write(path, data):
    with safe_open(path, "w") as f:
        json.dump(data, f, ensure_ascii=False, indent=1)
        f.write("\n")


def report(items, removals, doubts):
    by_kind = {}
    for removed, kept, key in removals:
        kind = "page" if not key.startswith("contenido:") else "content"
        by_kind[kind] = by_kind.get(kind, 0) + 1
    return {"made": datetime.date.today().isoformat(), "items_checked": len(items),
            "to_remove": len(removals), "by_kind": by_kind,
            "removals": [{"removed": f"{r[0]}/{r[1]}", "kept": f"{k[0]}/{k[1]}", "kept_status": items[k]["status"],
                          "key": key, "title": items[r]["title"], "url": items[r]["url"]}
                         for r, k, key in removals],
            "doubts": doubts}


def clean(apply):
    items = survey()
    removals, doubts = find_duplicates(items)
    summary = report(items, removals, doubts)
    _write("duplicados/informe.json", summary)
    if apply and removals:
        stamp = datetime.datetime.now().strftime("%Y%m%d-%H%M%S")
        shutil.copytree(safe_path("estado"), safe_path(f"duplicados/copia_estado_{stamp}"))
        states = {}
        with safe_open("duplicados/retirados.jsonl", "a") as log:
            for removed, kept, key in removals:
                source, item = removed
                state = states.setdefault(source, estado.load(source))
                state["pending"] = [i for i in state["pending"] if i != item]
                state.setdefault("duplicates", {})[item] = f"{kept[0]}/{kept[1]}"
                entry = {"date": stamp, "removed": f"{source}/{item}", "copy_of": f"{kept[0]}/{kept[1]}",
                         "key": key, "title": items[removed]["title"], "url": items[removed]["url"]}
                log.write(json.dumps(entry, ensure_ascii=False) + "\n")
        for state in states.values():
            estado.save(state)
        summary["applied"] = True
    return summary


def build_index():
    """Rebuild the index of every mode from what bandeja/ holds (offline)."""
    from .adaptadores import ADAPTERS
    from .ejecutar import load_sources
    configs = load_sources()
    adapters, result = {}, {}
    for mode in modos.MODES:
        pre = modos.prefix(mode)
        index, clashes = Index(pre), []
        index.keys = {}
        tray = safe_path(f"{pre}bandeja")
        for file in sorted(tray.glob("*/*/*.json")) if tray.exists() else []:
            source, item = file.parent.name, file.stem
            if source not in ADAPTERS:
                continue
            if source not in adapters:
                adapters[source] = ADAPTERS[source](configs.get(source))
                if hasattr(adapters[source], "_load"):
                    adapters[source]._load(None)
            try:
                with safe_open(f"entrada/{source}/{item}.json") as f:
                    raw = adapters[source].to_raw(json.load(f), item)
            except OSError:
                raw = None
            if raw is None:
                continue
            keys, me = keys_of(raw, source), f"{source}/{item}"
            clash = index.match(keys, me)
            if clash:
                clashes.append({"recipe": me, "copy_of": clash[1], "key": clash[0]})
            index.add(keys, me)
        index.save()
        result[mode] = {"keys": len(index.keys), "clashes": clashes}
    return result


def main(argv=None):
    args = list(sys.argv[1:] if argv is None else argv)
    if len(args) != 1 or args[0] not in {"informe", "limpiar", "construir"}:
        print(__doc__)
        return 2
    enter_root()
    if args[0] == "construir":
        print(json.dumps(build_index(), ensure_ascii=False, indent=1))
        return 0
    summary = clean(apply=args[0] == "limpiar")
    print(json.dumps({k: v for k, v in summary.items() if k not in {"removals", "doubts"}}
                     | {"doubts": len(summary["doubts"])}, ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
