# Robôs RPA em Python: projeto de referência

Projeto de estudo com um **framework de robôs modular** (estilo REFramework) e três processos
de exemplo que rodam com **Selenium, Playwright, pywinauto e PyAutoGUI**, todos com tratamento
de exceções, retentativas, evidências, logs estruturados, relatório e alertas.

Todos os dados são **fictícios**. O "portal da cooperativa" é uma página local servida pelo próprio robô.

> Para estudar, leia o **[GUIA.md](GUIA.md)**.

## Instalação (Windows)

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
pip install -e .                 # instala o pacote "robo" (pasta src/) em modo editável
playwright install chromium
copy .env.example .env           # ajuste se quiser
```

## Executar

```powershell
# 1) RPA Challenge (rpachallenge.com): planilha -> formulário que muda de lugar
python main.py rpa_challenge                     # Playwright (padrão)
python main.py rpa_challenge --engine selenium

# 2) Portal fictício de propostas de crédito: regras de negócio + sistema instável
python main.py cadastro_local --headless
python main.py cadastro_local --engine selenium --reset-checkpoint

# 3) Desktop: comprovantes no Bloco de Notas
python main.py desktop_notepad                   # pywinauto (padrão)
python main.py desktop_notepad --engine pyautogui --reset-checkpoint   # não mexa no mouse!

# Testes
pytest -v
```

| Flag | Efeito |
|---|---|
| `--engine` | `playwright`/`selenium` (web) ou `pywinauto`/`pyautogui` (desktop) |
| `--headless` | navegador sem janela |
| `--reset-checkpoint` | reprocessa itens já finalizados em execuções anteriores |
| `--log-level DEBUG` | mais detalhes no console |

**Código de saída:** `0` OK · `1` houve erros de negócio · `2` houve erros de sistema · `3` execução abortada.

## Onde ver o resultado

| Pasta | Conteúdo |
|---|---|
| `logs/` | `<processo>_<run_id>.log` (humano) e `robo.jsonl` (JSON para monitoramento) |
| `reports/` | relatório Excel por execução (aba Itens + aba Resumo) |
| `evidences/<run_id>/` | print (+ HTML na web) de cada erro de sistema |
| `data/input/` | planilhas de entrada geradas/baixadas pelo dispatcher |
| `data/checkpoints/` | itens já finalizados (para retomar após queda) |
| `output/` | arquivos gerados pelos robôs |

## Estrutura

```
main.py                         entrada (CLI)
src/robo/
  config.py                     configurações via .env (pydantic-settings)
  factories.py                  composition root: monta o robô (injeção de dependência)
  core/                         framework (não conhece Selenium/Playwright/etc.)
    exceptions.py               Business x System x Fatal
    framework.py                máquina de estados: init -> pega item -> processa -> fim
    process.py                  classe base dos processos (Template Method)
    interfaces.py               contratos: WebBrowser, DesktopEditor, Queue, Reporter, Notifier
    logger.py retry.py evidence.py models.py
  adapters/                     implementações concretas e trocáveis
    web/  desktop/  queue/  reporting/  notify/
  pages/                        Page Objects (seletores e ações de cada tela)
  processes/                    regras de cada robô
  utils/                        CPF, moeda
sistema_ficticio/               portal HTML usado pelo processo cadastro_local
tests/                          pytest (sem navegador: usa processos falsos)
```
