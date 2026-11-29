# Memora Studio — loja online

Site com Início, Produtos, uma página para cada produto, Entrar/Criar conta, Minha conta, Pagamento, Termos de compra e Política de privacidade.

## Preços: como funciona

O `catalogo.json` guarda o **valor-base** de cada produto. O site soma o repasse das tarifas e mostra o resultado como o preço do produto:

- valor-base até R$ 250: **+ R$ 30**
- valor-base acima de R$ 250 e até R$ 1.000: **+ R$ 50**
- valor-base acima de R$ 1.000: **+ R$ 100**
- **Cartão:** paga o preço mostrado, à vista ou em até **10x com juros**
- **Pix e boleto:** **4% de desconto** sobre os produtos (o frete não tem desconto)

| Produto | Valor-base | Cartão | Pix ou boleto |
|---|---|---|---|
| Moldura de quadro | 199,99 | 229,99 | 220,79 |
| Chaveiros (lote de 10) | 199,99 | 229,99 | 220,79 |
| Porta-chaves | 249,99 | 279,99 | 268,79 |
| Funko Pop mini | 299,99 | 349,99 | 335,99 |
| Outros pedidos (WhatsApp) | 299,99 | 349,99 | combinado |
| Esculturas | 399,99 | 449,99 | 431,99 |
| Funko Pop padrão | 599,99 | 649,99 | 623,99 |
| Funko Pop jumbo | 1299,99 | 1399,99 | 1343,99 |

Chaveiros: cada unidade acima de 10 custa 22,99 no cartão (19,99 + o mesmo repasse proporcional).

O cálculo é feito **no site e, de novo, no servidor** (o servidor ignora qualquer preço enviado pelo navegador). Para mudar valores, regras ou o desconto, edite o `catalogo.json` (`preco`, `config.repasse_tarifas.faixas`, `config.desconto_pix_boleto_pct`, `config.parcelas_max`) e rode `python3 scripts/gerar_site.py`.

Sobre o Funko Jumbo: com o repasse de R$ 50 você pagaria cerca de R$ 17 por venda, porque a tarifa é um percentual e o repasse é fixo. Por isso existe a faixa de **R$ 100 acima de R$ 1.000**, que deixa uma sobra de cerca de R$ 30 por Jumbo, parecida com a dos outros produtos. As faixas ficam em `catalogo.json` → `config.repasse_tarifas.faixas`.

### Parcelamento com juros
O site oferece até 10x no cartão e envia esse limite ao Mercado Pago. Os **juros são calculados e mostrados pelo Mercado Pago** ao cliente, com o valor de cada parcela e o total, antes de ele confirmar. **Não ative** a opção de parcelas sem acréscimo na sua conta do Mercado Pago (em *Taxas e parcelas*, ou menu equivalente), senão o juros passa a ser pago por você.

### Limite do Mercado Pago
O Mercado Pago **não permite excluir o "Dinheiro na conta"** (saldo) do Checkout Pro. Então um cliente poderia escolher "Pix ou boleto" e pagar com saldo, ficando com o desconto. Quando isso acontece o pedido é marcado como pago, com um **alerta** na coluna `alerta` da tabela `pedidos` no Supabase, para você conferir.

## Modo demonstração (já funciona agora)
Enquanto `supabaseUrl` e `supabaseAnonKey` estiverem vazios em `assets/js/config.js`, o site roda em **modo demonstração**: contas e pedidos ficam só no navegador, o captcha é ilustrativo, o frete é simulado e nada é cobrado. Uma faixa amarela avisa. **Não divulgue para clientes nesse modo.**

## Colocando no ar de verdade

### 1. Supabase (login, banco e funções)
1. Crie uma conta em supabase.com e um projeto novo.
2. **SQL Editor → New query**, cole `backend/supabase/schema.sql` e clique em **Run**.
3. **Authentication → Sign In / Providers → Email**: deixe "Confirm email" ligado, mínimo de **8** caracteres e exija maiúscula, minúscula, número e símbolo.
4. **Authentication → URL Configuration**: *Site URL* `https://mathiasreyesf.github.io/memorastudio/` e, em *Redirect URLs*, adicione `https://mathiasreyesf.github.io/memorastudio/conta.html`.
5. **Project Settings → API**: copie a *Project URL* e a chave **anon public** para `assets/js/config.js`. **Nunca** coloque a `service_role` no site.
6. **E-mail (obrigatório para vender):** o envio de e-mails que vem pronto no Supabase serve só para testes. Ele envia apenas para a sua equipe e tem limite de poucos e-mails por hora, então seus clientes não receberiam a confirmação de cadastro nem a recuperação de senha. Em **Authentication → Emails → SMTP Settings**, ative o **Custom SMTP** com um provedor de e-mail (Brevo ou Resend têm planos gratuitos; confira os limites).

