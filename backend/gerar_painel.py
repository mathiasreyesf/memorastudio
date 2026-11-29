#!/usr/bin/env python3
"""Junta cada função + a pasta _shared em UM arquivo para colar no editor do painel do Supabase.
Uso:  python3 backend/gerar_painel.py"""
import re, os
base = os.path.join(os.path.dirname(os.path.abspath(__file__)), "supabase")
fn = os.path.join(base, "functions")
def read(p): return open(os.path.join(fn, p), encoding="utf-8").read()
def sem_imports(s, manter_create=False):
    out = []
    for ln in s.split("\n"):
        if re.match(r'^import .*from "\.{1,2}/', ln): continue
        if ln.startswith("import { createClient }") and not manter_create: continue
        out.append(ln)
    return "\n".join(out)
sem_export = lambda s: re.sub(r"^export ", "", s, flags=re.M)
shared = sem_export(sem_imports(read("_shared/http.ts"), True)) + "\n" + sem_export(sem_imports(read("_shared/catalogo.ts"))) + "\n" + sem_export(sem_imports(read("_shared/frete.ts")))
head = "// ARQUIVO ÚNICO para colar no editor de Edge Functions do painel do Supabase (não precisa da CLI).\n// Gerado por backend/gerar_painel.py a partir de functions/_shared + a função.\n\n"
os.makedirs(os.path.join(base, "functions-painel"), exist_ok=True)
for name in ["frete", "criar-pedido", "mp-webhook"]:
    open(os.path.join(base, "functions-painel", name + ".ts"), "w", encoding="utf-8").write(head + shared + "\n// ===== função =====\n" + sem_imports(read(name + "/index.ts")))
print("gerado em backend/supabase/functions-painel/")
