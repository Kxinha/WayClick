%global appname wayclick

# systemd-rpm-macros define _udevrulesdir, e ele não está num fedora:latest
# pelado — que é onde o CI monta. Sem este fallback o %files quebra com
# 'File must begin with "/"', que é o que derrubou a v1.3.1 e a v1.3.2.
%{!?_udevrulesdir: %global _udevrulesdir %{_prefix}/lib/udev/rules.d}

Name:           wayclick
Version:        1.24.0
Release:        1%{?dist}
Summary:        Autoclicker for Wayland, using /dev/uinput

License:        MIT
URL:            https://github.com/Kxinha/WayClick
Source0:        %{name}-%{version}.tar.gz

BuildArch:      noarch
BuildRequires:  desktop-file-utils
Requires:       python3 >= 3.9
Requires:       python3-pyside6
Recommends:     (python3-pyside6-multimedia or python3-pyside6)
# os passos que olham a tela: achar imagem, cor de um ponto
Recommends:     python3-numpy
Recommends:     python3-gobject
Recommends:     pipewire-gstreamer
Recommends:     gstreamer1-plugins-base
Suggests:       passt

%description
An autoclicker that works on Wayland. It creates a virtual mouse in the kernel
through /dev/uinput, so its clicks arrive as real input with no X11, no xdotool
and nothing running as root. Goes from 1 click/s down to a 0.1 ms interval,
with a global hotkey, a hold mode, a multi-key keyboard macro, per-window key injection
and an anti-AFK nudge.

Members of the 'input' group can use it right after install; the package ships
the udev rule that grants that group access to /dev/uinput.

%prep
%autosetup

%build
# nada a compilar: um arquivo Python

%install
install -Dpm 0755 wayclick.py %{buildroot}%{_datadir}/%{name}/wayclick.py
install -d %{buildroot}%{_bindir}
cat > %{buildroot}%{_bindir}/%{name} <<'LAUNCH'
#!/usr/bin/env bash
exec python3 /usr/share/wayclick/wayclick.py "$@"
LAUNCH
chmod 0755 %{buildroot}%{_bindir}/%{name}
install -Dpm 0644 packaging/wayclick.desktop %{buildroot}%{_datadir}/applications/%{name}.desktop
install -Dpm 0644 packaging/wayclick.svg %{buildroot}%{_datadir}/icons/hicolor/scalable/apps/%{name}.svg
install -Dpm 0644 packaging/99-wayclick-uinput.rules %{buildroot}%{_udevrulesdir}/99-wayclick-uinput.rules
install -Dpm 0644 packaging/uinput.conf %{buildroot}%{_prefix}/lib/modules-load.d/wayclick-uinput.conf
install -Dpm 0644 LICENSE %{buildroot}%{_datadir}/licenses/%{name}/LICENSE

%check
desktop-file-validate %{buildroot}%{_datadir}/applications/%{name}.desktop
python3 -c "import ast,sys; ast.parse(open('wayclick.py').read())"

%post
/usr/sbin/udevadm control --reload-rules >/dev/null 2>&1 || :
/usr/sbin/modprobe uinput >/dev/null 2>&1 || :
/usr/bin/gtk-update-icon-cache -f -t %{_datadir}/icons/hicolor >/dev/null 2>&1 || :
/usr/bin/update-desktop-database %{_datadir}/applications >/dev/null 2>&1 || :

%files
%license LICENSE
%doc README.md README.pt-BR.md
%{_bindir}/%{name}
%{_datadir}/%{name}/
%{_datadir}/applications/%{name}.desktop
%{_datadir}/icons/hicolor/scalable/apps/%{name}.svg
%{_udevrulesdir}/99-wayclick-uinput.rules
%{_prefix}/lib/modules-load.d/wayclick-uinput.conf

%changelog
* Thu Dec 17 2026 Kxinha <noreply@github.com> - 1.24.0-1
- Fisch by AltS2: General and custom presets recognize reel skins by
  shape, preset image preview with color picking, custom fish marker
  color, recovery of late or missed casts, active time and cycles per
  minute.

* Wed Dec 16 2026 Kxinha <noreply@github.com> - 1.23.0-1
- Fisch by AltS2: General, Normal, Merlin's Staff and custom rod presets
  with their own colors and reel area, item hotbar profiles with
  intervals, limits and use counters, stop after a number of cycles,
  Blue, AMOLED and White themes, help on every field.
- About names the project owner and credits AltS2.

