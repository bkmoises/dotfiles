"""Aplica definições do repositório com backups por execução."""

import os
from pathlib import Path
import platform
import pwd
import shutil
import subprocess
import tempfile
import zipfile

from extras import download


ROOT = Path(__file__).resolve().parent
FONT_URL = "https://github.com/ryanoasis/nerd-fonts/releases/download/v3.5.1/FiraCode.zip"
FONT_DIR = Path("/usr/local/share/fonts/FiraCode-Nerd-Font")
SYSTEM_BIN = Path("/usr/bin")


def settings_paths():
    home = Path.home()
    config = Path(os.environ.get("XDG_CONFIG_HOME") or home / ".config")
    data = Path(os.environ.get("XDG_DATA_HOME") or home / ".local/share")
    zdot = Path(os.environ.get("ZDOTDIR") or home)
    tmux_config = ROOT / "tmux/.tmux.conf"
    xdg_tmux_config = config / "tmux/tmux.conf"
    links = {
        ROOT / "alacritty/alacritty.toml": config / "alacritty/alacritty.toml",
        ROOT / "btop/btop.conf": config / "btop/btop.conf",
        ROOT / "flamehot/flameshot.ini": config / "flameshot/flameshot.ini",
        ROOT / "ghostty/config.ghostty": config / "ghostty/config.ghostty",
        ROOT / "herdr/config.toml": config / "herdr/config.toml",
        ROOT / "herdr/herdr-nvim": config / "herdr/herdr-nvim",
        config / "herdr/herdr-nvim": config / "herdr-nvim",
        ROOT / "hunk/config.toml": config / "hunk/config.toml",
        ROOT / "qBittorrent/qBittorrent.conf": config / "qBittorrent/qBittorrent.conf",
        ROOT / "nvim": config / "nvim",
        ROOT / "starship.toml": config / "starship.toml",
        ROOT / "yazi": config / "yazi",
        tmux_config: home / ".tmux.conf",
    }
    links.update((ROOT / "zsh" / name, zdot / name) for name in (".zshrc", ".zshenv"))
    links.update((ROOT / "zsh" / name, home / name) for name in (".aliases.zsh", ".spaceshiprc.zsh"))
    if xdg_tmux_config.exists() or xdg_tmux_config.is_symlink():
        # TPM procura a configuração XDG antes de ~/.tmux.conf.
        links[home / ".tmux.conf"] = xdg_tmux_config
    copies = {
        ROOT / "agents/AGENTS.md": home / ".agents/AGENTS.md",
        ROOT / "qBittorrent/blue.qbtheme": config / "qBittorrent/blue.qbtheme",
    }
    copies.update(
        (source, home / ".agents/skills" / source.name)
        for source in sorted((ROOT / "agents/skills").iterdir()) if source.is_dir()
    )
    copies.update(
        (source, home / ".config/trigger-cmd" / source.name)
        for source in sorted((ROOT / "trigger-cmd").iterdir())
        if source.is_file() and not source.is_symlink()
    )
    extensions = ROOT / "gnome-shell/extensions"
    copies.update(
        (source, data / "gnome-shell/extensions" / source.name)
        for source in sorted(extensions.iterdir()) if source.is_dir()
    )
    copies.update(
        (source, home / ".tmux/plugins" / source.name)
        for source in sorted((ROOT / "tmux/.tmux/plugins").glob("*")) if source.is_dir()
    )
    return links, copies


def configure_qbittorrent_theme(source, theme, backup):
    key = r"General\CustomUIThemePath="
    original = source.read_text(encoding="utf-8")
    lines = original.splitlines(keepends=True)
    for index, line in enumerate(lines):
        if line.startswith(key):
            lines[index] = f"{key}{theme}\n"
            break
    else:
        raise ValueError(f"Chave do tema ausente em {source}.")
    updated = "".join(lines)
    if updated != original:
        shutil.copy2(source, backup / "qBittorrent.conf.repository")
        with tempfile.TemporaryDirectory(dir=source.parent) as directory:
            staged = Path(directory) / source.name
            shutil.copy2(source, staged)
            staged.write_text(updated, encoding="utf-8")
            staged.replace(source)


