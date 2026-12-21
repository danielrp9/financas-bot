# Financas Bot

## Problema que originou o projeto

Acompanhar finanças usando mais de um banco e cartão de crédito gera um atrito simples e diário: o dinheiro entra em uma conta, os gastos acontecem em outra, o limite de reserva fica em um terceiro cartão e as compras parceladas se espalham pelos meses seguintes. Para responder perguntas básicas (quanto já foi gasto no mês, onde está indo a maior parte do dinheiro, quanto ainda há de limite livre e se a fatura vai fechar no vermelho) era preciso abrir vários aplicativos bancários diferentes e somar tudo de cabeça.

Este projeto resolve isso centralizando os dados de todas as contas e cartões em um único resumo JSON (`data/resumo.json`), atualizado automaticamente na nuvem e exposto diretamente na tela inicial do celular. Sem planilha manual, sem servidor pago e sem precisar abrir aplicativo de banco toda vez que surge dúvida sobre um gasto.

---

## Como clonar e executar na prática

### 1. Criar o repositório privado
Clone ou copie este projeto para um repositório **privado** na sua conta do GitHub. Nunca deixe um repositório contendo `data/resumo.json` como público.

```bash
git clone [https://github.com/SEU_USUARIO/financas-bot.git](https://github.com/SEU_USUARIO/financas-bot.git)
cd financas-bot
```

### 2. Configurar suas regras de classificação
Edite `config/regras.json` ajustando:
* **`etiquetas`:** nomes, `tipo` (`fixo` ou `variavel`), `teto_mensal` e `palavras_chave` dos estabelecimentos que você realmente usa.
* **`limites_semaforo`:** percentuais de alerta para `amarelo` e `vermelho`.

### 3. Configurar as variáveis de ambiente
Crie um arquivo `.env` na raiz do projeto (garanta que ele esteja no `.gitignore` para nunca subir para o Git):

```env
PLUGGY_CLIENT_ID=seu_client_id
PLUGGY_CLIENT_SECRET=seu_client_secret
PLUGGY_ITEM_IDS=id_item_1,id_item_2
USE_MOCK=false
```

### 4. Executar o código localmente (teste opcional)
Ative um ambiente virtual Python, instale as dependências e execute o script principal configurado no workflow `.github/workflows/update.yml` para validar a geração do `data/resumo.json`:

