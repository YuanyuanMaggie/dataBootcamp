#!/usr/bin/env bash
set -euo pipefail
# Run in ~/dataBootcamp/storage/day11 on an Ubuntu VM, NOT in /tmp.
[ -f day11_io_modes.py ] || { echo 'Put day11_io_modes.py in this directory first'; exit 1; }
findmnt -T . -o TARGET,SOURCE,FSTYPE | tee filesystem.txt
fste=$(findmnt -n -T . -o FSTYPE)
if [ "$fste" = tmpfs ] || [ "$fste" = ramfs ]; then
  echo 'Refusing tmpfs/ramfs: choose a disk-backed lab directory.' >&2
  exit 1
fi
avail_kb=$(df -Pk . | awk 'NR==2 {print $4}')
if [ "$avail_kb" -lt 1572864 ]; then
  echo 'Need at least ~1.5 GiB free for two 512 MiB files plus margin.' >&2
  exit 1
fi
{
  date -Is
  uname -a
  python3 --version
  getconf PAGESIZE
  free -h
  lsblk -o NAME,SIZE,TYPE,FSTYPE,MOUNTPOINTS
  df -h .
} | tee env.txt
if ! command -v iostat >/dev/null 2>&1; then
  echo 'iostat not installed. Optional: sudo apt install sysstat; continuing without it.'
  python3 day11_io_modes.py --size-mib 512 --block-kib 1024 --rounds 3 --device vda | tee console.txt
else
  iostat -dx -y 1 > iostat.log &
  monpid=$!
  trap 'kill "$monpid" 2>/dev/null || true' EXIT
  python3 day11_io_modes.py --size-mib 512 --block-kib 1024 --rounds 3 --device vda | tee console.txt
  kill "$monpid" 2>/dev/null || true
  wait "$monpid" 2>/dev/null || true
  trap - EXIT
fi
printf '\nCreated: env.txt, filesystem.txt, console.txt, io-modes-results.csv; iostat.log if installed\n'
