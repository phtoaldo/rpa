"""Regras de negócio puras: sem navegador, sem tela -> fáceis de testar com pytest.
Validar ANTES de ir ao sistema economiza tempo e evita lixo no sistema."""
from robo.core.exceptions import BusinessException
from robo.utils.cpf import is_valid_cpf

MULTIPLO_MAXIMO_RENDA = 10  # política fictícia: valor até 10x a renda mensal


def validar_proposta(cpf: str, valor: float, renda: float) -> None:
    if not is_valid_cpf(cpf):
        raise BusinessException("CPF inválido")
    if valor <= 0:
        raise BusinessException("Valor solicitado deve ser maior que zero")
    if renda <= 0:
        raise BusinessException("Renda não informada")
    if valor > renda * MULTIPLO_MAXIMO_RENDA:
        raise BusinessException(
            f"Valor acima da política ({MULTIPLO_MAXIMO_RENDA}x a renda)")


def to_float(value: object) -> float:
    """Aceita 1500, 1500.5, '1.500,50', 'R$ 1.500,50'."""
    if isinstance(value, (int, float)):
        return float(value)
    text = str(value).replace("R$", "").strip()
    if "," in text:
        text = text.replace(".", "").replace(",", ".")
    try:
        return float(text)
    except ValueError as e:
        raise BusinessException(f"Valor numérico inválido: {value!r}") from e
