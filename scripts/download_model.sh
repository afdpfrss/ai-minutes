#!/bin/sh
# whisper.cpp の多言語モデル(small, 約 470MB)を models/ に取得する。リポジトリには含めない。
set -e
mkdir -p models
curl -L -o models/ggml-small.bin https://huggingface.co/ggerganov/whisper.cpp/resolve/main/ggml-small.bin
