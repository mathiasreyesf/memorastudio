#!/usr/bin/env python3
"""Gera o que o Google e as IAs leem sem executar JavaScript.

Uso (na pasta do projeto):   python3 scripts/gerar_site.py

Lê catalogo.json e site.json e (re)escreve:
  - uma página por produto (esculturas-personalizadas.html, etc.)
  - as listas de produtos e o FAQ da página inicial/produtos (entre os marcadores AUTO)
  - tags de SEO (canonical, Open Graph, dados estruturados JSON-LD)
  - sitemap.xml, robots.txt e llms.txt
Rode de novo sempre que mudar preços/textos no catalogo.json ou o endereço no site.json.
Não precisa instalar nada além do Python 3.
"""
import datetime
import html
import json
import re
import sys
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SITE = json.loads((ROOT / "site.json").read_text(encoding="utf-8"))
CAT = json.loads((ROOT / "catalogo.json").read_text(encoding="utf-8"))
CFG = CAT["config"]
BASE = SITE["site_url"].rstrip("/") + "/"
NOME = SITE["nome"]
OG = BASE + SITE["og_image"]
HOJE = datetime.date.today().isoformat()

# ---------- preços: mesma regra do site (assets/js/core.js) e do servidor (catalogo.ts) ----------
def q(d):
    return Decimal(d).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)

def acrescimo(base):
    for f in CFG["repasse_tarifas"]["faixas"]:
        if "ate" not in f or base <= Decimal(str(f["ate"])):
            return Decimal(str(f["acrescimo"]))
    raise SystemExit("repasse_tarifas.faixas sem faixa final")

def p_cartao(base):
    base = Decimal(str(base))
    return q(base + acrescimo(base))

def p_pix(cartao):
    return q(cartao * (100 - Decimal(str(CFG["desconto_pix_boleto_pct"]))) / 100)

def brl(d):
    s = f"{Decimal(d):,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
    return "R$ " + s

def preco_inicial(p):
    bases = [v["preco"] for v in p["variantes"]] if p.get("variantes") else [p["preco"]]
    return p_cartao(min(bases))

def esc(s):
    return html.escape(str(s), quote=True)

def subst(txt, p=None):
    out = (txt.replace("{prazo}", str(CFG["prazo_producao_dias"]))
              .replace("{desconto}", str(CFG["desconto_pix_boleto_pct"]))
              .replace("{parcelas}", str(CFG["parcelas_max"])))
    outros = next(x for x in CAT["produtos"] if x["id"] == "outros")
    out = out.replace("{preco_outros}", brl(preco_inicial(outros)))
    if p is not None:
        out = out.replace("{preco_este}", brl(preco_inicial(p)))
    return out

PRODS = CAT["produtos"]
H1 = lambda p: p["titulo_seo"].split(" | ")[0]
URL = lambda p: BASE + p["slug"] + ".html"

