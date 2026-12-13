# Spec do repositório de dotfiles

## Objetivo

Versionar configurações e preferências pessoais para reproduzir um ambiente de trabalho a partir de um clone do repositório. O instalador deve permitir aplicar os pacotes e as configurações de que cada máquina precisa, com uma prévia das mudanças e uma forma de recuperar arquivos substituídos.

A primeira etapa instala pacotes via APT no Ubuntu e em distribuições derivadas, tanto no sistema principal quanto em WSL. A instalação no Arch Linux fica para uma segunda etapa. O menu dessa distribuição continua disponível para simulação.

## Executar o instalador

Em um terminal interativo com Python 3.10 ou mais recente e o módulo padrão `curses`, rode `python3 install.py` na raiz do repositório. Os pacotes aparecem em ordem alfabética e começam marcados. Use ↑/↓ ou J/K para navegar, Espaço ou H para alternar um pacote, T ou L para alternar todos, Enter para revisar a seleção e Esc para voltar ou sair. Na revisão, escolha **Instalar selecionados** para aplicar. Use `python3 install.py --dry-run` para revisar a seleção sem instalar.

Edite [`packages/base.txt`](packages/base.txt) para mudar a lista compartilhada entre Ubuntu nativo e WSL. Use uma linha no formato `nome-apt | descrição` por pacote. Linhas vazias e linhas iniciadas com `#` são ignoradas.

A lista [`packages/desktop.txt`](packages/desktop.txt) usa o mesmo formato e está disponível no Ubuntu do sistema principal. O Discord usa o `.deb` oficial, o Spotify usa Snap e requer `snapd`, e os demais aplicativos usam os repositórios APT configurados. O Ubuntu oferece Ghostty por APT a partir da versão 26.04.

Os instaladores externos estão em `packages/extras.txt` e `extras.py`. Node.js, Neovim, FZF e Yazi usam os binários oficiais para x86-64 ou ARM64, instalados em `~/.local/share/dotfiles-tools`, com comandos em `~/.local/bin`. Frogmouth usa um ambiente virtual Python e Herdr usa seu instalador oficial. Inclua `~/.local/bin` no início do PATH para priorizar essas versões. Execute novamente para atualizar os binários externos e o Frogmouth. O Herdr já instalado é preservado. Para adicionar um novo instalador externo, registre seu identificador e descrição no manifesto e implemente a instalação em `extras.py`.

O instalador usa o APT com os repositórios já configurados e solicita privilégios administrativos quando necessário. A lista inclui pacotes de `main`, `universe` e `multiverse`. A disponibilidade depende da versão do Ubuntu e dos componentes habilitados. Se algum pacote falhar, o instalador grava a lista em um arquivo em `/tmp`, mostra o caminho no resumo e termina com código 1 depois das demais tentativas.

## Como acompanhar o trabalho

- Cada entrega tem um ID para referência em commits, issues e pull requests. Use o próximo ID disponível ao adicionar uma entrega e registre suas dependências quando houver.
- Marque `[x]` em cada subtarefa concluída. Se uma tarefa estiver bloqueada, registre o motivo junto ao item correspondente.
- Marque o item de aceite para concluir a entrega. Registre o ambiente e os comandos usados na validação junto à entrega ou no pull request.

## Entregas iniciais

### DF-01 · Criar o fluxo inicial de instalação

- [x] Criar `install.py` com menu de terminal, ajuda de uso e navegação por setas, Enter e Esc.
- [x] Perguntar a distribuição (Ubuntu ou Arch Linux) e o ambiente (sistema principal ou WSL).
- [x] Exibir um plano para cada combinação com o ambiente selecionado e o gerenciador previsto, APT ou pacman.

- [x] **Aceite.** `python3 install.py --help` funciona. Em um pseudoterminal Linux, os quatro fluxos mostram o plano esperado, com retorno e cancelamento pelo teclado. O simulador pode ser iniciado de outro diretório e apenas exibe o plano.

### DF-02 · Incluir pacotes gerais

Depende de DF-01.

- [x] Registrar os 30 pacotes do Ubuntu e suas descrições em um manifesto compartilhado entre sistema principal e WSL.
- [x] Permitir seleção individual e em lote pelo teclado e pedir confirmação antes de instalar.
- [x] Identificar os pacotes já instalados, tentar individualmente os demais e relatar falhas ao final.
- [x] Conferir os 30 nomes nos índices do Ubuntu 26.04 LTS e executar `apt-get -s` para cada pacote.

