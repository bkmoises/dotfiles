export HISTFILESIZE=100002
export HISTSIZE=100000
export _ZO_DOCTOR=0
export CAVEMAN_STATUSLINE_SAVINGS=0

export EDITOR=nvim
export PYENV_ROOT="$HOME/.pyenv"
export download="/mnt/c/Users/MoisesAndrade/Downloads"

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
