from builtins import map as apply_all

_ = apply_all(pow, xs, ys)  # B912: 4
_ = apply_all(pow, xs, ys, strict=False)
_ = apply_all(str, xs)


def use_custom_map(apply_all):
    return apply_all(pow, xs, ys)