* Tue Dec 15 2026 Kxinha <noreply@github.com> - 1.22.1-1
- Fisch by AltS2: reads only the meter or reel area straight from KWin on
  KDE (portal elsewhere), finds the meter again after a camera zoom.

* Tue Dec 15 2026 Kxinha <noreply@github.com> - 1.22.0-1
- Games > Roblox > Fisch fishing macro by AltS2: cast by reading the
  meter, Shake with Enter, predictive reel bar control, F2/F3.

* Wed Dec 09 2026 Kxinha <noreply@github.com> - 1.21.1-1
- Update now downloads, checks and installs the new version (package,
  AppImage or install.sh copy), then Restart now opens it.

* Wed Dec 09 2026 Kxinha <noreply@github.com> - 1.21.0-1
- Crosshair page: an overlay crosshair above full screen games (cross,
  dot, circle, T or an image; color or RGB, border, sizes, offset),
  optionally only while a chosen app is in full screen, with a hotkey.
- Recoil page: pulls the mouse down while the left button is held, with
  delay, stop time, only while aiming, app condition and a hotkey.
- Each macro can have its own on/off hotkey, and Import AHK lets you
  change the hotkeys and the Suspend key before adding.

* Mon Dec 07 2026 Kxinha <noreply@github.com> - 1.20.0-1
- Tower Defense: walks to the map vote boards and presses E Vote by
  itself, learns each board's photo, skips maps no strategy plays,
  closes and reopens the game when a match lands on such a map or the
  lobby never shows, trusts the chosen map when started mid match.

* Sun Dec 06 2026 Kxinha <noreply@github.com> - 1.19.1-1
- Tower Defense: a click the game answers with "you can't place here"
  moves on to the next point at once. Reconnect verified in game.

* Sun Dec 06 2026 Kxinha <noreply@github.com> - 1.19.0-1
- Tower Defense: when the random map is not the one of the chosen
  strategy, a strategy of the same mode whose map photo matches plays
  that match instead.

* Sun Dec 06 2026 Kxinha <noreply@github.com> - 1.18.1-1
- Tower Defense: a tower counts as placed only when the tower count goes
  up, an upgrade only when the cash drops; the ring color is no longer
  trusted. Wave and cash are read on light maps, a tower in hand is seen on
  any ground, late actions keep trying. Won a whole Easy match in game.
* Sun Dec 06 2026 Kxinha <noreply@github.com> - 1.18.0-1
- Tower Defense: strategies by wave, like Tower Defense Macro on Windows.
  16 ready strategies with credits to their authors, placed by wave with
  upgrades, sells, Skip wave rules, the lobby (mode, Solo, map vote),
  Restart or Return to Lobby after the match and Reconnect.
- The view is lined up with a photo of the strategy's map.
* Sun Dec 06 2026 Kxinha <noreply@github.com> - 1.17.0-1
- Sober accounts: Anti AFK per account presses Space every 10 minutes in
  that account's window while it is open, with no focus (◉ relay).
- Update check works again after the GitHub and GitLab accounts were
  renamed: it reads the GitHub releases page (no API rate limit) and asks
  GitLab and the GitHub API by id, which a rename cannot break.
* Wed Dec 02 2026 gabrielmf1998 <noreply@github.com> - 1.16.1-1
- Send key to a window: windows WayClick opened (◉) now get the mouse
  pointer with the keyboard for the moment of the key. Roblox in game takes
  keys only then, so 1.16.0 reached Sober but did nothing in game; tested in
  a Roblox game with the window in the background and minimized.
* Tue Dec 01 2026 gabrielmf1998 <noreply@github.com> - 1.16.0-1
- Send key to a window: windows WayClick opened itself (Sober accounts, and
  the usual Sober opened with the new Open my usual Sober button) take keys
  with no focus change, even minimized, through a small Wayland relay that
  keeps the Flatpak sandbox (marked with a filled circle on the Window page).
- Sober accounts: each window title carries the account name, and a saved
  row finds the same account again after it reopens.
* Tue Dec 01 2026 gabrielmf1998 <noreply@github.com> - 1.15.0-1
- Sober accounts: a frame rate limit per account (5 to 240 FPS, or the
  Roblox menu), written as the Roblox FramerateCap before the account opens,
  so alt accounts can run at 30 or 10 while the main one runs at 120.
- Settings > Sound volume is a slider from 0 (off) to 100%, on the cubic
  curve of the PipeWire volumes, 50% by default.
* Sun Nov 29 2026 gabrielmf1998 <noreply@github.com> - 1.14.2-1
- The hotkey sounds play again when Notification Sounds are muted in KDE:
  they go through a QAudioSink with their own entry in the volume mixer
  instead of a QSoundEffect, which Qt 6.12 opens as a notification.
