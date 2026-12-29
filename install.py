#!/usr/bin/env python3
"""Menu interativo para preparar um ambiente de dotfiles."""

import argparse
import os
from pathlib import Path
import platform
import re
import shutil
import subprocess
import sys
import tempfile
import tarfile
import textwrap
import urllib.error
import zipfile

from extras import download, install_extra
from system_settings import apply_settings

try:
    import curses
except ImportError:
    curses = None


DISTRIBUTIONS = ("Ubuntu", "Arch Linux")
ENVIRONMENTS = ("Sistema principal", "WSL")
PACKAGE_MANAGERS = {"Ubuntu": "APT", "Arch Linux": "pacman"}
BASE_MANIFEST = Path(__file__).resolve().parent / "packages" / "base.txt"
EXTRAS_MANIFEST = BASE_MANIFEST.with_name("extras.txt")
DESKTOP_MANIFEST = BASE_MANIFEST.with_name("desktop.txt")
WSL_MANIFEST = BASE_MANIFEST.with_name("wsl.txt")
ENTER_KEYS = (10, 13)


def read_manifest(path):
    packages = {}
    for line_number, raw_line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        name, _, description = (part.strip() for part in line.partition("|"))
        if not re.fullmatch(r"[a-z0-9][a-z0-9+.-]+", name) or not description.isprintable():
            raise ValueError(f"{path}:{line_number}: use o formato pacote-apt | descrição.")
        if name in packages:
            raise ValueError(f"{path}:{line_number}: pacote duplicado ({name}).")
        packages[name] = description
    return packages


def is_wsl():
    return bool(os.environ.get("WSL_DISTRO_NAME")) or "microsoft" in platform.release().lower()


def desktop_enabled(environment):
    return environment == ENVIRONMENTS[0] and not is_wsl()


def draw_line(screen, row, text, style=0):
    height, width = screen.getmaxyx()
    if row < height and width > 1:
        screen.addnstr(row, 0, text, width - 1, style)


def read_key(screen):
    key = screen.getch()
    if key in (ord("j"), ord("J")):
        return curses.KEY_DOWN
    if key in (ord("k"), ord("K")):
        return curses.KEY_UP
    if key != 27:
        return key

    # Alguns terminais enviam setas em modo normal mesmo com keypad ativo.
    screen.nodelay(True)
    try:
        prefix = screen.getch()
        if prefix in (ord("["), ord("O")):
            arrow = screen.getch()
            return {ord("A"): curses.KEY_UP, ord("B"): curses.KEY_DOWN}.get(arrow, -1)
        if prefix != -1:
            curses.ungetch(prefix)
    finally:
        screen.nodelay(False)
    return key


def menu(screen, step, title, options, selected=0, details=(), back=False, mode="Preparação"):
    while True:
        screen.erase()
        height, width = screen.getmaxyx()
        fits = height >= 13 and width >= 42
        if fits:
            draw_line(screen, 0, f"Dotfiles | {mode} | {step}", curses.A_BOLD)
            draw_line(screen, 2, title, curses.A_BOLD)
            for row, detail in enumerate(details, start=3):
                draw_line(screen, row, detail)
            for row, option in enumerate(options, start=7):
                active = row - 7 == selected
                prefix = "> " if active else "  "
                style = curses.A_REVERSE if active else curses.A_NORMAL
                draw_line(screen, row, prefix + option, style)
            draw_line(screen, 10, "↑/↓ ou J/K Mover   Enter Confirmar")
            draw_line(screen, 11, "Esc Voltar" if back else "Esc Sair")
        else:
            draw_line(screen, 0, "Amplie a janela (mín. 42 × 13).")
            draw_line(screen, 1, "Esc Voltar" if back else "Esc Sair")
        screen.refresh()

        key = read_key(screen)
        if key == 27:
            return None
        if fits and key == curses.KEY_UP:
            selected = (selected - 1) % len(options)
        elif fits and key == curses.KEY_DOWN:
            selected = (selected + 1) % len(options)
        elif fits and key in (*ENTER_KEYS, curses.KEY_ENTER):
            return selected


