# ENV
## GENERAL
export EDITOR=nvim
export _ZO_DOCTOR=0
export HISTFILESIZE=100002
export HISTSIZE=100000

## STACKS
export NVM_DIR="$HOME/.nvm"
export PYENV_ROOT="$HOME/.pyenv"

## IA
export CAVEMAN_STATUSLINE_SAVINGS=0

## WINDOWS
export USER_DIR="/mnt/c/Users/MoisesAndrade"
export DOWNLOADS="$USER_DIR/Downloads"
export OFFICE="/mnt/c/Program\ Files/Microsoft\ Office/root/Office16"

# PATH
export PATH="$HOME/.hunk/bin:$PATH"
export PATH="$HOME/.local/bin:$PATH"
export PATH="$HOME/.cargo/bin:$PATH"
export PATH="/usr/bin:$PATH"

typeset -U path
dotfiles_path=()
for dotfiles_dir in "$HOME/.local/bin" "$HOME/.cargo/bin" "$HOME/.profile" \
  "$HOME/anaconda3/bin" "$HOME/.local/bin/claude" "$HOME/.local/bin/copilot" \
  /usr/bin/lua /usr/bin/luarocks "$HOME/.local/scripts"; do
  if [[ -d "$dotfiles_dir" ]]; then
    dotfiles_path+=("$dotfiles_dir")
  fi
done
path=("${dotfiles_path[@]}" "${path[@]}")
unset dotfiles_dir dotfiles_path
