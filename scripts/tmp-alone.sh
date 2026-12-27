#!/bin/bash
# alone.sh RUSTC ARGS... : the interface's crate compiles alone, everything else side by side
how=-s; [[ " $* " == *" --crate-name flectar_mail_ui "* ]] && how=-x
exec flock $how /tmp/interface.lock "$@"