Se você **já tinha rodado uma versão anterior** do `schema.sql`, rode também:
```sql
alter table public.pedidos add column if not exists forma_pagamento text not null default 'cartao' check (forma_pagamento in ('cartao','pix_boleto'));
alter table public.pedidos add column if not exists desconto numeric(10,2) not null default 0 check (desconto >= 0);
alter table public.pedidos add column if not exists mp_payment_type text;
alter table public.pedidos add column if not exists alerta text;
revoke select on public.pedidos from authenticated;
grant select (id, numero, itens, subtotal, desconto, forma_pagamento, frete_servico, frete_valor, total, status, criado_em, endereco) on public.pedidos to authenticated;
```

### 2. Captcha (Cloudflare Turnstile)
1. Em dash.cloudflare.com → **Turnstile → Add site** (domínio do seu site).
2. Cole a **Site Key** em `turnstileSiteKey` no `config.js`.
3. No Supabase: **Authentication → Attack Protection → Enable Captcha protection**, escolha **Turnstile** e cole a **Secret Key**.

### 3. Frete (Melhor Envio)
Crie conta em melhorenvio.com.br e gere um token (comece pelo **sandbox**). O CEP de origem é um **segredo do servidor** (passo 5). Nunca escreva o CEP de origem em arquivo do projeto: o repositório é público.

### 4. Pagamento (Mercado Pago)
Em mercadopago.com.br/developers crie uma aplicação (Checkout Pro) e copie o **Access Token** (use o de teste primeiro). Leia os avisos da seção "Preços" sobre parcelas sem acréscimo e saldo.

### 5. Funções de servidor
**Opção A, pelo painel do Supabase (sem linha de comando):**
1. **Edge Functions → Secrets**: cadastre os segredos da tabela abaixo.
2. **Edge Functions → Deploy a new function → Via Editor**: nome `frete`, cole `backend/supabase/functions-painel/frete.ts` e faça o Deploy. Repita com `criar-pedido` e `mp-webhook`.
3. Na função **`mp-webhook`**, desligue **Verify JWT**. Nas outras duas, deixe ligada.

**Opção B, pela CLI:** na pasta `backend`, `supabase link --project-ref SEU_REF`, depois `supabase functions deploy frete`, `... criar-pedido` e `... mp-webhook --no-verify-jwt`.

| Segredo | Valor |
|---|---|
| `SITE_URL` | `https://mathiasreyesf.github.io/memorastudio/` |
| `ALLOWED_ORIGIN` | `https://mathiasreyesf.github.io` |
| `ORIGEM_CEP` | só os 8 números do CEP de onde o pedido sai |
| `MELHOR_ENVIO_TOKEN` | token do Melhor Envio |
| `MELHOR_ENVIO_ENV` | `sandbox` para testar, `production` para vender |
| `CONTATO_EMAIL` | seu e-mail |
| `MP_ACCESS_TOKEN` | Access Token do Mercado Pago (teste primeiro) |

Se mudar o código das funções, rode `python3 backend/gerar_painel.py` para refazer os arquivos do painel.

### 6. Atualizar o site no GitHub
Repositório: `github.com/mathiasreyesf/memorastudio`.
1. Baixe o `.zip` do projeto e **extraia**.
2. Se o repositório ainda tiver arquivos da primeira versão na raiz (`style.css`, `script.js`, `logo-mark.png`, `favicon.png`, `apple-touch-icon.png`), apague cada um (abra o arquivo → lixeira → *Commit changes*).
3. **Add file → Upload files**. Arraste **o conteúdo** da pasta extraída (não a pasta): todos os `.html`, `catalogo.json`, `site.json`, `sitemap.xml`, `robots.txt`, `llms.txt`, `README.md` e as pastas `assets`, `scripts` e `backend`.
4. Mensagem "nova loja" → **Commit changes**.
5. Espere 1 a 2 minutos (acompanhe em **Actions**), abra o site e use **Ctrl + F5**. Se o deploy falhar com "Deployment failed", use **Re-run jobs**. Confirme em **Settings → Pages** que a origem é a branch `main`, pasta `/ (root)`.
6. Para editar um arquivo depois: abra no GitHub → lápis → *Commit changes*.

### 7. Ligar o login real e preencher seus dados
Edite `assets/js/config.js` no GitHub: `supabaseUrl`, `supabaseAnonKey`, `turnstileSiteKey` e **`empresa`** (nome, CPF/CNPJ, endereço e e-mail do vendedor, que a lei exige em loja virtual e aparecem no rodapé e nas páginas legais).