- [x] **Aceite.** Validar a seleção nos dois fluxos Ubuntu com pseudoterminal e testar, com comandos simulados, que uma falha não interrompe os demais pacotes e que pacotes presentes são ignorados.
- [ ] Validar a instalação ponta a ponta em um Ubuntu limpo e repetir o fluxo para confirmar o estado final.

### DF-03 · Incluir pacotes específicos

Depende de DF-01 e DF-02.

- [ ] Definir perfis opcionais por finalidade, como desenvolvimento, com um manifesto por perfil em `packages/profiles/`.
- [ ] Permitir selecionar um perfil explicitamente e combinar seus pacotes com a base sem duplicatas.

- [ ] **Aceite.** A execução padrão aplica a base. Uma execução com o perfil selecionado inclui também os pacotes desse perfil.

### DF-04 · Incluir configurações de aplicações e preferências

Depende de DF-01. Para cada aplicação que precise ser instalada, registre a dependência do pacote em DF-02 ou DF-03.

- [ ] Inventariar configurações e preferências de usuário em `config/` e mapear cada arquivo ao seu destino em `$HOME` ou `$XDG_CONFIG_HOME`, conforme a aplicação.
- [ ] Incorporar a configuração de `add-too-path` quando a configuração do shell for migrada, usando `$HOME/.local/bin` como caminho portátil.
- [ ] Aplicar os arquivos com um mapeamento explícito. Mostrar conflitos na prévia, preservar arquivos existentes antes de substituí-los e documentar como restaurá-los.

- [ ] **Aceite.** Em um diretório pessoal temporário com um arquivo preexistente, a instalação preserva uma cópia, aplica a configuração e pode ser repetida sem gerar novos backups para conteúdo idêntico.

### DF-05 · Incluir definições do sistema

Execute `python3 install.py --apply-settings --dry-run` para revisar os destinos e `python3 install.py --apply-settings` para aplicar. As configurações ficam vinculadas ao clone, os complementos são copiados e os executáveis de `bin/` são instalados em `/usr/bin`. O comando instala FiraCode Nerd Font 3.5.1 e atualiza o cache do Fontconfig.

Cada execução mostra o diretório de backup em `~/.local/state/dotfiles/backups/`. Para restaurar um arquivo, remova o link ou a cópia aplicada e recoloque a entrada correspondente do backup no destino mostrado na prévia. No Pop!_OS, execute `dconf reset -f /` seguido de `dconf load / < CAMINHO_DO_BACKUP/dconf.ini` para restaurar o estado anterior do dconf na sua sessão.

A aplicação também define Zsh como shell de login da conta atual, prepara Oh My Zsh e Zinit, instala os temas Catppuccin Mocha de btop e bat, e executa o TPM para os plugins declarados na configuração do tmux. Se o shell mudar, o backup registra o caminho anterior em `login-shell`. Use `chsh -s` com esse caminho para restaurá-lo.

O diretório inteiro do Neovim é preservado no backup antes de ser substituído pelo link para `nvim/`. Os arquivos do Zsh e do tmux também usam links para o repositório. O tema Catppuccin e o TPM fornecidos em `tmux/.tmux/plugins/` são copiados para `~/.tmux/plugins/` antes de o TPM instalar os plugins declarados.

Depende de DF-01.

- [ ] Inventariar as definições de escopo global, como serviços e arquivos em `/etc`, e organizá-las em `system/` com destino e plataforma documentados.
- [ ] Criar uma etapa opcional que mostre as mudanças previstas, solicite privilégios quando necessários e documente como restaurar as definições anteriores.

- [ ] **Aceite.** O fluxo padrão preserva as definições globais. Na distribuição suportada, a etapa opcional mostra o plano sem aplicar mudanças no modo de prévia e pode ser aplicada e revertida em uma máquina descartável.

### DF-06 · Incluir configurações de agentes de IA

Depende de DF-04. Se a instalação de um agente fizer parte da entrega, registre-a também em DF-03.

- [ ] Identificar as configurações portáteis de cada agente, como instruções, preferências e modelos de configuração, e mapear seus destinos a partir de `agents/`.
- [ ] Definir quais valores serão fornecidos localmente. Versionar exemplos com placeholders e excluir credenciais, sessões e históricos do fluxo de importação.
- [ ] Revisar a instrução de atualização do Codex em `arquivos-atualizacao.txt` ao definir se ela continuará manual ou fará parte de um perfil.

- [ ] **Aceite.** Em um diretório pessoal temporário, a configuração de um agente fica disponível no destino esperado, e os arquivos versionados podem ser compartilhados sem expor dados privados.
