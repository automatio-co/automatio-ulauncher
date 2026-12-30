#!/usr/bin/env bash
# Works through the extension in the real Ulauncher 5 on a virtual screen: e2e/run.sh (in a dbus-run-session, with DISPLAY set).
set -eu
ID=com.github.automatio-co.automatio-ulauncher
HOME_OF_EXTENSIONS=~/.local/share/ulauncher/extensions
mkdir -p pictures "$HOME_OF_EXTENSIONS/$ID" ~/.config/ulauncher/ext_preferences
cp -r main.py automatio.py manifest.json versions.json images "$HOME_OF_EXTENSIONS/$ID/"
sed -i 's#^SITE = .*#SITE = "http://127.0.0.1:8765"#' "$HOME_OF_EXTENSIONS/$ID/automatio.py"
python3 -c "import os, pickle, sys; pickle.dump({'api_key': 'test-key', 'keyword': 'aut'}, open(os.path.expanduser('~/.config/ulauncher/ext_preferences/$ID.db'), 'wb'))"

python3 e2e/stand_in.py > asked.log &
openbox &
dunst -conf /dev/null &
xsetroot -solid '#3c4a5c'
ulauncher --hide-window --no-window-shadow -v > ulauncher.log 2>&1 &
sleep 8

shot() { import -window root "pictures/$1.png"; }
open_with() { ulauncher-toggle; sleep 2; xdotool key ctrl+a; xdotool type --delay 60 "$1"; sleep 3; }
expect() { # what, command
  if ! eval "$2"; then echo "NOT TRUE: $1"; shot stopped-here; cat asked.log; tail -60 ulauncher.log; exit 1; fi
}

open_with 'aut '; shot 1-tasks
expect 'the task list was asked for' "grep -q 'GET /api/v1/agent/jobs' asked.log"
xdotool key Return; sleep 2; shot 2-result
xdotool key Return; sleep 1
expect 'the result is on the clipboard' "xclip -o -selection clipboard | grep -q 'Desk C: 60 to 125 cm'"

open_with 'aut compare three standing desks'; shot 3-typed
xdotool key Return; sleep 3; shot 4-working
expect 'the task was given' "grep -q \"POST /api/v1/agent {'goal': 'compare three standing desks'}\" asked.log"
sleep 9; shot 5-done

open_with 'aut standing desks'; xdotool key Down; xdotool key Return; sleep 2; shot 6-search
expect 'the search was made' "grep -q \"web_search {'query': 'standing desks'}\" asked.log"
xdotool key Escape; sleep 1

open_with 'aut example.com/desks'; shot 7-page; xdotool key Return; sleep 2
expect 'the page is on the clipboard' "xclip -o -selection clipboard | grep -q 'Twelve desks'"
expect 'no error in the extension' "! grep -q Traceback ulauncher.log"
echo ALL STEPS PASSED
