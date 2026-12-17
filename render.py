#!/usr/bin/env python3
"""Inserisce data.json in un template e scrive la pagina.
Uso: python3 render.py data.json out.html [template.html]"""
import sys, pathlib
here = pathlib.Path(__file__).parent
tpl = sys.argv[3] if len(sys.argv) > 3 else str(here / "template.html")
data = pathlib.Path(sys.argv[1]).read_text(encoding="utf-8").replace("</", "<\\/")
html = pathlib.Path(tpl).read_text(encoding="utf-8").replace("/*DATA*/", data)
pathlib.Path(sys.argv[2]).write_text(html, encoding="utf-8")
