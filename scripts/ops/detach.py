# Start a command in its own session (setsid) so signals to the caller's process group don't reach it.
import os, sys
if os.fork(): sys.exit(0)
os.setsid()
if os.fork(): sys.exit(0)
fd = os.open(os.devnull, os.O_RDWR)
for i in (0, 1, 2): os.dup2(fd, i)
os.execvp(sys.argv[1], sys.argv[1:])
