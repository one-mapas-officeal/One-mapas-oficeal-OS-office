# args: $1 pasta, $2 mensagem, $3 session_id (ou vazio), $4 1 = liberar fora da pasta, $5 texto do guard.sh
cd "$1" || exit 1
command -v jq >/dev/null || apt-get install -y jq >/dev/null 2>&1
printf '%s' "$5" > /tmp/ct_guard.sh
export CT_ALLOW="$4"
S='{"hooks":{"PreToolUse":[{"matcher":"Bash","hooks":[{"type":"command","command":"bash /tmp/ct_guard.sh"}]}]}}'
exec claude -p "$2" --output-format json --permission-mode acceptEdits \
  --allowedTools "Bash,Read,Edit,Write,Glob,Grep" --settings "$S" \
  --append-system-prompt "Fale em português do Brasil. Trabalhe só na pasta atual." ${3:+--resume "$3"}