- Stereo output at the full level of the sound, each stream closed after it
  plays, and the sound output looked up right after opening instead of on
  the first F8 (about 600 ms on Qt 6.12).
- Tests: the harness has no audio server, and t_sounds_kwin records the
  sounds from a box with notifications muted.

* Sun Nov 29 2026 gabrielmf1998 <noreply@github.com> - 1.14.1-1
- The hotkey sounds are louder and longer: two notes of 75 ms with
  harmonics at -1.9 dBFS, where the old beep was 69 ms at -13.4 dBFS and
  got lost under game audio
- A start delay ticks each second and plays a sound when clicking begins
- Settings > Sound volume (25, 50, 75 or 100%) with a sample when picked

* Fri Nov 27 2026 gabrielmf1998 <noreply@github.com> - 1.14.0-1
- Send key to a window takes a list: up to 8 windows, each with its own
  key and interval, and the same window can take two keys
- Wayland windows get the focus for about a tenth of a second; what you
  type meanwhile is held and arrives right after, in your window
- A window that is covered, minimized or on another desktop stays
  invisible during that instant, comes back minimized, and the desktop,
  the focus and the order of the windows are the ones from before
- X11 windows and windows in the Dock never take the focus, each kind on
  its own lane, so they do not wait for the Wayland ones
- KWin calls go through the D-Bus connection WayClick already has,
  instead of one gdbus process per call, so window steps answer faster
- If WayClick stops in the middle of that instant, the window it hid is
  shown again as soon as WayClick opens

* Fri Nov 27 2026 gabrielmf1998 <noreply@github.com> - 1.13.0-1
- An AutoHotkey interpreter inside WayClick: a Run AutoHotkey code step
  runs v1 or v2 code with variables, math, functions, loops and timers,
  and Import AHK uses it for hotkeys whose bodies are real programs
- Hotstrings: a macro can run when a text is typed, like ::btw::by the
  way, with the *, ?, C, C1, B0 and O options
- Window conditions: a macro can work only in one window, or everywhere
  but it, like #IfWinActive, #IfWinNotActive and #HotIf WinActive()
- #MaxThreadsPerHotkey from a script lets a second press stop a while
  loop
- A sound when a macro turns on or off (toggle macros by default, an
  option for the others), and a Settings menu entry to silence them
* Fri Nov 27 2026 gabrielmf1998 <noreply@github.com> - 1.12.0-1
- Suspend hotkey on the Hotkeys page, like F7::Suspend in AutoHotkey: it
  switches the hotkey macros off and on and the game never receives it
- Check a pixel color can search an area, like PixelSearch, and click
  where it found the color
- Import AHK converts PixelGetColor, PixelSearch and ImageSearch with
  their if/else into screen steps (v1 BGR and column order, v2 RGB), and
  Suspend into the Suspend hotkey
- Loops of Send and a short Sleep hold each press for that Sleep, so the
  bhop script (hold Space, F9 every 15 ms) runs at about 32 presses/s
* Tue Nov 24 2026 gabrielmf1998 <noreply@github.com> - 1.11.1-1
- Each Sober account gets a time namespace of its own. Sober locks parts
  of /proc/self/ns/time, and an account sharing it with the usual Sober
  stopped 1 to 3 minutes after opening at status != SL_RESULT_SUCCESS
- The Sober accounts page says when an account is up, when it closes by
  itself, and why Sober stopped, from the FATAL line of its log

* Tue Nov 24 2026 gabrielmf1998 <noreply@github.com> - 1.11.0-1
- Sober accounts: more copies of Sober next to the usual one, each with
  its own Roblox sign-in, settings and a network of its own through pasta,
  so two accounts play at the same time, on the desktop or in the Dock
- The Dock picks which Sober it opens, the usual one or an account, and
  says so when a link cannot reach an account that is already open
- A sidebar in groups replaces the tabs, with search (Ctrl+F), Ctrl+Tab
  and Ctrl+PgDown, and only icons when the window is narrow
- uninstall.sh keeps the Sober accounts unless --purge, and never removes
  one that is open

* Sat Nov 21 2026 gabrielmf1998 <noreply@github.com> - 1.10.0-1
- The Tower Defense tab shows the game of the Dock inside WayClick about
  20 times a second, and mouse, wheel and keys over it go to the game
- Strategies with five towers and their spots, a timeline recorded by
  playing on the view or edited by hand, the lobby buttons and a lobby
  macro, shared as .wayclick files with their pictures
