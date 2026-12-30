def arithmetic_flags(old, a, b, subtract=False, bits=16):
    """Arithmetic status bits shared by the temporary V30 bridges."""
    sign = 1 << (bits-1)
    mask = 2*sign - 1
    a &= mask
    b &= mask
    result = a - b if subtract else a + b
    carry = result < 0 or result > mask
    overflow = ((a ^ b) if subtract else ~(a ^ b)) & (a ^ result) & sign
    result &= mask
    return ((old & ~0x8D5) | carry | (4 if (result & 255).bit_count() % 2 == 0 else 0)
            | ((a ^ b ^ result) & 16) | (64 if result == 0 else 0)
            | (128 if result & sign else 0) | (2048 if overflow else 0))