# ---------- JSON-LD ----------
def ld(obj):
    return '<script type="application/ld+json">' + json.dumps(obj, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/") + "</script>"

def ld_org():
    return {
        "@context": "https://schema.org", "@type": "OnlineStore", "name": NOME, "alternateName": [SITE["instagram_usuario"]],
        "url": BASE, "logo": BASE + "assets/img/logo-mark.png", "image": OG,
        "description": "Ateliê de impressão 3D em resina que faz peças personalizadas sob encomenda: Funko Pops, esculturas, chaveiros, porta-chaves e molduras de quadro. Envio para todo o Brasil.",
        "sameAs": [SITE["instagram"]], "areaServed": {"@type": "Country", "name": "Brasil"}, "knowsLanguage": "pt-BR",
        "contactPoint": {"@type": "ContactPoint", "contactType": "customer service", "telephone": SITE["telefone_internacional"], "availableLanguage": "pt-BR"},
    }

def ld_site():
    return {"@context": "https://schema.org", "@type": "WebSite", "name": NOME, "alternateName": [SITE["instagram_usuario"]], "url": BASE, "inLanguage": "pt-BR"}

def ld_faq(items, p=None):
    return {"@context": "https://schema.org", "@type": "FAQPage", "mainEntity": [
        {"@type": "Question", "name": i["p"], "acceptedAnswer": {"@type": "Answer", "text": subst(i["r"], p)}} for i in items]}

def ld_product(p):
    preco = preco_inicial(p)
    desc = subst(p["descricao_seo"], p)
    base = {"@context": "https://schema.org", "@type": "Product", "name": H1(p), "description": desc, "sku": p["id"], "image": [OG],
            "brand": {"@type": "Brand", "name": NOME}, "url": URL(p)}
    if p.get("variantes"):
        pr = [p_cartao(v["preco"]) for v in p["variantes"]]
        base["offers"] = {"@type": "AggregateOffer", "priceCurrency": "BRL", "lowPrice": str(min(pr)), "highPrice": str(max(pr)),
                          "offerCount": len(pr), "availability": "https://schema.org/InStock", "url": URL(p)}
    else:
        base["offers"] = {"@type": "Offer", "priceCurrency": "BRL", "price": str(preco), "availability": "https://schema.org/InStock", "url": URL(p),
                          "seller": {"@type": "Organization", "name": NOME}}
    return base

def ld_crumbs(p):
    return {"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": [
        {"@type": "ListItem", "position": 1, "name": "Início", "item": BASE},
        {"@type": "ListItem", "position": 2, "name": "Produtos", "item": BASE + "produtos.html"},
        {"@type": "ListItem", "position": 3, "name": H1(p), "item": URL(p)}]}

def ld_list():
    return {"@context": "https://schema.org", "@type": "ItemList", "itemListElement": [
        {"@type": "ListItem", "position": i + 1, "url": URL(p), "name": H1(p)} for i, p in enumerate(PRODS)]}

# ---------- blocos de HTML ----------
def seo_block(path, title, desc, kind="website", extra=None):
    url = BASE + path
    t = [f'<link rel="canonical" href="{esc(url)}">',
         '<meta name="robots" content="index,follow,max-image-preview:large">',
         f'<meta property="og:type" content="{kind}">', f'<meta property="og:site_name" content="{esc(NOME)}">', '<meta property="og:locale" content="pt_BR">',
         f'<meta property="og:title" content="{esc(title)}">', f'<meta property="og:description" content="{esc(desc)}">',
         f'<meta property="og:url" content="{esc(url)}">', f'<meta property="og:image" content="{esc(OG)}">',
         '<meta property="og:image:width" content="1200"><meta property="og:image:height" content="630">',
         f'<meta property="og:image:alt" content="{esc(NOME)}: peças personalizadas em impressão 3D de resina">',
         '<meta name="twitter:card" content="summary_large_image">', f'<meta name="twitter:title" content="{esc(title)}">',
         f'<meta name="twitter:description" content="{esc(desc)}">', f'<meta name="twitter:image" content="{esc(OG)}">']
    if SITE.get("google_site_verification"):
        t.append(f'<meta name="google-site-verification" content="{esc(SITE["google_site_verification"])}">')
    for o in (extra or []):
        t.append(ld(o))
    return "\n".join(t)

def card(p, i=0):
    from_p = preco_inicial(p)
    sub = f"lote de {p['qtd_min']}" if p.get("qtd_min") else ("3 tamanhos" if p.get("variantes") else "")
    parts = ['<div class="p-price">']
    if p.get("a_partir") or p.get("variantes"):
        parts.append("<small>a partir de</small>")
    parts.append(f"<strong>{brl(from_p)}</strong>")
    if sub:
        parts.append(f"<small>{sub}</small>")
    parts.append("</div>")
    pix = "" if p["fluxo"] == "whatsapp" else f'<p class="p-pix">ou {brl(p_pix(from_p))} no Pix ou boleto</p>'
    cta = "Pedir pelo WhatsApp" if p["fluxo"] == "whatsapp" else "Ver opções"
    return (f'<a class="p-card glow" href="{p["slug"]}.html" data-reveal><div class="p-stage"><span class="p-emoji" aria-hidden="true">{p["emoji"]}</span></div>'
            f'<div class="p-body"><h3>{esc(p["nome"])}</h3><p>{esc(p["resumo"])}</p>{"".join(parts)}{pix}<span class="p-cta">{cta}</span></div></a>')

def faq_html(items, p=None):
    return '<div class="faq">' + "".join(
        f'<details><summary>{esc(i["p"])}</summary><p>{esc(subst(i["r"], p))}</p></details>' for i in items) + "</div>"

def replace_block(text, name, content, path):
    pat = re.compile(rf"(<!--AUTO:{name}-->).*?(<!--/AUTO:{name}-->)", re.S)
    if not pat.search(text):
        sys.exit(f"Marcador AUTO:{name} não encontrado em {path}")
    return pat.sub(lambda m: m.group(1) + "\n" + content + "\n" + m.group(2), text, count=1)

def edit(path, fn):
    f = ROOT / path
    f.write_text(fn(f.read_text(encoding="utf-8"), path), encoding="utf-8")

# ---------- páginas dos produtos ----------
HEAD = """<!DOCTYPE html>
<html lang="pt-BR">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="referrer" content="strict-origin-when-cross-origin">
<meta http-equiv="Content-Security-Policy" content="default-src 'self'; script-src 'self' https://cdn.jsdelivr.net https://challenges.cloudflare.com; style-src 'self' 'unsafe-inline' https://fonts.googleapis.com; font-src https://fonts.gstatic.com; img-src 'self' data:; connect-src 'self' https://*.supabase.co https://viacep.com.br; frame-src https://challenges.cloudflare.com; base-uri 'self'; form-action 'self'; object-src 'none'">
<title>{title}</title>
<meta name="description" content="{desc}">
{seo}
<link rel="icon" type="image/png" href="assets/img/favicon.png">
<link rel="apple-touch-icon" href="assets/img/apple-touch-icon.png">
<meta name="theme-color" content="#201F20">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Fraunces:opsz,wght,SOFT@9..144,400..800,0..100&family=Inter:wght@400;500;600;700&display=swap" rel="stylesheet">
<link rel="stylesheet" href="assets/css/style.css">
<script src="assets/js/config.js"></script>
</head>
<body data-page="produtos">
<a class="skip" href="#conteudo">Pular para o conteúdo</a>
<main id="conteudo">
  <div class="wrap">
    <nav class="crumbs" aria-label="Você está em"><a href="index.html">Início</a> / <a href="produtos.html">Produtos</a> / <span>{nome}</span></nav>
    <div class="page-head" style="padding-top:18px">
      <h1>{h1}</h1>
      <p class="lead">{lead}</p>
    </div>
    <div class="price-box">
{prices}
    </div>
    <p style="margin-bottom:36px">{cta}</p>
    <div class="prose">
{texto}
    </div>
    <section class="section" style="padding-bottom:20px" aria-labelledby="como-t">
      <h2 class="section-title" id="como-t">Como pedir</h2>
      <ol class="steps">{passos}</ol>
    </section>
    <section class="section" style="padding-bottom:20px" aria-labelledby="faq-t">
      <h2 class="section-title" id="faq-t">Perguntas frequentes</h2>
      {faq}
    </section>
    <section class="section" style="padding-top:20px" aria-labelledby="rel-t">
      <h2 class="section-title" id="rel-t">Veja também</h2>
      <ul class="related">{related}</ul>
    </section>
  </div>
</main>
<script src="assets/js/core.js" defer></script>
<script src="assets/js/ui.js" defer></script>
<script src="assets/js/cart.js" defer></script>
<script src="assets/js/backend.js" defer></script>
<script src="assets/js/layout.js" defer></script>
</body>
</html>
"""

def passos(p):
    pct, parc, prazo = CFG["desconto_pix_boleto_pct"], CFG["parcelas_max"], CFG["prazo_producao_dias"]
    if p["fluxo"] == "whatsapp":
        itens = [("Chame no WhatsApp", "Conte a sua ideia e envie fotos ou desenhos de referência."),
                 ("Combine os detalhes", "A gente combina o tamanho, o prazo e o valor final com você."),
                 ("Produção e entrega", "Produzimos a peça e enviamos para o seu endereço pelos Correios.")]
    else:
        itens = [("Escolha as opções", "Selecione o tamanho e a quantidade e adicione ao carrinho."),
                 ("Descreva a peça", "Conte como você quer a peça. As fotos de referência vão pelo WhatsApp."),
                 ("Pague pela internet", f"Pix ou boleto com {pct}% de desconto, ou cartão em até {parc}x com juros."),
                 ("Receba em casa", f"Produzimos em {prazo} dias corridos e enviamos pelos Correios.")]
    return "".join(f"<li><h3>{esc(a)}</h3><p>{esc(b)}</p></li>" for a, b in itens)


def product_page(p):
    title = subst(p["titulo_seo"], p)
    desc = subst(p["descricao_seo"], p)
    pct, parc, prazo = CFG["desconto_pix_boleto_pct"], CFG["parcelas_max"], CFG["prazo_producao_dias"]
    if p["fluxo"] == "whatsapp":
        prices = (f'      <p class="big"><small style="font-size:.9rem;font-weight:500;color:var(--muted)">a partir de </small>{brl(preco_inicial(p))}</p>\n'
                  f"      <p>O valor final é combinado pelo WhatsApp, conforme o tamanho e a complexidade da peça.</p>")
        wa = f'https://wa.me/{SITE["whatsapp"]}?text=' + "Ol%C3%A1!%20Tenho%20uma%20ideia%20de%20pe%C3%A7a%20personalizada."
        cta = f'<a class="btn btn-primary" href="{wa}" target="_blank" rel="noopener noreferrer">Falar no WhatsApp</a>'
    else:
        lines = []
        if p.get("variantes"):
            for v in p["variantes"]:
                c = p_cartao(v["preco"])
                lines.append(f'      <p><strong>{esc(v["nome"])}:</strong> {brl(c)} no cartão ou <span class="pix">{brl(p_pix(c))} no Pix ou boleto</span></p>')
            prices = "\n".join(lines)
        else:
            c = preco_inicial(p)
            lead_small = "a partir de " if p.get("a_partir") else ""
            extra = ""
            if p.get("qtd_min"):
                unit = q(Decimal(str(p["preco_unidade_extra"])) * c / Decimal(str(p["preco"])))
                extra = f"      <p>Lote mínimo de {p['qtd_min']} unidades. Cada unidade acima disso custa {brl(unit)} no cartão.</p>\n"
            prices = (f'      <p class="big"><small style="font-size:.9rem;font-weight:500;color:var(--muted)">{lead_small}</small>{brl(c)}</p>\n'
                      f'      <p>no cartão, ou <span class="pix">{brl(p_pix(c))} no Pix ou boleto ({pct}% de desconto)</span></p>\n{extra}')
        prices += (f"\n      <p>Cartão em até {parc}x, com juros informados pelo Mercado Pago antes de você confirmar. Prazo de produção: {prazo} dias corridos, mais a entrega pelos Correios.</p>")
        cta = f'<a class="btn btn-primary" href="produtos.html#{p["id"]}">Escolher opções e comprar</a>'
    related = "".join(f'<li><a href="{o["slug"]}.html">{esc(o["nome"])}</a></li>' for o in PRODS if o["id"] != p["id"])
    extra_ld = [ld_product(p), ld_crumbs(p), ld_faq(p["faq"], p)]
    return HEAD.format(
        title=esc(title), desc=esc(desc), seo=seo_block(p["slug"] + ".html", title, desc, "product", extra_ld), nome=esc(p["nome"]),
        h1=esc(H1(p)), lead=esc(p["descricao"]), prices=prices, cta=cta,
        texto="\n".join(f"      <p>{esc(subst(t, p))}</p>" for t in p["texto"]), passos=passos(p), faq=faq_html(p["faq"], p), related=related)

for p in PRODS:
    (ROOT / (p["slug"] + ".html")).write_text(product_page(p), encoding="utf-8")

# ---------- index / produtos / legais ----------
IDX_T = "Memora Studio | Peças personalizadas em impressão 3D de resina"
IDX_D = "Ateliê de impressão 3D em resina: Funko Pop, esculturas, chaveiros, porta-chaves e molduras personalizados, com envio para todo o Brasil pelos Correios."
PRD_T = "Produtos personalizados em resina 3D | Memora Studio"
PRD_D = "Esculturas, Funko Pop, chaveiros, porta-chaves, molduras e pedidos personalizados em resina 3D. Veja os valores, o desconto no Pix e boleto e o parcelamento."

def idx(text, path):
    text = replace_block(text, "GRID", "".join(card(p, i) for i, p in enumerate(PRODS)), path)
    text = replace_block(text, "FAQ", faq_html(CFG["faq_geral"]), path)
    text = replace_block(text, "SEO", seo_block("", IDX_T, IDX_D, "website", [ld_org(), ld_site(), ld_faq(CFG["faq_geral"])]), path)
    text = re.sub(r"<title>.*?</title>", f"<title>{esc(IDX_T)}</title>", text, count=1)
    text = re.sub(r'<meta name="description" content=".*?">', f'<meta name="description" content="{esc(IDX_D)}">', text, count=1)
    return text
edit("index.html", idx)

def prd(text, path):
    text = replace_block(text, "GRID", "".join(card(p, i) for i, p in enumerate(PRODS)), path)
    text = replace_block(text, "SEO", seo_block("produtos.html", PRD_T, PRD_D, "website", [ld_list()]), path)
    text = re.sub(r"<title>.*?</title>", f"<title>{esc(PRD_T)}</title>", text, count=1)
    text = re.sub(r'<meta name="description" content=".*?">', f'<meta name="description" content="{esc(PRD_D)}">', text, count=1)
    return text
edit("produtos.html", prd)

for path, t, d in [("privacidade.html", "Política de Privacidade | Memora Studio", "Como a Memora Studio coleta, usa e protege os seus dados pessoais, conforme a LGPD."),
                   ("termos.html", "Termos e condições de compra | Memora Studio", "Condições de compra da Memora Studio: preços, formas de pagamento, parcelamento, prazo de produção, entrega, cancelamento e garantia.")]:
    edit(path, lambda text, pth, t=t, d=d: replace_block(text, "SEO", seo_block(pth, t, d), pth))

# ---------- sitemap, robots, llms.txt ----------
urls = [("", "1.0"), ("produtos.html", "0.9")] + [(p["slug"] + ".html", "0.8") for p in PRODS] + [("termos.html", "0.3"), ("privacidade.html", "0.3")]
(ROOT / "sitemap.xml").write_text('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n' + "".join(
    f"  <url><loc>{esc(BASE + u)}</loc><lastmod>{HOJE}</lastmod><priority>{pr}</priority></url>\n" for u, pr in urls) + "</urlset>\n", encoding="utf-8")
(ROOT / "robots.txt").write_text(f"User-agent: *\nAllow: /\n\nSitemap: {BASE}sitemap.xml\n", encoding="utf-8")

pct, parc, prazo = CFG["desconto_pix_boleto_pct"], CFG["parcelas_max"], CFG["prazo_producao_dias"]
llms = [f"# {NOME}", "",
        f"> {NOME} é um ateliê brasileiro de impressão 3D em resina que cria peças personalizadas sob encomenda: Funko Pops, esculturas, chaveiros, porta-chaves e molduras de quadro. Atende online e envia para todo o Brasil pelos Correios.", "",
        "## Produtos e valores (preço no cartão; o Pix e o boleto têm desconto)", ""]
for p in PRODS:
    c = preco_inicial(p)
    pre = "a partir de " if (p.get("a_partir") or p.get("variantes")) else ""
    pix = "" if p["fluxo"] == "whatsapp" else f"; {brl(p_pix(c))} no Pix ou boleto"
    llms.append(f"- [{H1(p)}]({URL(p)}): {subst(p['resumo'], p)}. {pre}{brl(c)}{pix}.")
llms += ["", "## Como comprar", "",
         f"- Pagamento: Pix e boleto com {pct}% de desconto; cartão em até {parc}x, com juros informados pelo Mercado Pago.",
         f"- Prazo de produção: {prazo} dias corridos, mais a entrega pelos Correios (PAC ou SEDEX, frete calculado pelo CEP).",
         "- É preciso criar uma conta para finalizar o pedido. Pedidos fora da lista são combinados pelo WhatsApp.", "",
         "## Contato", "", f"- Site: {BASE}", f"- Instagram: {SITE['instagram']} (@{SITE['instagram_usuario']})", f"- WhatsApp: {SITE['telefone_internacional']}", "",
         "## Páginas", "", f"- [Produtos]({BASE}produtos.html)", f"- [Termos de compra]({BASE}termos.html)", f"- [Política de privacidade]({BASE}privacidade.html)", ""]
(ROOT / "llms.txt").write_text("\n".join(llms), encoding="utf-8")

print(f"Gerado para {BASE}: {len(PRODS)} páginas de produto, sitemap.xml, robots.txt, llms.txt.")
