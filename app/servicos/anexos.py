"""Arquivos enviados por quem responde (recurso dos planos com anexos)."""
import io
import re
import zipfile

from .erros import ErroNegocio

MAX_ARQUIVO = 5 * 1024 * 1024
MAX_POR_RESPOSTA = 10 * 1024 * 1024
OFFICE = {
    "docx": ("word/", "application/vnd.openxmlformats-officedocument.wordprocessingml.document"),
    "xlsx": ("xl/", "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"),
}


def nome_seguro(nome):
    nome = str(nome or "").replace("\\", "/").rsplit("/", 1)[-1]
    nome = re.sub(r'[\x00-\x1f"<>|:*?;]', "", nome).strip(" .")
    base, ponto, extensao = nome.rpartition(".")
    return f"{base[:100]}.{extensao[:10].lower()}" if ponto and base else nome[:100] or "arquivo"


def _tipo(nome, dados):
    """Decide pelo conteúdo; o tipo informado pelo navegador não vale."""
    extensao = nome.rsplit(".", 1)[-1].lower()
    if dados.startswith(b"%PDF-") and extensao == "pdf":
        return "application/pdf"
    if dados.startswith(b"\x89PNG\r\n\x1a\n") and extensao == "png":
        return "image/png"
    if dados.startswith(b"\xff\xd8\xff") and extensao in ("jpg", "jpeg"):
        return "image/jpeg"
    if dados[:4] == b"RIFF" and dados[8:12] == b"WEBP" and extensao == "webp":
        return "image/webp"
    if extensao in OFFICE and dados.startswith(b"PK\x03\x04"):
        pasta, tipo = OFFICE[extensao]
        try:
            with zipfile.ZipFile(io.BytesIO(dados)) as pacote:
                if any(n.startswith(pasta) for n in pacote.namelist()):
                    return tipo
        except zipfile.BadZipFile:
            pass
    return None


def ler(arquivo):
    """Recebe o arquivo enviado e devolve (nome, tipo, dados) ou levanta ErroNegocio."""
    nome = nome_seguro(arquivo.filename)
    dados = arquivo.read(MAX_ARQUIVO + 1)
    if len(dados) > MAX_ARQUIVO:
        raise ErroNegocio("O arquivo deve ter no máximo 5 MB.")
    tipo = _tipo(nome, dados)
    if not tipo:
        raise ErroNegocio("Envie um arquivo PDF, imagem (PNG, JPG, WEBP), Word ou Excel.")
    return nome, tipo, dados
