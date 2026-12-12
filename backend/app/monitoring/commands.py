"""
Approved, Whitelisted Linux Monitoring Commands.
Strictly read-only monitoring operations to avoid remote system modification.
"""

APPROVED_MONITORING_COMMANDS = {
    "host_probe": "uname -srm",
    "cpu_usage": "top -bn1 | grep 'Cpu(s)' | awk '{print $2 + $4}'",
    "cpu_cores": "nproc || grep -c ^processor /proc/cpuinfo",
    "load_avg": "cat /proc/loadavg | awk '{print $1, $2, $3}'",
    "memory_free": "free -m | awk '/Mem:/ {print $2, $3, $4, $7}'",  # total, used, free, available
    "disk_usage": "df -m / | awk 'NR==2 {print $2, $3, $4, $5}'",   # total, used, free, percent
    "network_io": "cat /proc/net/dev | grep -v 'lo:' | awk 'NR>2 {rx+=$2; tx+=$10} END {print rx, tx}'",
    "uptime_seconds": "cat /proc/uptime | awk '{print int($1)}'",
    "os_release": "cat /etc/os-release | grep '^PRETTY_NAME=' | cut -d= -f2 | tr -d '\"'",
    "kernel_version": "uname -r",
    "process_count": "ps -e --no-headers | wc -l",
    "top_processes": "ps aux --sort=-%cpu | head -n 6",
}

APPROVED_COMMAND_SET = frozenset(APPROVED_MONITORING_COMMANDS.values())


def is_approved_command(command: str) -> bool:
    """Returns True only if command matches an entry in the approved read-only whitelist."""
    return command in APPROVED_COMMAND_SET
