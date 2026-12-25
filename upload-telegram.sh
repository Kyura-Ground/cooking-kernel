#!/bin/bash
# Publish only the signed ZIP from this CircleCI build.
set -euo pipefail

if [[ "${CIRCLE_BRANCH:-}" != lineage-24.0-exp || -n "${CIRCLE_PULL_REQUEST:-}" ]]; then
    echo "Skipping Telegram outside the experimental branch build."
    exit 0
fi
if [[ -z "${TG_BOT_TOKEN:-}" || -z "${TG_CHAT_ID:-}" ]]; then
    echo "Telegram credentials not set, skipping upload."
    exit 0
fi

revision=$(<logs/kernel-revision.txt)
[[ "$revision" =~ ^[0-9a-f]{40}$ ]] || { echo "Invalid kernel revision"; exit 1; }
shopt -s nullglob
zips=(out-zip/*-exp-"${revision:0:12}"-*-signed.zip)
zip_path=${zips[0]:-}
if (( ${#zips[@]} != 1 )) || [[ ! $zip_path =~ ^out-zip/[a-zA-Z0-9._-]+$ ||
    ! -f "$zip_path" || ! -s "$zip_path" || -L "$zip_path" ]]; then
    echo "Expected one signed experimental ZIP for $revision"
    exit 1
fi
checksum=$(sha256sum "$zip_path")
compiler=$(sed -n 's/^CONFIG_CC_VERSION_TEXT="\([^"]*\)"$/\1/p' logs/kernel.config)

feature_status() {
    if grep -qx "CONFIG_$1=y" logs/kernel.config; then echo Enabled; else echo Disabled; fi
}

caption="<b>EXPERIMENTAL | X00TD</b>
Branch: <code>$CIRCLE_BRANCH</code>
Kernel: <code>${revision:0:12}</code>
KernelSU: <code>$(feature_status KSU)</code>
NoMount: <code>$(feature_status NOMOUNT)</code>
Compiler: ${compiler%% (http*}
SHA-256: <code>${checksum%% *}</code>"

echo "Uploading ${zip_path##*/} to Telegram"
if curl --disable -fs --max-time 300 "https://api.telegram.org/bot$TG_BOT_TOKEN/sendDocument" \
    --form-string "chat_id=$TG_CHAT_ID" \
    --form "document=@$zip_path" \
    --form-string 'parse_mode=HTML' \
    --form-string "caption=$caption" |
    python3 -c '
import json, sys
reply = json.load(sys.stdin)
document = reply.get("result", {}).get("document", {})
sys.exit(reply.get("ok") is not True or document.get("file_name") != sys.argv[1])
' "${zip_path##*/}" 2>/dev/null; then
    echo "Telegram upload ok"
else
    echo "Telegram upload unconfirmed. ZIP retained in CircleCI artifacts."
fi
