def formatar_brl(valor: float) -> str:
    """1500.5 -> 'R$ 1.500,50'. Sem depender de locale (que varia entre máquinas)."""
    texto = f"{valor:,.2f}"                     # '1,500.50' (padrão americano)
    texto = texto.replace(",", "_").replace(".", ",").replace("_", ".")
    return f"R$ {texto}"