def place_user_file(source, destination, backup, *, link):
    if link and destination.is_symlink() and destination.resolve() == source.resolve():
        return
    destination.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=destination.parent) as directory:
        staged = Path(directory) / destination.name
        if link:
            staged.symlink_to(source)
        elif source.is_dir():
            shutil.copytree(source, staged, symlinks=True)
        else:
            shutil.copy2(source, staged)
        had_previous = destination.exists() or destination.is_symlink()
        if had_previous:
            backup.parent.mkdir(parents=True, exist_ok=True)
            shutil.move(destination, backup)
        try:
            staged.replace(destination)
        except OSError:
            if had_previous:
                shutil.move(backup, destination)
            raise


def install_system_file(command, source, destination, backup, mode):
    if destination.exists() or destination.is_symlink():
        backup.parent.mkdir(parents=True, exist_ok=True)
        subprocess.run([*command, "cp", "-a", "--", str(destination), str(backup)], check=True)
    subprocess.run(
        [*command, "install", "-D", "-m", mode, "--", str(source), str(destination)],
        check=True,
    )


def clone_plugin(url, destination, entry):
    if (destination / entry).is_file():
        return
    if destination.exists() or destination.is_symlink():
        raise ValueError(f"Instalação incompleta em {destination}.")
    destination.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(["git", "clone", "--depth", "1", url, str(destination)], check=True)


def append_config(destination, backup, content, *, marker):
    original = destination.read_text(encoding="utf-8") if destination.exists() else ""
    if marker in original:
        return
    with tempfile.TemporaryDirectory() as directory:
        staged = Path(directory) / destination.name
        if destination.exists():
            shutil.copy2(destination, staged)
        staged.write_text(original.rstrip("\n") + "\n\n" + content + "\n", encoding="utf-8")
        place_user_file(staged, destination, backup, link=False)


def apply_terminal_settings(command, backup, config):
    account = pwd.getpwuid(os.getuid())
    home = Path(account.pw_dir)
    zsh = shutil.which("zsh")
    bat = SYSTEM_BIN / "batcat"
    omz_env = os.environ.copy()
    omz = home / ".oh-my-zsh"
    omz_env.update(ZSH=str(omz), RUNZSH="no", CHSH="no")
    zinit = Path(os.environ.get("XDG_DATA_HOME") or home / ".local/share") / "zinit/zinit.git"
    tpm = home / ".tmux/plugins/tpm"
    bat_config = Path(subprocess.check_output([str(bat), "--config-dir"], text=True).strip())

    def previous(destination):
        return backup / "user" / destination.relative_to("/")

    with tempfile.TemporaryDirectory() as directory:
        staging = Path(directory)
        if not (omz / "oh-my-zsh.sh").is_file():
            installer = staging / "oh-my-zsh.sh"
            download("https://install.ohmyz.sh/", installer)
            subprocess.run(["sh", str(installer), "--unattended", "--keep-zshrc"], env=omz_env, check=True)
        for url, destination in (
            ("https://github.com/catppuccin/btop/raw/main/themes/catppuccin_mocha.theme",
             config / "btop/themes/catppuccin_mocha.theme"),
            ("https://github.com/catppuccin/bat/raw/main/themes/Catppuccin%20Mocha.tmTheme",
             bat_config / "themes/Catppuccin-mocha.tmTheme"),
        ):
            staged = staging / destination.name
            download(url, staged)
            place_user_file(staged, destination, previous(destination), link=False)

    clone_plugin("https://github.com/zdharma-continuum/zinit.git", zinit, "zinit.zsh")
    bat_link = home / ".local/bin/bat"
    place_user_file(bat, bat_link, previous(bat_link), link=True)
    bat_config_file = Path(subprocess.check_output([str(bat), "--config-file"], text=True).strip())
    append_config(bat_config_file, previous(bat_config_file),
                  '--theme="Catppuccin Mocha"', marker='--theme="Catppuccin Mocha"')
    subprocess.run([str(bat), "cache", "--build"], check=True)

    clone_plugin("https://github.com/tmux-plugins/tpm.git", tpm, "bin/install_plugins")
    subprocess.run([str(tpm / "bin/install_plugins")], check=True)

    if account.pw_shell != zsh:
        (backup / "login-shell").write_text(account.pw_shell + "\n", encoding="utf-8")
        subprocess.run([*command, "chsh", "-s", zsh, account.pw_name], check=True)


