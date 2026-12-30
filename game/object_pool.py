"""M72 $07A6 and $07EC. Free offsets travel through a FIFO, active ones through a sorted list."""

from .force import word, put


def allocate(ram, priority, handler):
    head = word(ram, 0x2EE0)
    if head == word(ram, 0x2EE2):
        return None
    slot = word(ram, 0x2054 + head)
    put(ram, 0x2EE0, (head + 2) % 192)
    put(ram, slot, handler)
    after = 0x540
    while word(ram, after + 24) < priority:
        after = word(ram, after + 28)
    before = word(ram, after + 26)
    put(ram, slot + 24, priority)
    put(ram, slot + 26, before)
    put(ram, slot + 28, after)
    put(ram, after + 26, slot)
    put(ram, before + 28, slot)
    return slot, before


def recycle(ram, slot):
    before, after = word(ram, slot + 26), word(ram, slot + 28)
    put(ram, after + 26, before)
    put(ram, before + 28, after)
    # Preserve the successor. The dispatcher reads it after the callback returns.
    for offset in (0, 4, 8):
        put(ram, slot + offset, 0)
    tail = word(ram, 0x2EE2)
    put(ram, 0x2054 + tail, slot)
    put(ram, 0x2EE2, (tail + 2) % 192)
    return before, after
