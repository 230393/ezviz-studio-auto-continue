import os, platform, sys, time, traceback
from . import winapi as W
from .detector import find_popup
from .env_win import WinEnv

def run(path):
    out = [f"EZVIZ Auto Continue V4 diagnostics  {time.ctime()}",
           f"python {sys.version.split()[0]}  {platform.platform()}",
           f"this tool elevated: {W.self_is_admin()}", ""]
    pids = W.ezviz_pids()
    out.append(f"EZVIZ pids: {pids}")
    for pid in pids:
        out.append(f"  pid {pid} elevated: {W.process_elevation(pid)}   (None = cannot query -> usually HIGHER privilege)")
    env = WinEnv(); st = env.ezviz_state(); out.append(f"state: {st}")
    for h, title, cls, rect in W.top_windows(set(pids)):
        out.append(f"  window hwnd={h} title={title!r} class={cls!r} rect={rect} minimized={W.is_minimized(h)}")
    cap = env.capture()
    if cap is not None:
        p = find_popup(cap[0])
        out.append(f"visual popup now: {p}")
    else:
        out.append("capture: unavailable")
    try:
        from . import uia
        if env._hwnd:
            out.append("\n--- UI Automation tree (EZVIZ) ---")
            import uiautomation as auto
            with auto.UIAutomationInitializerInThread():
                out.append(uia.dump_tree(env._hwnd))
                c = uia.find_continue(env._hwnd, 1.0)
                out.append(f"\nUIA 'Continue' control found: {bool(c)}")
    except Exception:
        out.append("UIA error:\n" + traceback.format_exc())
    open(path, "w", encoding="utf-8").write("\n".join(out))
    return path
