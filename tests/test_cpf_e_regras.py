import pytest

from robo.core.exceptions import BusinessException
from robo.processes.cadastro_local.rules import to_float, validar_proposta
from robo.utils.cpf import format_cpf, is_valid_cpf, normalize_cpf
from robo.utils.moeda import formatar_brl

CPF_OK = "52998224725"


@pytest.mark.parametrize("cpf,esperado", [
    (CPF_OK, True), ("529.982.247-25", True), ("52998224724", False),
    ("11111111111", False), ("123", False),
])
def test_is_valid_cpf(cpf, esperado):
    assert is_valid_cpf(cpf) is esperado


def test_normalize_cpf_recupera_zero_a_esquerda():
    assert normalize_cpf(1234567890) == "01234567890"
    assert normalize_cpf(1234567890.0) == "01234567890"
    assert format_cpf("1234567890") == "012.345.678-90"


@pytest.mark.parametrize("valor,esperado", [
    (1500, 1500.0), ("1.500,50", 1500.5), ("R$ 9.500,00", 9500.0), ("200.75", 200.75)])
def test_to_float(valor, esperado):
    assert to_float(valor) == esperado


def test_to_float_invalido_e_erro_de_negocio():
    with pytest.raises(BusinessException):
        to_float("abc")


def test_proposta_valida_passa():
    validar_proposta(CPF_OK, valor=10_000, renda=2_000)


@pytest.mark.parametrize("cpf,valor,renda,msg", [
    ("52998224724", 1000, 2000, "CPF inválido"),
    (CPF_OK, 0, 2000, "maior que zero"),
    (CPF_OK, 1000, 0, "Renda"),
    (CPF_OK, 30_000, 2000, "política"),
    (CPF_OK, 2000, 900, "mínimo")
])
def test_proposta_invalida(cpf, valor, renda, msg):
    with pytest.raises(BusinessException, match=msg):
        validar_proposta(cpf, valor, renda)


@pytest.mark.parametrize("valor,esperado", [
    (1500, "R$ 1.500,00"), (320.5, "R$ 320,50"), (1234567.891, "R$ 1.234.567,89"), (0, "R$ 0,00")])
def test_formatar_brl(valor, esperado):
    assert formatar_brl(valor) == esperado
