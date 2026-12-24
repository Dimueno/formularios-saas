"""Idioma da interface. O texto em português é a própria chave da tradução.

O conteúdo criado pelas organizações (títulos, perguntas, respostas) nunca é traduzido.
"""
from flask import g, has_request_context

from .traducoes import INGLES

IDIOMAS = ("pt", "en")


def atual():
    return g.get("idioma", "pt") if has_request_context() else "pt"


def tr(texto, **dados):
    if atual() == "en":
        texto = INGLES.get(texto, texto)
    return texto.format(**dados) if dados else texto
