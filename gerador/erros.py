"""Erros com mensagem pronta para a pessoa ler. As rotas transformam em resposta; as regras só avisam."""


class ErroDePedido(Exception):
    """O pedido não pode ser atendido do jeito que veio."""
    codigo = 400


class NaoExiste(ErroDePedido):
    codigo = 404


class AgoraNao(ErroDePedido):
    """O pedido é válido, mas falta algo ou o programa está ocupado."""
    codigo = 409
