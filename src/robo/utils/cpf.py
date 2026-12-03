import random
import re


def only_digits(value: object) -> str:
    return re.sub(r"\D", "", str(value))


def normalize_cpf(value: object) -> str:
    """Excel costuma guardar CPF como NÚMERO e some com o zero à esquerda:
    01234567890 vira 1234567890. zfill(11) devolve o zero. Clássico de RPA!"""
    if isinstance(value, float) and value.is_integer():
        value = int(value)
    return only_digits(value).zfill(11)


def _digit(base: str) -> str:
    total = sum(int(d) * w for d, w in zip(base, range(len(base) + 1, 1, -1)))
    rest = (total * 10) % 11
    return "0" if rest == 10 else str(rest)


def is_valid_cpf(cpf: str) -> bool:
    cpf = only_digits(cpf)
    if len(cpf) != 11 or cpf == cpf[0] * 11:
        return False
    return cpf[9] == _digit(cpf[:9]) and cpf[10] == _digit(cpf[:10])


def generate_cpf(rng: random.Random) -> str:
    base = "".join(str(rng.randint(0, 9)) for _ in range(9))
    base += _digit(base)
    return base + _digit(base)


def format_cpf(cpf: str) -> str:
    c = normalize_cpf(cpf)
    return f"{c[:3]}.{c[3:6]}.{c[6:9]}-{c[9:]}"