```bash
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

Em seguida, rode o comando de execução definido na etapa **Executar script financeiro** do arquivo `.github/workflows/update.yml` e confirme se o arquivo `data/resumo.json` foi gerado ou atualizado localmente.

### 5. Enviar os segredos para o GitHub Actions
Envie as variáveis do `.env` para os **GitHub Secrets** do seu repositório usando a GitHub CLI (`gh`):

```bash
gh auth login
gh secret set -f .env --repo SEU_USUARIO/financas-bot
gh secret list --repo SEU_USUARIO/financas-bot
```

Confirme que os quatro nomes (`PLUGGY_CLIENT_ID`, `PLUGGY_CLIENT_SECRET`, `PLUGGY_ITEM_IDS` e `USE_MOCK`) aparecem listados. Se preferir fazer pela interface web do GitHub, cadastre manualmente em **Settings → Secrets and variables → Actions → Repository secrets**.

### 6. Validar a execução na nuvem (GitHub Actions)
1. Acesse a aba **Actions** no menu superior do repositório (não dentro de *Settings*).
2. Selecione o workflow de atualização na barra lateral esquerda.
3. Clique em **Run workflow** → **Run workflow**.
4. Aguarde a execução ficar verde e abra `data/resumo.json` para confirmar que `atualizado_em` reflete a data e a hora da execução.

### 7. Gerar o token somente leitura para o celular
1. No GitHub: **Settings → Developer settings → Personal access tokens → Fine-grained tokens → Generate new token**.
2. Em **Repository access**, selecione **Only select repositories** e marque apenas `SEU_USUARIO/financas-bot`.
3. Em **Permissions → Repository permissions**, adicione **Contents** e defina como **Read-only** (`Metadata: Read-only` é adicionado automaticamente).
4. Clique em **Generate token** e copie o valor (`github_pat_...`).

### 8. Conectar ao widget no iPhone (Scriptable)
1. Instale o app **Scriptable** na App Store.
2. Crie um novo script e cole o código do widget.
3. Preencha `GITHUB_USER`, `GITHUB_REPO` e `GITHUB_TOKEN` (com o token `github_pat_...` gerado acima).
4. Execute com **Play (▶)** para validar a prévia e depois adicione o widget do Scriptable na tela inicial do iPhone (tamanho **Grande** para contas, limites e tags com barras de teto mensal; ou **Médio** para visão compacta).

---

## Fluxograma de conexão entre as partes

O diagrama abaixo ilustra como cada peça isolada se conecta em funcionamento, desde a origem dos dados bancários na Pluggy e as variáveis criptografadas no GitHub Secrets até o processamento algorítmico e a exibição no celular:

```mermaid
flowchart TD
    %% Origem externa dos dados
    subgraph ORIGEM["1. Origem dos Dados Bancários"]
        B1["Contas Correntes (BANK)<br/>Saldos e lançamentos"]
        B2["Cartões de Crédito (CREDIT)<br/>Limites, faturas e compras"]
        B1 -->|"Open Finance"| PLUGGY["Pluggy API<br/>(agrega e padroniza os bancos)"]
        B2 -->|"Open Finance"| PLUGGY
    end

    %% Configuração e segurança
    subgraph SEGREDOS["2. Credenciais & Regras"]
        SECRETS["GitHub Secrets<br/>• PLUGGY_CLIENT_ID<br/>• PLUGGY_CLIENT_SECRET<br/>• PLUGGY_ITEM_IDS<br/>• USE_MOCK"]
        REGRAS["config/regras.json<br/>• etiquetas e palavras_chave<br/>• fallback_categorias_pluggy<br/>• teto_mensal e limites_semaforo"]
    end

    %% Orquestração na nuvem
    subgraph ACTIONS["3. Automação na Nuvem (GitHub Actions)"]
        TRIGGER["Gatilho: Cron 3x/dia<br/>ou Run workflow (manual)"]
        RUNNER["Runner Ubuntu + Python<br/>Executa script de coleta"]
        TRIGGER --> RUNNER
    end

    %% Processamento algorítmico
    subgraph CORE["4. Processamento Algorítmico (src/analyzer.py)"]
        FILTER["Filtra mês atual (YYYY-MM)<br/>e detecta parcelas futuras (regex)"]
        CLASSIFY["Classifica cada gasto:<br/>fixo / variável / ponte_cobertura / Revisar"]
        CALC["Calcula indicadores:<br/>• saldo_projetado<br/>• media_diaria_disponivel (Livre/dia)<br/>• limite_usado_percentual<br/>• semaforo (verde / amarelo / vermelho)"]
        FILTER --> CLASSIFY --> CALC
    end

    %% Persistência
    subgraph REPO["5. Repositório Privado (GitHub)"]
        JSON["data/resumo.json<br/>(commit automático pelo Actions)"]
        PAT["Fine-grained Token<br/>(Contents: Read-only)"]
    end

    %% Consumo
    subgraph CONSUMO["6. Consumo no Dispositivo"]
        IOS["iOS: Scriptable<br/>Widget Grande / Médio na tela inicial"]
        OUTROS["Alternativas (Android / Web)<br/>KWGT, Tasker, HTTP Shortcuts ou Dashboard"]
    end

    %% Conexões entre os blocos
    SECRETS -->|"Injeta variáveis de ambiente"| RUNNER
    PLUGGY -->|"Autentica via Client ID/Secret<br/>e lê contas pelos Item IDs"| RUNNER
    RUNNER -->|"Entrega contas + transações"| FILTER
    REGRAS -->|"Define tags, tetos e limites"| CLASSIFY
    REGRAS -->|"Limites amarelo/vermelho"| CALC
    CALC -->|"Gera resumo consolidado"| JSON
    JSON -->|"HTTPS GET com Authorization: Bearer"| PAT
    PAT --> IOS
    PAT --> OUTROS