def choose_packages(screen, packages, environment, dry_run):
    names = tuple(sorted(packages))
    marked = set(names)
    cursor = first = 0
    mode = "Prévia" if dry_run else "Preparação"
    while True:
        screen.erase()
        height, width = screen.getmaxyx()
        fits = height >= 13 and width >= 42
        if fits:
            capacity = height - 9
            first = min(first, cursor)
            first = max(first, cursor - capacity + 1)
            draw_line(screen, 0, f"Dotfiles | {mode} | 3/4", curses.A_BOLD)
            draw_line(screen, 2, f"Pacotes iniciais · Ubuntu / {environment}", curses.A_BOLD)
            draw_line(screen, 3, f"{len(marked)}/{len(names)} marcados")
            for row, name in enumerate(names[first:first + capacity], start=4):
                mark = "x" if name in marked else " "
                style = curses.A_REVERSE if row - 4 + first == cursor else curses.A_NORMAL
                draw_line(screen, row, f"[{mark}] {name}", style)
            if names:
                for row, line in enumerate(
                    textwrap.wrap(packages[names[cursor]], width - 1)[:2], start=height - 5
                ):
                    draw_line(screen, row, line)
            else:
                draw_line(screen, height - 5, "O manifesto está vazio.")
            draw_line(screen, height - 3, "↑/↓ ou J/K Mover   H/Espaço Alternar")
            draw_line(screen, height - 2, "L/T Marcar/desmarcar todos")
            draw_line(screen, height - 1, "Enter Revisar   Esc Voltar")
        else:
            draw_line(screen, 0, "Amplie a janela (mín. 42 × 13).")
            draw_line(screen, 1, "Esc Voltar")
        screen.refresh()

        key = read_key(screen)
        if key == 27:
            return None
        if not fits:
            continue
        if names and key == curses.KEY_UP:
            cursor = (cursor - 1) % len(names)
        elif names and key == curses.KEY_DOWN:
            cursor = (cursor + 1) % len(names)
        elif names and key in (ord(" "), ord("h"), ord("H")):
            marked.symmetric_difference_update((names[cursor],))
        elif key in (ord("t"), ord("T"), ord("l"), ord("L")):
            marked = set() if len(marked) == len(names) else set(names)
        elif key in (*ENTER_KEYS, curses.KEY_ENTER):
            selected = tuple(name for name in names if name in marked)
            action = "Concluir prévia" if dry_run else "Instalar selecionados"
            if not selected:
                action = "Concluir sem instalar"
            choice = menu(
                screen, "4/4", "Revisar seleção", ("Voltar à lista", action),
                details=(
                    f"Fluxo: Ubuntu / {environment}",
                    f"Pacotes selecionados: {len(selected)}",
                    "Pode instalar dependências." if selected and not dry_run else "",
                ),
                back=True, mode=mode,
            )
            if choice == 1:
                return selected


