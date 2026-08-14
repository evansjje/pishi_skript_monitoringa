#!/usr/bin/env python3
"""
OS Monitoring Script
Collects and displays system metrics: CPU, memory, disk, network, and processes.
Runs a single collection cycle by default (or N cycles if specified).
"""

import argparse
import datetime
import json
import os
import platform
import shutil
import signal
import socket
import sys
import time
from collections import defaultdict
from typing import Dict, List, Optional, Tuple

try:
    import psutil
except ImportError:
    print("ERROR: 'psutil' library is required. Install it with: pip install psutil")
    sys.exit(1)


class Colors:
    """ANSI color codes for terminal output."""
    RESET = "\033[0m"
    BOLD = "\033[1m"
    RED = "\033[91m"
    GREEN = "\033[92m"
    YELLOW = "\033[93m"
    BLUE = "\033[94m"
    MAGENTA = "\033[95m"
    CYAN = "\033[96m"
    GRAY = "\033[90m"


def print_color(text: str, color: str = Colors.RESET, bold: bool = False) -> None:
    """Print colored text to terminal."""
    prefix = Colors.BOLD if bold else ""
    print(f"{prefix}{color}{text}{Colors.RESET}")


def get_size(bytes_val: int, suffix: str = "B") -> str:
    """Convert bytes to human-readable format."""
    factor = 1024
    for unit in ["", "K", "M", "G", "T", "P"]:
        if bytes_val < factor:
            return f"{bytes_val:.2f} {unit}{suffix}"
        bytes_val /= factor
    return f"{bytes_val:.2f} P{suffix}"


def get_cpu_info() -> Dict:
    """Get CPU usage and related information."""
    cpu_percent = psutil.cpu_percent(interval=0.1)
    cpu_count = psutil.cpu_count()
    cpu_freq = psutil.cpu_freq()
    load_avg = os.getloadavg() if hasattr(os, "getloadavg") else (0, 0, 0)

    return {
        "percent": cpu_percent,
        "count": cpu_count,
        "freq": cpu_freq.current if cpu_freq else 0,
        "load_avg": load_avg,
    }


def get_memory_info() -> Dict:
    """Get memory usage information."""
    vm = psutil.virtual_memory()
    sm = psutil.swap_memory()

    return {
        "total": vm.total,
        "available": vm.available,
        "percent": vm.percent,
        "used": vm.used,
        "free": vm.free,
        "swap_total": sm.total,
        "swap_used": sm.used,
        "swap_percent": sm.percent,
    }


def get_disk_info() -> List[Dict]:
    """Get disk usage information for all mounted partitions."""
    disks = []
    for partition in psutil.disk_partitions():
        try:
            usage = psutil.disk_usage(partition.mountpoint)
            disks.append({
                "device": partition.device,
                "mountpoint": partition.mountpoint,
                "fstype": partition.fstype,
                "total": usage.total,
                "used": usage.used,
                "free": usage.free,
                "percent": usage.percent,
            })
        except (PermissionError, OSError):
            # Skip partitions we can't access
            continue
    return disks


def get_network_info() -> Dict:
    """Get network I/O statistics."""
    net_io = psutil.net_io_counters()
    net_if_addrs = psutil.net_if_addrs()

    interfaces = {}
    for iface, addrs in net_if_addrs.items():
        ipv4 = None
        ipv6 = None
        mac = None
        for addr in addrs:
            if addr.family == socket.AF_INET:
                ipv4 = addr.address
            elif addr.family == socket.AF_INET6:
                ipv6 = addr.address
            elif addr.family == psutil.AF_LINK:
                mac = addr.address
        interfaces[iface] = {"ipv4": ipv4, "ipv6": ipv6, "mac": mac}

    return {
        "bytes_sent": net_io.bytes_sent,
        "bytes_recv": net_io.bytes_recv,
        "packets_sent": net_io.packets_sent,
        "packets_recv": net_io.packets_recv,
        "interfaces": interfaces,
    }


def get_process_info() -> List[Dict]:
    """Get top processes by CPU and memory usage."""
    processes = []
    for proc in psutil.process_iter(["pid", "name", "cpu_percent", "memory_percent", "status"]):
        try:
            pinfo = proc.info
            processes.append({
                "pid": pinfo["pid"],
                "name": pinfo["name"],
                "cpu": pinfo["cpu_percent"],
                "memory": pinfo["memory_percent"],
                "status": pinfo["status"],
            })
        except (psutil.NoSuchProcess, psutil.AccessDenied, psutil.ZombieProcess):
            continue

    # Sort by CPU usage descending and take top 5
    processes.sort(key=lambda x: x["cpu"], reverse=True)
    return processes[:5]


def get_system_info() -> Dict:
    """Get general system information."""
    uname = platform.uname()
    boot_time = datetime.datetime.fromtimestamp(psutil.boot_time())

    return {
        "hostname": socket.gethostname(),
        "os": f"{uname.system} {uname.release}",
        "arch": uname.machine,
        "python": platform.python_version(),
        "boot_time": boot_time.strftime("%Y-%m-%d %H:%M:%S"),
        "uptime": str(datetime.datetime.now() - boot_time).split(".")[0],
    }


