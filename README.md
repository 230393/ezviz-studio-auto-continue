# EZVIZ Auto Continue

Automatically accepts the **"Streaming media has been playing for a long time. Do you want to continue?"**
popups in the **EZVIZ Studio Windows app**, so your live camera view keeps running. It handles both:

- the dark *"Streaming media has been playing for a long time. Do you want to continue?"* popup, and
- the light *"Prompt Information - You've viewed the video for 5 minutes"* dialog (button shows a countdown, e.g. "Continue 4").

> Unofficial community tool. Not affiliated with or endorsed by EZVIZ. It only clicks the **Continue**
> button; it does not unlock, bypass or activate any paid feature (it never touches "Activate Video VIP").

## Quick start (no Python needed)

1. Go to the **[Releases](../../releases)** page and download `EZVIZ_Auto_Continue_V4.exe`.
2. Double-click it. If Windows shows "Windows protected your PC", click **More info → Run anyway**
   (see [Windows warnings](#windows-warnings)).
3. Open EZVIZ Studio and start a live view as usual.
4. In this app press **Start monitoring**, and leave both windows open.
   Keep the EZVIZ window visible (not minimized, not covered by another window).

When the popup appears the app clicks Continue, checks that the popup really disappeared and that the
video is still moving, and counts it under **VERIFIED dismissals**.

### If nothing happens
- If the status says EZVIZ runs at a higher privilege level, press **Restart as administrator**.
  (On the author's PC this was required, and the app has to match EZVIZ's privilege level.)
- Press **Diagnostics**; a file `EZVIZ_V4_diagnostics.txt` is saved in your user folder.
  [Open an issue](../../issues/new/choose) and attach it together with `EZVIZ_Auto_Continue_V4.log`.

## Windows warnings
The exe is not code-signed, so Windows SmartScreen or an antivirus may warn about an unknown publisher.
That is common for small open-source tools. The complete source is in this repository: you can read it
or build the exe yourself (below). The app does not use the internet, does not change EZVIZ, and does not
touch any EZVIZ files.

## Status of testing
Confirmed working by the author on one PC (Windows 10, 1920x1080, one EZVIZ Studio version, running as
administrator). Other setups (DPI scaling, multiple monitors, other EZVIZ versions) are untested, so please
report results in Issues.

## How it works
- **Detection:** finds the fixed-colour blue "Activate Video VIP" button, then the "Continue" button to its
  left, which must have Continue's thin grey outline. It never targets the VIP button.
- **Three click methods, tried in order and remembered per PC:** (1) UI Automation invoke,
  (2) direct window messages, (3) real mouse input with a hover approach that restores your cursor and
  previous window afterwards. On the author's PC only method 3 was accepted by EZVIZ.
- **Verification:** a click only counts if the popup is gone on two consecutive checks; the video area is then
  checked for changing pixels, and a frozen picture is reported as a warning, not a success.
- It never minimizes, restores or restarts EZVIZ.
- A normal-privilege program cannot send input to an elevated window (Windows UIPI), which is why the app
  detects this case and offers to restart as administrator.

## Limits
- The popup must be visible on screen.
- Button geometry was measured at 100% scaling on 1920x1080; the detector rescales by button size, but
  unusual layouts may need re-measuring (`ezviz_continue/detector.py`).
- Real input briefly moves your mouse to the button and back (about half a second).
- An EZVIZ update that changes the popup's look may require an update here.

## Build it yourself
Requires Python 3.10+ (tick "Add to PATH"). Double-click `BUILD_EXE_ON_WINDOWS.bat`; the exe appears in
`dist\`. Or run from source with `RUN_FROM_SOURCE.bat`. Tests (any OS): `python tests/test_engine.py`
(they use synthetic images, no camera footage).

## Contributing
Reports of what works or fails on your setup are the most valuable contribution. Pull requests welcome.

## License
MIT, see [LICENSE](LICENSE).
