class ErroNegocio(Exception):
    """Mensagem que pode ser mostrada ao usuário."""
    status = 400


class NaoEncontrado(ErroNegocio):
    status = 404


class SemPermissao(ErroNegocio):
    status = 403


class LimiteDoPlano(ErroNegocio):
    status = 402
