"""Servidor local de desenvolvimento. Em produção use waitress ou gunicorn (veja o README)."""
import os

from app import criar_app

app = criar_app()

if __name__ == "__main__":
    app.run(
        port=int(os.environ.get("PORTA", 5000)),
        debug=app.config["AMBIENTE"] == "desenvolvimento" and os.environ.get("DEPURAR") == "1",
    )
