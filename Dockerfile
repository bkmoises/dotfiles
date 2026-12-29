FROM ubuntu:26.04

RUN apt-get update \
    && apt-get install -y --no-install-recommends ca-certificates fontconfig python3 \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /opt/dotfiles
COPY . .

CMD ["bash", "-c", "python3 install.py --wsl-sandbox; exec bash -i"]
