"""Hierarquia de exceções do robô — a distinção mais importante em RPA.

BusinessException  -> o DADO/REGRA impede o item (CPF inválido, saldo insuficiente).
                      Tentar de novo dá o mesmo resultado: NÃO retenta. Item vai para
                      a área de negócio tratar.
SystemException    -> falha TÉCNICA (timeout, elemento não achado, sistema 503).
                      Provavelmente passa se tentar de novo: retenta e reinicia as apps.
FatalException     -> não adianta continuar (credencial inválida, sistema fora do ar
                      repetidas vezes). Aborta a execução e alerta.
"""


class RobotError(Exception):
    """Base de todas as exceções conhecidas do robô."""


class BusinessException(RobotError):
    pass


class SystemException(RobotError):
    pass


class FatalException(RobotError):
    pass
