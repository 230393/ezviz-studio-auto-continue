"""Strategy 1: Microsoft UI Automation. Asks EZVIZ's own button to perform its
action (Invoke / DoDefaultAction) - no mouse, no focus, no coordinates.
Works only if EZVIZ exposes the button through accessibility (Qt does so on demand
once a UIA client asks). Returns None/False cleanly when it doesn't."""
import uiautomation as auto

NAMES = ("Continue",)

def find_continue(hwnd, max_seconds=0.8):
    root = auto.ControlFromHandle(hwnd)
    if not root:
        return None
    for name in NAMES:
        c = auto.Control(searchFromControl=root, searchDepth=30, Name=name)
        if c.Exists(max_seconds, 0.2, False):
            return c
    return None

def invoke(control):
    """Return (ok, how). 'ok' only means the pattern call did not raise; the
    engine still verifies the popup actually went away."""
    try:
        p = control.GetInvokePattern()
        if p:
            p.Invoke(); return True, "UIA InvokePattern"
    except Exception as e:
        err = f"Invoke failed: {e}"
    else:
        err = "no InvokePattern"
    try:
        p = control.GetLegacyIAccessiblePattern()
        if p:
            p.DoDefaultAction(); return True, "MSAA DoDefaultAction"
    except Exception as e:
        err += f"; MSAA failed: {e}"
    return False, err

def dump_tree(hwnd, max_depth=12, max_nodes=600):
    """Diagnostics: text outline of what EZVIZ exposes."""
    lines = []; n = [0]
    def walk(c, d):
        if n[0] >= max_nodes or d > max_depth: return
        n[0] += 1
        try:
            pats = []
            for nm in ("Invoke", "LegacyIAccessible"):
                try:
                    if getattr(c, "Get%sPattern" % nm)(): pats.append(nm)
                except Exception: pass
            lines.append("  " * d + f"{c.ControlTypeName} name={c.Name!r} class={c.ClassName!r} rect={tuple(c.BoundingRectangle) if c.BoundingRectangle else None} patterns={pats}")
        except Exception as e:
            lines.append("  " * d + f"<error {e}>")
        for ch in c.GetChildren():
            walk(ch, d + 1)
    root = auto.ControlFromHandle(hwnd)
    if root: walk(root, 0)
    return "\n".join(lines)
