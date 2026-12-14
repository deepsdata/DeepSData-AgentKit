def total(lines):
    """Return the total in integer cents for (unit price, quantity) pairs."""
    return sum(price * count for price, count in lines)
