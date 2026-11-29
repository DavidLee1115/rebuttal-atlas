#!/bin/zsh
cd "$(dirname "$0")/web" || exit 1
echo "正在啟動 返修翻盤圖譜 · RebuttalAtlas (http://127.0.0.1:4181)..."
(sleep 2 && open "http://127.0.0.1:4181") &
npx vite preview --host 127.0.0.1 --port 4181