def run_wizard(screen, dry_run, wsl_sandbox=False):
    try:
        curses.curs_set(0)
    except curses.error:
        pass

    distribution_index = 0
    environment_index = 1 if wsl_sandbox else 0
    step = 3 if wsl_sandbox else 1
    while True:
        if step == 1:
            choice = menu(
                screen, "1/4", "Qual é a distribuição?", DISTRIBUTIONS, distribution_index
            )
            if choice is None:
                return None
            distribution_index = choice
            step = 2
        elif step == 2:
            choice = menu(
                screen, "2/4", "Onde o Linux está rodando?", ENVIRONMENTS,
                environment_index, back=True
            )
            if choice is None:
                step = 1
            else:
                environment_index = choice
                step = 3
        else:
            distribution = DISTRIBUTIONS[distribution_index]
            environment = ENVIRONMENTS[environment_index]
            if distribution == "Ubuntu":
                packages = read_manifest(BASE_MANIFEST)
                manifests = [EXTRAS_MANIFEST]
                if desktop_enabled(environment):
                    manifests.append(DESKTOP_MANIFEST)
                if environment == ENVIRONMENTS[1] and not wsl_sandbox:
                    manifests.append(WSL_MANIFEST)
                for manifest in manifests:
                    additions = read_manifest(manifest)
                    if packages.keys() & additions.keys():
                        raise ValueError("Há pacotes duplicados entre os manifestos.")
                    packages.update(additions)
                selected = choose_packages(screen, packages, environment, dry_run)
                if selected is not None:
                    return distribution, environment, selected
                if wsl_sandbox:
                    return None
                step = 2
                continue

            manager = PACKAGE_MANAGERS[distribution]
            scope = "Instância Linux no Windows" if environment == "WSL" else "Linux nativo"
            choice = menu(
                screen,
                "3/3",
                "Plano de instalação",
                ("Concluir simulação", "Voltar"),
                details=(
                    f"Fluxo: {distribution} / {environment}",
                    f"Gerenciador: {manager}",
                    f"Escopo: {scope}",
                    "Instalação de pacotes em etapa futura",
                ),
                back=True,
                mode="Simulação",
            )
            if choice == 0:
                return distribution, environment, ()
            step = 2


def install_apt_package(command, package):
    install = [*command, "-y", "--no-remove", "install", "--"]
    if package != "discord":
        return subprocess.run([*install, package]).returncode
    with tempfile.TemporaryDirectory(prefix="dotfiles-discord-") as directory:
        deb = Path(directory) / "discord.deb"
        download("https://discord.com/api/download?platform=linux&format=deb", deb)
        return subprocess.run([*install, str(deb)]).returncode


def install_packages(selected, environment=ENVIRONMENTS[1]):
    if not desktop_enabled(environment):
        desktop = read_manifest(DESKTOP_MANIFEST)
        selected = tuple(name for name in selected if name not in desktop)
    if environment != ENVIRONMENTS[1] or not is_wsl():
        wsl = read_manifest(WSL_MANIFEST)
        selected = tuple(name for name in selected if name not in wsl)
    if not selected:
        print("Nenhum pacote disponível para este ambiente.")
        return 0
    release = platform.freedesktop_os_release()
    if release.get("ID") != "ubuntu" and "ubuntu" not in release.get("ID_LIKE", "").split():
        raise ValueError("A instalação com APT requer Ubuntu ou uma distribuição derivada.")
    if not shutil.which("apt-get") or not shutil.which("dpkg-query"):
        raise ValueError("O ambiente precisa de apt-get e dpkg-query.")

    command = ["apt-get"]
    if os.geteuid() != 0:
        if not shutil.which("sudo"):
            raise ValueError("Execute como administrador ou disponibilize o sudo para usar o APT.")
        command.insert(0, "sudo")

    extra_names = read_manifest(EXTRAS_MANIFEST)
    already_installed, installed, failed = [], [], []
    updated = False
    for package in selected:
        if package in extra_names or package == "spotify":
            continue
        status = subprocess.run(
            ["dpkg-query", "-W", "-f=${Status}", "--", package],
            capture_output=True, text=True,
        )
        if status.returncode == 0 and status.stdout.strip().endswith(" ok installed"):
            already_installed.append(package)
            continue
        if not updated:
            if command[0] == "sudo" and subprocess.run(["sudo", "-v"]).returncode != 0:
                print("\nFalha ao obter privilégios administrativos; instalação ignorada.", file=sys.stderr)
                failed.extend(name for name in selected if name not in already_installed and name not in extra_names and name != "spotify")
                break
            print("\nAtualizando os índices do APT…", flush=True)
            update = subprocess.run([*command, "-o", "APT::Update::Error-Mode=any", "update"])
            if update.returncode != 0:
                print("A atualização falhou. Tentando com os índices disponíveis.", file=sys.stderr)
            updated = True
        print(f"\nInstalando {package}…", flush=True)
        try:
            result = install_apt_package(command, package)
            (installed if result == 0 else failed).append(package)
        except OSError as error:
            print(f"Falha em {package}: {error}", file=sys.stderr)
            failed.append(package)

    if "spotify" in selected:
        print("\nVerificando Spotify…", flush=True)
        try:
            snap = shutil.which("snap")
            if not snap:
                raise OSError("Spotify requer snapd.")
            status = subprocess.run([snap, "list", "spotify"], capture_output=True)
            if status.returncode == 0:
                already_installed.append("spotify")
            else:
                result = subprocess.run([*command[:-1], snap, "install", "spotify"])
                (installed if result.returncode == 0 else failed).append("spotify")
        except OSError as error:
            print(f"Falha em spotify: {error}", file=sys.stderr)
            failed.append("spotify")

    for package in selected:
        if package not in extra_names:
            continue
        print(f"\nInstalando {package}…", flush=True)
        try:
            install_extra(package)
            installed.append(package)
        except (OSError, ValueError, LookupError, StopIteration, subprocess.SubprocessError, urllib.error.URLError,
                EOFError, tarfile.TarError, zipfile.BadZipFile) as error:
            print(f"Falha em {package}: {error}", file=sys.stderr)
            failed.append(package)

    print("\nResumo da instalação")
    print("Já instalados:", ", ".join(already_installed) or "nenhum")
    print("Instalados nesta execução:", ", ".join(installed) or "nenhum")
    if failed:
        with tempfile.NamedTemporaryFile(
            mode="w", encoding="utf-8", dir="/tmp",
            prefix="dotfiles-pacotes-nao-instalados-", suffix=".txt", delete=False,
        ) as report:
            report.write("\n".join(failed) + "\n")
        print(f"Pacotes não instalados ({len(failed)}): {report.name}")
    else:
        print("Pacotes não instalados: nenhum")
    return int(bool(failed))


