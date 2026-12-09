# Sona Education 3

ACT and SAT practice for **blind and sighted students**, on Linux, Android and Windows.
The Linux version uses Python and **GTK 3** and is packaged for **NixOS**. Free software
under the **GNU GPL v3 or later**.

## The apps

* **ACT**: two practice tests, each with English, Math, Reading and Science.
* **SAT**: two practice tests, each with two Reading and Writing modules and two Math modules.

There are 160 questions in all. Every section can be taken in two ways:

* **Practice**: hear the answer and the reason after every question.
* **Test**: answers come at the end, and you can go back. Choose no time limit, standard time,
  time and a half, or double time in Settings.

Both apps also have pages about the tests, accommodations and tips.

The tests are shorter than the real ones, and scores are percents, not official scores. All
questions are original and multiple choice. ACT and SAT are trademarks of their owners, who did
not make or approve this app.

## Sign in and keep your progress

Pick a profile, create one (the password is optional), or continue as a guest. Scores, settings,
and your place and remaining time are saved as you go. Everything stays on your own device.
Passwords are stored only as salted hashes. They are a simple lock for shared devices, not strong
security, and a forgotten one cannot be recovered.

## Download for Android and Windows

Get these from the Releases page on GitHub:

* **Android 8 or newer**: `SonaEducation3.apk`, made for TalkBack. It needs no internet and asks for no permissions.
* **Windows 10 and 11**: `SonaEducation3-Setup.exe`, made for NVDA, JAWS and Narrator. It is
  not signed, so Windows may warn you: choose More info, then Run anyway.
  `SonaEducation3-Windows.zip` needs no installing: unpack it and start `SonaEducation3.exe`.

## Run or install on NixOS

```bash
nix-build && ./result/bin/sona-education-3    # or, with flakes: nix run .
bash scripts/install.sh                       # install into your user profile
```

## Keyboard

* **Tab**, **Shift+Tab** and **Enter**, or **Alt** with an underlined letter. **Escape** goes back.
* In a test, **1 to 4** or **A to D** choose an answer and **Enter** goes on.
* On Linux, **Alt+P** goes to the passage, **Alt+T** tells the time left, **F1** is help, **F5**
  repeats the last message, **Ctrl+plus** and **Ctrl+minus** change the text size, and **Ctrl+Q** quits.

## Changing the tests and building

The tests are plain text files in `sona_education_3/exams`. Check them with
`python3 tests/test_content.py`. The other versions are built with:

```bash
cd mobile/android && nix-shell sdk.nix --run ./build.sh
nix-shell -p curl unzip zip nsis librsvg imagemagick python3 --run windows/build.sh
```

## License

Copyright (C) 2026 Sona Education 3 contributors. Licensed under the GNU General Public
License, version 3 or later. The full text is in `LICENSE`.
