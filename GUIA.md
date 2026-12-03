# Guia de preparação: Dev RPA Python Pleno

Este guia acompanha o código deste repositório. Cada seção aponta os arquivos onde o conceito
está implementado. A ideia é **ler, rodar, quebrar e modificar**, não apenas ler.

Sumário:
1. [Do Roboteasy para Python](#1-do-roboteasy-para-python)
2. [Refresh de Python para RPA](#2-refresh-de-python-para-rpa)
3. [Arquitetura de um robô robusto](#3-arquitetura-de-um-robô-robusto)
4. [SOLID aplicado a robôs](#4-solid-aplicado-a-robôs)
5. [Exceções: a decisão mais importante](#5-exceções-a-decisão-mais-importante)
6. [Web: Selenium x Playwright](#6-web-selenium-x-playwright)
7. [Desktop: pywinauto x PyAutoGUI](#7-desktop-pywinauto-x-pyautogui)
8. [Logs, monitoramento e evidências](#8-logs-monitoramento-e-evidências)
9. [Casos reais que aconteceram neste projeto](#9-casos-reais-que-aconteceram-neste-projeto)
10. [Contexto de cooperativa de crédito](#10-contexto-de-cooperativa-de-crédito)
11. [Perguntas para a primeira semana](#11-perguntas-para-a-primeira-semana)
12. [Roteiro de estudo (7 dias)](#12-roteiro-de-estudo-7-dias)
13. [Checklist de revisão de um robô](#13-checklist-de-revisão-de-um-robô)

---

## 1. Do Roboteasy para Python

Você já sabe **o que** um robô precisa fazer. Em Python, o que muda é que **você** constrói a
estrutura que a ferramenta low-code dava pronta. Tabela de equivalências:

| No Roboteasy (low-code) | Em Python (neste projeto) |
|---|---|
| Fluxo/diagrama do robô | `core/framework.py` (máquina de estados) + `processes/*.py` |
| Fila de itens / tabela de entrada | `adapters/queue/excel_queue.py` (`TransactionQueue`) |
| Bloco try/catch do fluxo | `try/except` com `BusinessException` / `SystemException` |
| Captura de tela no erro | `core/evidence.py` |
| Variáveis/credenciais do orquestrador | `.env` + `config.py` (`pydantic-settings`, `SecretStr`) |
| Componentes reaproveitáveis | `pages/` (Page Objects) e `adapters/` |
| Logs do painel | `core/logger.py` (loguru: arquivo + JSON) |
| Agendamento | Agendador de Tarefas do Windows / orquestrador + **código de saída** do `main.py` |
| Gravador/seletor de elementos | DevTools do navegador (F12), `playwright codegen`, Inspect.exe / Accessibility Insights |

Ferramentas para descobrir seletores (o "gravador" do mundo Python):
- Web: **F12 → Elements**, botão direito → *Copy selector* (e depois **simplifique**!).
  `playwright codegen https://site` grava as ações e sugere seletores.
- Desktop: **Inspect.exe** (vem no Windows SDK) ou **Accessibility Insights for Windows**.
  No pywinauto: `app.window(...).print_control_identifiers()`.

## 2. Refresh de Python para RPA

Só o que você vai usar todo dia. Procure cada item no código.

**Ambiente e dependências**
```powershell
python -m venv .venv ; .\.venv\Scripts\Activate.ps1
pip install -r requirements.txt     # versões FIXAS (==): mesmo comportamento em toda máquina
```

**Tipagem**: não é obrigatória, mas em equipe ajuda muito (o editor avisa erros).
```python
def to_float(value: object) -> float: ...
def get_next(self) -> TransactionItem | None: ...
```

**dataclass**: classe de dados sem escrever `__init__` (`core/models.py`).
```python
@dataclass
class TransactionItem:
    id: str
    data: dict[str, Any]
    attempts: int = 0
    output: dict[str, Any] = field(default_factory=dict)  # NUNCA use {} direto como padrão
```

**Enum**: status com valores fixos, sem strings soltas (`Status.SUCCESS`, `ExitCode.FATAL`).

**Classes abstratas (ABC)**: definem um contrato (`core/interfaces.py`). Quem herda é obrigado
a implementar os métodos `@abstractmethod`, senão dá erro ao instanciar.

**Exceções customizadas e `raise ... from e`** (`core/exceptions.py`, adapters):
```python
except TimeoutException as e:
    raise SystemException(f"Timeout esperando '{selector}'") from e   # preserva a causa original
```

**Decorators**: função que "embrulha" outra (`core/retry.py`):
```python
@retry_system()          # se levantar SystemException, tenta de novo com espera crescente
def click(self, selector): ...
```

**Context managers (`with`)**: garantem limpeza mesmo com erro.
```python
with logger.contextualize(item_id=item.id):   # todo log dentro do bloco carrega o id do item
    ...
with path.open("a", encoding="utf-8") as f:   # arquivo sempre fechado
    ...
```

**pathlib**: caminhos sem concatenar string. `settings.output_dir / "comprovantes" / "a.txt"`.

**Walrus `:=`**, f-strings e `try/except/finally`: veja `Robot.run()`.

## 3. Arquitetura de um robô robusto

```
main.py ─► factories.py (monta tudo) ─► Robot (framework) ─► Processo ─► Page Objects ─► Adapter ─► lib
                                          │                                              (Selenium,
                                          ├─ TransactionQueue (Excel + checkpoint)        Playwright,
                                          ├─ Reporter (Excel)                             pywinauto...)
                                          ├─ Notifier (log / e-mail)
                                          └─ EvidenceManager
```

**Dispatcher x Performer.** O *dispatcher* prepara o trabalho (baixa/gera a planilha, lê e-mails,
consulta uma base) e o *performer* processa item a item. Aqui os dois estão no mesmo processo
(`dispatch()` e `process_item()`), mas em produção muitas vezes são **robôs separados**, ligados
por uma fila (tabela no banco, fila do orquestrador). Vantagem: dá para escalar vários
performers em paralelo e reprocessar só o que falhou.

**Máquina de estados** (`core/framework.py`), inspirada no REFramework do UiPath, padrão de
mercado que vale a pena conhecer pelo nome:

1. **INIT**: abre sistemas e faz login. Falhou N vezes → aborta (Fatal).
2. **GET TRANSACTION**: pega o próximo item. Fila vazia → END (sem nem abrir os sistemas).
3. **PROCESS**: processa o item.
   - Sucesso ou BusinessException → registra e segue.
   - SystemException → evidência, **fecha e reabre os sistemas** (estado desconhecido!),
     devolve o item para o fim da fila. Esgotou as tentativas → ERRO_SISTEMA.
   - N erros de sistema **seguidos** → **disjuntor**: aborta e alerta (o sistema deve estar fora;
     insistir só gera lixo e pode bloquear usuário).
4. **END**: fecha tudo (`finally`), salva relatório, notifica, devolve código de saída.

**Cada item começa de um estado conhecido.** `PropostaPage.open()` abre a tela do zero a cada
item, em vez de confiar que a tela anterior "deve estar" onde deveria.

**Idempotência e checkpoint.** Se o robô cair no item 300 de 500, a próxima execução deve
continuar do 301, **sem duplicar** cadastros/pagamentos. `ExcelQueue` grava os ids finalizados
em `data/checkpoints/`. Erro de sistema não entra no checkpoint (será tentado de novo).

**Valide o resultado, não a ação.** `desktop_notepad.py` confere se o arquivo existe e tem o
conteúdo certo; o adapter Selenium confere se o campo recebeu o valor. "Cliquei em salvar" não
é o mesmo que "salvou".

## 4. SOLID aplicado a robôs

| Princípio | O que significa | Onde está no código |
|---|---|---|
| **S**: Responsabilidade única | Cada classe tem um motivo para mudar | `rules.py` só regra; `portal_pages.py` só tela; `excel_reporter.py` só relatório |
| **O**: Aberto/fechado | Estender sem modificar | Novo processo = nova classe que herda `BaseProcess` + registro em `factories.py`. O `framework.py` não muda |
| **L**: Substituição de Liskov | Qualquer implementação serve onde a abstração é esperada | `SeleniumBrowser` e `PlaywrightBrowser` são intercambiáveis: mesmo resultado nos testes |
| **I**: Segregação de interface | Interfaces pequenas | `Notifier` tem 1 método; `Reporter`, 2. Ninguém depende do que não usa |
| **D**: Inversão de dependência | Depender de abstrações | Processos recebem um `WebBrowser` pronto (injeção via construtor). Por isso `tests/test_framework.py` testa o framework com um processo **falso**, sem navegador |

Padrões de projeto usados: **Template Method** (`BaseProcess`), **Adapter** (`adapters/`),
**Page Object** (`pages/`), **Composition Root / Injeção de dependência** (`factories.py`),
**Circuit Breaker** (disjuntor no framework), **Retry com backoff** (`retry.py`).

Cuidado com o exagero: SOLID é ferramenta, não religião. Um script de 50 linhas que roda uma
vez por mês não precisa de 6 camadas. Use a estrutura completa em robôs que vão para produção
e que outras pessoas vão manter.

## 5. Exceções: a decisão mais importante

Toda falha precisa ser classificada. Errar a classificação causa os piores problemas em produção.

| Tipo | Exemplos | Retenta? | Quem resolve |
|---|---|---|---|
| `BusinessException` | CPF inválido, valor acima da política, cliente já tem proposta, dado faltando na planilha | **Não**: daria o mesmo resultado | Área de negócio (aparece no relatório) |
| `SystemException` | Timeout, elemento não encontrado, 503, sistema lento, janela não abriu | **Sim**, reiniciando as aplicações | O próprio robô; se persistir, o dev |
| `FatalException` | Senha errada/expirada, sistema fora do ar (disjuntor), arquivo de entrada inexistente | **Não**: aborta tudo | Dev/suporte, via alerta |

Regras práticas:
- **Valide regras de negócio ANTES de ir ao sistema** (`rules.py`). Mais rápido, testável e não suja o sistema.
- **Login com senha errada é Fatal, não System.** Retentar bloqueia o usuário do robô (e em
  banco, desbloquear pode levar dias). Veja `LoginPage.login()`.
- **Traduza exceções de biblioteca** (TimeoutException, PlaywrightError, ElementNotFoundError)
  para `SystemException` **dentro do adapter**. O resto do robô não deve conhecer a lib.
- **Exceção inesperada** (`KeyError`, `ValueError`...) é tratada como erro de sistema; o log
  mostra o tipo e o traceback para você corrigir o código.
- Nunca `except: pass` silencioso. No mínimo, logue.
- Dois níveis de retry: **ação** (`@retry_system` num clique) e **item** (framework reabre tudo).

## 6. Web: Selenium x Playwright

| | Selenium | Playwright |
|---|---|---|
| Espera | Explícita: `WebDriverWait(...).until(EC...)` | **Auto-wait** em toda ação |
| Driver | Selenium Manager baixa sozinho (4.6+) | `playwright install chromium` |
| Seletores | `By.CSS_SELECTOR`, `By.XPATH`... | CSS, texto, role (`get_by_role`), etc. |
| Depuração | Prints / logs | **Trace viewer** (`ROBO_PLAYWRIGHT_TRACE=true`, depois `playwright show-trace evidences/<run>/trace.zip`) e `codegen` |
| Mercado | Mais legado, muito comum em empresas | Crescendo rápido, mais estável |

Nos dois casos:
- **Nunca `time.sleep()` para esperar tela.** Espere por uma condição (elemento visível, URL mudou, texto apareceu).
- **Seletores, do mais para o menos estável:** `data-testid` / `id` fixo > `name` > atributos
  estáveis (`ng-reflect-name` no RPA Challenge) > CSS com classe > texto > **XPath absoluto (nunca)**.
  No RPA Challenge os `id`s são **aleatórios** a cada carga: usar `id` ali quebraria.
- **Telas com múltiplos desfechos**: espere "qualquer um" e decida (`wait_any` em `PropostaPage.submit`).
- **Page Object**: seletores ficam num lugar só. Mudou a tela, você conserta um arquivo.
- iframes (`driver.switch_to.frame` / `page.frame_locator`), novas abas (`window_handles` /
  `context.expect_page`), downloads (`page.expect_download`) e alerts JS (`page.on("dialog")`)
  são os próximos tópicos para estudar; aparecem muito em sistemas bancários.

## 7. Desktop: pywinauto x PyAutoGUI

**Prefira pywinauto** (acessa a árvore de controles do Windows):
- Acha o controle pelo que ele **é** (classe, `control_id`, `auto_id`), não por onde está na tela.
- `set_edit_text` escreve via API: funciona sem foco, com a tela bloqueada e até minimizado.
- Backend `win32` para apps clássicos (muitos sistemas legados de banco), `uia` para modernos (WPF, .NET, Electron).
- Use `control_id`/`auto_id` em vez de textos: funcionam em qualquer idioma.

**PyAutoGUI** quando não há controles acessíveis: **Citrix/RDP/VDI** (você só recebe uma imagem),
apps que desenham tudo na tela, terminais emulados. Cuidados:
- `pyautogui.FAILSAFE = True`: mouse no canto superior esquerdo aborta.
- `pyautogui.write()` **não digita acentos**: use a área de transferência (`pyperclip` + Ctrl+V).
- Depende de **foco**, **resolução**, **escala do Windows (100%/125%)**, tema e de ninguém mexer no
  mouse. Por isso robôs desktop costumam rodar em **VM dedicada** com sessão fixa.
- Reconhecimento de imagem (`click_image` em `pyautogui_editor.py`): recortes tirados **na
  resolução da VM**, `confidence` < 1 (precisa de `opencv-python`), sempre com timeout.
- Atalhos de teclado dependem da config da máquina (veja o caso 9.5).

**Nunca deixe processo órfão**: guarde o processo que você abriu e mate-o no `close()` se não
fechar por bem. Em VM dedicada é comum também matar `chrome.exe`/`EXCEL.EXE` no INIT. Na sua
máquina pessoal, **não** faça isso (fecharia os seus próprios programas).

## 8. Logs, monitoramento e evidências

**Logs** (`core/logger.py`):
- Console para acompanhar, `.log` por execução para ler e `robo.jsonl` (JSON por linha) para
  ferramentas de monitoramento (ELK, Grafana/Loki, Splunk, Datadog).
- Todo registro carrega `run_id` (esta execução) e `item_id` (este item) → rastreabilidade total.
- Níveis: `DEBUG` detalhes · `INFO` fluxo normal · `WARNING` exceção de negócio / retry ·
  `ERROR` exceção de sistema · `CRITICAL` execução abortada.
- **Mascaramento de CPF** automático (LGPD) e `diagnose=False` (o traceback não imprime valores de variáveis).

**Relatório** (`reports/*.xlsx`): é o que a área de negócio olha. Status por item com cor,
mensagem clara para erros de negócio ("CPF inválido", não "KeyError: 'cpf'"), resumo com taxa
de sucesso e tempo médio.

**Evidências** (`evidences/<run_id>/`): print + HTML de cada erro de sistema. O HTML mostra
por que um seletor não casou. Como vimos na seção 9, **foi a evidência que revelou os bugs**.

**Código de saída** (`ExitCode`): o agendador/orquestrador sabe se deu certo sem ler log.

**Métricas** que gestores pedem: volume processado por dia, taxa de sucesso, taxa de erro de
negócio x sistema, tempo médio por item, horas humanas economizadas (itens × tempo manual).

**Alertas** (`Notifier`): erro de sistema ou abortou → e-mail/Teams. Configure `ROBO_SMTP_*` no `.env`.

## 9. Casos reais que aconteceram neste projeto

Ao construir este repositório, os robôs falharam de verdade. Cada falha é uma lição que vale ouro em entrevista e no dia a dia.

**9.1 O seletor "qualquer um" que pegava o elemento errado (Playwright).**
`wait_any` combinava 3 seletores com vírgula e usava `.first`, que pega o primeiro **na ordem do
HTML**, o `protocolo` (oculto), mesmo com o `erro-negocio` visível. Resultado: timeout falso.
*Como foi achado:* a evidência (print) mostrava a mensagem na tela. *Correção:* filtrar visíveis
antes (`.filter(visible=True).first`). Lição: **a evidência de erro é sua melhor amiga**.

**9.2 Estado guardado no lugar errado.** Na primeira versão, o portal guardava os CPFs no
`localStorage` do navegador. Ao reiniciar o navegador (retry), o "sistema esqueceu" e **aceitou
uma proposta duplicada**. Em sistema real, o estado está no servidor; mas a lição vale para o robô:
**reiniciar a aplicação não pode apagar o que já foi feito**, e é preciso pensar se um item que deu
timeout *pode ter sido gravado* antes de reenviar (veja o exercício do dia 4).

**9.3 `send_keys` que "funciona" mas não digita (Selenium).** Abrir com `driver.get()` a **mesma
URL** que já estava aberta deixava a página sem receber digitação: nenhum erro, campos vazios,
timeout depois. *Como foi achado:* print com campos vazios → hipóteses → **teste isolado** comparando
"mesma URL", "passando por about:blank" e "URL diferente". *Correção:* `about:blank` antes, e
`fill` passou a **conferir o valor** do campo. Lição: isole o problema num script pequeno; e
valide o resultado das ações.

**9.4 Foco e cliques que o Windows ignora (pywinauto).** `type_keys("^+s")` não abria o
"Salvar como" e, depois, o clique no botão "Salvar" logo que o diálogo abria era ignorado (o
diálogo ainda estava inicializando). *Correção:* mandar mensagens do Windows: `WM_COMMAND` com
o id do menu (4 = Salvar Como) e `IDOK` para confirmar. Funciona sem foco e em qualquer idioma.

**9.5 Atalho de teclado engolido e título sem extensão (PyAutoGUI).** `Ctrl+Shift+S` não
funcionava (no Windows, `Ctrl+Shift` costuma trocar o layout do teclado), mas `Ctrl+S` sim. E o
título "comprovante_C001.txt - Bloco de Notas" vinha **sem `.txt`** porque o Windows estava
configurado para ocultar extensões. Lição: **robô desktop depende da configuração da máquina**.
Documente a configuração da VM (idioma, layout, escala, resolução, extensões visíveis).

**9.6 O site que recusa robôs.** Baixar a planilha com `urllib` deu **HTTP 403**: o site bloqueia
o User-Agent padrão do Python. Correção: enviar um User-Agent de navegador.

**9.7 Zero à esquerda (no código de propósito).** Excel guarda CPF como número e
`01234567890` vira `1234567890`. `normalize_cpf()` aplica `zfill(11)`. Aparece em CPF, CNPJ,
conta, agência, CEP. Desconfie de toda coluna numérica que é na verdade um código.

## 10. Contexto de cooperativa de crédito

- **LGPD**: dados pessoais (CPF, nome, renda, saldo) não vão para log, print de evidência
  compartilhado, e-mail de alerta ou planilha esquecida na área de trabalho. Use **id do item**
  que não seja o CPF (`id_proposta`), mascare logs, apague arquivos temporários.
- **Credenciais**: nunca no código nem no Git. `.env` local; em produção, **cofre de senhas**
  (CyberArk, Azure Key Vault, HashiCorp Vault, Windows Credential Manager via `keyring`).
  Usuário do robô é **de serviço**, com permissão mínima.
- **Auditoria / Bacen / controles internos**: tudo que o robô fez precisa ser rastreável:
  quem (usuário do robô), quando, qual item, qual resultado, evidência. Por isso `run_id`,
  logs estruturados e relatórios guardados.
- **Ambientes**: desenvolvimento → **homologação** (dados de teste) → produção. Nunca teste em
  produção. Configuração por ambiente via `.env`/variáveis, não `if producao:` no código.
- **Sistemas legados**: muitas cooperativas usam sistemas core desktop (Delphi, .NET WinForms),
  emuladores de terminal e portais internos antigos (IE mode, iframes, popups). pywinauto e
  Selenium são os mais usados aí.
- **Horários e janelas**: processamentos noturnos, fechamento de mês, sistemas que ficam
  indisponíveis em horários específicos (o disjuntor ajuda aqui).
- **Segregação de funções**: robô que cadastra normalmente não aprova. Pergunte sobre isso.

## 11. Perguntas para a primeira semana

Sobre o ambiente (pergunte, mostra senioridade):
1. Existe um **template/framework interno** de robô? Tem um robô de referência que eu possa estudar?
2. Onde os robôs rodam? (VMs dedicadas, servidor, máquina física; Citrix?) Quem administra?
3. Como os robôs são **agendados e orquestrados**? (Agendador do Windows, Jenkins, Airflow, orquestrador próprio, ferramenta de mercado?)
4. Como são guardadas **credenciais**? Existe cofre?
5. Qual o fluxo de **Git** (branches, pull request, code review)? Tem CI?
6. Como é feito o **monitoramento** e quem recebe os alertas? Há plantão?
7. Existe ambiente de **homologação** dos sistemas que vou automatizar?
8. Como se documenta um processo antes de automatizar (PDD/SDD, mapeamento AS-IS/TO-BE)?
9. Padrões de logs e relatórios exigidos por auditoria/segurança?

Perguntas técnicas que podem fazer a você (e respostas curtas):
- *Diferença entre exceção de negócio e de sistema?* → Seção 5.
- *Como evitar `time.sleep`?* → Esperas explícitas / auto-wait por condição.
- *Elemento muda de id a cada carga, e agora?* → Outro atributo estável, texto/label vizinho, `data-testid`; nunca XPath absoluto.
- *Robô caiu no meio, o que acontece?* → Checkpoint/fila com status; reprocessa só pendentes; idempotência.
- *Como testar um robô?* → Regras puras com pytest; framework com adapters falsos (mock); ponta a ponta em homologação.
- *Selenium ou Playwright?* → Seção 6; depende do legado da empresa; Playwright é mais estável por auto-wait.
- *Quando usar PyAutoGUI?* → Só quando não há acesso aos controles (Citrix/imagem).
- *O que é SOLID? Exemplo prático?* → Seção 4 (troca de engine sem mexer no processo).

## 12. Roteiro de estudo (7 dias)

Cada dia: **ler** os arquivos, **rodar**, fazer o **exercício**. Use IA para tirar dúvidas, mas
digite o código você mesmo; é assim que a memória de Python volta.

| Dia | Ler | Rodar | Exercício |
|---|---|---|---|
| 1 | Seções 1-2, `core/models.py`, `core/exceptions.py`, `utils/` | `pytest -v` | Escreva `is_valid_cnpj()` em `utils/` com testes (dica: mesmo esquema do CPF) |
| 2 | Seção 3, `core/framework.py`, `core/process.py`, `tests/test_framework.py` | `python main.py desktop_notepad` | Adicione ao relatório o horário de início de cada item. Crie um teste novo no `test_framework.py` |
| 3 | Seção 6, `adapters/web/*`, `pages/rpa_challenge_page.py` | `rpa_challenge` com as duas engines | Com `ROBO_PLAYWRIGHT_TRACE=true`, rode e abra o trace. Depois rode `playwright codegen https://rpachallenge.com` |
| 4 | Seção 5, `processes/cadastro_local/*`, `pages/portal_pages.py` | `cadastro_local` com `ROBO_PORTAL_INSTABILIDADE=0.6` e depois com senha errada no `.env` | Nova regra: renda abaixo de R$ 1.000 → BusinessException (com teste). **Desafio:** antes de reenviar um item que deu timeout, consultar se o CPF já tem protocolo (idempotência) |
| 5 | Seção 7, `adapters/desktop/*` | `desktop_notepad` nas duas engines | Use `print_control_identifiers()` na Calculadora (`calc.exe`, backend `uia`) e faça um adapter que some dois números |
| 6 | Seção 8, `core/logger.py`, `adapters/notify/*` | Leia `logs/robo.jsonl` | Crie um `TeamsNotifier` (webhook) ou `CsvReporter` implementando a interface, registre em `factories.py`. Note que o framework não muda (O do SOLID) |
| 7 | Seções 9-13 | Tudo | Crie um **processo novo do zero** (ex.: ler uma planilha de boletos e preencher um formulário seu em `sistema_ficticio/`). Revise com o checklist abaixo |

## 13. Checklist de revisão de um robô

Antes de mandar um robô para produção (ou para code review):

- [ ] Nenhuma credencial/URL de ambiente fixa no código (tudo em config/`.env`)
- [ ] Nenhum `time.sleep` para esperar tela (só em polling curto)
- [ ] Seletores estáveis, centralizados em Page Objects
- [ ] Toda exceção classificada (Business / System / Fatal) com mensagem clara
- [ ] Login com falha → Fatal (não retentar)
- [ ] Item começa de estado conhecido; aplicações reiniciadas após erro de sistema
- [ ] Resultado validado (arquivo existe, protocolo capturado, valor gravado)
- [ ] Idempotente: rodar duas vezes não duplica nada; retoma após queda
- [ ] Evidência em erro de sistema; relatório de execução; código de saída
- [ ] Logs com `run_id`/`item_id`, sem dados pessoais
- [ ] Processos fechados no fim (`finally`), nenhum órfão
- [ ] Regras de negócio com testes automatizados
- [ ] Dependências com versão fixa em `requirements.txt`
- [ ] README com como rodar, configurar e o que fazer quando der erro
