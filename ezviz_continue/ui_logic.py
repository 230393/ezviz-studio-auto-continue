"""Pure helpers for the UI (no tkinter) so they can be unit-tested anywhere."""

def classify(status_text):
    """Map an engine status line to (level, headline). Levels: ok, busy, warn, bad, idle."""
    t = (status_text or "").strip()
    low = t.lower()
    if low.startswith("failed") or "internal error" in low:
        return "bad", "Needs attention"
    if low.startswith("ok via"):
        return "ok", "Popup handled"
    if "frozen" in low or "could not check" in low:
        return "warn", "Check EZVIZ"
    if low.startswith("popup found"):
        return "busy", "Clicking Continue..."
    if low.startswith("waiting") or "minimized" in low or "no visible window" in low or "higher privilege" in low:
        return "warn", "Waiting"
    if low.startswith("monitoring"):
        return "ok", "Watching for popups"
    if low.startswith("stopped"):
        return "idle", "Stopped"
    return "idle", "Ready"

def summary_line(stats):
    ok = ", ".join(f"{k}: {n}/{stats.per_strategy_try.get(k, 0)}" for k, n in stats.per_strategy_ok.items())
    return ok or "none yet"

def _rgb(h): return tuple(int(h[i:i + 2], 16) for i in (1, 3, 5))

def blend(c1, c2, t):
    """Colour between two '#rrggbb' values (t=0 -> c1, t=1 -> c2)."""
    a, b = _rgb(c1), _rgb(c2)
    return "#%02x%02x%02x" % tuple(int(round(a[i] + (b[i] - a[i]) * t)) for i in range(3))

def lighten(c, amt=0.18): return blend(c, "#ffffff", amt)
def darken(c, amt=0.22): return blend(c, "#000000", amt)
