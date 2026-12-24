"""Datas: gravadas em UTC (texto ISO) e exibidas no fuso configurado."""
from datetime import datetime, timedelta, timezone

from flask import current_app

from ..idioma import atual

FORMATO = "%Y-%m-%dT%H:%M:%S"


def agora():
    return datetime.now(timezone.utc).replace(tzinfo=None, microsecond=0)


def iso(data):
    return data.strftime(FORMATO)


def ler(texto):
    return datetime.strptime(texto, FORMATO)


def _fuso():
    return timedelta(hours=current_app.config["FUSO_HORAS"])


def mes_atual():
    return (agora() + _fuso()).strftime("%Y-%m")


def inicio_e_fim_do_mes():
    """Limites do mês local, convertidos para UTC."""
    inicio = (agora() + _fuso()).replace(day=1, hour=0, minute=0, second=0)
    fim = (inicio + timedelta(days=32)).replace(day=1)
    return iso(inicio - _fuso()), iso(fim - _fuso())


def exibir(texto, com_hora=True):
    if not texto:
        return ""
    formato = "%d %b %Y" if atual() == "en" else "%d/%m/%Y"
    return (ler(texto) + _fuso()).strftime(formato + " %H:%M" if com_hora else formato)


def de_campo_local(texto):
    """Converte o valor de <input type=datetime-local> para UTC."""
    if not texto:
        return None
    return iso(datetime.strptime(texto[:16], "%Y-%m-%dT%H:%M") - _fuso())


def para_campo_local(texto):
    return (ler(texto) + _fuso()).strftime("%Y-%m-%dT%H:%M") if texto else ""
