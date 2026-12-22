"""The address of this machine in the home network."""
import socket
import subprocess


def local_ip():
    """IPv4 address other devices can use, or None without a network."""
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.connect(("192.0.2.1", 9))  # sends nothing: only picks the way out
            ip = s.getsockname()[0]
        if not ip.startswith(("127.", "0.")):
            return ip
    except OSError:
        pass
    try:  # its own access point has no way out to the internet
        out = subprocess.run(["hostname", "-I"], capture_output=True, text=True, timeout=3).stdout
    except (OSError, subprocess.SubprocessError):
        return None
    return next((a for a in out.split() if a.count(".") == 3 and not a.startswith("127.")), None)