def main():
    parser = argparse.ArgumentParser(
        description="Instala os pacotes iniciais de dotfiles no Ubuntu.",
        epilog="Abra em um terminal e use ↑/↓, Enter e Esc para navegar.",
    )
    parser.add_argument("--dry-run", action="store_true", help="mostra a seleção sem executar o APT")
    parser.add_argument("--apply-settings", action="store_true", help="aplica as definições do repositório")
    parser.add_argument("--wsl-sandbox", action="store_true",
                        help="abre o perfil Ubuntu / WSL sem os pacotes de integração com o Windows")
    args = parser.parse_args()

    if args.apply_settings:
        try:
            return apply_settings(args.dry_run)
        except KeyboardInterrupt:
            print("\nAplicação das definições interrompida.", file=sys.stderr)
            return 130
        except (OSError, ValueError, subprocess.SubprocessError, zipfile.BadZipFile) as error:
            print(f"Falha ao aplicar as definições: {error}", file=sys.stderr)
            return 1

    if curses is None:
        print("O menu requer Python 3 com suporte a curses.", file=sys.stderr)
        return 1
    if not (sys.stdin.isatty() and sys.stdout.isatty()):
        print("Execute este comando em um terminal interativo.", file=sys.stderr)
        return 1

    try:
        result = curses.wrapper(run_wizard, args.dry_run, args.wsl_sandbox)
        if result is None:
            print("Preparação cancelada.")
            return 0

        distribution, environment, selected = result
        if distribution != "Ubuntu":
            print(f"Simulação concluída: {distribution} / {environment} (pacman).")
            return 0
        if not selected:
            print("Nenhum pacote selecionado.")
            return 0
        if args.dry_run:
            print(f"Prévia de instalação · Ubuntu / {environment}")
            print("Pacotes selecionados:", ", ".join(selected))
            return 0
        return install_packages(selected, environment)
    except KeyboardInterrupt:
        print("\nPreparação interrompida.")
        return 130
    except curses.error as error:
        print(f"Não foi possível usar o terminal: {error}", file=sys.stderr)
        return 1
    except (OSError, ValueError) as error:
        print(f"Não foi possível continuar: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
