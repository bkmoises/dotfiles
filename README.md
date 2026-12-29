# Dotfiles

Instalador interativo de pacotes e configurações para Ubuntu e distribuições derivadas, com opções para o sistema principal e WSL.

```bash
python3 install.py --dry-run
python3 install.py
python3 install.py --apply-settings --dry-run
python3 install.py --apply-settings
```

Consulte o [SPEC.md](SPEC.md) para conhecer o fluxo, os manifestos e a restauração dos backups.

## Sandbox Docker para Ubuntu WSL

Use estes comandos na raiz do repositório com o Docker disponível.

```bash
docker build -t dotfiles-wsl-sandbox .
docker run --rm -it dotfiles-wsl-sandbox
```

A sessão abre o instalador no perfil **Ubuntu / WSL**, com os pacotes de integração com o Windows omitidos. Ao concluir ou cancelar o menu, você recebe um shell. Para reabrir o menu nessa sessão, use `python3 install.py --wsl-sandbox`. Selecione `bat`, `git`, `tmux` e `zsh` no instalador antes de aplicar as configurações.

```bash
python3 install.py --apply-settings --dry-run
python3 install.py --apply-settings
```

Digite `exit` para encerrar a sessão e descartar o contêiner. A imagem fica disponível para iniciar outra sessão limpa.