**Sem CNPJ:** use o seu nome completo em `nome` e o seu CPF em `documento` (o Decreto 7.962/2013 pede nome e CPF ou CNPJ, quando houver). A lei também pede o **endereço físico e eletrônico** em local de destaque. Isso aparece publicamente no site, então decida com calma qual endereço usar (um contador ou advogado pode orientar, e abrir um MEI costuma ser o caminho mais simples para vender com frequência). O CEP de origem do frete continua sendo segredo do servidor, mas se você publicar o endereço completo ele deixa de ser sigiloso na prática. A faixa amarela some sozinha.

### 8. Teste antes de vender
Criar conta e confirmar o e-mail, adicionar produto, calcular frete, pagar uma vez no **Pix** e uma no **cartão** (com os dados de teste do Mercado Pago), ver o pedido virar **Pago** em *Minha conta → Meus pedidos*. Só depois troque para os tokens de produção.

## Aparecer no Google e nas IAs

**O que já está feito no código:**
- Conteúdo em HTML puro (robôs de IA geralmente não executam JavaScript): produtos, preços, perguntas frequentes e texto sobre a Memora Studio.
- Uma página para cada produto, com título e descrição próprios, dados estruturados (Product, FAQ, Organization) e imagem de compartilhamento.
- `sitemap.xml`, `robots.txt` e `llms.txt` (resumo do negócio para IAs; é uma convenção recente e **não há garantia** de que cada IA o leia).

**O que só você pode fazer (e é o que mais pesa):**
1. **Domínio próprio** (ex.: memorastudio.com.br). Em `usuario.github.io/memorastudio/` o `robots.txt` não é lido pelos robôs (só vale na raiz do domínio) e o nome da marca fica fraco. Depois de comprar o domínio, aponte-o para o GitHub Pages, ajuste `site_url` em `site.json`, rode `python3 scripts/gerar_site.py` e atualize `SITE_URL` e as URLs do Supabase.
2. **Google Search Console** (search.google.com/search-console): adicione o site, copie o código de verificação para `google_site_verification` em `site.json`, rode o gerador, envie e confirme. Depois, em *Sitemaps*, envie `sitemap.xml`.
3. **Fotos reais** das peças no lugar dos emojis (com texto alternativo). É o que mais faz diferença para buscas por imagem e para convencer quem compra.
4. **Instagram** @memorastudio.3d com o link do site na bio, e o Instagram linkando para as páginas dos produtos. Quanto mais sites e perfis confiáveis citarem a Memora Studio, melhor.
5. **Avaliações e conteúdo:** peça avaliações de clientes, publique antes/depois e novidades.

Ninguém consegue garantir a posição no Google nem ser citado por uma IA. O nome "Memora" é usado por muitos outros produtos, então vale sempre aparecer como "Memora Studio" (e @memorastudio.3d) para criar uma marca própria.

## Mudando preços e textos
Tudo está em `catalogo.json`. Depois de editar, rode `python3 scripts/gerar_site.py` (precisa do Python 3, sem instalar nada). Ele atualiza as páginas de produto, as listas, o sitemap e o `llms.txt`.

## Segurança: o que já está feito
- Senha com mínimo de 8 caracteres, maiúscula, minúscula, número e símbolo; o servidor guarda só o hash.
- Sugestões de senha geradas no navegador com `crypto.getRandomValues`.
- Captcha no login, cadastro e recuperação de senha.
- CPF validado no site e no banco; aparece mascarado na conta.
- Cada cliente só lê os próprios dados (RLS) e só vê as colunas necessárias dos pedidos.
- **Preço, desconto e frete são recalculados no servidor.** O webhook do Mercado Pago reconsulta o pagamento e nunca aceita valor menor que o pedido.
- Política de conteúdo (CSP), proteção contra clickjacking e nenhum dado de cliente inserido como HTML.

## Custos
| Item | Custo |
|---|---|
| GitHub Pages | grátis em repositório público |
| Supabase | plano Free US$ 0; Pro US$ 25/mês |
| Cloudflare Turnstile | grátis |
| Melhor Envio | cadastro e API grátis; você paga a etiqueta ao postar |
| Mercado Pago | sem mensalidade; Pix 0,99%, cartão de 3,98% a 4,98% conforme o prazo para receber, boleto R$ 3,99 |
| E-mail (SMTP) | provedores têm plano grátis, conforme o volume |
| Domínio próprio | cobrado por ano |

**Plano Free do Supabase:** projetos sem atividade por 7 dias são pausados e não há backup automático. Valores conferidos em novembro de 2026; confirme nos sites oficiais.

## Pendências suas
- Preencher `empresa` em `config.js` (CPF/CNPJ, endereço, e-mail).
- Revisar os **Termos** e a **Política de Privacidade** com um profissional (são textos-base).
- Status do pedido além de "Pago" (em produção, enviado, entregue) são alterados por você no painel do Supabase (*Table Editor → pedidos*).
