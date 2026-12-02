#!/bin/sh
# For the status bar: CPU (per core, like Activity Monitor) and memory of everything under the tmux server pid $1.
ps -A -o pid=,ppid=,%cpu=,rss= | awk -v root="$1" '
{ parent[$1] = $2; cpu[$1] = $3; mem[$1] = $4 }
END {
    for (p in parent) {
        q = p
        while (q > 1 && q != root) q = parent[q]
        if (q == root) { c += cpu[p]; m += mem[p] }
    }
    if (m >= 1048576) printf "cpu %d%%  mem %.1fG\n", c, m / 1048576
    else printf "cpu %d%%  mem %dM\n", c, m / 1024
}'
