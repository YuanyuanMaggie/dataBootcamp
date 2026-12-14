#!/usr/bin/env python3
"""Day 09: tiny deterministic, page-mapped, log-structured FTL toy.
Not an SSD benchmark or firmware emulator.
Run: python3 ftl_sim.py
"""
import csv
import random
from pathlib import Path

BLOCKS = 8
PAGES = 4
FREE = None


class TinyFTL:
    def __init__(self):
        # Each cell: None (erased), or (LBA, valid_bool).
        self.flash = [[FREE] * PAGES for _ in range(BLOCKS)]
        self.mapping = {}  # LBA -> (block, page)
        self.logical_writes = 0
        self.nand_programs = 0  # host programs + GC relocations
        self.gc_copies = 0
        self.gc_reads = 0
        self.block_erases = 0
        self.rows = []

    def free_positions(self, excluded_block=None):
        return [(b, p) for b in range(BLOCKS) if b != excluded_block
                for p in range(PAGES) if self.flash[b][p] is FREE]

    def program(self, lba, excluded_block=None):
        slots = self.free_positions(excluded_block)
        if not slots:
            raise RuntimeError("out of erased pages: reduce live LBA set")
        b, p = slots[0]
        assert self.flash[b][p] is FREE
        self.flash[b][p] = (lba, True)
        self.mapping[lba] = (b, p)
        self.nand_programs += 1

    def garbage_collect(self):
        available = len(self.free_positions())
        candidates = []
        for b, block in enumerate(self.flash):
            invalid = sum(cell is not FREE and not cell[1] for cell in block)
            live = sum(cell is not FREE and cell[1] for cell in block)
            # Only reclaim blocks containing stale pages; ensure safe relocation
            outside_free = len(self.free_positions(excluded_block=b))
            if invalid and live <= outside_free:
                candidates.append((-invalid, live, b))
        if not candidates:
            raise RuntimeError("no safe GC victim; insufficient overprovisioning")
        _, _, victim = min(candidates)
        for cell in list(self.flash[victim]):
            if cell is not FREE and cell[1]:
                lba, _ = cell
                self.gc_reads += 1
                self.program(lba, excluded_block=victim)
                self.gc_copies += 1
        self.flash[victim] = [FREE] * PAGES
        self.block_erases += 1
        return victim

    def write(self, lba, phase):
        gc_before = self.gc_copies
        erase_before = self.block_erases
        nand_before = self.nand_programs
        # Proactive GC: leave one full erase-block worth of headroom when possible.
        # This threshold/policy is pedagogical, not a real SSD algorithm.
        if len(self.free_positions()) <= PAGES and any(
            cell is not FREE and not cell[1]
            for block in self.flash for cell in block
        ):
            self.garbage_collect()
        if lba in self.mapping:
            old_b, old_p = self.mapping[lba]
            self.flash[old_b][old_p] = (lba, False)
        self.program(lba)
        self.logical_writes += 1
        copies = self.gc_copies - gc_before
        erases = self.block_erases - erase_before
        # Arbitrary *work units*, NOT microseconds or real latency.
        work_units = 1 + 2 * copies + 5 * erases
        self.rows.append({
            "step": self.logical_writes, "phase": phase, "lba": lba,
            "nand_programs_this_write": self.nand_programs - nand_before,
            "gc_copies_this_write": copies, "block_erases_this_write": erases,
            "free_pages_after": len(self.free_positions()),
            "toy_work_units": work_units,
        })
        # A key must always point to a currently valid physical page.
        assert all(self.flash[b][p] == (key, True)
                   for key, (b, p) in self.mapping.items())

    def stats(self):
        return {
            "host_logical_page_writes": self.logical_writes,
            "nand_page_programs": self.nand_programs,
            "gc_copied_pages": self.gc_copies,
            "gc_read_pages": self.gc_reads,
            "erase_operations": self.block_erases,
            "WAF": round(self.nand_programs / self.logical_writes, 3),
            "max_work_units": max(row["toy_work_units"] for row in self.rows),
        }

    def layout(self):
        for b, block in enumerate(self.flash):
            parts = []
            for c in block:
                parts.append("---" if c is FREE else ("V" if c[1] else "x") + str(c[0]).zfill(2))
            print(f"Block {b}: {' '.join(parts)}")


def main():
    sim = TinyFTL()
    rng = random.Random(9)
    # Fill 20 / 32 physical slots with 20 distinct logical addresses.
    for lba in range(20):
        sim.write(lba, "initial_fill")
    print("BEFORE updates", sim.stats())
    for _ in range(40):
        sim.write(rng.randrange(4), "random_update")
    sim.layout()
    print("AFTER updates", sim.stats())
    assert sim.nand_programs == sim.logical_writes + sim.gc_copies
    assert sim.nand_programs > sim.logical_writes  # this trace must trigger migration
    assert len(sim.mapping) == 20
    out = Path("ftl_events.csv")
    with out.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(sim.rows[0]))
        writer.writeheader()
        writer.writerows(sim.rows)
    print(f"Saved {out.resolve()}")


if __name__ == "__main__":
    main()