def display_system_info(info: Dict) -> None:
    """Display system information."""
    print_color("\n" + "=" * 60, Colors.CYAN, bold=True)
    print_color(" SYSTEM INFORMATION", Colors.CYAN, bold=True)
    print_color("=" * 60, Colors.CYAN, bold=True)
    print(f"  Hostname:    {info['hostname']}")
    print(f"  OS:          {info['os']}")
    print(f"  Architecture:{info['arch']}")
    print(f"  Python:      {info['python']}")
    print(f"  Boot time:   {info['boot_time']}")
    print(f"  Uptime:      {info['uptime']}")


def display_cpu_info(info: Dict) -> None:
    """Display CPU information."""
    print_color("\n" + "=" * 60, Colors.GREEN, bold=True)
    print_color(" CPU USAGE", Colors.GREEN, bold=True)
    print_color("=" * 60, Colors.GREEN, bold=True)

    cpu_percent = info["percent"]
    bar_length = 40
    filled = int(bar_length * cpu_percent / 100)
    bar = "█" * filled + "░" * (bar_length - filled)

    color = Colors.GREEN
    if cpu_percent > 80:
        color = Colors.RED
    elif cpu_percent > 60:
        color = Colors.YELLOW

    print(f"  Usage: {color}{bar}{Colors.RESET} {cpu_percent:.1f}%")
    print(f"  Cores: {info['count']}")
    if info["freq"]:
        print(f"  Frequency: {info['freq']:.0f} MHz")
    if info["load_avg"]:
        print(f"  Load avg: {', '.join(f'{x:.2f}' for x in info['load_avg'])}")


def display_memory_info(info: Dict) -> None:
    """Display memory information."""
    print_color("\n" + "=" * 60, Colors.BLUE, bold=True)
    print_color(" MEMORY USAGE", Colors.BLUE, bold=True)
    print_color("=" * 60, Colors.BLUE, bold=True)

    mem_percent = info["percent"]
    bar_length = 40
    filled = int(bar_length * mem_percent / 100)
    bar = "█" * filled + "░" * (bar_length - filled)

    color = Colors.GREEN
    if mem_percent > 80:
        color = Colors.RED
    elif mem_percent > 60:
        color = Colors.YELLOW

    print(f"  RAM: {color}{bar}{Colors.RESET} {mem_percent:.1f}%")
    print(f"  Total:     {get_size(info['total'])}")
    print(f"  Used:      {get_size(info['used'])}")
    print(f"  Available: {get_size(info['available'])}")
    print(f"  Free:      {get_size(info['free'])}")

    if info["swap_total"] > 0:
        print(f"  Swap: {info['swap_percent']:.1f}% "
              f"({get_size(info['swap_used'])} / {get_size(info['swap_total'])})")


def display_disk_info(disks: List[Dict]) -> None:
    """Display disk information."""
    print_color("\n" + "=" * 60, Colors.MAGENTA, bold=True)
    print_color(" DISK USAGE", Colors.MAGENTA, bold=True)
    print_color("=" * 60, Colors.MAGENTA, bold=True)

    for disk in disks:
        percent = disk["percent"]
        bar_length = 40
        filled = int(bar_length * percent / 100)
        bar = "█" * filled + "░" * (bar_length - filled)

        color = Colors.GREEN
        if percent > 80:
            color = Colors.RED
        elif percent > 60:
            color = Colors.YELLOW

        print(f"  {disk['mountpoint']} ({disk['fstype']}):")
        print(f"    {color}{bar}{Colors.RESET} {percent:.1f}%")
        print(f"    Total: {get_size(disk['total'])} | "
              f"Used: {get_size(disk['used'])} | "
              f"Free: {get_size(disk['free'])}")


def display_network_info(info: Dict) -> None:
    """Display network information."""
    print_color("\n" + "=" * 60, Colors.YELLOW, bold=True)
    print_color(" NETWORK", Colors.YELLOW, bold=True)
    print_color("=" * 60, Colors.YELLOW, bold=True)

    print(f"  Sent: {get_size(info['bytes_sent'])} | "
          f"Received: {get_size(info['bytes_recv'])}")
    print(f"  Packets sent: {info['packets_sent']} | "
          f"Packets received: {info['packets_recv']}")

    for iface, addrs in info["interfaces"].items():
        if addrs["ipv4"] or addrs["ipv6"]:
            print(f"  Interface {iface}:")
            if addrs["ipv4"]:
                print(f"    IPv4: {addrs['ipv4']}")
            if addrs["ipv6"]:
                print(f"    IPv6: {addrs['ipv6']}")
            if addrs["mac"]:
                print(f"    MAC:  {addrs['mac']}")