- A farm that only looks at the screen plays the matches by itself, with
  Start F4, Stop F5 and Pause F6, tries a tower again until it goes down,
  clicks skip wave, counts victories and defeats, reconnects and opens the
  game again by its link when it closes
- A log, the counts and a Discord report after each match

* Fri Nov 20 2026 gabrielmf1998 <noreply@github.com> - 1.9.0-1
- The Dock opens the game (Sober by default) inside a KWin of its own, in a
  window of fixed size, and Dock macros send keys, clicks and the wheel only
  to it and capture only it, so the desktop keeps its mouse and keyboard
- Screen, image, color and window steps of a Dock macro look at the Dock
  with no screen sharing dialog, even while its window is covered or
  minimized
- A roblox:// link in a Dock macro opens inside the Dock
- Record, Pick on screen and the Farm assistant work in the Dock

* Fri Nov 20 2026 gabrielmf1998 <noreply@github.com> - 1.8.0-1
- Watch steps keep looking for an image, a pixel color or a window while
  the next steps run, and can click it or take the macro to another step
- Window steps find a window by app name or by its whole title through
  KWin, wait for it to open or close and bring it to the front
- Count steps, Stop after N runs, and {run}, {time} and counters in
  notifications
- Record in the macro editor turns keys, clicks, drags and the wheel into
  steps
- Farm assistant builds a whole match farm, from opening the game and the
  lobby buttons to a strategy, skip and reconnect buttons, the end of the
  match and a Discord report
- Export and Import share macros with their pictures as .wayclick files,
  without webhooks or unsafe links

* Fri Nov 20 2026 gabrielmf1998 <noreply@github.com> - 1.7.1-1
- Imported AutoHotkey timers and waits shorter than 15.6 ms run every
  15.6 ms, like AutoHotkey on Windows, so a game that reads fewer keys per
  second no longer keeps getting keys after the macro stops; the import
  report says so
- A hotkey macro on the arm/disarm key (F8 by default, common in game
  scripts) takes that key while macros are on, and the clicker no longer
  arms with it; the Hotkeys tab and the import report warn about it
- New end to end test against Roblox (Sober) in a nested KWin with the real
  KDE share dialog: imported scripts, image and pixel steps, webhook
  screenshots, the restore token and every dialog choice

* Fri Nov 20 2026 gabrielmf1998 <noreply@github.com> - 1.7.0-1
- Screen steps in hotkey macros: go to an exact screen position and click,
  find an image on screen, check a pixel color, send a notification or a
  Discord webhook with screenshots, open a link or file
- Image and color steps can wait until something appears or disappears,
  and choose what comes next: continue, stop, start over or go to a step
- Pick on screen takes a position, a color or a picture from the screen,
  through the ScreenCast portal, remembered with a restore token
- An absolute pointer device puts the cursor on an exact pixel, with an
  optional curved, hand like movement and a random offset
- Import AHK turns Click X, Y and MouseMove X, Y into screen positions
- Image search checks every candidate in color, and keeps fine textures at
  full size, so look alikes in another color are not taken for the picture

* Wed Nov 18 2026 gabrielmf1998 <noreply@github.com> - 1.6.0-1
- Hotkey macros in the AutoHotkey style: each with its own hotkey, toggle,
  while held, once or always, and a list of steps
- The hotkey can be hidden from the game, like AutoHotkey does
- Import AHK turns the hotkeys of a .ahk script (v1 or v2) into macros;
  also wayclick --import FILE [--dry-run]
- The arm hotkey can be hidden from other apps too
- One input reader shared by every hotkey, relaying grabbed keyboards
- Timers sleep instead of spinning from 1 ms up, so nothing starves the relay

* Tue Sep 30 2026 gabrielmf1998 <noreply@github.com> - 1.5.0-1
- One Trigger field: any key or any mouse button, set by pressing it
- Two trigger modes instead of three; the trigger decides how it listens
- The hotkey is named for its job: arm/disarm, not trigger
- Thumb mouse buttons usable as trigger and as click

* Sun Sep 13 2026 gabrielmf1998 <noreply@github.com> - 1.4.0-1
- Keyboard macro takes several keys, each with its own interval
- Trigger picks which engines it holds, and says so before you press it
- Checks GitHub and GitLab for a newer release
- Hold mode no longer eats the mouse button when clicking is off

* Sat Aug 29 2026 gabrielmf1998 <noreply@github.com> - 1.3.0-1
- Tabs, system color schemes, new icons
