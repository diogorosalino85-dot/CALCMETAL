"""Gravacao atomica de arquivos JSON (temporario na mesma pasta + os.replace).

Uma falha no meio da gravacao (queda de energia, disco cheio, processo encerrado) deixa o arquivo
anterior intacto, em vez de um JSON truncado."""
import json
import os
import shutil
import tempfile


def gravar_json(caminho, dados, backup=False, **kw):
    """Grava `dados` em `caminho` de forma atomica. backup=True copia a versao anterior para
    `caminho + '.bak'` antes de substituir. kw vai para json.dump (ex.: indent, ensure_ascii)."""
    pasta = os.path.dirname(os.path.abspath(caminho))
    os.makedirs(pasta, exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix='.' + os.path.basename(caminho) + '.', suffix='.tmp', dir=pasta)
    try:
        with os.fdopen(fd, 'w', encoding='utf-8') as f:
            json.dump(dados, f, **kw)
            f.flush()
            os.fsync(f.fileno())
        if backup and os.path.exists(caminho):
            shutil.copy2(caminho, caminho + '.bak')
        os.replace(tmp, caminho)
    except BaseException:
        try:
            os.remove(tmp)
        except OSError:
            pass
        raise
