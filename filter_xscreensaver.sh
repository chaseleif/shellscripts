#! /usr/bin/env bash

cat <<EOF
xscreensaver comes with many screensavers
certain screensavers will seg-fault due to missing dependencies or else

this utility automates discovery of at least the seg-faulting screensavers
some screensavers may give a black screen, or otherwise not "fail"

The results will be printed to the screen

**With 277 screensavers, this can take nearly 10 minutes to complete**

Usage:
${BASH_SOURCE[0]}
  run without modifying ~/.xscreensaver

${BASH_SOURCE[0]} -i
  in-place modify ~/.xscreensaver to disable failing screensavers

This script will take a long time
The xscreensaver _daemon should be running_
The xscreensaver _timeout should be long enough_ to complete

EOF

cd /usr/lib64/misc/xscreensaver || exit

mapfile -t enabled < \
  <( \
    awk '/^programs:/{ f = 1 ; next }
      /^[a-zA-Z]*:/{ f = 0 }
      f' "$HOME/.xscreensaver" | \
    grep -Ev '^-' | \
    sed '/^[[:space:]]*$/d' | sed 's/GL://g' | \
    awk '{ print $1 }' )

conflicts=()
for screensaver in "${enabled[@]}" ; do
  pgrep -q "$screensaver" 2>/dev/null || continue
  conflicts+=("$screensaver")
done

printf "Found %d screensavers enabled\n" "${#enabled[@]}"
if [ "${#conflicts[@]}" -gt 0 ] ; then
  printf "Found %d screensavers " "${#conflicts[@]}"
  printf "whose name is currently found in pgrep, pgrep kill will be skipped\n"
fi
printf "Failing screensavers "
if [ "$1" = "-i" ] ; then
  printf "WILL"
else
  printf "will NOT"
fi
printf " be disabled in-place\n"
read -r -p "Continue and run the script? [y/N] " choice

[[ "$choice" =~ [yY].* ]] || exit

skipped=()
failed=()

if command -v xdotool >/dev/null 2>&1 ; then
  xdo() {
    command xdotool "$@"
  }
else 
  xdo() {
    :
  }
fi

for screensaver in "${enabled[@]}" ; do
  if ! [ -x "$screensaver" ] ; then
    skipped+=("$screensaver")
    continue
  fi
  ./"$screensaver" &
  pid="$!"
  for _ in {1..50} ; do
    wid="$(xdo search --pid "$pid" 2>/dev/null | head -n1)" && break
    sleep 0.1
  done
  sleep 1
  if pgrep --quiet --pid "$pid" ; then
    [ -n "$wid" ] && xdo windowquit "$wid" >/dev/null 2>&1
    sleep 1
    if pgrep --quiet --pid "$pid" ; then
      [ -n "$wid" ] && xdo windowkill "$wid" >/dev/null 2>&1
      sleep 0.3
      kill -SIGKILL "$pid" >/dev/null
    fi
    wait "$pid"
    if ! [[ " ${conflicts[*]} " =~ [[:space:]]$screensaver[[:space:]] ]] ; then
      pid="$(pgrep "$screensaver")"
      [ -n "$pid" ] && kill -SIGKILL "$pid"
    fi
  else
    failed+=("$screensaver")
    echo "failed: $screensaver"
  fi
done

printf "skipped:\n"
for screensaver in "${skipped[@]}" ; do
  printf "%s\n" "$screensaver"
done
printf "\nfailed:\n"
for screensaver in "${failed[@]}" ; do
  printf "%s\n" "$screensaver"
done

if [ "$1" = "-i" ] && [ "${#failed[@]}" -gt 0 ] ; then
  for screensaver in "${failed[@]}" ; do
    sed -i "/$screensaver/s/^/-/" "${HOME}/.xscreensaver"
  done
  printf "(disabled failed screensavers)\n"
fi

printf "done\n"
