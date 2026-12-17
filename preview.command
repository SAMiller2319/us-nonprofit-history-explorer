#!/bin/bash
# Double-click this file on a Mac to preview the site on your own computer.
# (Browsers will not load the data if you open index.html directly.)
cd "$(dirname "$0")"
echo "Opening http://localhost:8000  (close this window to stop the preview)"
( sleep 1; open "http://localhost:8000" ) &
python3 -m http.server 8000
