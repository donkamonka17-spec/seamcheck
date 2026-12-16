# bash completion for seamcheck.py
# Install: source this file from your shell startup (for example from .bashrc).

_seamcheck()
{
    local cur prev opts
    cur="${COMP_WORDS[COMP_CWORD]}"
    prev="${COMP_WORDS[COMP_CWORD-1]}"
    opts="-h --help --set --ratio --exact --lenient --fix --annotate --preview --quiet --explain --alpha --format"

    case "$prev" in
        --ratio)
            return 0
            ;;
    esac

    if [[ "$cur" == -* ]]; then
        COMPREPLY=( $(compgen -W "$opts" -- "$cur") )
    else
        COMPREPLY=( $(compgen -f -- "$cur") )
    fi
    return 0
}

complete -o filenames -F _seamcheck seamcheck.py seamcheck
