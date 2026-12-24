"""Tira os prints do README (docs/img) com o Chrome sem janela.

    python scripts/popular_banco.py --zerar
    python run.py                        # em outro terminal
    python scripts/gerar_prints.py       # PORTA diferente de 5000: defina PORTA
"""
import base64
import json
import os
import shutil
import socket
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

from websockets.sync.client import connect

from popular_banco import ADMIN, SENHA

SAIDA = Path(__file__).resolve().parent.parent / "docs" / "img"
URL = f"http://127.0.0.1:{os.environ.get('PORTA', 5000)}"
CHROMES = (r"C:\Program Files\Google\Chrome\Application\chrome.exe",
           shutil.which("chromium"), shutil.which("google-chrome"))


class Navegador:
    def __init__(self):
        with socket.socket() as s:
            s.bind(("127.0.0.1", 0))
            porta = s.getsockname()[1]
        self.perfil = tempfile.mkdtemp(prefix="prints-")
        exe = next((c for c in CHROMES if c and Path(c).exists()), None)
        if not exe:
            sys.exit("Chrome não encontrado.")
        self.processo = subprocess.Popen(
            [exe, "--headless=new", f"--remote-debugging-port={porta}",
             f"--user-data-dir={self.perfil}", "--hide-scrollbars", "--no-first-run",
             "--lang=pt-BR", "about:blank"],
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        for _ in range(100):
            try:
                abas = json.load(urllib.request.urlopen(f"http://127.0.0.1:{porta}/json", timeout=2))
                alvo = next(a["webSocketDebuggerUrl"] for a in abas if a["type"] == "page")
                break
            except Exception:
                time.sleep(0.2)
        self.ws = connect(alvo, max_size=None)
        self.n = 0

    def cmd(self, metodo, **params):
        self.n += 1
        self.ws.send(json.dumps({"id": self.n, "method": metodo, "params": params}))
        while True:
            r = json.loads(self.ws.recv())
            if r.get("id") == self.n:
                return r.get("result", {})

    def js(self, codigo):
        return self.cmd("Runtime.evaluate", expression=codigo,
                        returnByValue=True)["result"].get("value")

    def tamanho(self, largura, altura):
        self.cmd("Emulation.setDeviceMetricsOverride", width=largura, height=altura,
                 deviceScaleFactor=1, mobile=largura < 600)

    def ir(self, caminho):
        self.cmd("Page.navigate", url=URL + caminho)
        time.sleep(1.2)

    def foto(self, nome, rolar_ate=None):
        if rolar_ate:
            self.js(f"document.querySelector({json.dumps(rolar_ate)}).scrollIntoView()")
            time.sleep(0.3)
        dados = self.cmd("Page.captureScreenshot", format="png")["data"]
        (SAIDA / f"{nome}.png").write_bytes(base64.b64decode(dados))
        print("ok", nome, self.js("location.pathname"))

    def entrar(self, email):
        self.cmd("Network.clearBrowserCookies")
        self.ir("/entrar")
        self.js(f"document.querySelector('[name=email]').value={json.dumps(email)};"
                f"document.querySelector('[name=senha]').value={json.dumps(SENHA)};"
                "document.querySelector('main form').submit()")
        time.sleep(1.5)

    def fechar(self):
        self.ws.close()
        self.processo.terminate()
        self.processo.wait(10)
        shutil.rmtree(self.perfil, ignore_errors=True)


def main():
    SAIDA.mkdir(parents=True, exist_ok=True)
    nav = Navegador()
    try:
        nav.tamanho(1280, 800)
        nav.ir("/")
        nav.foto("01-inicio")
        nav.ir("/entrar")
        nav.foto("02-login")
        nav.ir("/cadastrar")
        nav.foto("03-cadastro")
        nav.entrar("ana@horizonte.test")
        nav.foto("04-painel")
        preferencias = {"tema": "escuro", "idioma": "en"}
        for nome, valor in preferencias.items():
            nav.cmd("Network.setCookie", name=nome, value=valor, url=URL)
        nav.ir("/painel")
        nav.foto("12-painel-escuro-en")
        for nome in preferencias:
            nav.cmd("Network.deleteCookies", name=nome, url=URL)
        nav.ir("/painel")
        editar = nav.js("[...document.querySelectorAll('a')].filter(a=>a.textContent==='Editar')"
                        ".pop().getAttribute('href')")
        link = nav.js("[...document.querySelectorAll('.copiar input')].pop().value")
        nav.ir(editar)
        nav.foto("05-editor", ".secao-editor")
        nav.foto("06-tipos-de-pergunta", ".tipos")
        nav.ir(editar.replace("/editor", "/respostas"))
        nav.foto("08-relatorios", ".graficos")
        nav.ir("/perfil")
        nav.foto("10-perfil")
        nav.ir("/plano")
        nav.foto("09-plano")
        nav.tamanho(390, 800)
        nav.cmd("Network.clearBrowserCookies")
        nav.ir("/f/" + link.rsplit("/f/", 1)[1])
        nav.foto("07-formulario-celular")
        nav.tamanho(1280, 800)
        nav.entrar(ADMIN)
        nav.foto("11-admin")
    finally:
        nav.fechar()


if __name__ == "__main__":
    main()
