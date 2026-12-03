from robo.core.logger import mask_sensitive


def test_mascara_cpf_formatado_e_puro():
    assert mask_sensitive("CPF 529.982.247-25 ok") == "CPF ***.982.247-** ok"
    assert mask_sensitive("cpf=52998224725") == "cpf=***.982.247-**"


def test_nao_mascara_outros_numeros():
    assert mask_sensitive("protocolo PRP-12345678") == "protocolo PRP-12345678"
