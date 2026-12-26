"""
CalcMetal - abre a interface numa janela propria (sem navegador, sem barra de endereco).
Usa o mesmo servidor local de servidor.py; ao fechar a janela, o programa encerra.
Se a janela nao puder ser criada (ex.: sem WebView2), abre no navegador padrao; o servidor fica no ar
ate o usuario fechar a mensagem de aviso.
"""
import os, sys, threading, traceback, webbrowser

RAIZ = os.path.dirname(os.path.abspath(__file__))
LOG = os.path.join(RAIZ, 'janela_erro.log')


def main():
    import servidor
    srv, url = servidor.criar_servidor()
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    try:
        import webview
        # Downloads (salvar modelo/relatorio) abrem a caixa "Salvar como" do Windows.
        webview.settings['ALLOW_DOWNLOADS'] = True
        # Links/pop-ups (ex.: relatorio para imprimir) abrem no navegador padrao.
        webview.settings['OPEN_EXTERNAL_LINKS_IN_BROWSER'] = True
        servidor.JANELA = webview.create_window('CalcMetal', url, width=1400, height=900, min_size=(900, 600),
                                                maximized=True, confirm_close=False, text_select=True)   # Salvar como / Abrir do Windows
        webview.start(private_mode=False)  # private_mode=False: guarda preferencias (localStorage) entre sessoes
    except Exception:
        with open(LOG, 'w', encoding='utf-8') as f:
            traceback.print_exc(file=f)
        servidor.JANELA = None
        try:
            aberto = webbrowser.open(url)
        except Exception:
            aberto = False
        if aberto:
            avisar('Nao foi possivel abrir a janela do CalcMetal; a interface foi aberta no navegador.\n\n'
                   'Feche esta mensagem para ENCERRAR o CalcMetal.\nDetalhes em janela_erro.log.', 0x40)
        else:
            avisar('Nao foi possivel abrir a janela do CalcMetal.\n\n'
                   'Use "abrir_no_navegador.bat".\nDetalhes em janela_erro.log.')
    srv.shutdown()
    servidor.liberar_url(url)


def avisar(msg, icone=0x10):
    try:
        import ctypes
        ctypes.windll.user32.MessageBoxW(None, msg, 'CalcMetal', icone)
    except Exception:
        print(msg)


if __name__ == '__main__':
    try:
        main()
    except Exception:
        with open(LOG, 'w', encoding='utf-8') as f:
            traceback.print_exc(file=f)
        raise
