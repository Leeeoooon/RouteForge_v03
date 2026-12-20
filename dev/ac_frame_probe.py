"""Temporary AC Python app template, compatible with the simulator's Python runtime."""
import os
import time

_stream = None


def acMain(ac_version):
    global _stream
    _stream = open(os.environ['ROUTEFORGE_FRAME_LOG'], 'w', 1)
    return 'RouteForgeFrameProbe'


def acUpdate(delta_t):
    if _stream is not None and delta_t > 0:
        _stream.write('%.6f,%.8f\n' % (time.time(), delta_t))


def acShutdown():
    if _stream is not None:
        _stream.close()

