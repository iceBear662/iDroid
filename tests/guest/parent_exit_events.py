# SPDX-License-Identifier: GPL-3.0-or-later
"""An adopted child must see both parent exit and socket EOF, in either order."""
import os
import select
import socket
import time

r,w=os.pipe()
pid=os.fork()
if not pid:
    os.close(r)
    a,b=socket.socketpair()
    ready,signal=os.pipe()
    parent=os.getpid()
    if not os.fork():
        os.close(ready)
        a.close()
        try:
            q=select.kqueue()
            q.control([select.kevent(parent,filter=select.KQ_FILTER_PROC,flags=select.KQ_EV_ADD,
                                     fflags=select.KQ_NOTE_EXIT),
                       select.kevent(b,filter=select.KQ_FILTER_READ,
                                     flags=select.KQ_EV_ADD|select.KQ_EV_CLEAR)],0,0)
            os.write(signal,b'1')
            end=time.monotonic()+3
            done=set()
            while len(done)<2 and time.monotonic()<end:
                for event in q.control(None,4,max(0,end-time.monotonic())):
                    if event.filter==select.KQ_FILTER_PROC:
                        assert event.fflags & select.KQ_NOTE_EXIT
                    else:
                        assert event.flags & select.KQ_EV_EOF
                    done.add(event.filter)
            if done=={select.KQ_FILTER_PROC,select.KQ_FILTER_READ}:
                os.write(w,b'1')
        finally:
            os._exit(0)
    os.close(signal)
    b.close()
    os.read(ready,1)
    os._exit(0)
os.close(w)
assert os.waitpid(pid,0)[1]==0
assert select.select([r],[],[],5)[0] and os.read(r,1)==b'1'
os.close(r)
print("PASS parent NOTE_EXIT and socket EOF")
