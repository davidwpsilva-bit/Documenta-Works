"""Native bootstrap with friendly progress; account configuration uses local browser UI."""

from contextlib import nullcontext
from pathlib import Path
import queue
import threading

from bootstrap_install import install, open_browser

LABELS = {
    1: "Conferindo seu computador",
    2: "Preparando o Documenta Works",
    3: "Instalando os componentes da busca",
    4: "Conferindo se está tudo pronto",
    5: "Concluindo a instalação",
    6: "Preparando sua ferramenta de IA",
    7: "Continue na tela de conexão que abrimos",
}
TIPS = (
    "Você pode continuar outras atividades. Mantenha esta janela aberta.",
    "Separe o link da pasta do Google Drive que deseja consultar.",
    "Pense em uma pergunta para testar, como: onde encontro a apresentação de início de um cliente?",
)


class Progress:
    enabled = True

    def __init__(self, events):
        self.events = events
        self.cancelled = threading.Event()

    def step(self, index, message=None):
        if self.cancelled.is_set():
            raise KeyboardInterrupt()
        self.events.put(("step", LABELS[index]))

    def message(self, text):
        pass

    def skip(self, index):
        pass

    def warning(self, index):
        pass

    def complete(self, index):
        pass

    def paused(self):
        return nullcontext()

    def on_url(self, url):
        self.events.put(("url", url))


def main():
    import argparse

    parser = argparse.ArgumentParser(description="Instalador visual Documenta Works")
    parser.add_argument("--context", type=Path)
    args = parser.parse_args()
    import tkinter as tk
    from tkinter import ttk

    root = tk.Tk()
    root.title("Documenta Works")
    root.geometry("620x520")
    root.minsize(560, 480)
    root.configure(bg="#070c16")
    events = queue.Queue()
    progress = Progress(events)
    state = {"busy": False, "url": "", "tip": 0}
    header = tk.Frame(root, bg="#0d1526", highlightthickness=1, highlightbackground="#1e293b")
    header.pack(fill="x")
    tk.Label(
        header,
        text="⚡ Documenta Works",
        font=("Segoe UI", 19, "bold"),
        fg="#f8fafc",
        bg="#0d1526",
        padx=30,
        pady=20,
    ).pack(anchor="w")
    body = tk.Frame(root, bg="#070c16", padx=30, pady=24)
    body.pack(fill="both", expand=True)
    title = tk.StringVar(value="Vamos preparar sua busca")
    detail = tk.StringVar(
        value="Instala o agente e o conector do Drive nas suas IAs, para usar em qualquer projeto. Preserva seus outros ajustes. Precisamos de internet; depois você conecta o Google."
    )
    tk.Label(
        body,
        textvariable=title,
        font=("Segoe UI", 17, "bold"),
        fg="#f0f6ff",
        bg="#070c16",
        anchor="w",
        justify="left",
        wraplength=520,
    ).pack(fill="x")
    bar = ttk.Progressbar(body, mode="indeterminate")
    bar.pack(fill="x", pady=(22, 16))
    tk.Label(
        body,
        textvariable=detail,
        font=("Segoe UI", 11),
        fg="#94a3b8",
        bg="#070c16",
        anchor="w",
        justify="left",
        wraplength=520,
    ).pack(fill="x")

    def worker():
        def consent(prompt):
            if not prompt.startswith("Autoriza preparar"):
                raise RuntimeError("Dados interativos pertencem à tela de conexão.")
            return "s"  # Granted by the visible Install button and description.

        try:
            code = install(
                Path(__file__).resolve().parent,
                input_fn=consent,
                output_fn=progress.message,
                progress=progress,
                web=True,
                context=args.context,
            )
            error_detail = None
        except KeyboardInterrupt:
            code = 130
            error_detail = None
        except Exception as exc:
            from bootstrap_install import InstallerError

            code = 1
            error_detail = str(exc) if isinstance(exc, InstallerError) else None
        events.put(("finished", (code, error_detail)))

    def start():
        state["busy"] = True
        primary.configure(state="disabled")
        bar.start(12)
        title.set("Preparando o Documenta Works")
        detail.set(TIPS[0])
        threading.Thread(target=worker, daemon=True).start()

    def reopen():
        if state["url"]:
            open_browser(state["url"])

    controls = tk.Frame(body, bg="#070c16")
    controls.pack(side="bottom", fill="x", pady=(16, 0))
    primary = tk.Button(
        controls,
        text="Instalar e continuar",
        command=start,
        bg="#0284c7",
        fg="white",
        activebackground="#2563eb",
        activeforeground="white",
        font=("Segoe UI", 11, "bold"),
        padx=18,
        pady=10,
        relief="flat",
    )
    primary.pack(side="left")
    link = tk.Button(
        controls,
        text="Abrir tela de conexão",
        command=reopen,
        bg="#1e293b",
        fg="#e2e8f0",
        font=("Segoe UI", 10),
        padx=12,
        pady=10,
        relief="flat",
    )

    def close():
        if state["busy"]:
            progress.cancelled.set()
            title.set("Encerrando com segurança")
            detail.set("Aguarde a etapa atual terminar. O que já estava instalado será preservado.")
        else:
            root.destroy()

    tk.Button(
        controls,
        text="Fechar",
        command=close,
        bg="#1e293b",
        fg="#cbd5e1",
        font=("Segoe UI", 10),
        padx=12,
        pady=10,
        relief="flat",
    ).pack(side="right")
    root.protocol("WM_DELETE_WINDOW", close)

    def poll():
        try:
            while True:
                kind, value = events.get_nowait()
                if kind == "step":
                    title.set(value)
                elif kind == "url":
                    state["url"] = value
                    title.set("Sua tela de conexão está aberta")
                    detail.set(
                        "Continue no navegador para conectar sua conta e escolher a pasta. Se a tela não abriu, use o botão abaixo."
                    )
                    link.pack(side="left", padx=8)
                elif kind == "finished":
                    code, error_detail = value if isinstance(value, tuple) else (value, None)
                    state["busy"] = False
                    bar.stop()
                    link.configure(state="disabled")
                    title.set(
                        {
                            0: "Preparação concluída",
                            2: "Precisamos conferir sua ferramenta de IA",
                            130: "Configuração encerrada",
                        }.get(code, "Não conseguimos concluir agora")
                    )
                    detail.set(
                        error_detail
                        or "Se concluiu a conexão no navegador, siga as instruções de lá para abrir sua IA. Se houve falha, peça à TI para conferir o diagnóstico. Sua configuração anterior foi preservada quando disponível."
                    )
        except queue.Empty:
            pass
        root.after(150, poll)

    def tip():
        if state["busy"] and not state["url"] and not progress.cancelled.is_set():
            state["tip"] = (state["tip"] + 1) % len(TIPS)
            detail.set(TIPS[state["tip"]])
        root.after(8000, tip)

    poll()
    tip()
    root.mainloop()


if __name__ == "__main__":
    try:
        main()
    except Exception:
        import sys

        text = "Não foi possível abrir a janela. Peça à TI para conferir Python 3.12 com Tk. A alternativa é Install-DocumentaWorks.ps1 --web."
        if sys.platform == "win32":
            import ctypes

            ctypes.windll.user32.MessageBoxW(None, text, "Documenta Works", 0x10)
        else:
            print(text)
