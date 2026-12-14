"""Keep a Budget server running while its configured LAN address is available."""

import argparse
import fcntl
import signal
import socket
import subprocess
from pathlib import Path
from threading import Event


def address_available(address):
    with socket.socket() as probe:
        try:
            probe.bind((address, 0))
        except OSError:
            return False
    return True


def stop(process):
    if process is None or process.poll() is not None:
        return
    process.terminate()
    try:
        process.wait(timeout=5)
    except subprocess.TimeoutExpired:
        process.kill()
        process.wait()


def supervise(address, command, shutdown):
    process = None
    previous_availability = None
    try:
        while not shutdown.is_set():
            available = address_available(address)
            if available != previous_availability:
                status = "available" if available else "unavailable"
                print(f"Budget Wi-Fi address {address}: {status}", flush=True)
                previous_availability = available
            if not available:
                stop(process)
                process = None
            elif process is None or process.poll() is not None:
                process = subprocess.Popen(command, start_new_session=True)
            shutdown.wait(2)
    finally:
        stop(process)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("address")
    parser.add_argument("command", nargs=argparse.REMAINDER)
    args = parser.parse_args()
    if not args.command:
        parser.error("a server command is required")
    shutdown = Event()
    signal.signal(signal.SIGINT, lambda *_: shutdown.set())
    signal.signal(signal.SIGTERM, lambda *_: shutdown.set())
    with Path(".budget-watch.lock").open("a") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            parser.exit(1, "Budget is already supervised in this directory.\n")
        supervise(args.address, args.command, shutdown)


if __name__ == "__main__":
    main()
