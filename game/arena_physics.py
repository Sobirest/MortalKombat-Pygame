"""Односторонние платформы и границы арены, общие для игрока и бота."""


def supported(rect, ground, platforms):
    return rect.bottom == ground or any(
        rect.bottom == platform.top and rect.right > platform.left and rect.left < platform.right
        for platform in platforms)


def fall(rect, velocity, gravity, ground, platforms):
    previous_bottom = rect.bottom
    velocity += gravity
    rect.y += velocity
    if velocity >= 0:
        landings = [ground] if previous_bottom <= ground <= rect.bottom else []
        landings.extend(p.top for p in platforms if previous_bottom <= p.top <= rect.bottom
                        and rect.right > p.left and rect.left < p.right)
        if landings:
            rect.bottom = min(landings)
            return 0
    if rect.bottom > ground:
        rect.bottom = ground
        return 0
    return velocity
