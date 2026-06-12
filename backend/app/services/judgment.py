"""Pass/fail judgment from measurement rules."""


def judge(item, measured: float | None) -> str | None:
    if measured is None:
        return None
    rule = item.rule_type or "plus_minus"
    if rule == "plus_minus":
        if item.spec_center is None or item.spec_tolerance is None:
            return None
        lo = item.spec_center - item.spec_tolerance
        hi = item.spec_center + item.spec_tolerance
        return "OK" if lo <= measured <= hi else "NG"
    if rule == "max_only":
        if item.spec_max is None:
            return None
        return "OK" if measured <= item.spec_max else "NG"
    if rule == "range":
        if item.spec_min is None or item.spec_max is None:
            return None
        return "OK" if item.spec_min <= measured <= item.spec_max else "NG"
    return None
