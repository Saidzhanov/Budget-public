#!/usr/bin/env bash
set -euo pipefail
umask 077
cd -- "$(dirname -- "$0")"

session=budget
port=8769

setup() (
    local address
    read -r -p "Reserved Wi-Fi IP of this phone (e.g. 192.168.1.50): " address
    address=$(python - "$address" <<'PY'
from ipaddress import IPv4Address, IPv4Network
import sys

try:
    address = IPv4Address(sys.argv[1].strip())
except ValueError:
    raise SystemExit("Enter the phone's Wi-Fi IP, for example 192.168.1.50.")
if not any(address in IPv4Network(block) for block in ("10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16")):
    raise SystemExit("Enter the private Wi-Fi IP assigned to this phone.")
print(address)
PY
    )
    if [[ ! -s password.txt ]]; then
        openssl rand -hex 24 > password.txt
    fi
    if [[ ! -f ca.pem && ! -f ca-key.pem ]]; then
        openssl req -x509 -newkey rsa:3072 -nodes -sha256 -days 3650 \
            -keyout ca-key.pem -out ca.pem -subj '/CN=Budget Home CA' \
            -addext 'basicConstraints=critical,CA:TRUE,pathlen:0' \
            -addext 'keyUsage=critical,keyCertSign,cRLSign'
    fi
    local tls_work
    tls_work=$(mktemp -d)
    trap 'rm -f -- "$tls_work/server.csr" "$tls_work/server.ext" "$tls_work/server.pem" "$tls_work/server-key.pem"; rmdir -- "$tls_work"' EXIT
    openssl req -new -newkey rsa:2048 -nodes -keyout "$tls_work/server-key.pem" \
        -out "$tls_work/server.csr" -subj "/CN=$address"
    printf 'subjectAltName=IP:%s\nextendedKeyUsage=serverAuth\n' "$address" > "$tls_work/server.ext"
    openssl x509 -req -in "$tls_work/server.csr" -CA ca.pem -CAkey ca-key.pem \
        -CAcreateserial -out "$tls_work/server.pem" -days 365 -sha256 -extfile "$tls_work/server.ext"
    mv -- "$tls_work/server.pem" "$tls_work/server-key.pem" .
    printf '%s\n' "$address" > lan-ip.txt

    # Initialize a starter chart only for a new database.
    python - <<'PY'
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory

from app import add_account, initialize_settings
from ledger import Ledger
from monthly_budget import MonthlyBudget

database = Path("budget.sqlite3")
if not database.exists():
    with TemporaryDirectory(dir=Path.cwd()) as directory:
        draft = Path(directory) / database
        ledger = Ledger(draft)
        ledger.add_account("gross", "Gross", "gross")
        MonthlyBudget(ledger)
        initialize_settings(ledger, demo=False)
        with closing(ledger._connect()) as connection, connection:
            connection.execute("DELETE FROM currencies WHERE code <> 'CAD'")
        for name, kind, currencies in (
            ("Cash", "wallet", ["CAD"]),
            ("Salary", "income", []),
            ("Groceries", "budget", []),
            ("Household", "budget", []),
            ("Emergency fund", "reserve", []),
        ):
            add_account(ledger, {"name": name, "kind": kind, "currencies": currencies})
        draft.replace(database)
PY

    mkdir -p "$HOME/.termux/boot"
    cat > "$HOME/.termux/boot/budget" <<'SH'
#!/data/data/com.termux/files/usr/bin/bash
exec bash "$HOME/budget/android.sh" start
SH
    chmod 700 "$HOME/.termux/boot/budget"
    openssl x509 -in ca.pem -outform DER -out "$HOME/storage/downloads/Budget-CA.crt"
    printf '\nOpen https://%s:%s/ after starting Budget.\nLogin: budget\nPassword: ' "$address" "$port"
    cat password.txt
    printf 'Public certificate: Downloads/Budget-CA.crt\n'
)

running() {
    tmux has-session -t "=$session" 2>/dev/null
}

start() {
    if running; then
        printf 'Budget is already running.\n'
        return
    fi
    tmux new-session -d -s "$session" 'exec bash "$HOME/budget/android.sh" serve >> "$HOME/budget/server.log" 2>&1'
    printf 'Budget started. Check the address in the browser.\n'
}

stop() {
    if ! running; then
        printf 'Budget is stopped.\n'
        return
    fi
    tmux send-keys -t "=$session" C-c
    for attempt in {1..12}; do
        if ! running; then
            termux-wake-unlock
            printf 'Budget stopped.\n'
            return
        fi
        sleep 1
    done
    printf 'Budget is still stopping. Check server.log before starting again.\n' >&2
    return 1
}

case "${1:-}" in
    setup) setup ;;
    start) start ;;
    stop) stop ;;
    restart) stop; start ;;
    status)
        if running; then
            printf 'Budget is running or waiting for Wi-Fi.\n'
        else
            printf 'Budget is stopped.\n'
        fi
        if [[ -f server.log ]]; then tail -n 15 server.log; fi
        ;;
    serve)
        termux-wake-lock
        address=$(cat lan-ip.txt)
        export BUDGET_LAN_PASSWORD
        BUDGET_LAN_PASSWORD=$(cat password.txt)
        exec python server_watch.py "$address" python app.py --db budget.sqlite3 --port "$port" \
            --lan-address "$address" --tls-cert server.pem --tls-key server-key.pem
        ;;
    *) printf 'Usage: bash android.sh {setup|start|stop|restart|status}\n' >&2; exit 2 ;;
esac
