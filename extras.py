"""Instala ferramentas externas no diretório do usuário."""

import hashlib
import json
import os
from pathlib import Path
import platform
import shutil
import subprocess
import sys
import tarfile
import tempfile
import urllib.request
import zipfile


ROOT = Path.home() / ".local" / "share" / "dotfiles-tools"
BIN = Path.home() / ".local" / "bin"
REPOSITORIES = {
    "neovim-latest": "neovim/neovim",
    "fzf-latest": "junegunn/fzf",
    "yazi": "sxyazi/yazi",
}


def download(url, destination):
    request = urllib.request.Request(url, headers={"User-Agent": "dotfiles-installer"})
    with urllib.request.urlopen(request, timeout=120) as response, destination.open("wb") as output:
        shutil.copyfileobj(response, output)


def release_asset(name, arch):
    repo = REPOSITORIES[name]
    request = urllib.request.Request(
        f"https://api.github.com/repos/{repo}/releases/latest",
        headers={"User-Agent": "dotfiles-installer", "Accept": "application/vnd.github+json"},
    )
    with urllib.request.urlopen(request, timeout=30) as response:
        release = json.load(response)
    if name == "neovim-latest":
        filename = f"nvim-linux-{'x86_64' if arch == 'amd64' else 'arm64'}.tar.gz"
    elif name == "fzf-latest":
        filename = f"fzf-{release['tag_name'].lstrip('v')}-linux_{arch}.tar.gz"
    else:
        cpu = "x86_64" if arch == "amd64" else "aarch64"
        filename = f"yazi-{cpu}-unknown-linux-gnu.zip"
    asset = next(item for item in release["assets"] if item["name"] == filename)
    if not all(character.isalnum() or character in ".-_" for character in release["tag_name"]):
        raise ValueError("Versão inválida na resposta do repositório.")
    return release["tag_name"], asset["browser_download_url"], asset.get("digest")


def safe_extract(archive, destination):
    destination.mkdir()
    if zipfile.is_zipfile(archive):
        with zipfile.ZipFile(archive) as data:
            for item in data.infolist():
                target = (destination / item.filename).resolve()
                if not target.is_relative_to(destination.resolve()) or (item.external_attr >> 16) & 0o170000 == 0o120000:
                    raise ValueError("Arquivo ZIP contém caminho inválido.")
            data.extractall(destination)
    else:
        with tarfile.open(archive) as data:
            for item in data.getmembers():
                target = (destination / item.name).resolve()
                if not target.is_relative_to(destination.resolve()) or item.isdev() or item.isfifo():
                    raise ValueError("Arquivo TAR contém caminho inválido.")
                if item.issym() or item.islnk():
                    link = (target.parent / item.linkname).resolve() if item.issym() else (destination / item.linkname).resolve()
                    if not link.is_relative_to(destination.resolve()):
                        raise ValueError("Arquivo TAR contém link inválido.")
            data.extractall(destination)


def link_binary(source, name):
    BIN.mkdir(parents=True, exist_ok=True)
    target = BIN / name
    if target.exists() or target.is_symlink():
        if not target.is_symlink() or not target.resolve().is_relative_to(ROOT.resolve()):
            raise ValueError(f"{target} já existe e não é gerenciado pelo instalador.")
    temporary = BIN / f".{name}.dotfiles-{os.getpid()}"
    try:
        temporary.symlink_to(source)
        os.replace(temporary, target)
    finally:
        temporary.unlink(missing_ok=True)


def install_archive(name):
    machine = platform.machine()
    arch = {"x86_64": "amd64", "aarch64": "arm64"}.get(machine)
    if not arch:
        raise ValueError(f"Arquitetura não suportada: {machine}")
    ROOT.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=ROOT, prefix=".download-") as temporary:
        temporary = Path(temporary)
        archive = temporary / "archive"
        if name == "nodejs":
            base = "https://nodejs.org/dist/latest/"
            checksums = temporary / "checksums"
            download(base + "SHASUMS256.txt", checksums)
            node_arch = "x64" if arch == "amd64" else "arm64"
            entries = [line.split() for line in checksums.read_text().splitlines()]
            checksum, filename = next(
                (digest, filename) for digest, filename in entries
                if filename.endswith(f"-linux-{node_arch}.tar.xz")
            )
            version = filename.split("-")[1]
            download(base + filename, archive)
            digest = "sha256:" + checksum
        else:
            version, url, digest = release_asset(name, arch)
            download(url, archive)
        if digest and digest != "sha256:" + hashlib.sha256(archive.read_bytes()).hexdigest():
            raise ValueError("O checksum do download não confere.")
        extracted = temporary / "unpacked"
        safe_extract(archive, extracted)
        version_dir = ROOT / f"{name}-{version}-{arch}"
        if not version_dir.exists():
            os.replace(extracted, version_dir)
        if name == "fzf-latest":
            binaries = {"fzf": version_dir / "fzf"}
        elif name == "neovim-latest":
            binaries = {"nvim": next(version_dir.glob("*/bin/nvim"))}
        elif name == "yazi":
            binaries = {binary: next(version_dir.glob(f"*/{binary}")) for binary in ("yazi", "ya")}
        else:
            binaries = {binary: next(version_dir.glob(f"*/bin/{binary}")) for binary in ("node", "npm", "npx")}
        for binary, source in binaries.items():
            if not source.is_file():
                raise ValueError(f"Executável ausente: {source}")
            source.chmod(source.stat().st_mode | 0o755)
            link_binary(source, binary)


def install_extra(name):
    if name in (*REPOSITORIES, "nodejs"):
        install_archive(name)
    elif name == "frogmouth":
        ROOT.mkdir(parents=True, exist_ok=True)
        env = ROOT / "frogmouth"
        if not (env / "bin" / "python").exists():
            subprocess.run([sys.executable, "-m", "venv", str(env)], check=True)
        subprocess.run([str(env / "bin" / "python"), "-m", "pip", "install", "--upgrade", "frogmouth"], check=True)
        link_binary(env / "bin" / "frogmouth", "frogmouth")
    elif name == "herdr":
        if shutil.which("herdr") or (BIN / "herdr").exists():
            print("Herdr já está disponível.")
            return
        with tempfile.TemporaryDirectory() as directory:
            script = Path(directory) / "install.sh"
            download("https://herdr.dev/install.sh", script)
            subprocess.run(["sh", str(script)], check=True)
    else:
        raise ValueError(f"Instalador desconhecido: {name}")