def display_process_info(processes: List[Dict]) -> None:
    """Display top processes."""
    print_color("\n" + "=" * 60, Colors.RED, bold=True)
    print_color(" TOP PROCESSES (by CPU)", Colors.RED, bold=True)
    print_color("=" * 60, Colors.RED, bold=True)

    if not processes:
        print("  No process information available.")
        return

    print(f"  {'PID':<8} {'NAME':<25} {'CPU%':<8} {'MEM%':<8} {'STATUS'}")
    print("  " + "-" * 55)
    for proc in processes:
        print(f"  {proc['pid']:<8} {proc['name'][:25]:<25} "
              f"{proc['cpu']:<8.1f} {proc['memory']:<8.1f} {proc['status']}")


def collect_all_metrics() -> Dict:
    """Collect all system metrics."""
    return {
        "timestamp": datetime.datetime.now().isoformat(),
        "system": get_system_info(),
        "cpu": get_cpu_info(),
        "memory": get_memory_info(),
        "disk": get_disk_info(),
        "network": get_network_info(),
        "processes": get_process_info(),
    }


def display_all_metrics(metrics: Dict) -> None:
    """Display all collected metrics."""
    display_system_info(metrics["system"])
    display_cpu_info(metrics["cpu"])
    display_memory_info(metrics["memory"])
    display_disk_info(metrics["disk"])
    display_network_info(metrics["network"])
    display_process_info(metrics["processes"])


def save_to_json(metrics: Dict, filename: str) -> None:
    """Save metrics to JSON file."""
    try:
        with open(filename, "w") as f:
            json.dump(metrics, f, indent=2, default=str)
        print_color(f"\n  Metrics saved to: {filename}", Colors.GRAY)
    except (IOError, OSError) as e:
        print_color(f"\n  ERROR: Failed to save metrics to {filename}: {e}", Colors.RED)


def main() -> int:
    """Main entry point."""
    parser = argparse.ArgumentParser(
        description="OS Monitoring Script - collects and displays system metrics"
    )
    parser.add_argument(
        "-i", "--iterations",
        type=int,
        default=1,
        help="Number of monitoring iterations (default: 1, use 0 for infinite)"
    )
    parser.add_argument(
        "-d", "--delay",
        type=float,
        default=2.0,
        help="Delay between iterations in seconds (default: 2.0)"
    )
    parser.add_argument(
        "-o", "--output",
        type=str,
        default=None,
        help="Save metrics to JSON file"
    )
    parser.add_argument(
        "-q", "--quiet",
        action="store_true",
        help="Suppress terminal output (only for JSON output)"
    )
    args = parser.parse_args()

    if args.iterations < 0:
        print_color("ERROR: Iterations must be >= 0 (0 means infinite)", Colors.RED)
        return 1

    if args.iterations == 0:
        print_color("Running in infinite mode. Press Ctrl+C to stop.", Colors.YELLOW)
        iterations = float("inf")
    else:
        iterations = args.iterations

    # Handle Ctrl+C gracefully
    def signal_handler(sig, frame):
        print_color("\n\nMonitoring stopped by user.", Colors.YELLOW)
        sys.exit(0)

    signal.signal(signal.SIGINT, signal_handler)

    try:
        iteration = 0
        while iteration < iterations:
            if iteration > 0:
                time.sleep(args.delay)

            if not args.quiet:
                print_color(f"\n{'#' * 60}", Colors.CYAN, bold=True)
                print_color(f"# MONITORING ITERATION {iteration + 1} "
                            f"({datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S')})",
                            Colors.CYAN, bold=True)
                print_color(f"{'#' * 60}", Colors.CYAN, bold=True)

            metrics = collect_all_metrics()

            if not args.quiet:
                display_all_metrics(metrics)

            if args.output:
                if iteration == 0:
                    # For first iteration, write directly
                    save_to_json(metrics, args.output)
                else:
                    # For subsequent iterations, append to existing file
                    try:
                        with open(args.output, "r") as f:
                            existing = json.load(f)
                        if isinstance(existing, list):
                            existing.append(metrics)
                        else:
                            existing = [existing, metrics]
                        with open(args.output, "w") as f:
                            json.dump(existing, f, indent=2, default=str)
                        if not args.quiet:
                            print_color(f"  Metrics appended to: {args.output}", Colors.GRAY)
                    except (IOError, OSError, json.JSONDecodeError) as e:
                        print_color(f"  ERROR: Failed to append to {args.output}: {e}", Colors.RED)

            iteration += 1

        if not args.quiet:
            print_color("\n" + "=" * 60, Colors.GREEN, bold=True)
            print_color(" Monitoring completed successfully!", Colors.GREEN, bold=True)
            print_color("=" * 60, Colors.GREEN, bold=True)

        return 0

    except KeyboardInterrupt:
        print_color("\n\nMonitoring interrupted.", Colors.YELLOW)
        return 130
    except Exception as e:
        print_color(f"\nERROR: Unexpected error: {e}", Colors.RED)
        return 1


if __name__ == "__main__":
    sys.exit(main())