# Hook PreToolUse do Claude Code: pede aprovação quando o comando Bash parece sair da pasta.
cmd=$(jq -r '.tool_input.command // empty')
[ "$CT_ALLOW" = 1 ] && exit 0
dir=$PWD; out=0
case $cmd in *'$'*|*'`'*) out=1;; esac
set -f
for t in $(printf '%s' "$cmd" | tr ';|&<>()' ' '); do
  t=${t//[\'\"]/}; t=${t#*=}
  case $t in
    ''|/dev/null) continue;;
    pkg|apt|apt-get|dpkg|sudo|su|pip|pip3|eval|source|'~'*) out=1; continue;;
    /*) p=$(realpath -m -- "$t");;
    *) p=$(realpath -m -- "$dir/$t");;
  esac
  case $p in "$dir"|"$dir"/*) ;; *) out=1;; esac
done
[ $out = 1 ] && echo '{"hookSpecificOutput":{"hookEventName":"PreToolUse","permissionDecision":"ask","permissionDecisionReason":"Comando fora da pasta escolhida"}}'
exit 0
