import os

path = "offset-demo.bin"

with open(path, "wb") as f:
    f.write(b"ABCDEFGHIJKLMNOPQRSTUVWXYZ")

fd1 = os.open(path, os.O_RDONLY)
fd2 = os.open(path, os.O_RDONLY)
fd3 = os.dup(fd1)


def show_offsets():
    for name, fd in [
        ("fd1", fd1),
        ("fd2", fd2),
        ("fd3", fd3),
    ]:
        print(
            name,
            "fd =", fd,
            "inode =", os.fstat(fd).st_ino,
            "offset =", os.lseek(fd, 0, os.SEEK_CUR)
        )


try:
    print("=== Initial ===")
    show_offsets()

    print("\n=== Read 5 bytes from fd1 ===")
    print(os.read(fd1, 5))
    show_offsets()

    print("\n=== Read 3 bytes from fd3 ===")
    print(os.read(fd3, 3))
    show_offsets()

    print("\n=== Read 2 bytes from fd2 ===")
    print(os.read(fd2, 2))
    show_offsets()

    print("\n=== Seek fd1 to byte 10 ===")
    os.lseek(fd1, 10, os.SEEK_SET)
    show_offsets()

    print("\n=== pread at offset 20 ===")
    print(os.pread(fd1, 3, 20))
    show_offsets()

finally:
    for fd in (fd1, fd2, fd3):
        os.close(fd)