"""One adapter per source. Each one knows how to list a source's recipes and how to
turn one of them into a "raw recipe" dict for cosecha.formato.build().

Interface (see base.Adapter):
    discover(client)     -> ordered list of item ids the source offers today
    fetch(client, item)  -> (original, raw_recipe)  original = what is stored in entrada/
"""
from .directo_al_paladar import DirectoAlPaladar
from .recetas_abuela import RecetasDeLaAbuela
from .recetas_cocina import RecetasCocina
from .recetas_com import RecetasCom
from .recetasgratis_web import RecetasGratisWeb
from .themealdb import TheMealDB
from .wikilibros import Wikilibros

ADAPTERS = {a.id: a for a in (RecetasDeLaAbuela, DirectoAlPaladar, TheMealDB, Wikilibros,
                                      RecetasCocina, RecetasCom, RecetasGratisWeb)}
