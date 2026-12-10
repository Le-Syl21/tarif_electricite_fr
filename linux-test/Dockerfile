FROM python:3.14-bookworm

USER root
RUN apt-get update \
    && apt-get install -y --no-install-recommends ffmpeg libturbojpeg0-dev \
    && rm -rf /var/lib/apt/lists/*

RUN useradd --create-home --shell /bin/bash vscode
ARG REQUIREMENTS_FILE=requirements_dev.txt
COPY requirements_dev.txt requirements_test.txt /tmp/requirements/
RUN python -m pip install --no-cache-dir -r "/tmp/requirements/${REQUIREMENTS_FILE}" \
    && rm -rf /tmp/requirements

USER vscode
ENV PATH="/home/vscode/.local/bin:${PATH}"
WORKDIR /workspace