def apply_settings(dry_run):
    release = platform.freedesktop_os_release()
    distribution = release.get("ID")
    if distribution not in {"ubuntu", "pop"} and "ubuntu" not in release.get("ID_LIKE", "").split():
        raise ValueError("As definições requerem Ubuntu ou uma distribuição derivada.")
    links, copies = settings_paths()
    config = Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config")
    scripts = [source for source in sorted((ROOT / "bin").iterdir())
               if source.is_file() and not source.is_symlink()]
    dconf_source = ROOT / "popos/backup-dconf.ini" if distribution == "pop" else None
    if dry_run:
        for entries, action in ((links, "Link"), (copies, "Cópia")):
            for source, destination in entries.items():
                print(f"{action} {source} → {destination}")
        for source in scripts:
            print(f"Executável {source} → {SYSTEM_BIN / source.name}")
        print(f"Fontes {FONT_URL} → {FONT_DIR}")
        if dconf_source:
            print(f"dconf load / ← {dconf_source}")
        print("Zsh como shell de login, Oh My Zsh e Zinit")
        print(f"Tema Catppuccin Mocha do btop → {config / 'btop/themes'}")
        print("Link ~/.local/bin/bat → /usr/bin/batcat, tema Catppuccin Mocha e cache do bat")
        print("TPM em ~/.tmux/plugins/tpm e instalação dos plugins declarados no tmux")
        return 0

    if os.geteuid() == 0 and os.environ.get("SUDO_USER"):
        raise ValueError("Execute o instalador com seu usuário. Ele solicita sudo nas etapas do sistema.")
    required = ["fc-cache", "git", "zsh", "tmux", str(SYSTEM_BIN / "batcat")]
    if dconf_source:
        required.append("dconf")
    for executable in required:
        if not shutil.which(executable):
            raise ValueError(f"Comando necessário: {executable}. Verifique os pacotes base, fontconfig e dconf-cli.")

    command = [] if os.geteuid() == 0 else ["sudo"]
    backup_root = Path.home() / ".local/state/dotfiles/backups"
    backup_root.mkdir(parents=True, exist_ok=True)
    backup = Path(tempfile.mkdtemp(prefix="settings-", dir=backup_root))
    print(f"Backup das definições em {backup}", flush=True)

    configure_qbittorrent_theme(
        ROOT / "qBittorrent/qBittorrent.conf", copies[ROOT / "qBittorrent/blue.qbtheme"], backup,
    )
    for entries, link in ((links, True), (copies, False)):
        for source, destination in entries.items():
            place_user_file(source, destination, backup / "user" / destination.relative_to("/"), link=link)
    if dconf_source:
        with (backup / "dconf.ini").open("wb") as output:
            subprocess.run(["dconf", "dump", "/"], stdout=output, check=True)
        with dconf_source.open("rb") as settings:
            subprocess.run(["dconf", "load", "/"], stdin=settings, check=True)

    for source in scripts:
        install_system_file(command, source, SYSTEM_BIN / source.name, backup / "bin" / source.name, "0755")
    with tempfile.TemporaryDirectory() as directory:
        archive = Path(directory) / "FiraCode.zip"
        download(FONT_URL, archive)
        with zipfile.ZipFile(archive) as font_zip:
            fonts = [entry for entry in font_zip.infolist()
                     if not entry.is_dir() and Path(entry.filename).suffix.lower() in {".ttf", ".otf"}]
            if not fonts:
                raise ValueError("O ZIP da FiraCode não contém fontes.")
            for entry in fonts:
                source = Path(directory) / Path(entry.filename).name
                with font_zip.open(entry) as zipped, source.open("wb") as output:
                    shutil.copyfileobj(zipped, output)
                install_system_file(command, source, FONT_DIR / source.name, backup / "fonts" / source.name, "0644")
    subprocess.run([*command, "fc-cache", "-f", str(FONT_DIR)], check=True)
    apply_terminal_settings(command, backup, config)
    return 0