```

---

## Ferramentas utilizadas além do código

O código Python sozinho só lê dados e gera um arquivo JSON. Para funcionar de ponta a ponta sem depender do computador ligado, o sistema combina quatro peças externas:

* **Pluggy (Open Finance API):** agregador responsável por conectar às instituições financeiras e padronizar saldos, limites, faturas e transações em uma única API. Foi escolhida porque elimina a necessidade de integrar individualmente com cada banco ou fazer scraping de aplicativos.
* **GitHub Actions:** executa o script Python na nuvem (cron agendado 3x ao dia e execução manual via `workflow_dispatch`) e faz o commit automático do `data/resumo.json` atualizado no próprio repositório.
* **GitHub Secrets + GitHub CLI (`gh`):** armazenam de forma criptografada as credenciais da Pluggy (`PLUGGY_CLIENT_ID`, `PLUGGY_CLIENT_SECRET`, `PLUGGY_ITEM_IDS` e `USE_MOCK`) para que o GitHub Actions rode sem expor chaves no código.
* **Fine-grained Personal Access Token (GitHub) + Scriptable (iOS):** como o repositório é privado, um token com permissão mínima (`Contents: Read-only` apenas nesse repositório) permite que o widget no iPhone leia o `data/resumo.json` diretamente via HTTPS sem expor dados bancários publicamente.

> **Sobre plataforma:** apenas a camada de exibição pronta usa o **Scriptable** (iOS). A coleta, a classificação e a publicação do `data/resumo.json` são independentes de sistema operacional e podem ser consumidas por Android (KWGT, Tasker, HTTP Shortcuts), bots ou dashboards web usando o mesmo endpoint autenticado.

---

## Integração e autenticação com a Pluggy

A autenticação na Pluggy acontece em duas etapas distintas:

1. **Credenciais da aplicação (`PLUGGY_CLIENT_ID` e `PLUGGY_CLIENT_SECRET`):** identificam o seu projeto na API da Pluggy para obtenção do token de acesso nas chamadas.
2. **Conexões bancárias (`PLUGGY_ITEM_IDS`):** cada conta ou cartão conectado via Open Finance gera um `Item ID` na Pluggy. É esse identificador que autoriza a leitura das contas (`BANK` e `CREDIT`) e das transações daquela instituição.

No fluxo em nuvem, o GitHub Actions injeta esses valores a partir dos **GitHub Secrets** (junto com `USE_MOCK=false` para uso da integração com a Pluggy, ou `USE_MOCK=true` para validação com dados fictícios). Quem clonar o projeto **precisa obrigatoriamente** cadastrar os próprios secrets no seu repositório privado, pois sem isso o workflow não consegue autenticar na Pluggy.

---

## Como a lógica é gerenciada no código

A regra de negócio fica concentrada em dois lugares: **`src/analyzer.py`** (cálculos e consolidação) e **`config/regras.json`** (classificação de gastos e tetos).

### 1. Classificação por etiquetas e fallback
Cada transação de gasto do mês atual é avaliada contra as regras do `config/regras.json`:
* **Palavras-chave (`etiquetas`):** verifica primeiro as listas de termos configuradas pelo usuário (ex.: `ifd*`, `atacarejo`, `padaria` → `Alimentação`; `academia`, `energia`, `internet`, `spotify`, `icloud` → `Gastos Fixos`). Cada etiqueta define seu `tipo` (`fixo` ou `variavel`) e um `teto_mensal` opcional.
* **Fallback da Pluggy (`fallback_categorias_pluggy`):** se nenhuma palavra-chave bater, o sistema tenta mapear a categoria original retornada pela Pluggy (ex.: `Groceries` → `Alimentação`, `Transport` → `Transporte`).
* **Revisão manual (`a_revisar`):** lançamentos que não casam com nenhuma regra caem automaticamente na etiqueta `Revisar` (`tipo: "pendente"`). Isso evita que gastos fiquem escondidos ou classificados errado e serve como lista de ajustes para refinar o `config/regras.json` (como transferências Pix para pessoas físicas).

### 2. Separação do mês atual e detecção de parcelas futuras
* **Totais mensais:** apenas transações com `data` iniciando no mês corrente (`YYYY-MM`) entram nas somas de `receitas`, `gastos_totais`, `gastos_fixos`, `gastos_variaveis` e `por_etiqueta`, evitando misturar meses anteriores.
* **Parcelas em andamento:** mesmo quando uma compra foi feita antes do mês atual, o `analyzer.py` aplica uma expressão regular (`(?:\bparc(?:ela)?\s*|\s)(\d{1,2})\s*/\s*(\d{1,2})\b`) na descrição para identificar parcelas entre `1` e `48`. Quando `total - atual > 0`, o sistema calcula `total_futuro` e deduplica pela chave `(conta_id, descricao, valor_abs)`.

### 3. Transferências de cobertura (`ponte_cobertura`)
Quando há movimentação entre contas próprias para cobrir fatura de outro cartão (ponte), a transação classificada como `ponte_cobertura` **não entra em `gastos_totais`**, evitando contagem dupla. Ela é rastreada separadamente em `ponte_em_aberto` e entra no cálculo de comprometimento.

### 4. Cálculo de folga diária (`media_diaria_disponivel`)
```text
saldo_projetado = (saldo_em_contas_corrente + receitas_do_mes) - (faturas_abertas + ponte_em_aberto)
media_diaria_disponivel = saldo_projetado / dias_restantes_no_mes (incluindo hoje)
```
Se `saldo_projetado` for menor ou igual a zero, a média diária exibida é `0.0`. O cálculo usa os dias restantes do calendário no mês atual (`ultimo_dia_mes - dia_atual + 1`).

### 5. Regras do semáforo (`semaforo`)
O status geral é definido pela pior condição atingida:
* **Vermelho:** `saldo_projetado < 0` **ou** comprometimento da receita ≥ `95.0%` (`vermelho_percentual_comprometido`) **ou** uso total de limite dos cartões ≥ `85.0%`.
* **Amarelo:** `ponte_em_aberto > 0` **ou** comprometimento da receita ≥ `75.0%` (`amarelo_percentual_comprometido`) **ou** uso total de limite ≥ `60.0%`.
* **Verde:** abaixo de todos os limites acima.

---

## Cuidados de segurança
* **Não faça commit de `.env` nem de tokens do GitHub.**
* **Use sempre token Fine-grained**, restrito a um único repositório e apenas com `Contents: Read-only`.
* **Mantenha o repositório privado** enquanto `data/resumo.json` contiver suas informações financeiras.
* Ao identificar lançamentos em `a_revisar` que pertencem a alguma categoria recorrente, adicione a palavra-chave no `config/regras.json` e execute novamente o workflow para recalcular as tags. 