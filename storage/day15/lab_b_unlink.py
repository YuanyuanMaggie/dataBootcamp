# lab_b_unlink.py
import os

path = "lab-b/open-file.txt"

with open(path, "wb") as f:
    f.write(b"Hello Storage")

fd = os.open(path, os.O_RDONLY)

try:
    print("Before unlink:", os.fstat(fd))
    os.unlink(path)

    print("Path exists:", os.path.exists(path))
    print("Link count:", os.fstat(fd).st_nlink)
    print("Data from open FD:", os.read(fd, 100))
    print("FD target:", os.readlink(f"/proc/self/fd/{fd}"))
finally:
    os.close(fd)